"""Translate owner tokens for badge catalog reads and activity refreshes."""

from __future__ import annotations

from source.Model.badge import BadgeCollection, FeaturedBadge
from source.Model.ids import SessionId
from source.Model.identity import hash_owner_token
from source.service.badge_service import BadgeService


class BadgeController:
    def __init__(self, service: BadgeService) -> None:
        self._service = service

    @staticmethod
    def _owner(owner_token: str | None) -> str:
        if not owner_token:
            raise ValueError("An authenticated owner token is required to access badges.")
        return hash_owner_token(owner_token)

    def read(self, owner_token: str | None) -> BadgeCollection:
        return self._service.read(self._owner(owner_token))

    def today_streak_for_session(self, owner_token: str | None, session_id: SessionId) -> int | None:
        return self._service.today_streak_for_session(self._owner(owner_token), session_id)

    def get_pinned_badge(self, owner_token: str | None) -> FeaturedBadge | None:
        return self._service.get_pinned_badge(self._owner(owner_token))

    def earned_count(self, owner_token: str | None) -> int:
        return self._service.earned_count(self._owner(owner_token))

    def set_pinned_badge(self, owner_token: str | None, badge_id: str | None) -> FeaturedBadge | None:
        if badge_id is not None and (not isinstance(badge_id, str) or len(badge_id) > 64):
            raise ValueError("Invalid badge ID.")
        return self._service.set_pinned_badge(self._owner(owner_token), badge_id)

    def list_pending_celebrations(self, owner_token: str | None) -> tuple[FeaturedBadge, ...]:
        return self._service.list_pending_celebrations(self._owner(owner_token))

    def acknowledge_celebrations(self, owner_token: str | None, award_keys: list[str]) -> None:
        if not isinstance(award_keys, list) or not 1 <= len(award_keys) <= 64 or any(
            not isinstance(key, str) or not key.strip() or len(key) > 80 for key in award_keys
        ):
            raise ValueError("Invalid award keys.")
        self._service.acknowledge_celebrations(self._owner(owner_token), tuple(award_keys))

    def refresh_after_activity(self, owner_token: str | None) -> None:
        if owner_token:
            self._service.refresh_after_activity(hash_owner_token(owner_token))


__all__ = ["BadgeController"]
