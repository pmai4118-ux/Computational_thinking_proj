"""Select one concrete practice target. Only a POST may create a linked attempt."""
from dataclasses import asdict, replace
from urllib.parse import urlencode, quote

from source.Model.evaluation import AnswerRevisionRef, EvaluationStatus
from source.Model.ids import VersionedRef
from source.Model.interview import SessionState
from source.Model.practice_attempt import Attempt, AttemptSource
from source.Model.question import ReviewStatus
from source.Model.repositories.interfaces import AttemptRepository
from source.service.interview_service import InterviewService


class AttemptError(Exception):
    def __init__(self, status: int):
        self.status = status


def practice_focus(report, expired: bool) -> dict:
    missing = [f for d in report.details for f in d.findings if f.status.value == "insufficient_evidence"]
    focus = dict(met=len(report.strengths), unmet=len(report.gaps), unresolved=len(missing),
                 waiting=sum(d.evaluation_status in (EvaluationStatus.PENDING, EvaluationStatus.PROCESSING)
                             for d in report.details),
                 failed=sum(d.evaluation_status == EvaluationStatus.FAILED for d in report.details),
                 kind="none", finding=None, exercise_id=None, question_number=None)
    if expired or report.status != "complete":
        return focus
    proposal = min(report.proposals, key=lambda p: p.priority, default=None)
    finding = proposal.finding if proposal else next(iter(report.gaps or missing), None)
    if finding:
        focus.update(kind="review" if proposal and proposal.exercise_ids else
                     "answer" if report.gaps and not proposal else "retry",
                     finding=asdict(finding),
                     question_number=next((i for i,d in enumerate(report.details,1)
                                           if d.answer_ref == finding.answer_ref), None),
                     exercise_id=proposal.exercise_ids[0] if proposal and proposal.exercise_ids else None)
    else:
        focus["kind"] = "choose"
    return focus


class RepracticeService:
    def __init__(self, sessions, content, evaluations, recommendations):
        self.sessions = sessions
        self.content = content
        self.evaluations = evaluations
        self.recommendations = recommendations
        self.links = sessions if isinstance(sessions, AttemptRepository) else None

    def _source(self, owner, sid, answer_ref):
        session = self.sessions.get_session(sid)
        if not session:
            raise AttemptError(404)
        if not owner or session.owner_token_hash != owner:
            raise AttemptError(403)
        if session.state == SessionState.EXPIRED:
            raise AttemptError(410)
        if session.state not in (SessionState.COMPLETED, SessionState.ENDED_EARLY):
            raise AttemptError(409)
        answer = self.sessions.get_answer(answer_ref)
        if not answer or answer.session_id != sid or answer.question_ref not in session.question_refs:
            raise AttemptError(404)
        return session, answer

    def _select(self, owner, sid, answer_ref, criterion, evaluation_id, exercise):
        session, answer = self._source(owner, sid, answer_ref)
        result = self.evaluations.get_completed_evaluation_for_answer(answer.ref)
        if (not result or result.id != evaluation_id or result.answer_ref != answer.ref
                or result.question_ref != answer.question_ref or result.rubric_ref != answer.rubric_ref
                or not any(c.criterion_id == criterion for c in result.criterion_checks)):
            raise AttemptError(422)
        rubric = self.content.get_rubric(answer.rubric_ref)
        if not rubric or not any(c.id == criterion for c in rubric.criteria):
            raise AttemptError(422)
        if exercise:
            matches = self.recommendations.recommend_for_session(session_id=sid, owner_token_hash=owner)
            if not any((item.exercise.id, item.exercise.version, item.gap.answer_ref,
                        item.gap.criterion_id, item.gap.evaluation_id) ==
                       (exercise.id, exercise.version, answer.ref, criterion, result.id)
                       for item in matches.suggestions):
                raise AttemptError(422)
        src = AttemptSource(sid, answer.ref, VersionedRef(result.id, result.version), criterion, exercise)
        original = self.content.get_question(answer.question_ref)
        if not self.links or not original or original.rubric_ref != answer.rubric_ref:
            return src, None
        # Active versions include an older approved original even when the bank hides it.
        versions = self.links.active_versions(original.id)
        for q in sorted(versions, key=lambda q: (q.ref != original.ref, -q.version)):
            if (q.role, q.level, q.language) != (original.role, original.level, original.language):
                continue
            if q.version < original.version or q.review.status != ReviewStatus.APPROVED:
                continue
            target = self.content.get_rubric(q.rubric_ref)
            if target and target.review.status == ReviewStatus.APPROVED:
                mode = "same_version" if q.ref == original.ref else "updated_independent"
                return src, Attempt(src, q.ref, q.rubric_ref, mode)
        return src, None

    def options(self, owner, sid, answer_ref, criterion, evaluation_id, exercise):
        source, attempt = self._select(owner, sid, answer_ref, criterion, evaluation_id, exercise)
        opened = self.links.open_attempt(owner, attempt) if attempt else None
        same = bool(attempt and attempt.mode == "same_version")
        resume = opened and opened.state == SessionState.IN_PROGRESS
        return dict(state="resume" if resume else "same_version" if same else
                    "updated_available" if attempt else "unavailable",
                    source_evaluation_ref=source.evaluation, exercise_ref=exercise,
                    expected_question_ref=attempt.question if attempt else None,
                    expected_rubric_ref=attempt.rubric if attempt else None,
                    comparison_eligible=same, reason=None if same else "version_changed" if attempt else "withdrawn",
                    resume_url=f"/sessions/{opened.id}" if resume else None)

    def start(self, owner: str, attempt: Attempt, request_id: str):
        src = attempt.source
        session, _ = self._source(owner, src.session_id, src.answer)
        question = self.content.get_question(attempt.question)
        if not self.links or not question:
            raise AttemptError(409)
        candidate = InterviewService.practice_session(question, owner, session.level, session.track)
        candidate = replace(candidate, language=session.language, role=session.role, level=session.level)

        def validate():
            _, current = self._select(owner, src.session_id, src.answer, src.criterion_id,
                                      src.evaluation.id, src.exercise)
            if current != attempt:
                raise AttemptError(409)

        return self.links.create_attempt(candidate, attempt, request_id, validate)

    def context(self, session_id, owner):
        link = self.links.attempt_for(session_id, owner) if self.links else None
        if not link:
            return None
        src = link.source
        url = f"/sessions/{quote(src.session_id, safe='')}/summary"
        if src.exercise:
            url = url.removesuffix("summary") + "exercises?" + urlencode(dict(
                exercise_id=src.exercise.id, version=src.exercise.version, answer_id=src.answer.id,
                revision=src.answer.revision, criterion_id=src.criterion_id, evaluation_id=src.evaluation.id))
        return dict(mode=link.mode, back=url, exercise=bool(src.exercise))
