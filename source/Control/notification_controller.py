"""Coordinate notification queries and state changes for the view layer."""

from source.Model.notification import Notification, NotificationCategory
from source.service.notification_service import NotificationService


class NotificationController:
    def __init__(self, service: NotificationService) -> None:
        self._service = service

    def list_for_owner(
        self,
        owner_token_hash: str,
        *,
        category: NotificationCategory | None,
        unread_only: bool,
        query: str,
    ) -> tuple[Notification, ...]:
        return self._service.list_for_owner(
            owner_token_hash,
            category=category,
            unread_only=unread_only,
            query=query,
        )

    def counts_for_owner(self, owner_token_hash: str) -> dict[str, int]:
        return self._service.counts_for_owner(owner_token_hash)

    def unread_count(self, owner_token_hash: str) -> int:
        return self._service.unread_count(owner_token_hash)

    def find_for_owner(self, notification_id: str, owner_token_hash: str) -> Notification | None:
        return self._service.find_for_owner(notification_id, owner_token_hash)

    def mark_read(self, notification_id: str, owner_token_hash: str) -> bool:
        return self._service.mark_read(notification_id, owner_token_hash)

    def mark_all_read(self, owner_token_hash: str) -> int:
        return self._service.mark_all_read(owner_token_hash)


__all__ = ["NotificationController"]
