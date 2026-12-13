"""Owner-scoped reads and serialized creation for linked practice sessions."""
from __future__ import annotations

from dataclasses import asdict
import json

from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import VersionedRef
from source.Model.interview import Session
from source.Model.practice_attempt import Attempt, AttemptSource
from source.Model.repositories.interfaces import AttemptConflict


def _signature(attempt: Attempt) -> str:
    return json.dumps(asdict(attempt), sort_keys=True, separators=(",", ":"))


class SQLiteAttempts:
    def active_versions(self, question_id: str) -> tuple:
        with self._connect() as db:
            rows = db.execute("""
                SELECT q.* FROM questions q JOIN sources s ON s.id=q.source_id
                WHERE q.id=? AND q.is_active=1 AND q.review_status='approved'
                AND s.license_status='verified' ORDER BY q.version DESC
            """, (question_id,)).fetchall()
        return tuple(self._row_to_question(row) for row in rows)

    def attempt_for(self, session_id: str, owner: str) -> Attempt | None:
        with self._connect() as db:
            row = db.execute("""
                SELECT l.*, t.question_refs_json FROM practice_attempt_links l
                JOIN sessions s ON s.id=l.source_session_id
                JOIN sessions t ON t.id=l.attempt_session_id
                WHERE t.id=? AND t.owner_token_hash=? AND s.owner_token_hash=?
            """, (session_id, owner, owner)).fetchone()
        if row is None:
            return None
        return Attempt(
            AttemptSource(row["source_session_id"],
                          AnswerRevisionRef(row["source_answer_id"], row["source_revision"]),
                          VersionedRef(row["source_evaluation_id"], row["source_evaluation_version"]),
                          row["criterion_id"],
                          VersionedRef(row["exercise_id"], row["exercise_version"]) if row["exercise_id"] else None),
            VersionedRef(**json.loads(row["question_refs_json"])[0]),
            VersionedRef(row["target_rubric_id"], row["target_rubric_version"]), row["mode"],
        )

    @staticmethod
    def _open_attempt(db, owner, attempt):
        src = attempt.source
        return db.execute("""
            SELECT t.* FROM practice_attempt_links l JOIN sessions t ON t.id=l.attempt_session_id
            JOIN sessions s ON s.id=l.source_session_id
            WHERE t.owner_token_hash=? AND s.owner_token_hash=? AND l.source_session_id=?
              AND l.source_answer_id=? AND l.source_revision=? AND l.criterion_id=?
              AND l.source_evaluation_id=? AND l.source_evaluation_version=? AND l.mode=?
              AND l.target_rubric_id=? AND l.target_rubric_version=?
              AND json_extract(t.question_refs_json,'$[0].id')=?
              AND json_extract(t.question_refs_json,'$[0].version')=?
              AND t.track=s.track AND t.level=s.level AND t.language=s.language AND t.role=s.role
              AND t.state IN ('in_progress','ended_early')
              AND NOT EXISTS (SELECT 1 FROM answers a WHERE a.session_id=t.id)
            ORDER BY t.created_at DESC LIMIT 1
        """, (owner, owner, src.session_id, src.answer.id, src.answer.revision, src.criterion_id,
              src.evaluation.id, src.evaluation.version, attempt.mode, attempt.rubric.id,
              attempt.rubric.version, attempt.question.id, attempt.question.version)).fetchone()

    def open_attempt(self, owner: str, attempt: Attempt) -> Session | None:
        with self._connect() as db:
            row = self._open_attempt(db, owner, attempt)
            return self._row_to_session(row) if row else None

    def create_attempt(self, session: Session, attempt: Attempt, request_id: str, validate) -> tuple[Session, bool]:
        src = attempt.source
        owner = session.owner_token_hash
        signature = _signature(attempt)
        with self._connect() as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("""
                SELECT t.*, r.signature FROM practice_requests r
                JOIN sessions t ON t.id=r.attempt_session_id
                JOIN sessions s ON s.id=r.source_session_id
                WHERE r.source_session_id=? AND r.request_id=?
                AND s.owner_token_hash=? AND t.owner_token_hash=?
            """, (src.session_id, request_id, owner, owner)).fetchone()
            if old:
                if old["signature"] != signature:
                    raise AttemptConflict()
                return self._row_to_session(old), False
            # No other writer can change eligibility between this read and commit.
            validate()
            existing = self._open_attempt(db, owner, attempt)
            if existing:
                session = self._row_to_session(existing)
                if session.state.value == "ended_early":
                    db.execute("UPDATE sessions SET state='in_progress' WHERE id=?", (session.id,))
                    session = self._row_to_session(db.execute("SELECT * FROM sessions WHERE id=?", (session.id,)).fetchone())
            else:
                self._insert_session(db, session)
                db.execute("""
                    INSERT INTO practice_attempt_links (
                        attempt_session_id,source_session_id,source_answer_id,source_revision,
                        source_evaluation_id,source_evaluation_version,criterion_id,
                        exercise_id,exercise_version,mode,target_rubric_id,target_rubric_version,request_id,created_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (session.id, src.session_id, src.answer.id, src.answer.revision,
                      src.evaluation.id, src.evaluation.version, src.criterion_id,
                      src.exercise.id if src.exercise else None, src.exercise.version if src.exercise else None,
                      attempt.mode, attempt.rubric.id, attempt.rubric.version, request_id, session.created_at.isoformat()))
            db.execute("INSERT INTO practice_requests VALUES (?,?,?,?)",
                       (src.session_id, request_id, session.id, signature))
            return session, existing is None

    @staticmethod
    def _pin_attempts(db, session_id=None):
        # Also reconciles completed v5 attempts during initialization.
        where = "AND l.attempt_session_id=?" if session_id else ""
        db.execute(f"""
            INSERT OR IGNORE INTO practice_results
            SELECT t.id,a.id,a.revision,e.id,e.version
            FROM practice_attempt_links l
            JOIN sessions t ON t.id=l.attempt_session_id
            JOIN sessions s ON s.id=l.source_session_id AND s.owner_token_hash=t.owner_token_hash
            JOIN answers a ON a.session_id=t.id
            JOIN evaluations e ON e.answer_id=a.id AND e.answer_revision=a.revision
            WHERE l.mode='same_version' AND t.state='completed' AND t.session_kind='practice_single'
              AND a.rubric_id=l.target_rubric_id AND a.rubric_version=l.target_rubric_version
              AND e.status='completed' AND (a.question_id,a.question_version)=(e.question_id,e.question_version)
              AND (a.rubric_id,a.rubric_version)=(e.rubric_id,e.rubric_version)
              AND a.revision=(SELECT max(revision) FROM answers WHERE id=a.id)
              AND NOT EXISTS (SELECT 1 FROM practice_results p WHERE p.attempt_session_id=t.id)
              {where}
            ORDER BY e.version DESC, e.evaluated_at DESC, e.id
        """, (session_id,) if session_id else ())

    def pinned_result(self, sid, owner):
        with self._connect() as db:
            row = db.execute("""
                SELECT r.* FROM practice_results r
                JOIN practice_attempt_links l ON l.attempt_session_id=r.attempt_session_id
                JOIN sessions t ON t.id=l.attempt_session_id JOIN sessions s ON s.id=l.source_session_id
                WHERE t.id=? AND s.owner_token_hash=? AND t.owner_token_hash=?
            """, (sid,owner,owner)).fetchone()
            if row:
                return (AnswerRevisionRef(row["answer_id"],row["revision"]),
                        VersionedRef(row["evaluation_id"],row["evaluation_version"]))
            return None

    def comparison_keys(self, owner, limit, offset):
        with self._connect() as db:
            rows = db.execute("""
                SELECT t.id AS sid, NULL AS aid, NULL AS rev, t.created_at AS stamp
                FROM practice_attempt_links l JOIN sessions t ON t.id=l.attempt_session_id
                JOIN sessions s ON s.id=l.source_session_id
                WHERE t.owner_token_hash=? AND s.owner_token_hash=?
                UNION ALL
                SELECT t.id,a.id,a.revision,a.submitted_at
                FROM answers a JOIN answers b ON b.id=a.id AND b.revision=a.revision-1
                  AND b.session_id=a.session_id
                JOIN sessions t ON t.id=a.session_id
                WHERE t.owner_token_hash=? AND t.state IN ('completed','ended_early')
                ORDER BY stamp DESC,sid,aid,rev DESC LIMIT ? OFFSET ?
            """,(owner,owner,owner,limit,offset)).fetchall()
        return [dict(r) for r in rows]
