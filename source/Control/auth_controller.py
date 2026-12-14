"""Coordinate account actions without coupling them to presentation templates."""

from source.Model.account import Account
from source.Model.candidate_profile import CandidateProfile
from source.Model.repositories.account_repository import AccountExistsError
from source.service.auth_service import (
    AuthError,
    AuthService,
    AuthenticationFailed,
    EmailSuggestionError,
    InvalidPassword,
    LoginRateLimited,
    PendingRegistrationStatus,
)


class AuthController:
    def __init__(self, service: AuthService) -> None:
        self._service = service

    @property
    def email_verification_required(self) -> bool:
        return self._service.email_verification_required

    @property
    def otp_ttl_minutes(self) -> int:
        return self._service.otp_ttl_minutes

    @property
    def otp_resend_cooldown_seconds(self) -> int:
        return self._service.otp_resend_cooldown_seconds

    def register(
        self, display_name: str, email: str, password: str, anonymous_owner_token: str | None
    ) -> tuple[Account, str]:
        return self._service.register(display_name, email, password, anonymous_owner_token)

    def start_registration_verification(
        self,
        display_name: str,
        email: str,
        password: str,
        anonymous_owner_token: str | None,
        *,
        language: str = "vi",
    ) -> tuple[str, str, int]:
        return self._service.start_registration_verification(
            display_name,
            email,
            password,
            anonymous_owner_token,
            language=language,
        )

    def get_pending_registration_status(
        self, pending_token: str | None
    ) -> PendingRegistrationStatus | None:
        return self._service.get_pending_registration_status(pending_token)

    def check_registration_delivery_status(
        self, pending_token: str | None
    ) -> dict[str, object]:
        return self._service.check_registration_delivery_status(pending_token)

    def cancel_pending_registration(
        self, pending_token: str | None
    ) -> tuple[str, str] | None:
        return self._service.cancel_pending_registration(pending_token)

    def verify_registration_otp(
        self, pending_token: str | None, code: str
    ) -> tuple[Account, str]:
        return self._service.verify_registration_otp(pending_token, code)

    def resend_registration_otp(
        self, pending_token: str | None, *, language: str = "vi"
    ) -> tuple[str, int]:
        return self._service.resend_registration_otp(pending_token, language=language)

    def authenticate(
        self, email: str, password: str, client_ip: str | None
    ) -> tuple[Account, str]:
        return self._service.authenticate(email, password, client_ip)

    def account_for_owner_token(self, token: str | None) -> Account | None:
        return self._service.account_for_owner_token(token)

    def candidate_profile(self, account_id: str) -> CandidateProfile:
        return self._service.candidate_profile(account_id)

    def update_candidate_profile(self, account_id: str, **fields: str) -> CandidateProfile:
        return self._service.update_candidate_profile(account_id, **fields)

    def change_password(
        self, account_id: str, current_password: str, new_password: str
    ) -> None:
        self._service.change_password(account_id, current_password, new_password)


__all__ = [
    "AccountExistsError", "AuthController", "AuthError", "AuthenticationFailed",
    "EmailSuggestionError", "InvalidPassword", "LoginRateLimited",
    "PendingRegistrationStatus",
]
