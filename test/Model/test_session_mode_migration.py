"""Existing SQLite sessions keep their original evaluation timing on upgrade."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from source.Model.ids import SessionId, QuestionId, VersionedRef
from source.Model.interview import EvaluationTiming
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore


def test_old_session_table_adds_evaluation_timing_without_losing_rows(tmp_path: Path) -> None:
    database = tmp_path / "old-session.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY, owner_token_hash TEXT NOT NULL, role TEXT NOT NULL,
                level TEXT NOT NULL, language TEXT NOT NULL, state TEXT NOT NULL,
                question_refs_json TEXT NOT NULL, current_index INTEGER NOT NULL,
                answer_refs_json TEXT NOT NULL, created_at TEXT, updated_at TEXT
            );
        """)
        connection.execute("""
            INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            "session.before-upgrade", "owner", "backend_developer", "intern_fresher",
            "vi", "in_progress", '[{"id":"question.old","version":1}]', 0,
            "[]", None, None,
        ))
    store = SQLiteRepositoryStore(database)
    saved = store.get_session(SessionId("session.before-upgrade"))
    assert saved is not None
    assert saved.repractice is None
    assert saved.evaluation_timing is EvaluationTiming.PER_QUESTION
    assert saved.question_refs[0].id == "question.old"
    assert store.list_competency_profile("owner") == ()
    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='competency_profiles'"
        ).fetchone() == (1,)

def test_old_draft_table_gains_history_flag_without_losing_answer_text(tmp_path: Path) -> None:
    database = tmp_path / "old-draft.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE answer_drafts (
                session_id TEXT NOT NULL, question_id TEXT NOT NULL, question_version INTEGER NOT NULL,
                text TEXT NOT NULL, updated_at TEXT NOT NULL,
                PRIMARY KEY (session_id, question_id, question_version)
            );
        """)
        connection.execute(
            "INSERT INTO answer_drafts VALUES (?, ?, ?, ?, ?)",
            ("session.legacy", "question.legacy", 1, "**Saved bold** với tiếng Việt", "2026-12-01"),
        )
    store = SQLiteRepositoryStore(database)
    assert store.get_draft(SessionId("session.legacy"), VersionedRef(QuestionId("question.legacy"), 1)) == "**Saved bold** với tiếng Việt"
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT keep_in_history FROM answer_drafts").fetchone() == (0,)
    # Reopening an already migrated database is safe.
    SQLiteRepositoryStore(database)
