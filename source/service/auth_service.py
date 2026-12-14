"""Account registration and local email/password authentication."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import base64
from collections.abc import Callable
import hashlib
import hmac
import logging
import os
from pathlib import Path
import re
import secrets
from threading import Lock
import time
import unicodedata
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4
from zxcvbn import zxcvbn

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from source.Model.account import Account, PendingRegistration
from source.Model.candidate_profile import CandidateProfile
from source.Model.identity import hash_owner_token
from source.Model.repositories.account_repository import (
    AccountExistsError,
    AccountRepository,
    SQLiteAccountRepository,
)
from source.service.email_sender import (
    EmailDeliveryError,
    EmailDomainTypoError,
    EmailSender,
    UndeliverableEmailError,
)
from source.service.notification_service import NotificationService

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
logger = logging.getLogger(__name__)
BLOCKED_PASSWORDS = frozenset({
    "123456789012345", "1234567890123456", "passwordpassword", "password123456",
    "qwerty123456789", "letmeinletmein", "iloveyouiloveyou", "adminadminadmin",
})
PHONE_PATTERN = re.compile(r"^\+?[\d\s().-]{7,30}$")
CAREER_STAGES = frozenset({"", "intern", "fresher", "junior"})


class AuthError(ValueError):
    """Safe user-facing authentication failure."""


class AuthenticationFailed(AuthError):
    """The provided email and password did not authenticate."""


class LoginRateLimited(AuthError):
    """Too many recent authentication failures."""


class InvalidPassword(AuthError):
    """The password does not satisfy the documented minimum rules."""


class EmailSuggestionError(AuthError):
    """The email domain looks mistyped and has a likely intended correction."""

    def __init__(self, message: str, *, suggested_email: str) -> None:
        super().__init__(message)
        self.suggested_email = suggested_email


@dataclass(frozen=True, slots=True)
class PendingRegistrationStatus:
    email: str
    display_name: str
    cooldown_seconds: int
    delivery_bounced: bool = False


def normalize_email(value: str) -> str:
    email = value.strip().casefold()
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise AuthError("Nhập địa chỉ email hợp lệ, ví dụ ten@gmail.com.")
    local_part, domain = email.rsplit("@", 1)
    if len(local_part.encode("utf-8")) > 64 or any(
        not part or part.startswith("-") or part.endswith("-")
        for part in domain.split(".")
    ):
        raise AuthError("Địa chỉ email chưa hợp lệ.")
    return email


def normalize_display_name(value: str) -> str:
    name = " ".join(value.split())
    if not 1 <= len(name) <= 100:
        raise AuthError("Nhập họ và tên từ 1 đến 100 ký tự.")
    if any(ord(char) < 32 for char in name):
        raise AuthError("Họ và tên chứa ký tự không hợp lệ.")
    return name


class AuthService:
    PASSWORD_MIN_LENGTH = 8
    PASSWORD_MAX_LENGTH = 256
    LOGIN_LIMIT = 10
    LOGIN_WINDOW = timedelta(minutes=15)
    OTP_LENGTH = 6
    OTP_MAX_ATTEMPTS = 5
    PENDING_RETENTION_GRACE = timedelta(hours=1)

    def __init__(
        self,
        repository: AccountRepository,
        *,
        signing_key: str | None,
        key_file: Path | None,
        notification_service: NotificationService | None = None,
        email_sender: EmailSender | None = None,
        require_email_verification: bool = False,
        otp_ttl_minutes: int = 10,
        otp_resend_cooldown_seconds: int = 60,
    ) -> None:
        if require_email_verification and email_sender is None:
            raise ValueError("EmailSender is required when email verification is enabled.")
        self._repository = repository
        self._notification_service = notification_service
        self._email_sender = email_sender
        self._require_email_verification = bool(require_email_verification)
        self._otp_ttl_minutes = max(1, int(otp_ttl_minutes))
        self._otp_resend_cooldown_seconds = max(5, int(otp_resend_cooldown_seconds))
        self._signing_key = self._load_signing_key(signing_key, key_file)
        self._bounce_check_lock = Lock()
        self._last_bounce_check: dict[str, float] = {}
        self._hasher = PasswordHasher(
            time_cost=2,
            memory_cost=19_456,
            parallelism=1,
            hash_len=32,
            salt_len=16,
        )
        self._dummy_hash = self._hasher.hash(secrets.token_urlsafe(24))

    @property
    def email_verification_required(self) -> bool:
        return self._require_email_verification and self._email_sender is not None

    @property
    def otp_ttl_minutes(self) -> int:
        return self._otp_ttl_minutes

    @property
    def otp_resend_cooldown_seconds(self) -> int:
        return self._otp_resend_cooldown_seconds

    @staticmethod
    def _load_signing_key(configured: str | None, key_file: Path | None) -> bytes:
        if configured:
            key = configured.encode("utf-8")
            if len(key) < 32:
                raise ValueError("AUTH_SECRET_KEY must contain at least 32 bytes.")
            return key
        if key_file is None:
            return secrets.token_bytes(32)
        key_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            key = key_file.read_bytes()
            if len(key) < 32:
                raise RuntimeError("Local authentication key is invalid; replace it before startup.")
            return key
        key = secrets.token_bytes(32)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(key)
        return key

    @staticmethod
    def _password_bytes(password: str) -> str:
        return unicodedata.normalize("NFC", password)

    def validate_password(self, password: str, email: str) -> str:
        normalized = self._password_bytes(password)
        if not self.PASSWORD_MIN_LENGTH <= len(normalized) <= self.PASSWORD_MAX_LENGTH:
            raise InvalidPassword("Mật khẩu cần dài từ 8 đến 256 ký tự.")
        if normalized.casefold() in BLOCKED_PASSWORDS:
            raise InvalidPassword("Mật khẩu này quá phổ biến. Hãy chọn một cụm từ dài và riêng cho tài khoản.")
        local_part = email.split("@", 1)[0]
        if len(local_part) >= 4 and local_part.casefold() in normalized.casefold():
            raise InvalidPassword("Không dùng tên email làm một phần mật khẩu.")
        strength = zxcvbn(normalized, user_inputs=[local_part, "interviewus"])
        if strength["score"] < 3:
            raise InvalidPassword(
                "Mật khẩu dễ đoán. Hãy dùng một cụm từ dài hơn, ít phổ biến hơn."
            )
        return normalized

    def _fingerprints(self, email: str, client_ip: str | None) -> tuple[str, ...]:
        values = ["email:" + email]
        if client_ip:
            values.append("ip:" + client_ip)
        return tuple(
            hmac.new(self._signing_key, value.encode("utf-8"), hashlib.sha256).hexdigest()
            for value in values
        )

    def _is_limited(self, fingerprints: tuple[str, ...]) -> bool:
        return self._repository.rate_limited(
            fingerprints, datetime.now(UTC) - self.LOGIN_WINDOW, self.LOGIN_LIMIT
        )

    def owner_token(self, account: Account) -> str:
        digest = hmac.new(
            self._signing_key,
            b"interview-owner:" + account.account_id.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        signature = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return f"account_{account.account_id}.{signature}"

    def account_for_owner_token(self, token: str | None) -> Account | None:
        if not token or not token.startswith("account_"):
            return None
        try:
            account_id, signature = token.removeprefix("account_").split(".", 1)
        except ValueError:
            return None
        account = self._repository.find_by_id(account_id)
        if account is None:
            return None
        expected = self.owner_token(account).rsplit(".", 1)[1]
        return account if hmac.compare_digest(signature, expected) else None

    def candidate_profile(self, account_id: str) -> CandidateProfile:
        if self._repository.find_by_id(account_id) is None:
            raise AuthError("Không tìm thấy tài khoản.")
        return self._repository.get_candidate_profile(account_id)

    def update_candidate_profile(
        self,
        account_id: str,
        *,
        display_name: str,
        phone: str,
        linkedin_url: str,
        github_url: str,
        university: str,
        major: str,
        graduation_year: str,
        semester: str,
        career_stage: str,
        target_position: str,
    ) -> CandidateProfile:
        account = self._repository.find_by_id(account_id)
        if account is None:
            raise AuthError("Không tìm thấy tài khoản.")

        clean_name = normalize_display_name(display_name)
        clean_phone = phone.strip()
        if clean_phone and (
            not PHONE_PATTERN.fullmatch(clean_phone)
            or not 7 <= sum(char.isdigit() for char in clean_phone) <= 15
        ):
            raise AuthError("Số điện thoại cần có từ 7 đến 15 chữ số.")

        clean_university = self._profile_text(university, "Tên trường", 200)
        clean_major = self._profile_text(major, "Chuyên ngành", 120)
        clean_target = self._profile_text(target_position, "Vị trí mục tiêu", 120)
        clean_stage = career_stage.strip().casefold()
        if clean_stage not in CAREER_STAGES:
            raise AuthError("Chọn trình độ thực tế trong danh sách.")

        clean_year = self._optional_integer(
            graduation_year, "Năm tốt nghiệp", minimum=1950,
            maximum=datetime.now().year + 10,
        )
        clean_semester = self._optional_integer(
            semester, "Kỳ học", minimum=1, maximum=12,
        )
        profile = CandidateProfile(
            account_id=account_id,
            phone=clean_phone,
            linkedin_url=self._profile_url(
                linkedin_url, label="LinkedIn", allowed_hosts={"linkedin.com", "www.linkedin.com"},
                path_prefix="/in/",
            ),
            github_url=self._profile_url(
                github_url, label="GitHub", allowed_hosts={"github.com", "www.github.com"},
                path_prefix="/", single_profile_segment=True,
            ),
            university=clean_university,
            major=clean_major,
            graduation_year=clean_year,
            semester=clean_semester,
            career_stage=clean_stage,
            target_position=clean_target,
        )
        self._repository.save_candidate_profile(profile, display_name=clean_name)
        return profile

    @staticmethod
    def _profile_text(value: str, label: str, max_length: int) -> str:
        normalized = " ".join(value.split())
        if len(normalized) > max_length or any(ord(char) < 32 for char in normalized):
            raise AuthError(f"{label} không được vượt quá {max_length} ký tự.")
        return normalized

    @staticmethod
    def _optional_integer(
        value: str, label: str, *, minimum: int, maximum: int
    ) -> int | None:
        raw = value.strip()
        if not raw:
            return None
        if not raw.isdecimal():
            raise AuthError(f"{label} cần là một số hợp lệ.")
        number = int(raw)
        if not minimum <= number <= maximum:
            raise AuthError(f"{label} cần nằm trong khoảng {minimum}–{maximum}.")
        return number

    @staticmethod
    def _profile_url(
        value: str,
        *,
        label: str,
        allowed_hosts: set[str],
        path_prefix: str,
        single_profile_segment: bool = False,
    ) -> str:
        raw = value.strip()
        if not raw:
            return ""
        if len(raw) > 300 or any(ord(char) < 32 for char in raw):
            raise AuthError(f"Liên kết {label} chưa hợp lệ.")
        candidate = raw if "://" in raw else "https://" + raw
        try:
            parsed = urlsplit(candidate)
            host = (parsed.hostname or "").casefold()
            port = parsed.port
        except ValueError:
            raise AuthError(f"Liên kết {label} chưa hợp lệ.") from None
        path = parsed.path.rstrip("/")
        path_parts = [part for part in path.split("/") if part]
        valid_path = path.startswith(path_prefix) and bool(path_parts)
        if single_profile_segment:
            valid_path = valid_path and len(path_parts) == 1
        if (
            parsed.scheme.casefold() not in {"http", "https"}
            or host not in allowed_hosts
            or port is not None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or not valid_path
        ):
            raise AuthError(f"Nhập liên kết hồ sơ {label} hợp lệ.")
        return urlunsplit(("https", host, path, "", ""))

    def change_password(
        self, account_id: str, current_password: str, new_password: str
    ) -> None:
        account = self._repository.find_by_id(account_id)
        if account is None or not account.password_hash:
            raise AuthError("Không tìm thấy thông tin tài khoản để đổi mật khẩu.")
        try:
            matches = self._hasher.verify(
                account.password_hash, self._password_bytes(current_password)
            )
        except (VerifyMismatchError, VerificationError, InvalidHashError, TypeError):
            matches = False
        if not matches:
            raise AuthError("Mật khẩu hiện tại chưa đúng.")
        normalized_new = self.validate_password(new_password, account.email)
        if hmac.compare_digest(
            self._password_bytes(current_password).encode("utf-8"),
            normalized_new.encode("utf-8"),
        ):
            raise InvalidPassword("Mật khẩu mới cần khác mật khẩu hiện tại.")
        if not self._repository.update_password_hash(
            account_id, self._hasher.hash(normalized_new)
        ):
            raise AuthError("Không thể cập nhật mật khẩu. Hãy thử lại.")
        if self._notification_service is not None:
            self._record_account_notification(
                self._notification_service.record_password_changed,
                hash_owner_token(self.owner_token(account)),
            )

    def _finalize_account(
        self,
        account: Account,
        previous_owner_hash: str | None,
    ) -> tuple[Account, str]:
        self._repository.create(account)
        owner_token = self.owner_token(account)
        account_owner_hash = hash_owner_token(owner_token)
        if previous_owner_hash:
            self._repository.claim_anonymous_history(
                previous_owner_hash, account_owner_hash
            )
            if self._notification_service is not None:
                self._record_account_notification(
                    self._notification_service.transfer_owner,
                    previous_owner_hash,
                    account_owner_hash,
                )
        if self._notification_service is not None:
            self._record_account_notification(
                self._notification_service.record_account_created,
                account_owner_hash,
            )
        return account, owner_token

    def register(
        self, display_name_input: str, email_input: str, password: str,
        anonymous_owner_token: str | None,
    ) -> tuple[Account, str]:
        email = normalize_email(email_input)
        display_name = normalize_display_name(display_name_input)
        safe_password = self.validate_password(password, email)
        account = Account(
            account_id=uuid4().hex,
            email=email,
            password_hash=self._hasher.hash(safe_password),
            created_at=datetime.now(UTC),
            display_name=display_name,
        )
        cleaned_anon = (anonymous_owner_token or "").strip()
        previous_owner_hash = (
            hash_owner_token(cleaned_anon)
            if cleaned_anon and not cleaned_anon.startswith("account_")
            else None
        )
        return self._finalize_account(account, previous_owner_hash)

    @classmethod
    def _generate_otp_code(cls) -> str:
        return f"{secrets.randbelow(10 ** cls.OTP_LENGTH):0{cls.OTP_LENGTH}d}"

    def _hash_otp_code(self, email: str, code: str) -> str:
        payload = f"interview-otp:{email}:{code}".encode("utf-8")
        return hmac.new(self._signing_key, payload, hashlib.sha256).hexdigest()

    def _pending_token(self, email: str) -> str:
        encoded_email = base64.urlsafe_b64encode(email.encode("utf-8")).decode("ascii").rstrip("=")
        digest = hmac.new(
            self._signing_key,
            b"interview-pending-reg:" + email.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        signature = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return f"pending_{encoded_email}.{signature}"

    def pending_email_from_token(self, token: str | None) -> str | None:
        if not token or not token.startswith("pending_"):
            return None
        try:
            encoded_email, signature = token.removeprefix("pending_").split(".", 1)
            padding = "=" * (-len(encoded_email) % 4)
            email = base64.urlsafe_b64decode(encoded_email + padding).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return None
        expected = self._pending_token(email).rsplit(".", 1)[1]
        return email if hmac.compare_digest(signature, expected) else None

    def _remaining_cooldown(self, last_sent_at: datetime, now: datetime) -> int:
        elapsed = (now - last_sent_at.astimezone(UTC)).total_seconds()
        remaining = self._otp_resend_cooldown_seconds - elapsed
        if remaining <= 0:
            return 0
        return int(remaining) + (1 if remaining % 1 > 0 else 0)

    def start_registration_verification(
        self,
        display_name_input: str,
        email_input: str,
        password: str,
        anonymous_owner_token: str | None,
        *,
        language: str = "vi",
    ) -> tuple[str, str, int]:
        if self._email_sender is None:
            raise AuthError(
                "Không thể gửi email xác nhận lúc này. Vui lòng kiểm tra lại cấu hình SMTP hoặc thử lại sau."
            )
        email = normalize_email(email_input)
        display_name = normalize_display_name(display_name_input)
        safe_password = self.validate_password(password, email)
        if self._repository.find_by_email(email) is not None:
            raise AccountExistsError("That email is already registered.")

        now = datetime.now(UTC)
        self._repository.purge_expired_pending_registrations(now - self.PENDING_RETENTION_GRACE)
        existing = self._repository.get_pending_registration(email)
        if existing is not None and self._remaining_cooldown(existing.last_sent_at, now) > 0:
            raise AuthError(
                "Mã xác nhận vừa được gửi tới email này. Hãy kiểm tra hộp thư hoặc đợi ít phút trước khi yêu cầu mã mới."
            )

        cleaned_anon = (anonymous_owner_token or "").strip()
        anon_hash = (
            hash_owner_token(cleaned_anon)
            if cleaned_anon and not cleaned_anon.startswith("account_")
            else None
        )
        password_hash = self._hasher.hash(safe_password)
        code = self._generate_otp_code()
        code_hash = self._hash_otp_code(email, code)

        try:
            message_id = self._email_sender.send_registration_otp(
                to_email=email,
                display_name=display_name,
                code=code,
                ttl_minutes=self._otp_ttl_minutes,
                language=language,
            )
        except EmailDomainTypoError as error:
            raise EmailSuggestionError(
                "Tên miền email có vẻ bị gõ nhầm. Hãy kiểm tra và sửa lại địa chỉ email.",
                suggested_email=error.suggested_email,
            ) from error
        except UndeliverableEmailError as error:
            raise AuthError(
                "Địa chỉ email hoặc tên miền không tồn tại nên không thể nhận thư. Vui lòng kiểm tra và sửa lại email."
            ) from error
        except EmailDeliveryError as error:
            raise AuthError(
                "Không thể gửi email xác nhận lúc này. Vui lòng kiểm tra lại cấu hình SMTP hoặc thử lại sau."
            ) from error

        pending = PendingRegistration(
            email=email,
            display_name=display_name,
            password_hash=password_hash,
            code_hash=code_hash,
            created_at=now,
            expires_at=now + timedelta(minutes=self._otp_ttl_minutes),
            last_sent_at=now,
            attempts=0,
            anonymous_owner_token_hash=anon_hash,
            last_message_id=message_id if isinstance(message_id, str) else None,
            delivery_bounced=False,
        )
        self._repository.save_pending_registration(pending)
        with self._bounce_check_lock:
            self._last_bounce_check.pop(email, None)
        return self._pending_token(email), email, self._otp_resend_cooldown_seconds

    def get_pending_registration_status(
        self, pending_token: str | None
    ) -> PendingRegistrationStatus | None:
        email = self.pending_email_from_token(pending_token)
        if email is None:
            return None
        if self._repository.find_by_email(email) is not None:
            self._repository.delete_pending_registration(email)
            return None
        pending = self._repository.get_pending_registration(email)
        if pending is None:
            return None
        now = datetime.now(UTC)
        return PendingRegistrationStatus(
            email=pending.email,
            display_name=pending.display_name,
            cooldown_seconds=self._remaining_cooldown(pending.last_sent_at, now),
            delivery_bounced=pending.delivery_bounced,
        )

    def check_registration_delivery_status(
        self, pending_token: str | None
    ) -> dict[str, object]:
        email = self.pending_email_from_token(pending_token)
        if email is None:
            return {"state": "none"}
        if self._repository.find_by_email(email) is not None:
            self._repository.delete_pending_registration(email)
            return {"state": "none"}
        pending = self._repository.get_pending_registration(email)
        if pending is None:
            return {"state": "none"}
        if pending.delivery_bounced:
            return {"state": "bounced", "email": pending.email}

        checker = getattr(self._email_sender, "check_registration_bounce", None)
        if not callable(checker):
            return {"state": "sent", "email": pending.email}

        now_mono = time.monotonic()
        with self._bounce_check_lock:
            last_checked = self._last_bounce_check.get(email, 0.0)
            if now_mono - last_checked < 4.0:
                return {"state": "sent", "email": pending.email}
            if len(self._last_bounce_check) > 512:
                self._last_bounce_check.clear()
            self._last_bounce_check[email] = now_mono

        if checker(
            to_email=pending.email,
            message_id=pending.last_message_id,
            sent_at=pending.last_sent_at,
        ):
            self._repository.mark_pending_registration_bounced(pending.email)
            return {"state": "bounced", "email": pending.email}
        return {"state": "sent", "email": pending.email}

    def cancel_pending_registration(
        self, pending_token: str | None
    ) -> tuple[str, str] | None:
        email = self.pending_email_from_token(pending_token)
        if email is None:
            return None
        pending = self._repository.get_pending_registration(email)
        self._repository.delete_pending_registration(email)
        with self._bounce_check_lock:
            self._last_bounce_check.pop(email, None)
        if pending is None:
            return None
        return pending.display_name, pending.email

    def verify_registration_otp(
        self, pending_token: str | None, code_input: str
    ) -> tuple[Account, str]:
        email = self.pending_email_from_token(pending_token)
        if email is None:
            raise AuthError(
                "Phiên xác nhận email không hợp lệ hoặc đã hết hạn. Vui lòng đăng ký lại."
            )
        pending = self._repository.get_pending_registration(email)
        if pending is None:
            raise AuthError(
                "Phiên xác nhận email không hợp lệ hoặc đã hết hạn. Vui lòng đăng ký lại."
            )
        if self._repository.find_by_email(email) is not None:
            self._repository.delete_pending_registration(email)
            raise AccountExistsError("That email is already registered.")

        now = datetime.now(UTC)
        if pending.expires_at.astimezone(UTC) <= now:
            raise AuthError("Mã xác nhận đã hết hạn. Hãy bấm Gửi lại mã hoặc đăng ký lại.")
        if pending.attempts >= self.OTP_MAX_ATTEMPTS:
            raise AuthError(
                "Bạn đã nhập sai mã quá 5 lần. Hãy bấm Gửi lại mã để nhận mã mới."
            )

        normalized_code = "".join(code_input.split())
        if not (
            len(normalized_code) == self.OTP_LENGTH
            and normalized_code.isascii()
            and normalized_code.isdigit()
        ):
            raise AuthError("Nhập đúng mã xác nhận gồm 6 chữ số từ email.")

        expected_hash = self._hash_otp_code(email, normalized_code)
        if not hmac.compare_digest(pending.code_hash, expected_hash):
            attempts = self._repository.increment_pending_registration_attempts(email)
            if attempts >= self.OTP_MAX_ATTEMPTS:
                raise AuthError(
                    "Bạn đã nhập sai mã quá 5 lần. Hãy bấm Gửi lại mã để nhận mã mới."
                )
            raise AuthError(
                "Mã xác nhận chưa đúng. Vui lòng kiểm tra lại hộp thư và thử lại."
            )

        account = Account(
            account_id=uuid4().hex,
            email=pending.email,
            password_hash=pending.password_hash,
            created_at=now,
            display_name=pending.display_name,
        )
        created_account, owner_token = self._finalize_account(
            account, pending.anonymous_owner_token_hash
        )
        self._repository.delete_pending_registration(pending.email)
        return created_account, owner_token

    def resend_registration_otp(
        self, pending_token: str | None, *, language: str = "vi"
    ) -> tuple[str, int]:
        if self._email_sender is None:
            raise AuthError(
                "Không thể gửi email xác nhận lúc này. Vui lòng kiểm tra lại cấu hình SMTP hoặc thử lại sau."
            )
        email = self.pending_email_from_token(pending_token)
        if email is None:
            raise AuthError(
                "Phiên xác nhận email không hợp lệ hoặc đã hết hạn. Vui lòng đăng ký lại."
            )
        pending = self._repository.get_pending_registration(email)
        if pending is None:
            raise AuthError(
                "Phiên xác nhận email không hợp lệ hoặc đã hết hạn. Vui lòng đăng ký lại."
            )
        if self._repository.find_by_email(email) is not None:
            self._repository.delete_pending_registration(email)
            raise AccountExistsError("That email is already registered.")

        now = datetime.now(UTC)
        if self._remaining_cooldown(pending.last_sent_at, now) > 0:
            raise AuthError(
                "Vui lòng đợi hết thời gian chờ trước khi gửi lại mã xác nhận."
            )

        code = self._generate_otp_code()
        code_hash = self._hash_otp_code(email, code)
        try:
            message_id = self._email_sender.send_registration_otp(
                to_email=pending.email,
                display_name=pending.display_name,
                code=code,
                ttl_minutes=self._otp_ttl_minutes,
                language=language,
            )
        except EmailDomainTypoError as error:
            raise EmailSuggestionError(
                "Tên miền email có vẻ bị gõ nhầm. Hãy kiểm tra và sửa lại địa chỉ email.",
                suggested_email=error.suggested_email,
            ) from error
        except UndeliverableEmailError as error:
            raise AuthError(
                "Địa chỉ email hoặc tên miền không tồn tại nên không thể nhận thư. Vui lòng kiểm tra và sửa lại email."
            ) from error
        except EmailDeliveryError as error:
            raise AuthError(
                "Không thể gửi email xác nhận lúc này. Vui lòng kiểm tra lại cấu hình SMTP hoặc thử lại sau."
            ) from error

        updated = PendingRegistration(
            email=pending.email,
            display_name=pending.display_name,
            password_hash=pending.password_hash,
            code_hash=code_hash,
            created_at=pending.created_at,
            expires_at=now + timedelta(minutes=self._otp_ttl_minutes),
            last_sent_at=now,
            attempts=0,
            anonymous_owner_token_hash=pending.anonymous_owner_token_hash,
            last_message_id=message_id if isinstance(message_id, str) else None,
            delivery_bounced=False,
        )
        self._repository.save_pending_registration(updated)
        with self._bounce_check_lock:
            self._last_bounce_check.pop(email, None)
        return pending.email, self._otp_resend_cooldown_seconds

    def ensure_demo_account(
        self,
        email_input: str,
        password: str,
        *,
        display_name: str = "Demo Learner",
    ) -> Account:
        """Create the configured fixture account once, without resetting an existing one."""
        email = normalize_email(email_input)
        existing = self._repository.find_by_email(email)
        if existing is not None:
            return existing
        safe_password = self.validate_password(password, email)
        account = Account(
            account_id=uuid4().hex,
            email=email,
            password_hash=self._hasher.hash(safe_password),
            created_at=datetime.now(UTC),
            display_name=normalize_display_name(display_name),
        )
        try:
            account = self._repository.create(account)
        except AccountExistsError:
            existing = self._repository.find_by_email(email)
            if existing is None:
                raise
            return existing
        if self._notification_service is not None:
            self._record_account_notification(
                self._notification_service.record_account_created,
                hash_owner_token(self.owner_token(account)),
            )
        return account

    @staticmethod
    def _record_account_notification(action: Callable[..., object], *args: str) -> None:
        try:
            action(*args)
        except Exception:
            logger.exception("Could not record an account notification.")

    def authenticate(
        self, email_input: str, password: str, client_ip: str | None
    ) -> tuple[Account, str]:
        try:
            email = normalize_email(email_input)
        except AuthError:
            email = email_input.strip().casefold()[:254]
        fingerprints = self._fingerprints(email, client_ip)
        if self._is_limited(fingerprints):
            raise LoginRateLimited("Thử đăng nhập quá nhiều lần. Đợi 15 phút rồi thử lại.")

        account = self._repository.find_by_email(email)
        stored_hash = account.password_hash if account and account.password_hash else self._dummy_hash
        try:
            password_matches = self._hasher.verify(stored_hash, self._password_bytes(password))
        except (VerifyMismatchError, VerificationError, InvalidHashError, TypeError):
            password_matches = False
        if account is None or account.password_hash is None or not password_matches:
            self._repository.record_failed_attempt(fingerprints, datetime.now(UTC))
            raise AuthenticationFailed("Email hoặc mật khẩu chưa đúng.")
        self._repository.clear_attempts(fingerprints)
        return account, self.owner_token(account)

__all__ = [
    "AccountExistsError", "AuthError", "AuthService", "AuthenticationFailed",
    "EmailSuggestionError", "InvalidPassword", "LoginRateLimited",
    "PendingRegistrationStatus", "normalize_display_name", "normalize_email",
]
