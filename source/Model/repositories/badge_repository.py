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
    def award_once(self, owner_token_hash: str, award: BadgeAward) -> bool: ...

    def list_awards(self, owner_token_hash: str) -> tuple[BadgeAward, ...]: ...

    def mark_notified(self, owner_token_hash: str, badge_id: str) -> None: ...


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
        )

    def award_once(self, owner_token_hash: str, award: BadgeAward) -> bool:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection, connection:
                cursor = connection.execute(
                    """INSERT OR IGNORE INTO badge_awards (
                        owner_token_hash, badge_id, earned_at, notification_pending
                    ) VALUES (?, ?, ?, ?)""",
                    (
                        owner_token_hash,
                        award.badge_id,
                        award.earned_at.astimezone(UTC).isoformat(),
                        award.notification_pending,
                    ),
                )
                return cursor.rowcount == 1
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot save badge award {award.badge_id}: {error}") from error

    def list_awards(self, owner_token_hash: str) -> tuple[BadgeAward, ...]:
        self._validate_owner(owner_token_hash)
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT badge_id, earned_at, notification_pending FROM badge_awards "
                    "WHERE owner_token_hash = ? ORDER BY earned_at, badge_id",
                    (owner_token_hash,),
                ).fetchall()
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot list badge awards: {error}") from error
        return tuple(self._record(row) for row in rows)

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

    def award_once(self, owner_token_hash: str, award: BadgeAward) -> bool:
        SQLiteBadgeRepository._validate_owner(owner_token_hash)
        key = (owner_token_hash, award.badge_id)
        with self._lock:
            if key in self._awards:
                return False
            self._awards[key] = award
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


__all__ = ["BadgeStore", "InMemoryBadgeRepository", "SQLiteBadgeRepository"]
