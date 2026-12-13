"""SMTP email delivery for registration OTP verification (stdlib smtplib, zero extra deps)."""

from __future__ import annotations

from email.message import EmailMessage
from html import escape
import logging
import smtplib
import ssl
from typing import Protocol

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when an outbound verification email could not be delivered."""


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
    ) -> None: ...


class SmtpEmailSender:
    """Delivers transactional OTP emails over STARTTLS (587) or SSL (465) SMTP."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        from_email: str | None = None,
        use_tls: bool = True,
        timeout_seconds: float = 15.0,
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

    def _build_message(
        self,
        *,
        to_email: str,
        display_name: str,
        code: str,
        ttl_minutes: int,
        language: str,
    ) -> EmailMessage:
        is_en = (language or "vi").strip().casefold() == "en"
        safe_name = display_name.strip() or ("there" if is_en else "bạn")
        msg = EmailMessage()
        msg["From"] = f"interviewUS <{self._from_email}>"
        msg["To"] = to_email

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
    ) -> None:
        message = self._build_message(
            to_email=to_email,
            display_name=display_name,
            code=code,
            ttl_minutes=ttl_minutes,
            language=language,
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
        except (smtplib.SMTPException, OSError) as error:
            logger.warning(
                "Failed to deliver registration OTP via SMTP host=%s port=%s (%s)",
                self._host,
                self._port,
                type(error).__name__,
            )
            raise EmailDeliveryError("SMTP email delivery failed.") from error


__all__ = ["EmailDeliveryError", "EmailSender", "SmtpEmailSender"]
