"""Compare only the criterion selected on a specific saved answer."""

from dataclasses import dataclass

from source.Model.evaluation import CriterionStatus, EvaluationResult, EvaluationStatus
from source.Model.interview import Answer, RepracticeSource, Session, SessionState
from source.Model.question import Criterion
from source.Model.repositories.interfaces import ContentRepository, EvaluationRepository, SessionRepository
from source.service.java_track_adapter import adapt_rubric_for_track


@dataclass(frozen=True, slots=True)
class RepracticeComparison:
    source: RepracticeSource
    label: str
    before: int | None
    after: int | None
    maximum: int
    improved: bool
    status: str


def scored_criterion(
    answer: Answer, result: EvaluationResult | None, criterion: Criterion,
) -> int | None:
    if (
        result is None or result.status is not EvaluationStatus.COMPLETED
        or result.answer_ref != answer.ref or result.question_ref != answer.question_ref
        or result.rubric_ref != answer.rubric_ref
    ):
        return None
    check = next((c for c in result.criterion_checks if c.criterion_id == criterion.id), None)
    if (
        check is None or check.status is CriterionStatus.INSUFFICIENT_EVIDENCE
        or check.score not in criterion.allowed_scores
    ):
        return None
    for item in check.evidence:
        if item.answer_ref != answer.ref:
            continue
        if item.observation and item.observation.strip():
            return check.score
        start, end = item.start_offset, item.end_offset
        if (start is not None and end is not None and 0 <= start < end <= len(answer.text)
                and item.quote and item.quote.strip() and answer.text[start:end] == item.quote):
            return check.score
    return None


def source_criterion(
    source: RepracticeSource, session: Session, answer: Answer, content: ContentRepository,
) -> Criterion | None:
    if (
        session.id != source.session_id or answer.session_id != session.id
        or answer.ref != source.answer_ref or answer.question_ref not in session.question_refs
        or session.state not in (SessionState.COMPLETED, SessionState.ENDED_EARLY)
    ):
        return None
    rubric = content.get_rubric(answer.rubric_ref)
    if rubric is None:
        return None
    rubric = adapt_rubric_for_track(rubric, session.track, language=session.language)
    return next((c for c in rubric.criteria if c.id == source.criterion_id), None)


def compare_repractice(
    attempt: Session, target: Answer | None, result: EvaluationResult | None,
    sessions: SessionRepository, evaluations: EvaluationRepository, content: ContentRepository,
) -> RepracticeComparison | None:
    """Both the badge and summary consume the same comparison, including missing scores."""
    source = attempt.repractice
    if source is None or target is None or attempt.state is not SessionState.COMPLETED:
        return None
    original = sessions.get_session(source.session_id)
    if original is None or original.owner_token_hash != attempt.owner_token_hash:
        return None
    answer = sessions.get_answer(source.answer_ref)
    if answer is None:
        return None
    criterion = source_criterion(source, original, answer, content)
    if criterion is None:
        return None
    previous = evaluations.get_evaluation(source.evaluation_id, source.evaluation_version)
    before = scored_criterion(answer, previous, criterion)
    after = None
    status = "changed"
    if (
        target.session_id == attempt.id and target.question_ref == answer.question_ref
        and attempt.question_refs == (target.question_ref,) and target.rubric_ref == answer.rubric_ref
        and original.track == attempt.track and original.language == attempt.language
    ):
        after = scored_criterion(target, result, criterion)
        if result is None or result.status in (EvaluationStatus.PENDING, EvaluationStatus.PROCESSING):
            status = "pending"
        elif result.status is EvaluationStatus.FAILED:
            status = "failed"
        elif before is None or after is None:
            status = "missing"
        else:
            status = "ready"
    return RepracticeComparison(
        source, criterion.label, before, after, criterion.max_score,
        before is not None and after is not None and after > before, status,
    )
