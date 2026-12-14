"""Owner-scoped, idempotent persistence for earned badges."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
import sqlite3
from threading import Lock, RLock
from typing import Iterator, Protocol, runtime_checkable

from source.Model.badge import BadgeAward
from source.Model.repositories.interfaces import RepositoryError


@runtime_checkable
class BadgeStore(Protocol):
    def award_once(
        self, owner_token_hash: str, award: BadgeAward, *, supersedes: tuple[str, ...] = ()
    ) -> bool: ...

    def list_awards(self, owner_token_hash: str) -> tuple[BadgeAward, ...]: ...

    def mark_notified(self, owner_token_hash: str, badge_id: str) -> None: ...

    def get_pinned_badge_id(self, owner_token_hash: str) -> str | None: ...

    def set_pinned_badge_id(
        self, owner_token_hash: str, badge_id: str | None, updated_at: datetime
    ) -> None: ...

    def list_pending_celebrations(self, owner_token_hash: str) -> tuple[BadgeAward, ...]: ...

    def mark_celebrated(self, owner_token_hash: str, award_keys: tuple[str, ...]) -> None: ...


class SQLiteBadgeRepository:
    """Persist one badge award per owner and badge with a unique database key."""

    def __init__(self, database_path: str | Path) -> None:
        self._path = str(database_path)
        self._lock = RLock()
        self._shared_connection: sqlite3.Connection | None = None
        if self._path == ":memory:":
            self._shared_connection = sqlite3.connect(":memory:", check_same_thread=False)
            self._shared_connection.row_factory = sqlite3.Row
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection, connection:
            # Lock before inspecting the schema and include DDL in the transaction.
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS badge_awards (
                    owner_token_hash TEXT NOT NULL,
                    badge_id TEXT NOT NULL,
                    earned_at TEXT NOT NULL,
                    PRIMARY KEY (owner_token_hash, badge_id)
                )"""
            )
            columns = {row[1] for row in connection.execute("PRAGMA table_info(badge_awards)")}
            if "xp_reward" in columns:
                connection.execute("DROP TABLE IF EXISTS badge_awards__migrated")
                connection.execute(
                    """CREATE TABLE badge_awards__migrated (
                        owner_token_hash TEXT NOT NULL,
                        badge_id TEXT NOT NULL,
                        earned_at TEXT NOT NULL,
                        PRIMARY KEY (owner_token_hash, badge_id)
                    )"""
                )
                connection.execute(
                    """INSERT INTO badge_awards__migrated (owner_token_hash, badge_id, earned_at)
                    SELECT owner_token_hash, badge_id, earned_at FROM badge_awards"""
                )
                connection.execute("DROP TABLE badge_awards")
                connection.execute("ALTER TABLE badge_awards__migrated RENAME TO badge_awards")

            # Historical awards must not generate fresh notifications.
            if "notification_pending" not in columns or "xp_reward" in columns:
                connection.execute(
                    "ALTER TABLE badge_awards ADD COLUMN notification_pending INTEGER NOT NULL DEFAULT 0"
                )
            if "celebration_pending" not in columns or "xp_reward" in columns:
                connection.execute(
                    "ALTER TABLE badge_awards ADD COLUMN celebration_pending INTEGER NOT NULL DEFAULT 0"
                )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS badge_preferences (
                    owner_token_hash TEXT PRIMARY KEY,
                    pinned_badge_id TEXT,
                    updated_at TEXT NOT NULL
                )"""
            )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._shared_connection is not None:
            with self._lock:
                yield self._shared_connection
            return
        connection = sqlite3.connect(self._path, timeout=15.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA busy_timeout = 15000;")
            yield connection
        finally:
            connection.close()

    @staticmethod
    def _validate_owner(owner_token_hash: str) -> None:
        if not isinstance(owner_token_hash, str) or not owner_token_hash.strip():
            raise ValueError("owner_token_hash must be a non-empty string.")

    @staticmethod
    def _record(row: sqlite3.Row) -> BadgeAward:
        return BadgeAward(
            badge_id=str(row["badge_id"]),
            earned_at=datetime.fromisoformat(str(row["earned_at"])),
            notification_pending=bool(row["notification_pending"]),
            celebration_pending=bool(row["celebration_pending"]),
        )

    def award_once(
        self, owner_token_hash: str, award: BadgeAward, *, supersedes: tuple[str, ...] = ()
    ) -> bool:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection, connection:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO badge_awards (
                        owner_token_hash, badge_id, earned_at, notification_pending, celebration_pending
                    ) VALUES (?, ?, ?, ?, ?)""",
                    (
                        owner_token_hash,
                        award.badge_id,
                        award.earned_at.astimezone(UTC).isoformat(),
                        award.notification_pending,
                        award.celebration_pending,
                    ),
                )
                inserted = cursor.rowcount == 1
                if inserted and supersedes:
                    self._clear_pending(connection, owner_token_hash, supersedes)
                return inserted
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot save badge award {award.badge_id}: {error}") from error

    def list_awards(self, owner_token_hash: str) -> tuple[BadgeAward, ...]:
        return self._list_awards(owner_token_hash, pending_only=False)

    def list_pending_celebrations(self, owner_token_hash: str) -> tuple[BadgeAward, ...]:
        return self._list_awards(owner_token_hash, pending_only=True)

    def _list_awards(self, owner_token_hash: str, *, pending_only: bool) -> tuple[BadgeAward, ...]:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT badge_id, earned_at, notification_pending, celebration_pending "
                    "FROM badge_awards WHERE owner_token_hash = ? "
                    "AND (? = 0 OR celebration_pending = 1) ORDER BY earned_at, badge_id",
                    (owner_token_hash, pending_only),
                ).fetchall()
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot list badge awards: {error}") from error
        return tuple(self._record(row) for row in rows)

    @staticmethod
    def _clear_pending(connection: sqlite3.Connection, owner: str, keys: tuple[str, ...]) -> None:
        connection.executemany(
            "UPDATE badge_awards SET celebration_pending = 0 WHERE owner_token_hash = ? AND badge_id = ?",
            ((owner, key) for key in keys),
        )

    def mark_celebrated(self, owner_token_hash: str, award_keys: tuple[str, ...]) -> None:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection, connection:
                self._clear_pending(connection, owner_token_hash, award_keys)
        except sqlite3.Error as error:
            raise RepositoryError("Cannot acknowledge badge celebrations.") from error

    def get_pinned_badge_id(self, owner_token_hash: str) -> str | None:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT pinned_badge_id FROM badge_preferences WHERE owner_token_hash = ?",
                    (owner_token_hash,),
                ).fetchone()
                return row[0] if row else None
        except sqlite3.Error as error:
            raise RepositoryError("Cannot read pinned badge.") from error

    def set_pinned_badge_id(
        self, owner_token_hash: str, badge_id: str | None, updated_at: datetime
    ) -> None:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection, connection:
                connection.execute(
                    """INSERT INTO badge_preferences (owner_token_hash, pinned_badge_id, updated_at)
                       VALUES (?, ?, ?) ON CONFLICT(owner_token_hash) DO UPDATE SET
                       pinned_badge_id = excluded.pinned_badge_id, updated_at = excluded.updated_at""",
                    (owner_token_hash, badge_id, updated_at.astimezone(UTC).isoformat()),
                )
        except sqlite3.Error as error:
            raise RepositoryError("Cannot save pinned badge.") from error

    def mark_notified(self, owner_token_hash: str, badge_id: str) -> None:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection, connection:
                connection.execute(
                    "UPDATE badge_awards SET notification_pending = 0 WHERE owner_token_hash = ? AND badge_id = ?",
                    (owner_token_hash, badge_id),
                )
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot acknowledge badge notification {badge_id}: {error}") from error


