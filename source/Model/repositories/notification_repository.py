"""SQLite repository for owner-scoped notification records."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Iterator, Protocol

from source.Model.notification import Notification, NotificationCategory


class NotificationStore(Protocol):
    """Persistence contract for owner-scoped notifications."""

    def add(self, notification: Notification) -> bool: ...
    def list_for_owner(
        self,
        owner_token_hash: str,
        *,
        category: NotificationCategory | None = None,
        unread_only: bool = False,
        query: str = "",
        limit: int = 100,
    ) -> tuple[Notification, ...]: ...
    def counts_for_owner(self, owner_token_hash: str) -> dict[str, int]: ...
    def unread_count(self, owner_token_hash: str) -> int: ...
    def find_for_owner(self, notification_id: str, owner_token_hash: str) -> Notification | None: ...
    def mark_read(self, notification_id: str, owner_token_hash: str, now: datetime) -> bool: ...
    def mark_all_read(self, owner_token_hash: str, now: datetime) -> int: ...
    def transfer_owner(self, old_owner_hash: str, new_owner_hash: str) -> None: ...


class NotificationRepository:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            if str(self.database_path) != ":memory:":
                connection.execute("PRAGMA journal_mode = WAL;")
            with connection:
                # Lock before inspecting the schema and include DDL in the transaction.
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS notifications (
                        id TEXT PRIMARY KEY,
                        owner_token_hash TEXT NOT NULL,
                        event_key TEXT NOT NULL,
                        category TEXT NOT NULL CHECK (category IN ('interview', 'assessment', 'account', 'badge')),
                        title TEXT NOT NULL,
                        message TEXT NOT NULL,
                        target_url TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        read_at TEXT,
                        UNIQUE (owner_token_hash, event_key)
                    )"""
                )
                table_row = connection.execute(
                    "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'notifications'"
                ).fetchone()
                if table_row is not None and "'badge'" not in (table_row["sql"] or ""):
                    connection.execute("DROP TABLE IF EXISTS notifications__migrated")
                    connection.execute(
                        """CREATE TABLE notifications__migrated (
                            id TEXT PRIMARY KEY,
                            owner_token_hash TEXT NOT NULL,
                            event_key TEXT NOT NULL,
                            category TEXT NOT NULL CHECK (category IN ('interview', 'assessment', 'account', 'badge')),
                            title TEXT NOT NULL,
                            message TEXT NOT NULL,
                            target_url TEXT NOT NULL,
                            created_at TEXT NOT NULL,
                            read_at TEXT,
                            UNIQUE (owner_token_hash, event_key)
                        )"""
                    )
                    connection.execute(
                        """INSERT INTO notifications__migrated (
                            id, owner_token_hash, event_key, category, title, message,
                            target_url, created_at, read_at
                        )
                        SELECT id, owner_token_hash, event_key, category, title, message,
                               target_url, created_at, read_at
                        FROM notifications"""
                    )
                    connection.execute("DROP TABLE notifications")
                    connection.execute("ALTER TABLE notifications__migrated RENAME TO notifications")
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_notifications_owner_created "
                    "ON notifications (owner_token_hash, created_at DESC)"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_notifications_owner_unread "
                    "ON notifications (owner_token_hash, read_at, created_at DESC)"
                )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=15.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA busy_timeout = 15000;")
            yield connection
        finally:
            connection.close()

    @staticmethod
    def _record(row: sqlite3.Row | None) -> Notification | None:
        if row is None:
            return None
        return Notification(
            notification_id=row["id"],
            owner_token_hash=row["owner_token_hash"],
            event_key=row["event_key"],
            category=NotificationCategory(row["category"]),
            title=row["title"],
            message=row["message"],
            target_url=row["target_url"],
            created_at=datetime.fromisoformat(row["created_at"]),
            read_at=datetime.fromisoformat(row["read_at"]) if row["read_at"] else None,
        )

    def add(self, notification: Notification) -> bool:
        with self._connect() as connection, connection:
            cursor = connection.execute(
                """INSERT OR IGNORE INTO notifications (
                    id, owner_token_hash, event_key, category, title, message,
                    target_url, created_at, read_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    notification.notification_id,
                    notification.owner_token_hash,
                    notification.event_key,
                    notification.category.value,
                    notification.title,
                    notification.message,
                    notification.target_url,
                    notification.created_at.astimezone(UTC).isoformat(),
                    notification.read_at.astimezone(UTC).isoformat() if notification.read_at else None,
                ),
            )
            return cursor.rowcount == 1

    def list_for_owner(
        self,
        owner_token_hash: str,
        *,
        category: NotificationCategory | None = None,
        unread_only: bool = False,
        query: str = "",
        limit: int = 100,
    ) -> tuple[Notification, ...]:
        clauses = ["owner_token_hash = ?"]
        parameters: list[object] = [owner_token_hash]
        if category is not None:
            clauses.append("category = ?")
            parameters.append(category.value)
        if unread_only:
            clauses.append("read_at IS NULL")
        if query:
            escaped_query = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            clauses.append("(title LIKE ? ESCAPE '\\' OR message LIKE ? ESCAPE '\\')")
            parameters.extend((f"%{escaped_query}%", f"%{escaped_query}%"))
        parameters.append(limit)
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM notifications WHERE {' AND '.join(clauses)} "
                "ORDER BY created_at DESC, id DESC LIMIT ?",
                parameters,
            ).fetchall()
        return tuple(item for row in rows if (item := self._record(row)) is not None)

    def counts_for_owner(self, owner_token_hash: str) -> dict[str, int]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT category, COUNT(*) AS total,
                    SUM(CASE WHEN read_at IS NULL THEN 1 ELSE 0 END) AS unread
                    FROM notifications WHERE owner_token_hash = ? GROUP BY category""",
                (owner_token_hash,),
            ).fetchall()
        counts = {"total": 0, "unread": 0, **{category.value: 0 for category in NotificationCategory}}
        for row in rows:
            counts["total"] += row["total"]
            counts["unread"] += row["unread"] or 0
            counts[row["category"]] = row["total"]
        return counts

    def unread_count(self, owner_token_hash: str) -> int:
        with self._connect() as connection:
            return int(connection.execute(
                "SELECT COUNT(*) FROM notifications WHERE owner_token_hash = ? AND read_at IS NULL",
                (owner_token_hash,),
            ).fetchone()[0])

    def find_for_owner(self, notification_id: str, owner_token_hash: str) -> Notification | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM notifications WHERE id = ? AND owner_token_hash = ?",
                (notification_id, owner_token_hash),
            ).fetchone()
        return self._record(row)

    def mark_read(self, notification_id: str, owner_token_hash: str, now: datetime) -> bool:
        with self._connect() as connection, connection:
            cursor = connection.execute(
                "UPDATE notifications SET read_at = COALESCE(read_at, ?) "
                "WHERE id = ? AND owner_token_hash = ?",
                (now.astimezone(UTC).isoformat(), notification_id, owner_token_hash),
            )
            return cursor.rowcount == 1

    def mark_all_read(self, owner_token_hash: str, now: datetime) -> int:
        with self._connect() as connection, connection:
            cursor = connection.execute(
                "UPDATE notifications SET read_at = ? "
                "WHERE owner_token_hash = ? AND read_at IS NULL",
                (now.astimezone(UTC).isoformat(), owner_token_hash),
            )
            return cursor.rowcount

    def transfer_owner(self, old_owner_hash: str, new_owner_hash: str) -> None:
        if not old_owner_hash or old_owner_hash == new_owner_hash:
            return
        with self._connect() as connection, connection:
            connection.execute(
                """DELETE FROM notifications
                WHERE owner_token_hash = ? AND event_key IN (
                    SELECT event_key FROM notifications WHERE owner_token_hash = ?
                )""",
                (old_owner_hash, new_owner_hash),
            )
            connection.execute(
                "UPDATE notifications SET owner_token_hash = ? WHERE owner_token_hash = ?",
                (new_owner_hash, old_owner_hash),
            )


