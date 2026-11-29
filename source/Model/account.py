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


__all__ = ["Account"]
