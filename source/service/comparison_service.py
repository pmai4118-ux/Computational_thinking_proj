"""Compare only an explicit pair of immutable, owner-authorized results."""
from dataclasses import asdict
from urllib.parse import quote, urlencode

from source.Model.evaluation import AnswerRevisionRef, CriterionStatus, EvaluationStatus
from source.Model.interview import SessionState, SessionKind
from source.Model.repositories.interfaces import AttemptRepository, RETRYABLE_EVALUATION_FAILURES
from source.service.java_track_adapter import adapt_rubric_for_track
from source.service.practice_activity import utc
from source.service.practice_goal_service import VIETNAM_TZ
from source.service.repractice_service import AttemptError


def classify(old, new, scores):
    if any(c.status == CriterionStatus.INSUFFICIENT_EVIDENCE or c.score not in scores for c in (old, new)):
        return "insufficient_evidence", None
    delta = new.score - old.score
    if delta < 0 or (old.status == CriterionStatus.MET and new.status != CriterionStatus.MET):
        return "needs_review", delta
    if new.status == CriterionStatus.MET:
        return ("maintained" if old.status == CriterionStatus.MET else "resolved"), delta
    return ("partly_improved" if delta > 0 else "needs_practice"), delta


def _evidence(check, answer):
    items = []
    for ev in check.evidence:
        if ev.answer_ref != answer.ref:
            continue
        if ev.observation:
            items.append(asdict(ev))
        elif (ev.quote and ev.start_offset is not None and ev.end_offset is not None
              and 0 <= ev.start_offset < ev.end_offset <= len(answer.text)
              and answer.text[ev.start_offset:ev.end_offset] == ev.quote):
            items.append(asdict(ev))
    return dict(score=check.score, status=check.status.value, evidence=items,
                explanation=check.unresolved_reason or check.explanation)


def _side(answer, result):
    query = urlencode(dict(answer_id=answer.id, revision=answer.revision))
    return dict(session_id=answer.session_id, answer_ref=asdict(answer.ref),
                evaluation_ref=dict(id=result.id, version=result.version),
                question_ref=asdict(answer.question_ref), rubric_ref=asdict(answer.rubric_ref),
                submitted_at=utc(answer.submitted_at).astimezone(VIETNAM_TZ).isoformat(),
                url=f"/sessions/{quote(answer.session_id, safe='')}/review?{query}")


def _matches(answer, result):
    return (result and result.status == EvaluationStatus.COMPLETED and result.answer_ref == answer.ref
            and result.rubric_ref == answer.rubric_ref and result.question_ref == answer.question_ref)


def compare_pair(before, after, first, last, rubric, focus=None):
    if (not before or not after or before.question_ref != after.question_ref
            or before.rubric_ref != after.rubric_ref or not _matches(before, first) or not _matches(after, last)):
        return []
    if first.maximum_score != rubric.maximum_score or last.maximum_score != rubric.maximum_score:
        return []
    left = {c.criterion_id: c for c in first.criterion_checks}
    right = {c.criterion_id: c for c in last.criterion_checks}
    if len(left) != len(first.criterion_checks) or len(right) != len(last.criterion_checks):
        return []
    if left.keys() != right.keys() or left.keys() != {c.id for c in rubric.criteria}:
        return []
    if focus and focus not in left:
        return []
    rows = []
    for c in sorted(rubric.criteria, key=lambda item: item.id != focus):
        old, new = left[c.id], right[c.id]
        result, delta = classify(old, new, c.allowed_scores)
        rows.append(dict(criterion_id=c.id, label=c.label, maximum_score=c.max_score,
                         before=_evidence(old, before), after=_evidence(new, after),
                         result=result, delta=delta,
                         next_action=dict(kind="choose_question", url="/question-bank")
                         if result in ("resolved", "maintained") else
                         dict(kind="review", url=_side(after, last)["url"] + "&criterion_id=" + quote(c.id, safe=""))))
    return rows


def award_source(pair):
    if pair["state"] != "ready":
        return None
    for row in pair["criteria"]:
        if pair["kind"] == "repractice" and row["criterion_id"] != pair["focus_criterion_id"]:
            continue
        if row["delta"] is not None and row["delta"] > 0:
            return dict(kind=pair["kind"], criterion_id=row["criterion_id"], url=pair["url"],
                        before=pair["before"], after=pair["after"])
    return None