class InMemoryBadgeRepository:
    """Thread-safe badge store for app compositions without a SQLite database."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._awards: dict[tuple[str, str], BadgeAward] = {}
        self._pins: dict[str, str | None] = {}

    def award_once(
        self, owner_token_hash: str, award: BadgeAward, *, supersedes: tuple[str, ...] = ()
    ) -> bool:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        key = (owner_token_hash, award.badge_id)
        with self._lock:
            if key in self._awards:
                return False
            self._awards[key] = award
            self._clear_pending(owner_token_hash, supersedes)
            return True

    def list_awards(self, owner_token_hash: str) -> tuple[BadgeAward, ...]:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        with self._lock:
            return tuple(
                award
                for (owner, _), award in sorted(self._awards.items())
                if owner == owner_token_hash
            )

    def mark_notified(self, owner_token_hash: str, badge_id: str) -> None:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        key = (owner_token_hash, badge_id)
        with self._lock:
            self._awards[key] = replace(self._awards[key], notification_pending=False)

    def get_pinned_badge_id(self, owner_token_hash: str) -> str | None:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        with self._lock:
            return self._pins.get(owner_token_hash)

    def set_pinned_badge_id(
        self, owner_token_hash: str, badge_id: str | None, updated_at: datetime
    ) -> None:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        with self._lock:
            self._pins[owner_token_hash] = badge_id

    def list_pending_celebrations(self, owner_token_hash: str) -> tuple[BadgeAward, ...]:
        return tuple(a for a in self.list_awards(owner_token_hash) if a.celebration_pending)

    def _clear_pending(self, owner: str, keys: tuple[str, ...]) -> None:
        for key in keys:
            if award := self._awards.get((owner, key)):
                self._awards[owner, key] = replace(award, celebration_pending=False)

    def mark_celebrated(self, owner_token_hash: str, award_keys: tuple[str, ...]) -> None:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        with self._lock:
            self._clear_pending(owner_token_hash, award_keys)


__all__ = ["BadgeStore", "InMemoryBadgeRepository", "SQLiteBadgeRepository"]
