"""Translate owner tokens for badge catalog reads and activity refreshes."""

from __future__ import annotations

from source.Model.badge import BadgeCollection
from source.Model.identity import hash_owner_token
from source.service.badge_service import BadgeService


class BadgeController:
    def __init__(self, service: BadgeService) -> None:
        self._service = service

    def read(self, owner_token: str | None) -> BadgeCollection:
        if not owner_token:
            raise ValueError("An authenticated owner token is required to read badges.")
        return self._service.read(hash_owner_token(owner_token))

    def refresh_after_activity(self, owner_token: str | None) -> None:
        if owner_token:
            self._service.refresh_after_activity(hash_owner_token(owner_token))


__all__ = ["BadgeController"]