class ComparisonService:
    def __init__(self, sessions, content, evaluations):
        self.sessions = sessions
        self.content = content
        self.evaluations = evaluations
        self.links = sessions if isinstance(sessions, AttemptRepository) else None

    def detail(self, owner, sid, aid=None, start=None, end=None, criterion=None):
        target = self.sessions.get_session(sid)
        if not target or not owner or target.owner_token_hash != owner:
            raise AttemptError(404)
        revision = any(v is not None for v in (aid,start,end))
        if revision and (not aid or not start or start < 1 or end != start + 1):
            raise AttemptError(422)
        query = dict(answer_id=aid, from_revision=start, to_revision=end) if revision else {}
        if criterion:
            query["criterion_id"] = criterion
        path = f"/sessions/{quote(sid,safe='')}/comparison"
        result = dict(state="unavailable", reason="unavailable", retryable=False,
                      kind="revision" if revision else "repractice", focus_criterion_id=None,
                      url=path + ("?" + urlencode(query) if query else ""), criteria=[], before=None, after=None)
        if revision:
            if target.state not in (SessionState.COMPLETED, SessionState.ENDED_EARLY):
                raise AttemptError(409)
            a = self.sessions.get_answer(AnswerRevisionRef(aid, start))
            b = self.sessions.get_answer(AnswerRevisionRef(aid, end))
            if not a or not b or a.session_id != sid or b.session_id != sid:
                raise AttemptError(404)
            first = self.evaluations.get_completed_evaluation_for_answer(a.ref)
            last = self.evaluations.get_completed_evaluation_for_answer(b.ref)
            if criterion and first and not any(c.criterion_id == criterion for c in first.criterion_checks):
                raise AttemptError(422)
            focus = criterion
        else:
            link = self.links.attempt_for(sid, owner) if self.links else None
            if not link:
                raise AttemptError(404)
            if link.mode != "same_version":
                return dict(result, state="independent", reason="version_changed")
            src = link.source
            source = self.sessions.get_session(src.session_id)
            if (not source or source.owner_token_hash != owner
                    or source.state not in (SessionState.COMPLETED, SessionState.ENDED_EARLY)
                    or target.session_kind != SessionKind.PRACTICE_SINGLE
                    or len(target.question_refs) != 1 or target.state == SessionState.EXPIRED
                    or (source.track, source.language, source.level, source.role) !=
                       (target.track, target.language, target.level, target.role)):
                return result
            focus = src.criterion_id
            a = self.sessions.get_answer(src.answer)
            if (not a or a.session_id != source.id or a.question_ref not in source.question_refs
                    or a.question_ref != link.question or a.rubric_ref != link.rubric):
                return result
            if target.state != SessionState.COMPLETED:
                return dict(result, state="awaiting_submission", reason="not_closed")
            pinned = self.links.pinned_result(sid, owner)
            if not pinned:
                answers = self.sessions.list_answers_for_session(sid)
                if not answers:
                    return result
                latest = self.evaluations.get_latest_evaluation_for_answer(max(answers,key=lambda x:x.revision).ref)
                if latest and latest.status == EvaluationStatus.FAILED:
                    return dict(result, state="failed", reason=latest.failure_code,
                                retryable=latest.failure_code in RETRYABLE_EVALUATION_FAILURES)
                if latest and latest.status == EvaluationStatus.COMPLETED:
                    return result
                return dict(result, state="assessing", reason="pending")
            b = self.sessions.get_answer(pinned[0])
            first = self.evaluations.get_evaluation(src.evaluation.id, src.evaluation.version)
            last = self.evaluations.get_evaluation(pinned[1].id, pinned[1].version)
        if not b or b.session_id != sid or b.question_ref not in target.question_refs:
            return result
        question = self.content.get_question(b.question_ref)
        rubric = self.content.get_rubric(b.rubric_ref)
        if not question or not rubric or question.rubric_ref != b.rubric_ref:
            return result
        rubric = adapt_rubric_for_track(rubric, target.track, language=question.language)
        rows = compare_pair(a, b, first, last, rubric, focus)
        if not rows:
            return result
        if criterion and not any(row["criterion_id"] == criterion for row in rows):
            raise AttemptError(422)
        return dict(result, state="ready", reason=None, focus_criterion_id=focus,
                    before=_side(a, first), after=_side(b, last), criteria=rows)

    def first_improvement(self, owner):
        offset = 0
        while True:
            keys = self.links.comparison_keys(owner, 50, offset)
            for key in keys:
                rev = key["rev"]
                try:
                    pair = self.detail(owner, key["sid"], key["aid"], rev-1 if rev else None, rev)
                except AttemptError:
                    continue
                source = award_source(pair)
                if source:
                    return source
            if len(keys) < 50:
                return None
            offset += len(keys)

    def award_url(self, owner, stored):
        # Only expose the exact pair used for the original award.
        a, b = stored["before"], stored["after"]
        rev = stored["kind"] == "revision"
        try:
            pair = self.detail(owner, b["session_id"], b["answer_ref"]["id"] if rev else None,
                               a["answer_ref"]["revision"] if rev else None,
                               b["answer_ref"]["revision"] if rev else None)
        except AttemptError:
            return None
        if pair["before"] == a and pair["after"] == b:
            return pair["url"] + ("&" if rev else "?") + urlencode({"criterion_id":stored["criterion_id"]})
        return None

    def page(self, owner, page=1, size=12):
        keys = self.links.comparison_keys(owner, size+1, (page-1)*size) if self.links else []
        items = []
        for key in keys[:size]:
            rev = key["rev"]
            try:
                pair = self.detail(owner, key["sid"], key["aid"], rev-1 if rev else None, rev)
            except AttemptError:
                continue
            row = next(iter(pair["criteria"]), {})
            if rev:
                row = next((c for c in pair["criteria"] if c["delta"] is not None and c["delta"] > 0), row)
            items.append(dict(session_id=key["sid"], state=pair["state"], kind=pair["kind"],
                              url=pair["url"], label=row.get("label"), result=row.get("result"),
                              before_date=(pair["before"] or {}).get("submitted_at"),
                              after_date=(pair["after"] or {}).get("submitted_at") or key["stamp"]))
        return dict(items=items, page=page, has_more=len(keys)>size)
