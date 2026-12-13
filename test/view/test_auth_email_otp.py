"""End-to-end tests for email OTP registration verification and SMTP sender."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sqlite3
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest

from source.config import EmailVerificationSettings, ProviderMode, Settings, load_settings
from source.main import create_app
from source.service.email_sender import EmailDeliveryError, SmtpEmailSender

ORIGIN = {"Origin": "http://testserver"}
STRONG_PASSWORD = "Correct-Horse-Battery!2026"


@dataclass
class SentOtp:
    to_email: str
    display_name: str
    code: str
    ttl_minutes: int
    language: str


class FakeEmailSender:
    def __init__(self, *, fail_next: bool = False) -> None:
        self.sent: list[SentOtp] = []
        self.fail_next = fail_next

    def send_registration_otp(
        self,
        *,
        to_email: str,
        display_name: str,
        code: str,
        ttl_minutes: int,
        language: str = "vi",
    ) -> None:
        if self.fail_next:
            self.fail_next = False
            raise EmailDeliveryError("Simulated SMTP outage")
        self.sent.append(
            SentOtp(
                to_email=to_email,
                display_name=display_name,
                code=code,
                ttl_minutes=ttl_minutes,
                language=language,
            )
        )


def _otp_settings(db_path: Path, *, cooldown: int = 60, ttl: int = 10) -> Settings:
    return Settings(
        provider=ProviderMode.FIXTURE,
        database_path=db_path,
        email_verification=EmailVerificationSettings(
            require_email_otp=True,
            otp_ttl_minutes=ttl,
            otp_resend_cooldown_seconds=cooldown,
        ),
    )


def test_registration_without_otp_config_keeps_direct_flow(tmp_path: Path) -> None:
    settings = load_settings(
        {"EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "direct.sqlite3")}
    )
    with TestClient(create_app(settings=settings)) as client:
        reg_page = client.get("/auth/register")
        assert reg_page.status_code == 200
        assert "Tiếp tục &amp; gửi mã xác nhận" not in reg_page.text

        res = client.post(
            "/auth/register",
            headers=ORIGIN,
            data={
                "display_name": "Direct User",
                "email": "direct@example.test",
                "password": STRONG_PASSWORD,
                "password_confirm": STRONG_PASSWORD,
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert res.status_code == 303
        assert res.headers["location"] == "/goals"
        assert client.get("/auth/me").json()["authenticated"] is True


def test_full_email_otp_registration_attempts_cooldown_resend_and_verify(tmp_path: Path) -> None:
    db_path = tmp_path / "otp.sqlite3"
    sender = FakeEmailSender()
    app = create_app(settings=_otp_settings(db_path), email_sender=sender)

    with TestClient(app) as client:
        # Without pending cookie, /auth/verify-email redirects back to /auth/register
        no_cookie = client.get("/auth/verify-email", follow_redirects=False)
        assert no_cookie.status_code == 303
        assert no_cookie.headers["location"].startswith("/auth/register")

        # Register page advertises OTP step
        reg_page = client.get("/auth/register")
        assert reg_page.status_code == 200
        assert "Tiếp tục &amp; gửi mã xác nhận" in reg_page.text

        # Submit registration -> sends OTP, sets pending cookie, does NOT create account yet
        reg = client.post(
            "/auth/register",
            headers=ORIGIN,
            data={
                "display_name": "Nguyen Minh Anh",
                "email": "MinhAnh@Example.Test",
                "password": STRONG_PASSWORD,
                "password_confirm": STRONG_PASSWORD,
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg.status_code == 303
        assert reg.headers["location"].startswith("/auth/verify-email")
        assert "interview_pending_reg=" in reg.headers.get("set-cookie", "")
        assert len(sender.sent) == 1
        first_otp = sender.sent[0]
        assert first_otp.to_email == "minhanh@example.test"
        assert first_otp.display_name == "Nguyen Minh Anh"
        assert len(first_otp.code) == 6 and first_otp.code.isdigit()
        assert first_otp.language == "vi"

        # Verify SQLite stores ONLY hashes (never plaintext password or plaintext OTP)
        with sqlite3.connect(db_path) as conn:
            account_count = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
            assert account_count == 0
            row = conn.execute(
                "SELECT email, password_hash, code_hash, attempts FROM pending_registrations"
            ).fetchone()
            assert row is not None
            assert row[0] == "minhanh@example.test"
            assert STRONG_PASSWORD not in row[1]
            assert first_otp.code not in row[2]
            assert row[3] == 0

        # Cannot log in yet before OTP verification
        assert client.get("/auth/me").json()["authenticated"] is False

        # Open verify page
        verify_page = client.get("/auth/verify-email")
        assert verify_page.status_code == 200
        assert "minhanh@example.test" in verify_page.text
        assert 'id="auth-otp"' in verify_page.text
        assert 'data-otp-resend-btn' in verify_page.text

        # Invalid non-6-digit code
        bad_fmt = client.post(
            "/auth/verify-email",
            headers=ORIGIN,
            data={"code": "12ab", "next": "/dashboard"},
        )
        assert bad_fmt.status_code == 400
        assert "6 chữ số" in bad_fmt.text

        # Resend within cooldown is blocked with 429 and sends no second email
        early_resend = client.post(
            "/auth/verify-email/resend",
            headers=ORIGIN,
            data={"next": "/dashboard"},
            follow_redirects=False,
        )
        assert early_resend.status_code == 429
        assert len(sender.sent) == 1

        # Wrong OTP 5 times locks out the current code
        wrong_code = "000000" if first_otp.code != "000000" else "999999"
        for attempt_idx in range(5):
            wrong_res = client.post(
                "/auth/verify-email",
                headers=ORIGIN,
                data={"code": wrong_code, "next": "/dashboard"},
            )
            assert wrong_res.status_code == 400
            if attempt_idx < 4:
                assert "Mã xác nhận chưa đúng" in wrong_res.text
            else:
                assert "quá 5 lần" in wrong_res.text

        # Even the previously valid code is now rejected after 5 failed attempts
        locked_res = client.post(
            "/auth/verify-email",
            headers=ORIGIN,
            data={"code": first_otp.code, "next": "/dashboard"},
        )
        assert locked_res.status_code == 400
        assert "quá 5 lần" in locked_res.text

        # Move last_sent_at back past cooldown and resend a fresh code
        past = (datetime.now(UTC) - timedelta(seconds=120)).isoformat()
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                "UPDATE pending_registrations SET last_sent_at = ? WHERE email = ?",
                (past, "minhanh@example.test"),
            )
            conn.commit()

        resent = client.post(
            "/auth/verify-email/resend",
            headers=ORIGIN,
            data={"next": "/dashboard"},
            follow_redirects=False,
        )
        assert resent.status_code == 303
        assert "resent=1" in resent.headers["location"]
        assert len(sender.sent) == 2
        second_otp = sender.sent[1]

        resent_page = client.get(resent.headers["location"])
        assert resent_page.status_code == 200
        assert "Đã gửi mã xác nhận mới tới email của bạn." in resent_page.text

        # Verify with the fresh code (including whitespace tolerance: "123 456")
        spaced_code = f"{second_otp.code[:3]} {second_otp.code[3:]}"
        verified = client.post(
            "/auth/verify-email",
            headers=ORIGIN,
            data={"code": spaced_code, "next": "/dashboard"},
            follow_redirects=False,
        )
        assert verified.status_code == 303
        assert verified.headers["location"] == "/goals"

        # Now authenticated, account exists, and pending record is deleted
        me = client.get("/auth/me").json()
        assert me["authenticated"] is True
        assert me["email"] == "minhanh@example.test"
        assert me["display_name"] == "Nguyen Minh Anh"

        with sqlite3.connect(db_path) as conn:
            assert conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 1
            assert conn.execute("SELECT COUNT(*) FROM pending_registrations").fetchone()[0] == 0


def test_expired_otp_is_rejected_and_smtp_failure_leaves_db_clean(tmp_path: Path) -> None:
    db_path = tmp_path / "otp_edge.sqlite3"
    sender = FakeEmailSender(fail_next=True)
    app = create_app(settings=_otp_settings(db_path), email_sender=sender)

    with TestClient(app) as client:
        # SMTP outage returns safe error (tested in English too) and saves nothing
        failed = client.post(
            "/auth/register?lang=en",
            headers=ORIGIN,
            data={
                "display_name": "Edge Learner",
                "email": "edge@example.test",
                "password": STRONG_PASSWORD,
                "password_confirm": STRONG_PASSWORD,
                "next": "/dashboard",
            },
        )
        assert failed.status_code == 400
        assert "Could not send the verification email right now" in failed.text
        assert "Simulated SMTP outage" not in failed.text
        with sqlite3.connect(db_path) as conn:
            assert conn.execute("SELECT COUNT(*) FROM pending_registrations").fetchone()[0] == 0

        # Retry succeeds when SMTP recovers
        ok = client.post(
            "/auth/register?lang=en",
            headers=ORIGIN,
            data={
                "display_name": "Edge Learner",
                "email": "edge@example.test",
                "password": STRONG_PASSWORD,
                "password_confirm": STRONG_PASSWORD,
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert ok.status_code == 303
        assert len(sender.sent) == 1
        assert sender.sent[0].language == "en"

        # Force pending code expiry and verify rejection
        expired_at = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                "UPDATE pending_registrations SET expires_at = ? WHERE email = ?",
                (expired_at, "edge@example.test"),
            )
            conn.commit()

        expired_res = client.post(
            "/auth/verify-email?lang=en",
            headers=ORIGIN,
            data={"code": sender.sent[0].code, "next": "/dashboard"},
        )
        assert expired_res.status_code == 400
        assert "expired" in expired_res.text.casefold()
        assert client.get("/auth/me").json()["authenticated"] is False


def test_smtp_email_sender_normalizes_gmail_app_password_and_handles_starttls_and_ssl() -> None:
    sender = SmtpEmailSender(
        host="smtp.gmail.com",
        port=587,
        username="owner@gmail.com",
        password="abcd efgh ijkl mnop",
        use_tls=True,
    )
    mock_smtp = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_smtp

    with patch("source.service.email_sender.smtplib.SMTP", return_value=mock_cm) as smtp_cls:
        sender.send_registration_otp(
            to_email="student@example.test",
            display_name="Minh",
            code="482910",
            ttl_minutes=10,
            language="vi",
        )
        smtp_cls.assert_called_once_with("smtp.gmail.com", 587, timeout=15.0)
        mock_smtp.starttls.assert_called_once()
        mock_smtp.login.assert_called_once_with("owner@gmail.com", "abcdefghijklmnop")
        sent_msg = mock_smtp.send_message.call_args.args[0]
        assert "482910" in sent_msg["Subject"]
        assert sent_msg["To"] == "student@example.test"

    ssl_sender = SmtpEmailSender(
        host="smtp.gmail.com",
        port=465,
        username="owner@gmail.com",
        password="abcdefghijklmnop",
        use_tls=True,
    )
    with patch("source.service.email_sender.smtplib.SMTP_SSL", side_effect=OSError("network down")):
        with pytest.raises(EmailDeliveryError):
            ssl_sender.send_registration_otp(
                to_email="student@example.test",
                display_name="Minh",
                code="123456",
                ttl_minutes=10,
                language="en",
            )
