"""Account identity records used by local email/password authentication."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Account:
    account_id: str
    email: str
    password_hash: str | None
    created_at: datetime
    display_name: str = ""


@dataclass(frozen=True, slots=True)
class PendingRegistration:
    """Short-lived unverified account registration waiting for 6-digit email OTP confirmation."""

    email: str
    display_name: str
    password_hash: str
    code_hash: str
    created_at: datetime
    expires_at: datetime
    last_sent_at: datetime
    attempts: int = 0
    anonymous_owner_token_hash: str | None = None
    last_message_id: str | None = None
    delivery_bounced: bool = False


__all__ = ["Account", "PendingRegistration"]
