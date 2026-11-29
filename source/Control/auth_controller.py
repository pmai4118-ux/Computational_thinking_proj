"""Coordinate account actions without coupling them to presentation templates."""

from source.Model.account import Account
from source.Model.candidate_profile import CandidateProfile
from source.Model.repositories.account_repository import AccountExistsError
from source.service.auth_service import (
    AuthError,
    AuthService,
    AuthenticationFailed,
    InvalidPassword,
    LoginRateLimited,
)


class AuthController:
    def __init__(self, service: AuthService) -> None:
        self._service = service

    def register(
        self, display_name: str, email: str, password: str, anonymous_owner_token: str | None
    ) -> tuple[Account, str]:
        return self._service.register(display_name, email, password, anonymous_owner_token)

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
    "InvalidPassword", "LoginRateLimited",
]
