"""Project immutable assessments into an anonymous learner competency profile."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from source.Model.competency_profile import (
    CompetencyProfileEntry,
    CompetencyProgressionReport,
    CriterionDisplayStatus,
    RecentCriterionScore,
    SkillGapTier,
    SkillProgressionSummary,
    SkillSessionObservation,
    SkillSummaryState,
    compute_criterion_display_status,
)
from source.Model.evaluation import AnswerRevisionRef, CriterionStatus, EvaluationResult
from source.Model.ids import CriterionId, EvaluationId, SessionId, SkillId
from source.Model.interview import Answer, Session, SessionState
from source.Model.repositories.interfaces import (
    CompetencyProfileRepository,
    ContentRepository,
    EvaluationRepository,
    SessionRepository,
)
from source.service.practice_activity import PracticeActivity


@dataclass(frozen=True, slots=True)
class _Observation:
    skill_id: SkillId
    criterion_type: str
    status: CriterionStatus
    score: int | None
    maximum_score: int
    difficulty: str
    evaluated_at: datetime
    session_id: SessionId
    answer_ref: AnswerRevisionRef
    evaluation_id: EvaluationId
    evaluation_version: int
    criterion_id: CriterionId


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _session_sort_key(session: Session) -> tuple[datetime, str]:
    created = session.created_at or datetime.min.replace(tzinfo=UTC)
    return (_utc(created), str(session.id))


def _aggregate_session_skill_status(
    *,
    met_count: int,
    partial_count: int,
    unmet_count: int,
    unresolved_count: int,
) -> CriterionDisplayStatus:
    decidable = met_count + partial_count + unmet_count
    if decidable == 0:
        return "unresolved"
    if partial_count == 0 and unmet_count == 0 and unresolved_count == 0:
        return "met"
    if met_count == 0 and partial_count == 0 and unmet_count > 0:
        return "unmet"
    return "partial"


class CompetencyProfileService:
    """Rebuild a small profile from completed results so retries cannot double count.

    Only the latest answer revision per question in a finished interview contributes.
    Unanswered questions (such as after early termination) never produce observations
    or synthetic zero scores. Profile rows are disposable projections; answers and
    evaluations remain authoritative.
    """

    def __init__(
        self,
        *,
        content_repo: ContentRepository,
        session_repo: SessionRepository,
        evaluation_repo: EvaluationRepository,
        profile_repo: CompetencyProfileRepository,
    ) -> None:
        self._content_repo = content_repo
        self._session_repo = session_repo
        self._evaluation_repo = evaluation_repo
        self._profile_repo = profile_repo

    def refresh_for_answer(self, answer: Answer) -> None:
        session = self._session_repo.get_session(answer.session_id)
        if session is not None and session.state in (SessionState.COMPLETED, SessionState.ENDED_EARLY):
            self.refresh(session.owner_token_hash)

    def _collect_observations(
        self,
        sessions: tuple[Session, ...],
        answers_for_session: Callable[[SessionId], tuple[Answer, ...]],
        completed_evaluation: Callable[[AnswerRevisionRef], EvaluationResult | None],
    ) -> tuple[list[Session], list[_Observation]]:
        finished_sessions = sorted(
            (s for s in sessions if s.state in (SessionState.COMPLETED, SessionState.ENDED_EARLY)),
            key=_session_sort_key,
        )
        all_observations: list[_Observation] = []
        evaluated_sessions: list[Session] = []

        for session in finished_sessions:
            latest_answers: dict[object, Answer] = {}
            for answer in answers_for_session(session.id):
                if answer.question_ref not in session.question_refs:
                    continue
                previous = latest_answers.get(answer.question_ref)
                if previous is None or answer.revision > previous.revision:
                    latest_answers[answer.question_ref] = answer

            session_had_completed_eval = False
            for answer in latest_answers.values():
                evaluation = completed_evaluation(answer.ref)
                if evaluation is None or evaluation.evaluated_at is None:
                    continue
                question = self._content_repo.get_question(answer.question_ref)
                rubric = self._content_repo.get_rubric(answer.rubric_ref)
                if (
                    question is None
                    or rubric is None
                    or evaluation.question_ref != answer.question_ref
                    or evaluation.rubric_ref != answer.rubric_ref
                ):
                    continue
                criteria = {criterion.id: criterion for criterion in rubric.criteria}
                for check in evaluation.criterion_checks:
                    criterion = criteria.get(check.criterion_id)
                    if criterion is None or not criterion.criterion_type:
                        continue
                    if check.status is CriterionStatus.INSUFFICIENT_EVIDENCE:
                        if check.score is not None:
                            continue
                    elif (
                        check.score is None
                        or criterion.max_score <= 0
                        or not 0 <= check.score <= criterion.max_score
                    ):
                        continue
                    session_had_completed_eval = True
                    for skill_id in dict.fromkeys(question.skill_ids):
                        all_observations.append(
                            _Observation(
                                skill_id=skill_id,
                                criterion_type=criterion.criterion_type,
                                status=check.status,
                                score=check.score,
                                maximum_score=criterion.max_score,
                                difficulty=question.difficulty,
                                evaluated_at=_utc(evaluation.evaluated_at),
                                session_id=session.id,
                                answer_ref=answer.ref,
                                evaluation_id=evaluation.id,
                                evaluation_version=evaluation.version,
                                criterion_id=criterion.id,
                            )
                        )
            if session_had_completed_eval:
                evaluated_sessions.append(session)

        return evaluated_sessions, all_observations

    def _read_observations(self, owner_token_hash: str) -> tuple[list[Session], list[_Observation]]:
        return self._collect_observations(
            self._session_repo.list_sessions_by_owner(owner_token_hash),
            self._session_repo.list_answers_for_session,
            self._evaluation_repo.get_completed_evaluation_for_answer,
        )

    def refresh(self, owner_token_hash: str) -> tuple[CompetencyProfileEntry, ...]:
        """Backfill old results and replace the owner's materialized profile."""
        _sessions, raw_observations = self._read_observations(owner_token_hash)
        observations: dict[tuple[SkillId, str], list[_Observation]] = defaultdict(list)
        for obs in raw_observations:
            observations[(obs.skill_id, obs.criterion_type)].append(obs)

        entries: list[CompetencyProfileEntry] = []
        for (skill_id, criterion_type), history in sorted(observations.items()):
            history.sort(
                key=lambda item: (
                    item.evaluated_at,
                    item.answer_ref.id,
                    item.answer_ref.revision,
                    item.evaluation_id,
                    item.criterion_id,
                )
            )
            latest = history[-1]
            scored = [
                RecentCriterionScore(item.score, item.maximum_score, item.status)
                for item in history
                if item.score is not None
            ]
            entries.append(
                CompetencyProfileEntry(
                    skill_id=skill_id,
                    criterion_type=criterion_type,
                    observed_count=len(history),
                    met_count=sum(item.status is CriterionStatus.MET for item in history),
                    unmet_count=sum(item.status is CriterionStatus.UNMET for item in history),
                    unresolved_count=sum(
                        item.status is CriterionStatus.INSUFFICIENT_EVIDENCE for item in history
                    ),
                    latest_status=latest.status,
                    latest_evaluated_at=latest.evaluated_at,
                    latest_session_id=latest.session_id,
                    latest_answer_ref=latest.answer_ref,
                    latest_evaluation_id=latest.evaluation_id,
                    latest_evaluation_version=latest.evaluation_version,
                    latest_criterion_id=latest.criterion_id,
                    recent_scored=tuple(scored[-3:]),
                )
            )
        self._profile_repo.replace_competency_profile(owner_token_hash, tuple(entries))
        return self._profile_repo.list_competency_profile(owner_token_hash)

    def build_progression(self, owner_token_hash: str) -> CompetencyProgressionReport:
        """Build session-by-session status history per skill for Figma D12 (no overall score)."""
        return self._build_report(*self._read_observations(owner_token_hash))

    def build_progression_from_activity(
        self,
        activity: PracticeActivity,
        evaluations: Mapping[AnswerRevisionRef, EvaluationResult],
    ) -> CompetencyProgressionReport:
        """Reuse one owner's history and completed results from the same badge read."""
        observations = self._collect_observations(
            activity.sessions, activity.answers.__getitem__, evaluations.get,
        )
        return self._build_report(*observations)

    def _build_report(
        self, evaluated_sessions: list[Session], raw_observations: list[_Observation],
    ) -> CompetencyProgressionReport:
        catalog_skills = self._content_repo.list_skills()
        skill_labels: dict[SkillId, str] = {s.id: s.label for s in catalog_skills}
        for obs in raw_observations:
            skill_labels.setdefault(obs.skill_id, str(obs.skill_id))

        canonical_order = (
            SkillId("skill.programming.code_semantics"),
            SkillId("skill.backend.data_consistency"),
            SkillId("skill.algorithms.correctness_and_complexity"),
            SkillId("skill.engineering.code_review_and_verification"),
        )
        ordered_skill_ids: list[SkillId] = [s for s in canonical_order if s in skill_labels]
        for s in sorted(skill_labels):
            if s not in ordered_skill_ids:
                ordered_skill_ids.append(s)

        by_skill_and_session: dict[tuple[SkillId, SessionId], list[_Observation]] = defaultdict(list)
        by_skill_all: dict[SkillId, list[_Observation]] = defaultdict(list)
        for obs in raw_observations:
            by_skill_and_session[(obs.skill_id, obs.session_id)].append(obs)
            by_skill_all[obs.skill_id].append(obs)

        all_timestamps = [obs.evaluated_at for obs in raw_observations]
        overall_start = min(all_timestamps) if all_timestamps else None
        overall_end = max(all_timestamps) if all_timestamps else None

        summaries: list[SkillProgressionSummary] = []
        for skill_id in ordered_skill_ids:
            session_history: list[SkillSessionObservation] = []
            for session in evaluated_sessions:
                bucket = by_skill_and_session.get((skill_id, session.id))
                if not bucket:
                    continue
                met_c = 0
                partial_c = 0
                unmet_c = 0
                unresolved_c = 0
                for item in bucket:
                    disp = compute_criterion_display_status(item.score, item.maximum_score)
                    if disp == "met":
                        met_c += 1
                    elif disp == "partial":
                        partial_c += 1
                    elif disp == "unmet":
                        unmet_c += 1
                    else:
                        unresolved_c += 1
                disp_status = _aggregate_session_skill_status(
                    met_count=met_c,
                    partial_count=partial_c,
                    unmet_count=unmet_c,
                    unresolved_count=unresolved_c,
                )
                session_history.append(
                    SkillSessionObservation(
                        session_id=session.id,
                        evaluated_at=max(item.evaluated_at for item in bucket),
                        display_status=disp_status,
                        observed_count=len(bucket),
                        met_count=met_c,
                        partial_count=partial_c,
                        unmet_count=unmet_c,
                        unresolved_count=unresolved_c,
                    )
                )

            skill_obs = by_skill_all.get(skill_id, [])
            observed_sessions = len(session_history)
            decidable_sessions = sum(
                1 for item in session_history if item.display_status != "unresolved"
            )
            insufficient_data = decidable_sessions < 2

            if observed_sessions == 0:
                state: SkillSummaryState = "unobserved"
                gap_tier = SkillGapTier.NONE
                needs_probe = False
                summary_label = "Chưa có dữ liệu đánh giá"
            else:
                latest_sess = session_history[-1]
                if decidable_sessions == 0 or latest_sess.display_status == "unresolved":
                    state = "insufficient_evidence"
                    gap_tier = SkillGapTier.UNRESOLVED
                elif latest_sess.display_status == "met":
                    state = "observed_strength"
                    gap_tier = SkillGapTier.NONE
                else:
                    state = "needs_practice"
                    latest_sess_obs = by_skill_and_session[(skill_id, latest_sess.session_id)]
                    has_foundational_gap = any(
                        o.status is CriterionStatus.UNMET and o.difficulty == "foundational"
                        for o in latest_sess_obs
                    ) or any(
                        o.status is CriterionStatus.UNMET and o.difficulty == "foundational"
                        for o in skill_obs[-4:]
                    )
                    gap_tier = (
                        SkillGapTier.FOUNDATION
                        if has_foundational_gap
                        else SkillGapTier.APPLIED
                    )

                needs_probe = (
                    state == "insufficient_evidence" or latest_sess.unresolved_count > 0
                )

                if insufficient_data:
                    summary_label = "Chưa đủ dữ liệu"
                else:
                    decidable_items = [
                        s for s in session_history if s.display_status != "unresolved"
                    ]
                    met_streak = 0
                    for s in reversed(decidable_items):
                        if s.display_status == "met":
                            met_streak += 1
                        else:
                            break
                    if met_streak >= 2 and latest_sess.display_status == "met":
                        summary_label = f"Đạt {met_streak} phiên gần nhất"
                    elif latest_sess.display_status == "met":
                        summary_label = "Đạt ở phiên gần nhất"
                    elif latest_sess.display_status == "partial":
                        summary_label = "Cần bổ sung ở phiên gần nhất"
                    elif latest_sess.display_status == "unmet":
                        summary_label = "Chưa đạt ở phiên gần nhất"
                    else:
                        summary_label = "Chưa đủ bằng chứng ở phiên gần nhất"

            summaries.append(
                SkillProgressionSummary(
                    skill_id=skill_id,
                    skill_label=skill_labels[skill_id],
                    state=state,
                    insufficient_data=insufficient_data,
                    gap_tier=gap_tier,
                    needs_clarification_probe=needs_probe,
                    session_history=tuple(session_history),
                    summary_label=summary_label,
                    observed_session_count=observed_sessions,
                    decidable_session_count=decidable_sessions,
                    observed_criterion_count=len(skill_obs),
                    period_start=session_history[0].evaluated_at if session_history else None,
                    period_end=session_history[-1].evaluated_at if session_history else None,
                )
            )

        sample_count = len(evaluated_sessions)
        if sample_count == 0:
            scope_note = (
                "Chưa có phiên hoàn tất được chấm điểm. Bảng tiến triển sẽ cập nhật theo từng phiên mà không quy ra điểm phần trăm tổng hợp."
            )
        else:
            scope_note = (
                f"Tổng hợp trên {sample_count} phiên đã chấm; chỉ so sánh trạng thái quan sát được theo từng phiên, không tính điểm phần trăm tổng thể."
            )

        return CompetencyProgressionReport(
            skills=tuple(summaries),
            sample_session_count=sample_count,
            period_start=overall_start,
            period_end=overall_end,
            scope_note=scope_note,
        )


__all__ = ["CompetencyProfileService"]
