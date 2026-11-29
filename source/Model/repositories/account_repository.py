"""SQLite persistence for account identities and short-lived rate-limit records."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator

from source.Model.account import Account
from source.Model.candidate_profile import CandidateProfile


class AccountExistsError(ValueError):
    """An account already uses the requested email."""


class SQLiteAccountRepository:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection, connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    display_name TEXT NOT NULL DEFAULT '',
                    password_hash TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS auth_attempts (
                    fingerprint TEXT NOT NULL,
                    attempted_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS candidate_profiles (
                    account_id TEXT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
                    phone TEXT NOT NULL DEFAULT '',
                    linkedin_url TEXT NOT NULL DEFAULT '',
                    github_url TEXT NOT NULL DEFAULT '',
                    university TEXT NOT NULL DEFAULT '',
                    major TEXT NOT NULL DEFAULT '',
                    graduation_year INTEGER,
                    semester INTEGER,
                    career_stage TEXT NOT NULL DEFAULT '',
                    target_position TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_auth_attempts_recent
                    ON auth_attempts (fingerprint, attempted_at);
                """
            )
            columns = {row[1] for row in connection.execute("PRAGMA table_info(accounts)")}
            if "display_name" not in columns:
                connection.execute(
                    "ALTER TABLE accounts ADD COLUMN display_name TEXT NOT NULL DEFAULT ''"
                )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON;")
        try:
            yield connection
        finally:
            connection.close()

    @staticmethod
    def _account(row: sqlite3.Row | None) -> Account | None:
        if row is None:
            return None
        return Account(
            account_id=row["id"],
            email=row["email"],
            password_hash=row["password_hash"],
            created_at=datetime.fromisoformat(row["created_at"]),
            display_name=row["display_name"] if "display_name" in row.keys() else "",
        )

    def find_by_email(self, email: str) -> Account | None:
        with self._connect() as connection:
            return self._account(
                connection.execute("SELECT * FROM accounts WHERE email = ?", (email,)).fetchone()
            )

    def find_by_id(self, account_id: str) -> Account | None:
        with self._connect() as connection:
            return self._account(
                connection.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
            )

    def create(self, account: Account) -> Account:
        try:
            with self._connect() as connection, connection:
                connection.execute(
                    "INSERT INTO accounts (id, email, display_name, password_hash, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (account.account_id, account.email, account.display_name, account.password_hash,
                     account.created_at.isoformat()),
                )
        except sqlite3.IntegrityError as error:
            raise AccountExistsError("That email is already registered.") from error
        return account

    def get_candidate_profile(self, account_id: str) -> CandidateProfile:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM candidate_profiles WHERE account_id = ?", (account_id,)
            ).fetchone()
        if row is None:
            return CandidateProfile(account_id=account_id)
        return CandidateProfile(
            account_id=row["account_id"],
            phone=row["phone"],
            linkedin_url=row["linkedin_url"],
            github_url=row["github_url"],
            university=row["university"],
            major=row["major"],
            graduation_year=row["graduation_year"],
            semester=row["semester"],
            career_stage=row["career_stage"],
            target_position=row["target_position"],
        )

    def save_candidate_profile(
        self, profile: CandidateProfile, *, display_name: str
    ) -> None:
        with self._connect() as connection, connection:
            updated = connection.execute(
                "UPDATE accounts SET display_name = ? WHERE id = ?",
                (display_name, profile.account_id),
            )
            if updated.rowcount != 1:
                raise LookupError("Account does not exist.")
            connection.execute(
                """INSERT INTO candidate_profiles (
                    account_id, phone, linkedin_url, github_url, university, major,
                    graduation_year, semester, career_stage, target_position
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id) DO UPDATE SET
                    phone = excluded.phone,
                    linkedin_url = excluded.linkedin_url,
                    github_url = excluded.github_url,
                    university = excluded.university,
                    major = excluded.major,
                    graduation_year = excluded.graduation_year,
                    semester = excluded.semester,
                    career_stage = excluded.career_stage,
                    target_position = excluded.target_position""",
                (
                    profile.account_id,
                    profile.phone,
                    profile.linkedin_url,
                    profile.github_url,
                    profile.university,
                    profile.major,
                    profile.graduation_year,
                    profile.semester,
                    profile.career_stage,
                    profile.target_position,
                ),
            )

    def update_password_hash(self, account_id: str, password_hash: str) -> bool:
        with self._connect() as connection, connection:
            updated = connection.execute(
                "UPDATE accounts SET password_hash = ? WHERE id = ?",
                (password_hash, account_id),
            )
            return updated.rowcount == 1

    def claim_anonymous_history(self, old_owner_hash: str, account_owner_hash: str) -> None:
        """Attach this browser's existing sessions and profile to a newly created account."""
        if not old_owner_hash or old_owner_hash == account_owner_hash:
            return
        with self._connect() as connection, connection:
            connection.execute(
                "UPDATE sessions SET owner_token_hash = ? WHERE owner_token_hash = ?",
                (account_owner_hash, old_owner_hash),
            )
            connection.execute(
                "UPDATE competency_profiles SET owner_token_hash = ? WHERE owner_token_hash = ?",
                (account_owner_hash, old_owner_hash),
            )

    def rate_limited(self, fingerprints: tuple[str, ...], cutoff: datetime, limit: int) -> bool:
        if not fingerprints:
            return False
        placeholders = ",".join("?" for _ in fingerprints)
        with self._connect() as connection:
            count = connection.execute(
                f"SELECT COUNT(*) FROM auth_attempts WHERE fingerprint IN ({placeholders}) "
                "AND attempted_at >= ?",
                (*fingerprints, cutoff.astimezone(UTC).isoformat()),
            ).fetchone()[0]
        return count >= limit

    def record_failed_attempt(self, fingerprints: tuple[str, ...], now: datetime) -> None:
        moment = now.astimezone(UTC).isoformat()
        with self._connect() as connection, connection:
            connection.executemany(
                "INSERT INTO auth_attempts (fingerprint, attempted_at) VALUES (?, ?)",
                ((fingerprint, moment) for fingerprint in set(fingerprints)),
            )
            connection.execute(
                "DELETE FROM auth_attempts WHERE attempted_at < ?",
                (datetime.fromtimestamp(datetime.now(UTC).timestamp() - 86_400, UTC).isoformat(),),
            )

    def clear_attempts(self, fingerprints: tuple[str, ...]) -> None:
        if not fingerprints:
            return
        placeholders = ",".join("?" for _ in fingerprints)
        with self._connect() as connection, connection:
            connection.execute(
                f"DELETE FROM auth_attempts WHERE fingerprint IN ({placeholders})", fingerprints
            )


__all__ = ["AccountExistsError", "SQLiteAccountRepository"]
