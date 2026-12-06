"""Coordinate owner identity and badge catalog progress for views and action routes."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from source.Model.badge import BadgeCollection
from source.Model.identity import hash_owner_token
from source.service.badge_service import BadgeService

logger = logging.getLogger(__name__)


class BadgeController:
    def __init__(self, service: BadgeService) -> None:
        self._service = service
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="badge-progress")
        self._lock = Lock()
        self._pending: set[str] = set()
        self._dirty: set[str] = set()

    def read(self, owner_token: str | None) -> BadgeCollection:
        if not owner_token:
            raise ValueError("An authenticated owner token is required to read badges.")
        return self._service.read(hash_owner_token(owner_token))

    def refresh_after_activity(self, owner_token: str | None) -> None:
        """Queue a reconciliation so badge work cannot delay a saved learner action."""
        if not owner_token:
            return
        owner_hash = hash_owner_token(owner_token)
        with self._lock:
            if owner_hash in self._pending:
                self._dirty.add(owner_hash)
                return
            self._pending.add(owner_hash)
        try:
            self._executor.submit(self._reconcile_until_current, owner_hash)
        except RuntimeError:
            with self._lock:
                self._pending.discard(owner_hash)
                self._dirty.discard(owner_hash)
            logger.exception("Badge progress refresh could not be queued.")

    def award_completed_session(self, owner_token: str | None) -> None:
        """Record the first-session badge without running the full progress projection."""
        if not owner_token:
            return
        try:
            self._service.award_completed_session(hash_owner_token(owner_token))
        except Exception:
            logger.exception("Completed-session badge award failed after session completion.")

    def _reconcile_until_current(self, owner_hash: str) -> None:
        while True:
            try:
                self._service.read(owner_hash)
            except Exception:
                logger.exception("Badge progress refresh failed after saved learner activity.")
            with self._lock:
                if owner_hash in self._dirty:
                    self._dirty.discard(owner_hash)
                    continue
                self._pending.discard(owner_hash)
                return

    def close(self) -> None:
        """Wait for queued award reconciliation before application teardown."""
        self._executor.shutdown(wait=True, cancel_futures=False)


__all__ = ["BadgeController"]
