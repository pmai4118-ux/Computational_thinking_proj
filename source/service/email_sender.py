"""SMTP email delivery, DNS MX deliverability validation, and IMAP bounce detection (stdlib only)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from html import escape
import imaplib
import logging
from pathlib import Path
import secrets
import smtplib
import socket
import ssl
import struct
from threading import Lock
import time
from typing import Protocol
from uuid import uuid4

logger = logging.getLogger(__name__)

_IMAP_MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

RESERVED_UNROUTABLE_TLDS = frozenset({"invalid", "localhost", "local", "test", "example", "internal"})
RESERVED_UNROUTABLE_DOMAINS = frozenset({"example.com", "example.org", "example.net", "localhost"})

COMMON_DOMAIN_TYPOS: dict[str, str] = {
    "gmial.com": "gmail.com",
    "gmal.com": "gmail.com",
    "gmai.com": "gmail.com",
    "gamil.com": "gmail.com",
    "gnail.com": "gmail.com",
    "gimail.com": "gmail.com",
    "gmaill.com": "gmail.com",
    "gmail.con": "gmail.com",
    "gmail.co": "gmail.com",
    "gmail.cm": "gmail.com",
    "gmail.om": "gmail.com",
    "gmail.vn": "gmail.com",
    "gmai.vn": "gmail.com",
    "hotmial.com": "hotmail.com",
    "hotmal.com": "hotmail.com",
    "hotmail.con": "hotmail.com",
    "outlok.com": "outlook.com",
    "outllok.com": "outlook.com",
    "outlook.con": "outlook.com",
    "yaho.com": "yahoo.com",
    "yahooo.com": "yahoo.com",
    "yahoo.con": "yahoo.com",
    "iclould.com": "icloud.com",
    "icoud.com": "icloud.com",
}

_BOUNCE_INDICATORS = (
    "550 ",
    "550-",
    "5.1.1",
    "5.1.2",
    "5.4.4",
    "address not found",
    "does not exist",
    "user unknown",
    "no such user",
    "unknown user",
    "recipient rejected",
    "undeliverable",
    "could not be delivered",
    "message not delivered",
    "delivery incomplete",
    "domain not found",
    "action: failed",
)

_MX_CACHE_TTL_SECONDS = 600.0
_MX_CACHE_MAX_ENTRIES = 512
_mx_cache_lock = Lock()
_mx_cache: dict[str, tuple[str, float]] = {}


class EmailDeliveryError(RuntimeError):
    """Raised when an outbound verification email could not be delivered."""


class UndeliverableEmailError(EmailDeliveryError):
    """Raised when the recipient email domain cannot receive mail."""


class EmailDomainTypoError(UndeliverableEmailError):
    """Raised when the recipient domain matches a common typo of a major mail provider."""

    def __init__(self, *, suggested_domain: str, suggested_email: str) -> None:
        super().__init__(f"Likely email domain typo; suggested {suggested_domain}.")
        self.suggested_domain = suggested_domain
        self.suggested_email = suggested_email


class EmailSender(Protocol):
    """Contract for sending short-lived account verification codes."""

    def send_registration_otp(
        self,
        *,
        to_email: str,
        display_name: str,
        code: str,
        ttl_minutes: int,
        language: str = "vi",
    ) -> str | None: ...


def _system_dns_servers() -> list[str]:
    servers: list[str] = []
    resolv = Path("/etc/resolv.conf")
    if resolv.is_file():
        try:
            for line in resolv.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if stripped.startswith("nameserver "):
                    parts = stripped.split()
                    if len(parts) >= 2:
                        candidate = parts[1].strip()
                        try:
                            socket.inet_aton(candidate)
                            if candidate not in servers:
                                servers.append(candidate)
                        except OSError:
                            continue
        except OSError:
            pass
    for fallback in ("8.8.8.8", "1.1.1.1"):
        if fallback not in servers:
            servers.append(fallback)
    return servers


def _encode_dns_name(domain: str) -> bytes:
    encoded = bytearray()
    for label in domain.strip(".").split("."):
        raw = label.encode("ascii")
        if not 1 <= len(raw) <= 63:
            raise ValueError("Invalid DNS label length.")
        encoded.append(len(raw))
        encoded.extend(raw)
    encoded.append(0)
    return bytes(encoded)


def _read_dns_name(packet: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    jumped = False
    original_next = offset
    hops = 0
    length = len(packet)

    while offset < length and hops < 16:
        token = packet[offset]
        if token == 0:
            offset += 1
            if not jumped:
                original_next = offset
            break
        if (token & 0xC0) == 0xC0:
            if offset + 1 >= length:
                break
            pointer = ((token & 0x3F) << 8) | packet[offset + 1]
            if not jumped:
                original_next = offset + 2
                jumped = True
            offset = pointer
            hops += 1
            continue
        label_len = token
        start = offset + 1
        end = start + label_len
        if end > length:
            break
        labels.append(packet[start:end].decode("ascii", errors="ignore"))
        offset = end
        if not jumped:
            original_next = offset

    return ".".join(labels).casefold(), original_next


def _query_dns_mx_udp(domain: str, server: str, *, timeout: float = 2.5) -> tuple[str, list[tuple[int, str]]]:
    """Query DNS MX records over UDP (RFC 1035). Returns (status, [(pref, exchange), ...])."""
    txid = secrets.randbits(16)
    header = struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0)
    question = _encode_dns_name(domain) + struct.pack("!HH", 15, 1)  # QTYPE=MX (15), QCLASS=IN (1)
    packet = header + question

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.sendto(packet, (server, 53))
        response, _ = sock.recvfrom(2048)

    if len(response) < 12:
        return "unknown", []
    rx_txid, flags, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", response[:12])
    if rx_txid != txid:
        return "unknown", []
    rcode = flags & 0x000F
    if rcode == 3:
        return "nxdomain", []
    if rcode != 0:
        return "unknown", []

    offset = 12
    for _ in range(qdcount):
        _, offset = _read_dns_name(response, offset)
        offset += 4
        if offset > len(response):
            return "unknown", []

    mx_records: list[tuple[int, str]] = []
    for _ in range(ancount):
        if offset >= len(response):
            break
        _, offset = _read_dns_name(response, offset)
        if offset + 10 > len(response):
            break
        rtype, _, _, rdlength = struct.unpack("!HHIH", response[offset : offset + 10])
        offset += 10
        rdata_end = offset + rdlength
        if rdata_end > len(response):
            break
        if rtype == 15 and rdlength >= 3:
            preference = struct.unpack("!H", response[offset : offset + 2])[0]
            exchange, _ = _read_dns_name(response, offset + 2)
            mx_records.append((preference, exchange))
        offset = rdata_end

    if mx_records:
        if all(pref == 0 and exchange == "" for pref, exchange in mx_records):
            return "null_mx", []
        valid_mx = [(pref, ex) for pref, ex in mx_records if ex]
        if valid_mx:
            return "mx", valid_mx
        return "null_mx", []
    return "no_mx", []


def _check_domain_mx_status(ascii_domain: str, *, timeout: float = 2.5) -> str:
    now = time.monotonic()
    with _mx_cache_lock:
        cached = _mx_cache.get(ascii_domain)
        if cached is not None and cached[1] > now:
            return cached[0]

    result = "unknown"
    for server in _system_dns_servers()[:3]:
        try:
            status, _ = _query_dns_mx_udp(ascii_domain, server, timeout=timeout)
        except (OSError, TimeoutError, ValueError):
            continue
        if status in {"mx", "nxdomain", "null_mx"}:
            result = status
            break
        if status == "no_mx":
            # RFC 5321 fallback: accept domain if it resolves to an A/AAAA address.
            try:
                socket.getaddrinfo(ascii_domain, None)
                result = "a_fallback"
            except socket.gaierror:
                result = "no_mail_host"
            break

    if result != "unknown":
        with _mx_cache_lock:
            if len(_mx_cache) >= _MX_CACHE_MAX_ENTRIES:
                _mx_cache.clear()
            _mx_cache[ascii_domain] = (result, now + _MX_CACHE_TTL_SECONDS)
    return result


def validate_recipient_deliverability(email: str, *, dns_timeout: float = 2.5) -> None:
    """Validate that the recipient email domain is routable and can receive mail."""
    local_part, _, raw_domain = email.strip().rpartition("@")
    domain = raw_domain.casefold().rstrip(".")
    if not local_part or not domain or "." not in domain:
        raise UndeliverableEmailError("Recipient email domain is invalid.")

    suggested = COMMON_DOMAIN_TYPOS.get(domain)
    if suggested is not None:
        raise EmailDomainTypoError(
            suggested_domain=suggested,
            suggested_email=f"{local_part}@{suggested}",
        )

    tld = domain.rsplit(".", 1)[-1]
    if domain in RESERVED_UNROUTABLE_DOMAINS or tld in RESERVED_UNROUTABLE_TLDS:
        raise UndeliverableEmailError(f"Reserved or unroutable email domain: {domain}")

    try:
        ascii_domain = domain.encode("idna").decode("ascii")
    except UnicodeError as error:
        raise UndeliverableEmailError("Recipient domain is not valid IDNA.") from error

    status = _check_domain_mx_status(ascii_domain, timeout=dns_timeout)
    if status in {"nxdomain", "null_mx", "no_mail_host"}:
        raise UndeliverableEmailError(f"Domain cannot receive email ({status}): {domain}")


def _body_looks_like_bounce(raw_text: str) -> bool:
    lowered = raw_text.casefold()
    return any(marker in lowered for marker in _BOUNCE_INDICATORS)


class SmtpEmailSender:
    """Delivers transactional OTP emails over STARTTLS (587) or SSL (465) SMTP,
    with DNS MX pre-validation and optional IMAP bounce detection."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str | None = None,
        use_tls: bool = True,
        timeout_seconds: float = 10.0,
        verify_recipient_domain: bool = True,
        imap_host: str | None = None,
        imap_port: int = 993,
    ) -> None:
        self._host = host.strip()
        self._port = int(port)
        self._username = username.strip()
        cleaned_password = password
        if self._host.casefold() == "smtp.gmail.com":
            compact = "".join(password.split())
            if len(compact) == 16 and compact.isascii() and compact.isalpha():
                cleaned_password = compact
        self._password = cleaned_password
        self._from_email = (from_email or username).strip()
        self._use_tls = bool(use_tls)
        self._timeout_seconds = float(timeout_seconds)
        self._verify_recipient_domain = bool(verify_recipient_domain)
        if imap_host is not None:
            self._imap_host: str | None = imap_host.strip() or None
        elif self._host.casefold() == "smtp.gmail.com":
            self._imap_host = "imap.gmail.com"
        else:
            self._imap_host = None
        self._imap_port = int(imap_port)

    def _build_message(
        self,
        *,
        to_email: str,
        display_name: str,
        code: str,
        ttl_minutes: int,
        language: str,
        message_id: str,
    ) -> EmailMessage:
        is_en = (language or "vi").strip().casefold() == "en"
        safe_name = display_name.strip() or ("there" if is_en else "bạn")
        msg = EmailMessage()
        msg["From"] = f"interviewUS <{self._from_email}>"
        msg["To"] = to_email
        msg["Message-ID"] = message_id

        if is_en:
            msg["Subject"] = f"[interviewUS] Your verification code: {code}"
            plain = (
                f"Hello {safe_name},\n\n"
                f"Use the 6-digit code below to complete your interviewUS registration:\n\n"
                f"    {code}\n\n"
                f"This code expires in {ttl_minutes} minutes.\n"
                f"If you did not request an account, you can safely ignore this email.\n"
            )
            html = f"""<!doctype html>
<html lang="en">
<body style="margin:0;padding:24px;background:#F7F5F0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#17181F;">
  <div style="max-width:480px;margin:0 auto;background:#FFFFFF;border:1px solid #E5E1D8;border-radius:12px;padding:28px;">
    <p style="margin:0 0 12px;font-size:15px;font-weight:600;color:#213A8F;">interviewUS</p>
    <h1 style="margin:0 0 12px;font-size:20px;line-height:1.35;">Verify your email address</h1>
    <p style="margin:0 0 18px;font-size:14px;line-height:1.6;color:#4B5063;">
      Hello {escape(safe_name)}, enter the 6-digit code below to finish creating your account:
    </p>
    <div style="margin:0 0 18px;padding:16px;border-radius:10px;background:#F3F5FA;border:1px solid #D9E0F2;text-align:center;">
      <span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:30px;font-weight:700;letter-spacing:8px;color:#213A8F;">{escape(code)}</span>
    </div>
    <p style="margin:0 0 8px;font-size:13px;color:#5D6275;">This code is valid for <strong>{ttl_minutes} minutes</strong>.</p>
    <p style="margin:0;font-size:12px;color:#7A8094;">If you did not sign up for interviewUS, please ignore this email.</p>
  </div>
</body>
</html>"""
        else:
            msg["Subject"] = f"[interviewUS] Mã xác nhận đăng ký: {code}"
            plain = (
                f"Xin chào {safe_name},\n\n"
                f"Nhập mã xác nhận gồm 6 chữ số sau để hoàn tất đăng ký tài khoản interviewUS:\n\n"
                f"    {code}\n\n"
                f"Mã có hiệu lực trong {ttl_minutes} phút.\n"
                f"Nếu bạn không thực hiện yêu cầu đăng ký này, hãy bỏ qua email này.\n"
            )
            html = f"""<!doctype html>
<html lang="vi">
<body style="margin:0;padding:24px;background:#F7F5F0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#17181F;">
  <div style="max-width:480px;margin:0 auto;background:#FFFFFF;border:1px solid #E5E1D8;border-radius:12px;padding:28px;">
    <p style="margin:0 0 12px;font-size:15px;font-weight:600;color:#213A8F;">interviewUS</p>
    <h1 style="margin:0 0 12px;font-size:20px;line-height:1.35;">Xác nhận địa chỉ email của bạn</h1>
    <p style="margin:0 0 18px;font-size:14px;line-height:1.6;color:#4B5063;">
      Xin chào {escape(safe_name)}, hãy nhập mã gồm 6 chữ số dưới đây để hoàn tất tạo tài khoản:
    </p>
    <div style="margin:0 0 18px;padding:16px;border-radius:10px;background:#F3F5FA;border:1px solid #D9E0F2;text-align:center;">
      <span style="font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:30px;font-weight:700;letter-spacing:8px;color:#213A8F;">{escape(code)}</span>
    </div>
    <p style="margin:0 0 8px;font-size:13px;color:#5D6275;">Mã xác nhận có hiệu lực trong <strong>{ttl_minutes} phút</strong>.</p>
    <p style="margin:0;font-size:12px;color:#7A8094;">Nếu bạn không thực hiện đăng ký tài khoản interviewUS, hãy bỏ qua email này.</p>
  </div>
</body>
</html>"""

        msg.set_content(plain)
        msg.add_alternative(html, subtype="html")
        return msg

    def send_registration_otp(
        self,
        *,
        to_email: str,
        display_name: str,
        code: str,
        ttl_minutes: int,
        language: str = "vi",
    ) -> str:
        if self._verify_recipient_domain:
            validate_recipient_deliverability(to_email)

        from_domain = self._from_email.rpartition("@")[2].strip() or "interviewus.local"
        message_id = f"<interviewus-otp-{uuid4().hex}@{from_domain}>"
        message = self._build_message(
            to_email=to_email,
            display_name=display_name,
            code=code,
            ttl_minutes=ttl_minutes,
            language=language,
            message_id=message_id,
        )
        context = ssl.create_default_context()
        try:
            if self._port == 465:
                with smtplib.SMTP_SSL(
                    self._host,
                    self._port,
                    timeout=self._timeout_seconds,
                    context=context,
                ) as server:
                    server.login(self._username, self._password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(
                    self._host,
                    self._port,
                    timeout=self._timeout_seconds,
                ) as server:
                    server.ehlo()
                    if self._use_tls:
                        server.starttls(context=context)
                        server.ehlo()
                    server.login(self._username, self._password)
                    server.send_message(message)
        except smtplib.SMTPRecipientsRefused as error:
            raise UndeliverableEmailError("SMTP server refused recipient address.") from error
        except (smtplib.SMTPException, OSError) as error:
            logger.warning(
                "Failed to deliver registration OTP via SMTP host=%s port=%s (%s)",
                self._host,
                self._port,
                type(error).__name__,
            )
            raise EmailDeliveryError("SMTP email delivery failed.") from error
        return message_id

    def check_registration_bounce(
        self,
        *,
        to_email: str,
        message_id: str | None,
        sent_at: datetime,
    ) -> bool:
        """Inspect recent mailer-daemon DSN bounce emails in sender inbox (read-only)."""
        if not self._imap_host:
            return False

        target_email = to_email.strip().casefold()
        bare_msg_id = (message_id or "").strip().strip("<>").casefold()
        cutoff = sent_at.astimezone(UTC) - timedelta(minutes=2)
        since_day = (datetime.now(UTC) - timedelta(days=1))
        since_imap = f"{since_day.day:02d}-{_IMAP_MONTHS[since_day.month - 1]}-{since_day.year}"

        imap: imaplib.IMAP4_SSL | None = None
        try:
            imap = imaplib.IMAP4_SSL(
                self._imap_host,
                self._imap_port,
                timeout=6.0,
                ssl_context=ssl.create_default_context(),
            )
            imap.login(self._username, self._password)
            status, _ = imap.select("INBOX", readonly=True)
            if status != "OK":
                return False

            status, data = imap.search(
                None, "SINCE", since_imap, "FROM", '"mailer-daemon"'
            )
            if status != "OK" or not data or not data[0]:
                return False

            msg_nums = data[0].split()[-12:]
            for msg_num in reversed(msg_nums):
                fetch_status, parts = imap.fetch(
                    msg_num,
                    "(BODY.PEEK[HEADER.FIELDS (DATE SUBJECT FROM)] BODY.PEEK[TEXT])",
                )
                if fetch_status != "OK" or not parts:
                    continue
                header_text = ""
                body_chunks: list[str] = []
                for item in parts:
                    if not isinstance(item, tuple) or len(item) < 2:
                        continue
                    meta = item[0].decode("latin-1", errors="ignore").upper()
                    chunk = item[1].decode("utf-8", errors="replace")
                    if "HEADER.FIELDS" in meta:
                        header_text = chunk
                    else:
                        body_chunks.append(chunk)
                full_text = header_text + "\n" + "\n".join(body_chunks)
                lowered = full_text.casefold()
                if not _body_looks_like_bounce(lowered):
                    continue

                if bare_msg_id and bare_msg_id in lowered:
                    return True

                if target_email and target_email in lowered:
                    msg_date = _parse_header_date(header_text)
                    if msg_date is None or msg_date >= cutoff:
                        return True
        except (imaplib.IMAP4.error, OSError, TimeoutError, ValueError) as error:
            logger.debug(
                "Skipping IMAP bounce check on host=%s (%s)",
                self._imap_host,
                type(error).__name__,
            )
            return False
        finally:
            if imap is not None:
                try:
                    imap.logout()
                except Exception:
                    pass
        return False


def _parse_header_date(header_text: str) -> datetime | None:
    for line in header_text.splitlines():
        if line.casefold().startswith("date:"):
            raw = line.split(":", 1)[1].strip()
            try:
                parsed = parsedate_to_datetime(raw)
                if parsed.tzinfo is None:
                    return parsed.replace(tzinfo=UTC)
                return parsed.astimezone(UTC)
            except (TypeError, ValueError, OverflowError):
                return None
    return None


__all__ = [
    "COMMON_DOMAIN_TYPOS",
    "EmailDeliveryError",
    "EmailDomainTypoError",
    "EmailSender",
    "SmtpEmailSender",
    "UndeliverableEmailError",
    "validate_recipient_deliverability",
]
