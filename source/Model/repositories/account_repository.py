"""SQLite persistence for account identities and short-lived rate-limit records."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Lock
from typing import Iterator, Protocol

from source.Model.account import Account, PendingRegistration
from source.Model.candidate_profile import CandidateProfile
from source.Model.practice_goal import PracticeGoal
from source.Model.repositories.interfaces import RepositoryError


class AccountExistsError(ValueError):
    """An account already uses the requested email."""


class AccountRepository(Protocol):
    """Persistence contract for account identities, profiles, and login rate limits."""

    def find_by_email(self, email: str) -> Account | None: ...
    def find_by_id(self, account_id: str) -> Account | None: ...
    def create(self, account: Account) -> Account: ...
    def get_candidate_profile(self, account_id: str) -> CandidateProfile: ...
    def get_practice_goal(self, account_id: str) -> PracticeGoal | None: ...
    def untracked_goals(self) -> tuple[str, ...]: ...
    def initialize_goal_history(self, account_id: str, owner: str, week: date) -> None: ...
    def goal_history(self, owner: str) -> dict[date, int]: ...
    def save_practice_goal(self, account_id: str, goal: PracticeGoal, owner: str, week: date) -> None: ...
    def save_candidate_profile(self, profile: CandidateProfile, *, display_name: str) -> None: ...
    def update_password_hash(self, account_id: str, password_hash: str) -> bool: ...
    def claim_anonymous_history(self, old_owner_hash: str, account_owner_hash: str) -> None: ...
    def rate_limited(self, fingerprints: tuple[str, ...], cutoff: datetime, limit: int) -> bool: ...
    def record_failed_attempt(self, fingerprints: tuple[str, ...], now: datetime) -> None: ...
    def clear_attempts(self, fingerprints: tuple[str, ...]) -> None: ...
    def save_pending_registration(self, pending: PendingRegistration) -> None: ...
    def get_pending_registration(self, email: str) -> PendingRegistration | None: ...
    def increment_pending_registration_attempts(self, email: str) -> int: ...
    def mark_pending_registration_bounced(self, email: str) -> None: ...
    def delete_pending_registration(self, email: str) -> None: ...
    def purge_expired_pending_registrations(self, now: datetime) -> None: ...


class SQLiteAccountRepository:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            if str(self.database_path) != ":memory:":
                connection.execute("PRAGMA journal_mode = WAL;")
            with connection:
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
                    CREATE TABLE IF NOT EXISTS practice_goals (
                        account_id TEXT PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
                        track TEXT NOT NULL CHECK(track IN ('python_backend', 'java_backend')),
                        level TEXT NOT NULL CHECK(level IN ('intern', 'fresher')),
                        weekly_days INTEGER NOT NULL CHECK(weekly_days BETWEEN 1 AND 7),
                        pending_days INTEGER CHECK(pending_days BETWEEN 1 AND 7),
                        pending_from TEXT,
                        CHECK((pending_days IS NULL) = (pending_from IS NULL))
                    );
                    CREATE TABLE IF NOT EXISTS practice_goal_history (
                        account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                        owner_token_hash TEXT NOT NULL,
                        effective_week TEXT NOT NULL,
                        weekly_days INTEGER NOT NULL CHECK(weekly_days BETWEEN 1 AND 7),
                        PRIMARY KEY (account_id, effective_week)
                    );
                    CREATE INDEX IF NOT EXISTS goal_history_owner
                        ON practice_goal_history(owner_token_hash);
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
                    CREATE TABLE IF NOT EXISTS pending_registrations (
                        email TEXT PRIMARY KEY COLLATE NOCASE,
                        display_name TEXT NOT NULL,
                        password_hash TEXT NOT NULL,
                        code_hash TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL,
                        last_sent_at TEXT NOT NULL,
                        attempts INTEGER NOT NULL DEFAULT 0,
                        anonymous_owner_token_hash TEXT,
                        last_message_id TEXT,
                        delivery_bounced INTEGER NOT NULL DEFAULT 0
                    );
                    """
                )
                columns = {row[1] for row in connection.execute("PRAGMA table_info(accounts)")}
                if "display_name" not in columns:
                    connection.execute(
                        "ALTER TABLE accounts ADD COLUMN display_name TEXT NOT NULL DEFAULT ''"
                    )
                pending_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(pending_registrations)")
                }
                if "last_message_id" not in pending_columns:
                    connection.execute(
                        "ALTER TABLE pending_registrations ADD COLUMN last_message_id TEXT"
                    )
                if "delivery_bounced" not in pending_columns:
                    connection.execute(
                        "ALTER TABLE pending_registrations ADD COLUMN delivery_bounced INTEGER NOT NULL DEFAULT 0"
                    )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=15.0)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA busy_timeout = 15000;")
            connection.execute("PRAGMA foreign_keys = ON;")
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

    @staticmethod
    def _record_schedule(
        connection: sqlite3.Connection, account_id: str, owner: str, week: date, goal: PracticeGoal,
    ) -> None:
        schedule = {week: goal.weekly_days}
        if goal.pending_from and goal.pending_days:
            schedule[max(week, goal.pending_from)] = goal.pending_days
        connection.executemany(
            "INSERT INTO practice_goal_history VALUES (?, ?, ?, ?)",
            [(account_id, owner, d.isoformat(), days) for d, days in schedule.items()],
        )

    def untracked_goals(self) -> tuple[str, ...]:
        with self._connect() as connection:
            return tuple(row[0] for row in connection.execute(
                "SELECT account_id FROM practice_goals EXCEPT SELECT account_id FROM practice_goal_history"
            ))

    def initialize_goal_history(self, account_id: str, owner: str, week: date) -> None:
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT * FROM practice_goals WHERE account_id=? AND NOT EXISTS
                   (SELECT 1 FROM practice_goal_history WHERE account_id=?)""", (account_id, account_id),
            ).fetchone()
            if row:
                goal = PracticeGoal(
                    row["track"], row["level"], row["weekly_days"], row["pending_days"],
                    date.fromisoformat(row["pending_from"]) if row["pending_from"] else None,
                )
                self._record_schedule(connection, account_id, owner, week, goal)

    def goal_history(self, owner: str) -> dict[date, int]:
        with self._connect() as connection:
            return {date.fromisoformat(row[0]): row[1] for row in connection.execute(
                "SELECT effective_week, weekly_days FROM practice_goal_history WHERE owner_token_hash=?",
                (owner,),
            )}

    def get_practice_goal(self, account_id: str) -> PracticeGoal | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM practice_goals WHERE account_id = ?", (account_id,)
            ).fetchone()
        if row is None:
            return None
        return PracticeGoal(
            track=row["track"], level=row["level"], weekly_days=row["weekly_days"],
            pending_days=row["pending_days"],
            pending_from=date.fromisoformat(row["pending_from"]) if row["pending_from"] else None,
        )

    def save_practice_goal(self, account_id: str, goal: PracticeGoal, owner: str, week: date) -> None:
        try:
            with self._connect() as connection, connection:
                connection.execute(
                    """INSERT INTO practice_goals
                           (account_id, track, level, weekly_days, pending_days, pending_from)
                       VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(account_id) DO UPDATE SET
                           track=excluded.track, level=excluded.level, weekly_days=excluded.weekly_days,
                           pending_days=excluded.pending_days, pending_from=excluded.pending_from""",
                    (account_id, goal.track, goal.level, goal.weekly_days, goal.pending_days,
                     goal.pending_from.isoformat() if goal.pending_from else None),
                )
                connection.execute(
                    "DELETE FROM practice_goal_history WHERE account_id=? AND effective_week>=?",
                    (account_id, week.isoformat()),
                )
                self._record_schedule(connection, account_id, owner, week, goal)
        except sqlite3.Error as error:
            raise RepositoryError("Cannot save the practice goal.") from error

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
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if "competency_profiles" in tables:
                connection.execute(
                    """DELETE FROM competency_profiles
                    WHERE owner_token_hash = ? AND (skill_id, criterion_type) IN (
                        SELECT skill_id, criterion_type FROM competency_profiles WHERE owner_token_hash = ?
                    )""",
                    (old_owner_hash, account_owner_hash),
                )
            if "learning_plans" in tables:
                connection.execute(
                    """UPDATE learning_plans
                    SET is_active = 0
                    WHERE owner_token_hash = ? AND is_active = 1 AND language IN (
                        SELECT language FROM learning_plans
                        WHERE owner_token_hash = ? AND is_active = 1
                    )""",
                    (old_owner_hash, account_owner_hash),
                )
            if "learning_progress" in tables:
                connection.execute(
                    """DELETE FROM learning_progress
                    WHERE owner_token_hash = ? AND (language, catalog_version, item_key) IN (
                        SELECT language, catalog_version, item_key
                        FROM learning_progress
                        WHERE owner_token_hash = ?
                    )""",
                    (old_owner_hash, account_owner_hash),
                )
            for table in (
                "sessions",
                "competency_profiles",
                "job_analyses",
                "follow_up_probes",
                "decision_replay_runs",
                "learning_plans",
                "learning_progress",
            ):
                if table in tables:
                    connection.execute(
                        f"UPDATE {table} SET owner_token_hash = ? WHERE owner_token_hash = ?",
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

    @staticmethod
    def _pending_registration(row: sqlite3.Row | None) -> PendingRegistration | None:
        if row is None:
            return None
        keys = set(row.keys())
        return PendingRegistration(
            email=row["email"],
            display_name=row["display_name"],
            password_hash=row["password_hash"],
            code_hash=row["code_hash"],
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=datetime.fromisoformat(row["expires_at"]),
            last_sent_at=datetime.fromisoformat(row["last_sent_at"]),
            attempts=int(row["attempts"] or 0),
            anonymous_owner_token_hash=row["anonymous_owner_token_hash"],
            last_message_id=row["last_message_id"] if "last_message_id" in keys else None,
            delivery_bounced=bool(row["delivery_bounced"]) if "delivery_bounced" in keys else False,
        )

    def save_pending_registration(self, pending: PendingRegistration) -> None:
        with self._connect() as connection, connection:
            connection.execute(
                """INSERT INTO pending_registrations (
                       email, display_name, password_hash, code_hash,
                       created_at, expires_at, last_sent_at, attempts,
                       anonymous_owner_token_hash, last_message_id, delivery_bounced
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(email) DO UPDATE SET
                       display_name = excluded.display_name,
                       password_hash = excluded.password_hash,
                       code_hash = excluded.code_hash,
                       created_at = excluded.created_at,
                       expires_at = excluded.expires_at,
                       last_sent_at = excluded.last_sent_at,
                       attempts = excluded.attempts,
                       anonymous_owner_token_hash = excluded.anonymous_owner_token_hash,
                       last_message_id = excluded.last_message_id,
                       delivery_bounced = excluded.delivery_bounced""",
                (
                    pending.email,
                    pending.display_name,
                    pending.password_hash,
                    pending.code_hash,
                    pending.created_at.astimezone(UTC).isoformat(),
                    pending.expires_at.astimezone(UTC).isoformat(),
                    pending.last_sent_at.astimezone(UTC).isoformat(),
                    pending.attempts,
                    pending.anonymous_owner_token_hash,
                    pending.last_message_id,
                    1 if pending.delivery_bounced else 0,
                ),
            )

    def get_pending_registration(self, email: str) -> PendingRegistration | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM pending_registrations WHERE email = ?", (email,)
            ).fetchone()
        return self._pending_registration(row)

    def increment_pending_registration_attempts(self, email: str) -> int:
        with self._connect() as connection, connection:
            connection.execute(
                "UPDATE pending_registrations SET attempts = attempts + 1 WHERE email = ?",
                (email,),
            )
            row = connection.execute(
                "SELECT attempts FROM pending_registrations WHERE email = ?", (email,)
            ).fetchone()
            return int(row["attempts"]) if row is not None else 0

    def mark_pending_registration_bounced(self, email: str) -> None:
        with self._connect() as connection, connection:
            connection.execute(
                "UPDATE pending_registrations SET delivery_bounced = 1 WHERE email = ?",
                (email,),
            )

    def delete_pending_registration(self, email: str) -> None:
        with self._connect() as connection, connection:
            connection.execute("DELETE FROM pending_registrations WHERE email = ?", (email,))

    def purge_expired_pending_registrations(self, now: datetime) -> None:
        with self._connect() as connection, connection:
            connection.execute(
                "DELETE FROM pending_registrations WHERE expires_at < ?",
                (now.astimezone(UTC).isoformat(),),
            )


class MemoryAccountRepository:
    """In-memory account store for composition-root tests with injected fake repositories."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._accounts_by_id: dict[str, Account] = {}
        self._id_by_email: dict[str, str] = {}
        self._profiles: dict[str, CandidateProfile] = {}
        self._goals: dict[str, PracticeGoal] = {}
        self._schedules: dict[str, dict[date, int]] = {}
        self._attempts: list[tuple[str, datetime]] = []
        self._pending_registrations: dict[str, PendingRegistration] = {}

    def find_by_email(self, email: str) -> Account | None:
        with self._lock:
            account_id = self._id_by_email.get(email.casefold())
            return self._accounts_by_id.get(account_id) if account_id else None

    def find_by_id(self, account_id: str) -> Account | None:
        with self._lock:
            return self._accounts_by_id.get(account_id)

    def create(self, account: Account) -> Account:
        key = account.email.casefold()
        with self._lock:
            if key in self._id_by_email or account.account_id in self._accounts_by_id:
                raise AccountExistsError("That email is already registered.")
            self._accounts_by_id[account.account_id] = account
            self._id_by_email[key] = account.account_id
            return account

    def get_practice_goal(self, account_id: str) -> PracticeGoal | None:
        with self._lock:
            return self._goals.get(account_id)

    def save_practice_goal(self, account_id: str, goal: PracticeGoal, owner: str, week: date) -> None:
        with self._lock:
            if account_id not in self._accounts_by_id:
                raise ValueError("Unknown account")
            self._goals[account_id] = goal
            schedule = {d: n for d, n in self._schedules.get(owner, {}).items() if d < week}
            schedule[week] = goal.weekly_days
            if goal.pending_from and goal.pending_days:
                schedule[max(week, goal.pending_from)] = goal.pending_days
            self._schedules[owner] = schedule

    def goal_history(self, owner: str) -> dict[date, int]:
        with self._lock:
            return self._schedules.get(owner, {}).copy()

    def untracked_goals(self) -> tuple[str, ...]:
        return ()

    def initialize_goal_history(self, account_id: str, owner: str, week: date) -> None:
        # In-memory goals are always created alongside their history.
        return None

    def get_candidate_profile(self, account_id: str) -> CandidateProfile:
        with self._lock:
            return self._profiles.get(account_id, CandidateProfile(account_id=account_id))

    def save_candidate_profile(
        self, profile: CandidateProfile, *, display_name: str
    ) -> None:
        with self._lock:
            existing = self._accounts_by_id.get(profile.account_id)
            if existing is None:
                raise LookupError("Account does not exist.")
            self._accounts_by_id[profile.account_id] = replace(
                existing, display_name=display_name
            )
            self._profiles[profile.account_id] = profile

    def update_password_hash(self, account_id: str, password_hash: str) -> bool:
        with self._lock:
            existing = self._accounts_by_id.get(account_id)
            if existing is None:
                return False
            self._accounts_by_id[account_id] = replace(
                existing, password_hash=password_hash
            )
            return True

    def claim_anonymous_history(self, old_owner_hash: str, account_owner_hash: str) -> None:
        del old_owner_hash, account_owner_hash

    def rate_limited(self, fingerprints: tuple[str, ...], cutoff: datetime, limit: int) -> bool:
        if not fingerprints:
            return False
        fp_set = set(fingerprints)
        cutoff_utc = cutoff.astimezone(UTC)
        with self._lock:
            count = sum(
                1
                for fp, ts in self._attempts
                if fp in fp_set and ts.astimezone(UTC) >= cutoff_utc
            )
        return count >= limit

    def record_failed_attempt(self, fingerprints: tuple[str, ...], now: datetime) -> None:
        moment = now.astimezone(UTC)
        retention_cutoff = datetime.fromtimestamp(datetime.now(UTC).timestamp() - 86_400, UTC)
        with self._lock:
            self._attempts = [
                (fp, ts) for fp, ts in self._attempts if ts >= retention_cutoff
            ]
            for fp in set(fingerprints):
                self._attempts.append((fp, moment))

    def clear_attempts(self, fingerprints: tuple[str, ...]) -> None:
        if not fingerprints:
            return
        fp_set = set(fingerprints)
        with self._lock:
            self._attempts = [(fp, ts) for fp, ts in self._attempts if fp not in fp_set]

    def save_pending_registration(self, pending: PendingRegistration) -> None:
        with self._lock:
            self._pending_registrations[pending.email.casefold()] = pending

    def get_pending_registration(self, email: str) -> PendingRegistration | None:
        with self._lock:
            return self._pending_registrations.get(email.casefold())

    def increment_pending_registration_attempts(self, email: str) -> int:
        key = email.casefold()
        with self._lock:
            existing = self._pending_registrations.get(key)
            if existing is None:
                return 0
            updated = replace(existing, attempts=existing.attempts + 1)
            self._pending_registrations[key] = updated
            return updated.attempts

    def mark_pending_registration_bounced(self, email: str) -> None:
        key = email.casefold()
        with self._lock:
            existing = self._pending_registrations.get(key)
            if existing is None:
                return
            self._pending_registrations[key] = replace(existing, delivery_bounced=True)

    def delete_pending_registration(self, email: str) -> None:
        with self._lock:
            self._pending_registrations.pop(email.casefold(), None)

    def purge_expired_pending_registrations(self, now: datetime) -> None:
        cutoff = now.astimezone(UTC)
        with self._lock:
            expired = [
                key
                for key, item in self._pending_registrations.items()
                if item.expires_at.astimezone(UTC) < cutoff
            ]
            for key in expired:
                self._pending_registrations.pop(key, None)


__all__ = [
    "AccountExistsError",
    "AccountRepository",
    "MemoryAccountRepository",
    "SQLiteAccountRepository",
]
