"""Immutable provenance for one retry. No answer text or owner tokens."""
from dataclasses import dataclass
from typing import Literal

from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import CriterionId, EvaluationId, ExerciseId, QuestionId, RubricId, SessionId, VersionedRef


@dataclass(frozen=True, slots=True)
class AttemptSource:
    session_id: SessionId
    answer: AnswerRevisionRef
    evaluation: VersionedRef[EvaluationId]
    criterion_id: CriterionId
    exercise: VersionedRef[ExerciseId] | None = None


@dataclass(frozen=True, slots=True)
class Attempt:
    source: AttemptSource
    question: VersionedRef[QuestionId]
    rubric: VersionedRef[RubricId]
    mode: Literal["same_version", "updated_independent"]