class MemoryNotificationRepository:
    """In-memory notification store for composition-root tests without SQLite I/O."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._items: dict[str, Notification] = {}

    def add(self, notification: Notification) -> bool:
        with self._lock:
            if notification.notification_id in self._items or any(
                item.owner_token_hash == notification.owner_token_hash
                and item.event_key == notification.event_key
                for item in self._items.values()
            ):
                return False
            self._items[notification.notification_id] = notification
            return True

    def list_for_owner(
        self,
        owner_token_hash: str,
        *,
        category: NotificationCategory | None = None,
        unread_only: bool = False,
        query: str = "",
        limit: int = 100,
    ) -> tuple[Notification, ...]:
        lowered = query.casefold()
        with self._lock:
            matched = [
                item
                for item in self._items.values()
                if item.owner_token_hash == owner_token_hash
                and (category is None or item.category is category)
                and (not unread_only or item.read_at is None)
                and (
                    not lowered
                    or lowered in item.title.casefold()
                    or lowered in item.message.casefold()
                )
            ]
        matched.sort(
            key=lambda n: (n.created_at.astimezone(UTC).isoformat(), n.notification_id),
            reverse=True,
        )
        return tuple(matched[:limit])

    def counts_for_owner(self, owner_token_hash: str) -> dict[str, int]:
        counts = {"total": 0, "unread": 0, **{cat.value: 0 for cat in NotificationCategory}}
        with self._lock:
            for item in self._items.values():
                if item.owner_token_hash != owner_token_hash:
                    continue
                counts["total"] += 1
                if item.read_at is None:
                    counts["unread"] += 1
                counts[item.category.value] += 1
        return counts

    def unread_count(self, owner_token_hash: str) -> int:
        with self._lock:
            return sum(
                1
                for item in self._items.values()
                if item.owner_token_hash == owner_token_hash and item.read_at is None
            )

    def find_for_owner(self, notification_id: str, owner_token_hash: str) -> Notification | None:
        with self._lock:
            item = self._items.get(notification_id)
            return item if item and item.owner_token_hash == owner_token_hash else None

    def mark_read(self, notification_id: str, owner_token_hash: str, now: datetime) -> bool:
        with self._lock:
            item = self._items.get(notification_id)
            if item is None or item.owner_token_hash != owner_token_hash:
                return False
            if item.read_at is None:
                self._items[notification_id] = replace(item, read_at=now.astimezone(UTC))
            return True

    def mark_all_read(self, owner_token_hash: str, now: datetime) -> int:
        moment = now.astimezone(UTC)
        updated = 0
        with self._lock:
            for nid, item in list(self._items.items()):
                if item.owner_token_hash == owner_token_hash and item.read_at is None:
                    self._items[nid] = replace(item, read_at=moment)
                    updated += 1
        return updated

    def transfer_owner(self, old_owner_hash: str, new_owner_hash: str) -> None:
        if not old_owner_hash or old_owner_hash == new_owner_hash:
            return
        with self._lock:
            existing_keys = {
                item.event_key
                for item in self._items.values()
                if item.owner_token_hash == new_owner_hash
            }
            for nid, item in list(self._items.items()):
                if item.owner_token_hash != old_owner_hash:
                    continue
                if item.event_key in existing_keys:
                    del self._items[nid]
                else:
                    self._items[nid] = replace(item, owner_token_hash=new_owner_hash)


__all__ = [
    "MemoryNotificationRepository",
    "NotificationRepository",
    "NotificationStore",
]
