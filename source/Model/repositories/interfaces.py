"""Repository protocols isolating Services from SQLite or file storage (F03)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, runtime_checkable

from source.Model.adaptive_probe import FollowUpProbe
from source.Model.competency_profile import CompetencyProfileEntry
from source.Model.decision_replay import ReplayRun
from source.Model.job_posting import JobAnalysisRecord
from source.Model.evaluation import AnswerRevisionRef, EvaluationResult
from source.Model.exercise import Exercise
from source.Model.ids import (
    AnswerId,
    EvaluationId,
    ExerciseId,
    QuestionId,
    RubricId,
    SessionId,
    SourceId,
    VersionedRef,
)
from source.Model.practice_attempt import Attempt
from source.Model.interview import Answer, Session
from source.Model.question import Question, Rubric, Skill, SourceMetadata


class RepositoryError(RuntimeError):
    """Base persistence error decoupled from HTTP or database driver types."""


class AttemptConflict(RepositoryError):
    """The idempotency key already belongs to another request."""


@runtime_checkable
class AttemptRepository(Protocol):
    def comparison_keys(self, owner: str, limit: int, offset: int) -> list[dict]: ...
    def pinned_result(self, sid: str, owner: str) -> tuple[AnswerRevisionRef, VersionedRef] | None: ...
    def active_versions(self, question_id: str) -> tuple[Question, ...]: ...
    def attempt_for(self, session_id: str, owner: str) -> Attempt | None: ...
    def open_attempt(self, owner: str, attempt: Attempt) -> Session | None: ...
    def create_attempt(self, session: Session, attempt: Attempt, request_id: str,
                       validate: Callable[[], None]) -> tuple[Session, bool]: ...


class RecordNotFoundError(RepositoryError):
    """Raised when updating or referencing a missing aggregate record."""


class DuplicateRecordError(RepositoryError):
    """Raised when attempting to overwrite an immutable versioned record."""


class EvaluationInProgressError(RepositoryError):
    """Another worker already owns the active evaluation attempt."""


class EvaluationRetryNotAllowedError(RepositoryError):
    """The latest failed attempt has a permanent failure code."""


RETRYABLE_EVALUATION_FAILURES = frozenset({
    "PROVIDER_TIMEOUT", "PROVIDER_QUOTA_EXCEEDED", "PROVIDER_HTTP_ERROR",
    "PROVIDER_NETWORK_ERROR", "PROVIDER_INCOMPLETE_RESPONSE",
    "PROVIDER_OUTPUT_INVALID", "EVALUATION_INTERRUPTED", "EVALUATION_FAILED",
})


class DuplicateSubmissionConflictError(RepositoryError):
    """Raised when a client_submission_id is reused with different answer content."""

    def __init__(self, message: str, *, existing_answer: Answer) -> None:
        super().__init__(message)
        self.existing_answer = existing_answer


class AnswerLockedError(RepositoryError):
    """The active question already has a submission or has changed."""


@runtime_checkable
class ContentRepository(Protocol):
    """Read/write operations for versioned skills, sources, rubrics, questions, and exercises."""

    def save_skill(self, skill: Skill) -> None: ...

    def list_skills(self) -> tuple[Skill, ...]: ...

    def save_source(self, source: SourceMetadata) -> None: ...

    def get_source(self, source_id: SourceId) -> SourceMetadata | None: ...

    def save_rubric(self, rubric: Rubric) -> None: ...

    def get_rubric(self, ref: VersionedRef[RubricId]) -> Rubric | None: ...

    def save_question(self, question: Question) -> None: ...

    def get_question(self, ref: VersionedRef[QuestionId]) -> Question | None: ...

    def list_approved_questions(
        self,
        *,
        role: str,
        level: str,
        language: str,
    ) -> tuple[Question, ...]: ...

    def save_exercise(self, exercise: Exercise) -> None: ...

    def get_exercise(self, ref: VersionedRef[ExerciseId]) -> Exercise | None: ...

    def list_approved_exercises(self) -> tuple[Exercise, ...]: ...


@runtime_checkable
class SessionRepository(Protocol):
    """Persistence contract for interview sessions and idempotent answer revisions."""

    def create_session(self, session: Session) -> Session: ...

    def get_session(self, session_id: SessionId) -> Session | None: ...

    def list_sessions_by_owner(self, owner_token_hash: str) -> tuple[Session, ...]: ...

    def list_history_sessions_by_owner(self, owner_token_hash: str) -> tuple[Session, ...]: ...

    def update_session(self, session: Session) -> Session: ...

    def record_session_elapsed(self, session_id: SessionId, elapsed_seconds: int) -> Session: ...

    def advance_session(self, session_id: SessionId, from_question_index: int) -> Session: ...

    def resume_ended_session(self, session_id: SessionId) -> Session: ...

    def save_answer(self, answer: Answer) -> tuple[Answer, bool]:
        """Persist `answer` and attach its reference to the owning session.

        Returns `(stored_answer, idempotent_replay)`.
        Raises `DuplicateSubmissionConflictError` if `(session_id, client_submission_id)`
        already exists with different question version or answer text.
        """
        ...

    def get_answer(self, ref: AnswerRevisionRef) -> Answer | None: ...

    def get_latest_answer(self, answer_id: AnswerId) -> Answer | None: ...

    def list_answers_for_session(self, session_id: SessionId) -> tuple[Answer, ...]: ...

    def save_draft(self, session_id: SessionId, question_ref: VersionedRef[QuestionId], text: str, *, keep_in_history: bool = False) -> None: ...

    def get_draft(self, session_id: SessionId, question_ref: VersionedRef[QuestionId]) -> str | None: ...


@runtime_checkable
class EvaluationRepository(Protocol):
    """Persistence contract for versioned answer evaluations."""

    def save_evaluation(self, result: EvaluationResult, *, reuse_completed: bool = False) -> EvaluationResult: ...

    def claim_evaluation(self, answer_ref: AnswerRevisionRef, question_ref: VersionedRef[QuestionId], rubric_ref: VersionedRef[RubricId]) -> EvaluationResult: ...

    def prepare_evaluation(self, answer_ref: AnswerRevisionRef, question_ref: VersionedRef[QuestionId], rubric_ref: VersionedRef[RubricId], *, retry_failed: bool = False, recover_interrupted: bool = False) -> EvaluationResult: ...

    def complete_evaluation(self, claim: EvaluationResult, result: EvaluationResult) -> EvaluationResult: ...

    def fail_evaluation(self, claim: EvaluationResult, code: str, message: str) -> EvaluationResult: ...

    def get_evaluation(
        self,
        evaluation_id: EvaluationId,
        version: int | None = None,
    ) -> EvaluationResult | None: ...

    def get_completed_evaluation_for_answer(
        self,
        answer_ref: AnswerRevisionRef,
    ) -> EvaluationResult | None: ...

    def get_latest_evaluation_for_answer(
        self,
        answer_ref: AnswerRevisionRef,
    ) -> EvaluationResult | None: ...


@runtime_checkable
class CompetencyProfileRepository(Protocol):
    """Materialized profile rows; assessed answers remain the source of truth."""

    def replace_competency_profile(
        self, owner_token_hash: str, entries: tuple[CompetencyProfileEntry, ...]
    ) -> None: ...

    def list_competency_profile(
        self, owner_token_hash: str
    ) -> tuple[CompetencyProfileEntry, ...]: ...


@runtime_checkable
class JobPostingRepository(Protocol):
    """Persistence contract for original JDs and their derived evidence-linked analyses."""

    def save_job_analysis(self, record: JobAnalysisRecord) -> JobAnalysisRecord: ...

    def get_job_analysis(self, analysis_id: str) -> JobAnalysisRecord | None: ...

    def list_job_analyses_by_owner(self, owner_token_hash: str) -> tuple[JobAnalysisRecord, ...]: ...


@runtime_checkable
class FollowUpProbeRepository(Protocol):
    """Persistence contract for bounded adaptive follow-up probes."""

    def save_probe(self, probe: FollowUpProbe) -> FollowUpProbe: ...

    def get_probe(self, probe_id: str) -> FollowUpProbe | None: ...

    def list_probes_for_session(self, session_id: SessionId) -> tuple[FollowUpProbe, ...]: ...

    def list_probes_for_answer(self, answer_ref: AnswerRevisionRef) -> tuple[FollowUpProbe, ...]: ...


@runtime_checkable
class DecisionReplayRepository(Protocol):
    """Persistence contract for owner-scoped Decision Replay traversal runs."""

    def save_replay_run(self, run: ReplayRun) -> ReplayRun: ...

    def get_replay_run(self, run_id: str) -> ReplayRun | None: ...

    def list_replay_runs_by_owner(self, owner_token_hash: str) -> tuple[ReplayRun, ...]: ...


__all__ = [
    "CompetencyProfileRepository",
    "ContentRepository",
    "DecisionReplayRepository",
    "DuplicateRecordError",
    "FollowUpProbeRepository",
    "JobPostingRepository",
    "DuplicateSubmissionConflictError",
    "EvaluationInProgressError",
    "EvaluationRepository",
    "EvaluationRetryNotAllowedError",
    "RecordNotFoundError",
    "RepositoryError",
    "RETRYABLE_EVALUATION_FAILURES",
    "SessionRepository",
]


class RequestBudgetRepository(Protocol):
    def reserve(self) -> bool:
        """Consume one available attempt atomically."""
        ...
