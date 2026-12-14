"""Interview session and immutable answer domain records (F02)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import (
    AnswerId,
    CriterionId,
    EvaluationId,
    QuestionId,
    RubricId,
    SessionId,
    VersionedRef,
    require_non_empty_id,
    require_non_negative_int,
    require_positive_int,
)


class SessionState(StrEnum):
    """Lifecycle states for an interview practice session."""

    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ENDED_EARLY = "ended_early"
    EXPIRED = "expired"


class EvaluationTiming(StrEnum):
    PER_QUESTION = "per_question"  # Existing API sessions remain compatible.
    AFTER_SESSION = "after_session"


class SessionKind(StrEnum):
    """Purpose and selection strategy for an interview session."""

    STANDARD = "standard"
    DIAGNOSTIC = "diagnostic"
    PRACTICE_SINGLE = "practice_single"


@dataclass(frozen=True, slots=True)
class Answer:
    """Immutable submitted answer snapshot tied to exact question and rubric versions.

    Original text is preserved verbatim (including whitespace/newlines) so evidence
    quote offsets remain valid across retries and reloads.
    """

    id: AnswerId
    revision: int
    session_id: SessionId
    question_ref: VersionedRef[QuestionId]
    rubric_ref: VersionedRef[RubricId]
    text: str
    submitted_at: datetime
    client_submission_id: str | None = None

    def __post_init__(self) -> None:
        require_non_empty_id(self.id, "Answer.id")
        require_positive_int(self.revision, "Answer.revision")
        require_non_empty_id(self.session_id, "Answer.session_id")
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("Answer.text must contain non-whitespace characters.")
        if len(self.text) > 20_000:
            raise ValueError("Answer.text must not exceed 20,000 characters.")
        if self.client_submission_id is not None:
            require_non_empty_id(self.client_submission_id, "Answer.client_submission_id")
            if len(self.client_submission_id) > 128:
                raise ValueError("Answer.client_submission_id must not exceed 128 characters.")

    @property
    def ref(self) -> AnswerRevisionRef:
        return AnswerRevisionRef(id=self.id, revision=self.revision)


@dataclass(frozen=True, slots=True)
class RepracticeSource:
    """The saved answer and assessed criterion selected by the learner."""

    session_id: SessionId
    answer_id: AnswerId
    revision: int
    evaluation_id: EvaluationId
    evaluation_version: int
    criterion_id: CriterionId

    @property
    def answer_ref(self) -> AnswerRevisionRef:
        return AnswerRevisionRef(self.answer_id, self.revision)


@dataclass(frozen=True, slots=True)
class Session:
    """Interview session aggregate bound to an anonymous server-side owner hash."""

    id: SessionId
    owner_token_hash: str
    role: str
    level: str
    language: str
    state: SessionState
    question_refs: tuple[VersionedRef[QuestionId], ...]
    current_index: int = 0
    answer_refs: tuple[AnswerRevisionRef, ...] = ()
    created_at: datetime | None = None
    updated_at: datetime | None = None
    evaluation_timing: EvaluationTiming = EvaluationTiming.PER_QUESTION
    session_kind: SessionKind = SessionKind.STANDARD
    track: str = "python_backend"
    blueprint_id: str | None = None
    jd_analysis_id: str | None = None
    selection_notice: str | None = None
    elapsed_seconds: int = 0
    repractice: RepracticeSource | None = None
    custom_title: str | None = None

    def __post_init__(self) -> None:
        require_non_empty_id(self.id, "Session.id")
        require_non_empty_id(self.owner_token_hash, "Session.owner_token_hash")
        require_non_empty_id(self.role, "Session.role")
        require_non_empty_id(self.level, "Session.level")
        require_non_empty_id(self.language, "Session.language")
        require_non_empty_id(self.track, "Session.track")
        if not isinstance(self.state, SessionState):
            raise ValueError("Session.state must be a SessionState member.")
        if not isinstance(self.evaluation_timing, EvaluationTiming):
            raise ValueError("Session.evaluation_timing must be an EvaluationTiming member.")
        if not isinstance(self.session_kind, SessionKind):
            raise ValueError("Session.session_kind must be a SessionKind member.")
        if self.repractice is not None and (
            self.session_kind is not SessionKind.PRACTICE_SINGLE
            or len(self.question_refs) != 1 or self.repractice.session_id == self.id
        ):
            raise ValueError("Repractice must link one question to a separate source session.")
        if self.blueprint_id is not None:
            require_non_empty_id(self.blueprint_id, "Session.blueprint_id")
        if self.jd_analysis_id is not None:
            require_non_empty_id(self.jd_analysis_id, "Session.jd_analysis_id")
        if self.selection_notice is not None and not isinstance(self.selection_notice, str):
            raise ValueError("Session.selection_notice must be a string or None.")
        if self.custom_title is not None:
            if not isinstance(self.custom_title, str) or not self.custom_title.strip():
                raise ValueError("Session.custom_title must be a non-empty string or None.")
            if len(self.custom_title) > 120:
                raise ValueError("Session.custom_title must not exceed 120 characters.")
        if not self.question_refs:
            raise ValueError("Session.question_refs must contain at least one question.")
        logical_ids = [q_ref.id for q_ref in self.question_refs]
        if len(set(logical_ids)) != len(logical_ids):
            raise ValueError("Session.question_refs cannot repeat the same logical QuestionId.")
        require_non_negative_int(self.current_index, "Session.current_index")
        require_non_negative_int(self.elapsed_seconds, "Session.elapsed_seconds")
        if self.current_index > len(self.question_refs):
            raise ValueError("Session.current_index cannot exceed len(question_refs).")
        if self.state is SessionState.IN_PROGRESS and self.current_index >= len(self.question_refs):
            raise ValueError("An in_progress Session must point to an active question index.")

    @property
    def current_question_ref(self) -> VersionedRef[QuestionId] | None:
        if self.state is not SessionState.IN_PROGRESS:
            return None
        return self.question_refs[self.current_index]


def session_can_open_results(
    state: SessionState | str, answered_count: int, total_questions: int
) -> bool:
    """Return True when results can be opened (finished or all session slots answered)."""
    state_value = str(getattr(state, "value", state) or "").lower()
    if state_value in (SessionState.COMPLETED.value, SessionState.ENDED_EARLY.value):
        return True
    return answered_count >= total_questions


__all__ = [
    "Answer",
    "Session",
    "SessionKind",
    "SessionState",
    "EvaluationTiming",
    "session_can_open_results",
]
