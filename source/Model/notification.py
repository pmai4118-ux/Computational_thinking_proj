"""Persisted notification records for a learner's interview workspace."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class NotificationCategory(StrEnum):
    INTERVIEW = "interview"
    ASSESSMENT = "assessment"
    ACCOUNT = "account"
    BADGE = "badge"


@dataclass(frozen=True, slots=True)
class Notification:
    notification_id: str
    owner_token_hash: str
    event_key: str
    category: NotificationCategory
    title: str
    message: str
    target_url: str
    created_at: datetime
    read_at: datetime | None = None

    def __post_init__(self) -> None:
        for field_name in ("notification_id", "owner_token_hash", "event_key", "title", "message"):
            value = getattr(self, field_name)
            if not value or not value.strip():
                raise ValueError(f"Notification.{field_name} must not be empty.")
        if len(self.title) > 160 or len(self.message) > 500:
            raise ValueError("Notification title and message exceed their size limits.")
        if not self.target_url.startswith("/") or self.target_url.startswith("//") or "\\" in self.target_url:
            raise ValueError("Notification target_url must be a local application path.")


__all__ = ["Notification", "NotificationCategory"]
