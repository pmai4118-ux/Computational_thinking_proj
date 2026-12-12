"""Persistence protocol, SQLite, and in-memory implementations for Learning Plans & Progress."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
import json
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Iterable, Iterator, Literal, Protocol, runtime_checkable

from source.Model.learning_path import LearningProgressItem, SavedLearningPlanRecord
from source.Model.repositories.interfaces import RepositoryError

_LEARNING_TABLES_DDL = """
CREATE TABLE IF NOT EXISTS learning_plans (
    id TEXT PRIMARY KEY,
    owner_token_hash TEXT NOT NULL,
    language TEXT NOT NULL,
    catalog_version TEXT NOT NULL,
    jd_analysis_id TEXT,
    request_json TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    is_active INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_learning_plans_owner_active
    ON learning_plans (owner_token_hash, language, is_active);

CREATE TABLE IF NOT EXISTS learning_progress (
    owner_token_hash TEXT NOT NULL,
    language TEXT NOT NULL,
    catalog_version TEXT NOT NULL,
    item_key TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    PRIMARY KEY (owner_token_hash, language, catalog_version, item_key)
);
"""


def _dt_to_iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def _iso_to_dt(raw: str) -> datetime:
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _normalize_language(language: str) -> Literal["python", "java"]:
    lower = language.strip().lower()
    if lower in ("python", "python_backend", "py"):
        return "python"
    return "java"


class PlanChanged(RepositoryError):
    """Another tab changed the plan after preview."""


@runtime_checkable
class LearningPathRepository(Protocol):
    """Persistence contract for owner-scoped active learning plans and completed item keys."""

    def save_active_plan(
        self, record: SavedLearningPlanRecord, *, progress_keys: tuple[str, ...] | None = None,
        expected: SavedLearningPlanRecord | None = None, check_current: bool = False,
    ) -> SavedLearningPlanRecord: ...

    def get_active_plan(
        self,
        owner_token_hash: str,
        *,
        language: str | None = None,
    ) -> SavedLearningPlanRecord | None: ...

    def list_completed_items(
        self,
        owner_token_hash: str,
        *,
        language: str,
        catalog_version: str,
    ) -> tuple[LearningProgressItem, ...]: ...

    def set_item_completed(
        self,
        *,
        owner_token_hash: str,
        language: str,
        catalog_version: str,
        item_key: str,
        completed: bool,
        completed_at: datetime | None = None,
    ) -> tuple[str, ...]: ...

    def replace_completed_items(
        self,
        *,
        owner_token_hash: str,
        language: str,
        catalog_version: str,
        item_keys: Iterable[str],
        completed_at: datetime | None = None,
    ) -> tuple[str, ...]: ...


class SQLiteLearningPathRepository:
    """SQLite repository operating on `learning_plans` and `learning_progress` tables."""

    def __init__(self, database_path: str | Path) -> None:
        self._path_str = str(database_path)
        self._is_memory = self._path_str == ":memory:"
        self._lock = Lock()
        self._shared_conn: sqlite3.Connection | None = None
        if self._is_memory:
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._shared_conn = conn
        else:
            Path(self._path_str).parent.mkdir(parents=True, exist_ok=True)
        self._ensure_tables()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._shared_conn is not None:
            with self._lock:
                yield self._shared_conn
            return
        conn = sqlite3.connect(self._path_str, timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA busy_timeout = 15000;")
            yield conn
        finally:
            conn.close()

    def _ensure_tables(self) -> None:
        try:
            with self._connect() as conn:
                if not self._is_memory:
                    conn.execute("PRAGMA journal_mode = WAL;")
                with conn:
                    conn.executescript(_LEARNING_TABLES_DDL)
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot initialize learning_path SQLite tables: {error}") from error

    @staticmethod
    def _row_to_plan(row: sqlite3.Row) -> SavedLearningPlanRecord:
        lang = _normalize_language(str(row["language"]))
        return SavedLearningPlanRecord(
            id=str(row["id"]),
            owner_token_hash=str(row["owner_token_hash"]),
            language=lang,
            catalog_version=str(row["catalog_version"]),
            jd_analysis_id=str(row["jd_analysis_id"]) if row["jd_analysis_id"] is not None else None,
            request_payload=json.loads(str(row["request_json"])),
            plan_payload=json.loads(str(row["plan_json"])),
            is_active=bool(int(row["is_active"])),
            created_at=_iso_to_dt(str(row["created_at"])),
            updated_at=_iso_to_dt(str(row["updated_at"])),
        )

    def save_active_plan(
        self, record: SavedLearningPlanRecord, *, progress_keys: tuple[str, ...] | None = None,
        expected: SavedLearningPlanRecord | None = None, check_current: bool = False,
    ) -> SavedLearningPlanRecord:
        lang = _normalize_language(record.language)
        normalized = replace(record, language=lang, is_active=True)
        req_json = json.dumps(normalized.request_payload, ensure_ascii=False)
        plan_json = json.dumps(normalized.plan_payload, ensure_ascii=False)
        created_iso = _dt_to_iso(normalized.created_at)
        updated_iso = _dt_to_iso(normalized.updated_at)
        try:
            with self._connect() as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                scope = (normalized.owner_token_hash, lang, normalized.catalog_version)
                if check_current:
                    row = conn.execute(
                        "SELECT * FROM learning_plans WHERE owner_token_hash=? AND language=? AND is_active=1",
                        scope[:2],
                    ).fetchone()
                    if (self._row_to_plan(row) if row else None) != expected:
                        raise PlanChanged("Plan changed")
                if progress_keys is not None:
                    existing = {row[0] for row in conn.execute(
                        """SELECT item_key FROM learning_progress WHERE owner_token_hash=?
                           AND language=? AND catalog_version=?""", scope)}
                    wanted = set(progress_keys)
                    conn.executemany(
                        """DELETE FROM learning_progress WHERE owner_token_hash=? AND language=?
                           AND catalog_version=? AND item_key=?""",
                        [(*scope, key) for key in existing - wanted],
                    )
                    conn.executemany(
                        "INSERT INTO learning_progress VALUES (?,?,?,?,?)",
                        [(*scope, key, updated_iso) for key in wanted - existing],
                    )
                conn.execute(
                    """
                    UPDATE learning_plans
                       SET is_active = 0, updated_at = ?
                     WHERE owner_token_hash = ? AND language = ? AND is_active = 1 AND id != ?;
                    """,
                    (updated_iso, normalized.owner_token_hash, lang, normalized.id),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO learning_plans (
                        id, owner_token_hash, language, catalog_version, jd_analysis_id,
                        request_json, plan_json, is_active, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?);
                    """,
                    (
                        normalized.id,
                        normalized.owner_token_hash,
                        lang,
                        normalized.catalog_version,
                        normalized.jd_analysis_id,
                        req_json,
                        plan_json,
                        created_iso,
                        updated_iso,
                    ),
                )
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot persist active learning plan: {error}") from error
        return normalized

    def get_active_plan(
        self,
        owner_token_hash: str,
        *,
        language: str | None = None,
    ) -> SavedLearningPlanRecord | None:
        if not owner_token_hash:
            return None
        try:
            with self._connect() as conn:
                if language is not None:
                    lang = _normalize_language(language)
                    row = conn.execute(
                        """
                        SELECT *
                          FROM learning_plans
                         WHERE owner_token_hash = ? AND language = ? AND is_active = 1
                         ORDER BY updated_at DESC, rowid DESC
                         LIMIT 1;
                        """,
                        (owner_token_hash, lang),
                    ).fetchone()
                else:
                    row = conn.execute(
                        """
                        SELECT *
                          FROM learning_plans
                         WHERE owner_token_hash = ? AND is_active = 1
                         ORDER BY updated_at DESC, rowid DESC
                         LIMIT 1;
                        """,
                        (owner_token_hash,),
                    ).fetchone()
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot query active learning plan: {error}") from error
        if row is None:
            return None
        return self._row_to_plan(row)

    def list_completed_items(
        self,
        owner_token_hash: str,
        *,
        language: str,
        catalog_version: str,
    ) -> tuple[LearningProgressItem, ...]:
        if not owner_token_hash:
            return ()
        lang = _normalize_language(language)
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT owner_token_hash, language, catalog_version, item_key, completed_at
                      FROM learning_progress
                     WHERE owner_token_hash = ? AND language = ? AND catalog_version = ?
                     ORDER BY item_key ASC;
                    """,
                    (owner_token_hash, lang, catalog_version),
                ).fetchall()
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot list learning progress items: {error}") from error
        return tuple(
            LearningProgressItem(
                owner_token_hash=str(r["owner_token_hash"]),
                language=_normalize_language(str(r["language"])),
                catalog_version=str(r["catalog_version"]),
                item_key=str(r["item_key"]),
                completed_at=_iso_to_dt(str(r["completed_at"])),
            )
            for r in rows
        )

    def set_item_completed(
        self,
        *,
        owner_token_hash: str,
        language: str,
        catalog_version: str,
        item_key: str,
        completed: bool,
        completed_at: datetime | None = None,
    ) -> tuple[str, ...]:
        lang = _normalize_language(language)
        key = item_key.strip()
        if not key:
            raise RepositoryError("item_key must not be empty.")
        stamp = _dt_to_iso(completed_at or datetime.now(UTC))
        try:
            with self._connect() as conn, conn:
                if completed:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO learning_progress (
                            owner_token_hash, language, catalog_version, item_key, completed_at
                        ) VALUES (?, ?, ?, ?, ?);
                        """,
                        (owner_token_hash, lang, catalog_version, key, stamp),
                    )
                else:
                    conn.execute(
                        """
                        DELETE FROM learning_progress
                         WHERE owner_token_hash = ? AND language = ? AND catalog_version = ? AND item_key = ?;
                        """,
                        (owner_token_hash, lang, catalog_version, key),
                    )
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot update learning progress item: {error}") from error
        return tuple(
            item.item_key
            for item in self.list_completed_items(
                owner_token_hash, language=lang, catalog_version=catalog_version
            )
        )

    def replace_completed_items(
        self,
        *,
        owner_token_hash: str,
        language: str,
        catalog_version: str,
        item_keys: Iterable[str],
        completed_at: datetime | None = None,
    ) -> tuple[str, ...]:
        lang = _normalize_language(language)
        deduped = sorted({k.strip() for k in item_keys if k and k.strip()})
        stamp = _dt_to_iso(completed_at or datetime.now(UTC))
        try:
            with self._connect() as conn, conn:
                conn.execute(
                    """
                    DELETE FROM learning_progress
                     WHERE owner_token_hash = ? AND language = ? AND catalog_version = ?;
                    """,
                    (owner_token_hash, lang, catalog_version),
                )
                for key in deduped:
                    conn.execute(
                        """
                        INSERT INTO learning_progress (
                            owner_token_hash, language, catalog_version, item_key, completed_at
                        ) VALUES (?, ?, ?, ?, ?);
                        """,
                        (owner_token_hash, lang, catalog_version, key, stamp),
                    )
        except sqlite3.Error as error:
            raise RepositoryError(f"Cannot replace learning progress items: {error}") from error
        return tuple(deduped)


class InMemoryLearningPathRepository:
    """Thread-safe in-memory LearningPathRepository for isolated unit tests."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._plans: dict[str, SavedLearningPlanRecord] = {}
        self._progress: dict[tuple[str, str, str, str], LearningProgressItem] = {}

    def save_active_plan(
        self, record: SavedLearningPlanRecord, *, progress_keys: tuple[str, ...] | None = None,
        expected: SavedLearningPlanRecord | None = None, check_current: bool = False,
    ) -> SavedLearningPlanRecord:
        lang = _normalize_language(record.language)
        normalized = replace(record, language=lang, is_active=True)
        with self._lock:
            scope = (normalized.owner_token_hash, lang, normalized.catalog_version)
            if check_current:
                active = next((p for p in self._plans.values() if p.is_active and
                               (p.owner_token_hash, p.language) == scope[:2]), None)
                if active != expected:
                    raise PlanChanged("Plan changed")
            if progress_keys is not None:
                wanted = set(progress_keys)
                for key in list(self._progress):
                    if key[:3] == scope and key[3] not in wanted:
                        del self._progress[key]
                for item_key in wanted:
                    key = (*scope, item_key)
                    self._progress.setdefault(key, LearningProgressItem(*key, normalized.updated_at))
            for pid, existing in list(self._plans.items()):
                if (
                    existing.owner_token_hash == normalized.owner_token_hash
                    and existing.language == lang
                    and existing.is_active
                    and pid != normalized.id
                ):
                    self._plans[pid] = replace(
                        existing, is_active=False, updated_at=normalized.updated_at
                    )
            self._plans[normalized.id] = normalized
        return normalized

    def get_active_plan(
        self,
        owner_token_hash: str,
        *,
        language: str | None = None,
    ) -> SavedLearningPlanRecord | None:
        if not owner_token_hash:
            return None
        target_lang = _normalize_language(language) if language is not None else None
        with self._lock:
            candidates = [
                p
                for p in self._plans.values()
                if p.owner_token_hash == owner_token_hash
                and p.is_active
                and (target_lang is None or p.language == target_lang)
            ]
        if not candidates:
            return None
        candidates.sort(key=lambda item: (item.updated_at, item.id), reverse=True)
        return candidates[0]

    def list_completed_items(
        self,
        owner_token_hash: str,
        *,
        language: str,
        catalog_version: str,
    ) -> tuple[LearningProgressItem, ...]:
        if not owner_token_hash:
            return ()
        lang = _normalize_language(language)
        with self._lock:
            matched = [
                item
                for (owner, l_code, ver, _key), item in self._progress.items()
                if owner == owner_token_hash and l_code == lang and ver == catalog_version
            ]
        matched.sort(key=lambda item: item.item_key)
        return tuple(matched)

    def set_item_completed(
        self,
        *,
        owner_token_hash: str,
        language: str,
        catalog_version: str,
        item_key: str,
        completed: bool,
        completed_at: datetime | None = None,
    ) -> tuple[str, ...]:
        lang = _normalize_language(language)
        key = item_key.strip()
        if not key:
            raise RepositoryError("item_key must not be empty.")
        ts = completed_at or datetime.now(UTC)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        map_key = (owner_token_hash, lang, catalog_version, key)
        with self._lock:
            if completed:
                self._progress[map_key] = LearningProgressItem(
                    owner_token_hash=owner_token_hash,
                    language=lang,
                    catalog_version=catalog_version,
                    item_key=key,
                    completed_at=ts,
                )
            else:
                self._progress.pop(map_key, None)
        return tuple(
            item.item_key
            for item in self.list_completed_items(
                owner_token_hash, language=lang, catalog_version=catalog_version
            )
        )

    def replace_completed_items(
        self,
        *,
        owner_token_hash: str,
        language: str,
        catalog_version: str,
        item_keys: Iterable[str],
        completed_at: datetime | None = None,
    ) -> tuple[str, ...]:
        lang = _normalize_language(language)
        deduped = sorted({k.strip() for k in item_keys if k and k.strip()})
        ts = completed_at or datetime.now(UTC)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        with self._lock:
            to_remove = [
                mk
                for mk in self._progress
                if mk[0] == owner_token_hash and mk[1] == lang and mk[2] == catalog_version
            ]
            for mk in to_remove:
                del self._progress[mk]
            for key in deduped:
                self._progress[(owner_token_hash, lang, catalog_version, key)] = LearningProgressItem(
                    owner_token_hash=owner_token_hash,
                    language=lang,
                    catalog_version=catalog_version,
                    item_key=key,
                    completed_at=ts,
                )
        return tuple(deduped)


__all__ = [
    "InMemoryLearningPathRepository",
    "LearningPathRepository",
    "LearningProgressItem",
    "SQLiteLearningPathRepository",
    "SavedLearningPlanRecord",
]
