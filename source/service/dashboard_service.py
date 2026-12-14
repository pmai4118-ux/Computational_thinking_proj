"""Owner-scoped Dashboard metrics, streak, and activity heatmap computation."""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
import json
from pathlib import Path

from source.Model.evaluation import CriterionStatus, EvaluationStatus
from source.Model.ids import CriterionId, QuestionId, SessionId, VersionedRef
from source.Model.interview import Answer, RepracticeSource, Session, SessionKind, SessionState
from source.Model.practice_goal import PracticeGoal
from source.Model.question import Question
from source.Model.repositories.interfaces import (
    ContentRepository,
    EvaluationRepository,
    SessionRepository,
    RepositoryError,
)
from source.service.learning_journey import LearningJourney
from source.service.practice_activity import PracticeActivity
from source.service.practice_goal_service import (
    VIETNAM_TZ,
    PracticeGoalService,
    PracticeProgress,
    PracticeSuggestion,
    practice_progress,
)
from source.service.question_metadata_service import canonical_catalog_slug, get_card_copy

HEATMAP_RECENT_DAYS = 90
DIFFICULTY_ORDER = ("foundational", "applied", "intermediate", "advanced")
TRACK_LABELS = {
    "java_backend": "Java Backend",
    "python_backend": "Python Backend",
}


@dataclass(frozen=True, slots=True)
class DifficultyProgress:
    """Solved, total, attempting, and rubric metrics for one question difficulty tier."""

    difficulty: str
    solved: int
    total: int
    attempting: int
    decidable_evaluations_count: int = 0
    rubric_average_percent: float | None = None
    family_solved: int = 0
    family_total: int = 0


@dataclass(frozen=True, slots=True)
class DashboardKpis:
    """Deterministic summary metrics for the Dashboard progress & rubric overview."""

    answered_questions_total: int
    unique_questions_solved: int
    question_bank_total: int
    essay_answered_count: int
    code_answered_count: int
    answered_last_7_days: int
    rubric_average_percent: float | None
    evaluated_answers_count: int
    decidable_evaluations_count: int
    unresolved_evaluations_count: int
    pending_evaluations_count: int
    rubric_band_label: str
    current_streak_days: int
    longest_streak_days: int
    streak_goal_days: int
    attempting_questions_count: int = 0
    question_family_total: int = 0
    unique_families_solved: int = 0
    unique_families_attempting: int = 0
    difficulty_breakdown: tuple[DifficultyProgress, ...] = ()


    @property
    def experience_points(self) -> int:
        return self.unique_questions_solved * 10


@dataclass(frozen=True, slots=True)
class HeatmapDay:
    """Single calendar day in the activity heatmap."""

    date_iso: str
    weekday_index: int  # 0=Mon (T2) .. 6=Sun (CN)
    count: int
    answers_count: int
    sessions_count: int
    level: int  # 0..4
    is_today: bool
    is_future: bool
    in_current_streak: bool


@dataclass(frozen=True, slots=True)
class DashboardHeatmap:
    """Activity heatmap data covering the rolling past year or a selected prior year."""

    year: int
    total_activities_52w: int
    total_activities_90d: int
    days: tuple[HeatmapDay, ...]
    total_active_days_52w: int = 0
    total_active_days_90d: int = 0
    selected_year: int | None = None
    available_years: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class DashboardActivityEvent:
    """Chronological activity event for the GitHub-style Contribution Activity timeline."""

    date_iso: str
    timestamp_iso: str
    event_type: str  # "session_started" | "answers_submitted"
    session_kind: SessionKind
    question_id: str | None
    session_id: SessionId
    title: str
    kind_label: str
    track_label: str
    state: SessionState
    action_url: str
    answers_count: int
    total_questions: int


@dataclass(frozen=True, slots=True)
class DashboardSessionItem:
    """Recent session summary row for live Dashboard rendering."""

    session_id: SessionId
    session_kind: SessionKind
    title: str
    kind_label: str
    created_label: str
    track_label: str
    state: SessionState
    current_index: int
    answered_count: int
    evaluated_count: int
    total_questions: int
    has_pending_evaluations: bool
    action_url: str
    action_label: str


@dataclass(frozen=True, slots=True)
class DashboardSummary:
    """Complete computed Dashboard view state for one owner."""

    generated_at: datetime
    demo_mode_label: str | None
    resume_session_id: SessionId | None
    has_pending_evaluations: bool
    kpis: DashboardKpis
    heatmap: DashboardHeatmap
    recent_sessions: tuple[DashboardSessionItem, ...]
    history_total: int
    goal: PracticeGoal | None
    progress: PracticeProgress
    suggestion: PracticeSuggestion | None
    has_diagnostic: bool
    study: dict | None = None
    activity_events: tuple[DashboardActivityEvent, ...] = ()


def _to_vn_datetime(dt: datetime) -> datetime:
    aware = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
    return aware.astimezone(VIETNAM_TZ)


@lru_cache(maxsize=1)
def _question_family_map() -> dict[str, str]:
    families_path = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "localization"
        / "question_families.json"
    )
    try:
        payload = json.loads(families_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError):
        return {}
    mapping: dict[str, str] = {}
    for family in payload.get("families", ()):
        fid = str(family.get("family_id") or "").strip()
        if not fid:
            continue
        mapping[fid] = fid
        variants = family.get("variants") or {}
        if isinstance(variants, dict):
            for ref in variants.values():
                if isinstance(ref, dict) and ref.get("id"):
                    mapping[str(ref["id"])] = fid
    return mapping


def _family_id_for_question(qid: QuestionId | str) -> str:
    raw = str(qid)
    return _question_family_map().get(raw, raw)


def _activity_level(count: int) -> int:
    if count <= 0:
        return 0
    if count == 1:
        return 1
    if count <= 3:
        return 2
    if count <= 5:
        return 3
    return 4


def _rubric_band_label(
    average_percent: float | None,
    *,
    pending_count: int,
    unresolved_count: int,
) -> str:
    if average_percent is None:
        if pending_count > 0:
            return "Đang chấm bài"
        if unresolved_count > 0:
            return "Chưa đủ căn cứ"
        return "Chưa có dữ liệu"
    if average_percent >= 85.0:
        return "Fresher Khá Giỏi"
    if average_percent >= 70.0:
        return "Vững nền tảng"
    if average_percent >= 50.0:
        return "Đang tiến bộ"
    return "Cần củng cố"


def _format_session_title(
    session: Session,
    *,
    ordinal: int,
) -> tuple[str, str, str]:
    is_practice = (
        str(session.id).startswith("session.practice.")
        or len(session.question_refs) == 1
    )
    kind_label = "Lượt luyện bổ trợ" if is_practice else "Phiên luyện phỏng vấn"
    if session.session_kind is SessionKind.DIAGNOSTIC:
        kind_label = "Kiểm tra đầu vào"
    created_label = ""
    if session.created_at is not None:
        created_label = _to_vn_datetime(session.created_at).strftime("%d/%m/%Y %H:%M")
        title = f"{kind_label} #{ordinal} · {created_label}"
    else:
        title = f"{kind_label} #{ordinal} ({len(session.question_refs)} câu hỏi)"
    return title, kind_label, created_label


def _session_results_unlocked(session: Session, *, answered_count: int) -> bool:
    if session.state in (SessionState.COMPLETED, SessionState.ENDED_EARLY):
        return True
    return (
        answered_count >= len(session.question_refs)
        and len(session.question_refs) > 0
        and session.state is not SessionState.IN_PROGRESS
    )


def _is_code_answer(answer: Answer, question: Question | None) -> bool:
    if question is not None and question.coding_config is not None:
        if question.coding_config.mode == "required":
            return True
    return "```" in answer.text


class DashboardService:
    """Computes live Dashboard KPIs, streaks, heatmap, and session history."""

    def __init__(
        self,
        *,
        content_repo: ContentRepository,
        session_repo: SessionRepository,
        evaluation_repo: EvaluationRepository,
        demo_mode_label: str | None = None,
        goal_service: PracticeGoalService | None = None,
        journey: LearningJourney | None = None,
    ) -> None:
        self._content_repo = content_repo
        self._session_repo = session_repo
        self._evaluation_repo = evaluation_repo
        self._demo_mode_label = demo_mode_label
        self._goals = goal_service
        self._journey = journey

    def build(
        self,
        *,
        owner_token_hash: str | None,
        account_id: str | None = None,
        language: str = "vi",
        now: datetime | None = None,
        recent_limit: int = 10,
        year: int | None = None,
        include_study: bool = True,
    ) -> DashboardSummary:
        now_vn = _to_vn_datetime(now or datetime.now(UTC))
        today_vn = now_vn.date()
        goal = self._goals.read(account_id, today=today_vn) if self._goals and account_id else None

        approved_questions = (
            *self._content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language="vi",
            ),
            *self._content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language="en",
            ),
        )
        unique_approved_by_id: dict[QuestionId, Question] = {}
        for q in approved_questions:
            unique_approved_by_id.setdefault(q.id, q)
        question_bank_total = len(unique_approved_by_id)
        question_cache: dict[VersionedRef[QuestionId], Question | None] = {
            q.ref: q for q in approved_questions
        }
        difficulty_by_id: dict[QuestionId, str] = {
            qid: (q.difficulty if q.difficulty in DIFFICULTY_ORDER else "applied")
            for qid, q in unique_approved_by_id.items()
        }

        activity = PracticeActivity.read(self._session_repo, owner_token_hash)
        sessions = activity.sessions

        total_answered = 0
        unique_question_ids: set[QuestionId] = set()
        attempting_candidate_ids: set[QuestionId] = set()
        essay_count = 0
        code_count = 0
        answered_last_7_days = 0
        seven_days_ago = today_vn - timedelta(days=6)

        normalized_score_sum = 0.0
        evaluated_answers_count = 0
        decidable_evaluations_count = 0
        unresolved_evaluations_count = 0
        pending_evaluations_count = 0
        diff_score_sum: dict[str, float] = {d: 0.0 for d in DIFFICULTY_ORDER}
        diff_decidable_count: dict[str, int] = {d: 0 for d in DIFFICULTY_ORDER}

        answers_by_day: dict[date, int] = {}
        review_sources: dict[str, tuple[str, str]] = {}
        retry_sources: dict[str, tuple[Answer, RepracticeSource]] = {}
        last_results: dict[str, tuple[datetime, CriterionId | None]] = {}
        sessions_by_day: dict[date, int] = {}
        resume_session_id = activity.resume
        recent_items: list[DashboardSessionItem] = []
        raw_activity_events: list[DashboardActivityEvent] = []

        total_sessions = len(sessions)

        for position, session in enumerate(sessions):
            session_vn_dt = _to_vn_datetime(session.created_at) if session.created_at is not None else None
            if session_vn_dt is not None:
                s_date = session_vn_dt.date()
                sessions_by_day[s_date] = sessions_by_day.get(s_date, 0) + 1

            raw_answers = activity.answers[session.id]
            latest_answers: dict[VersionedRef[QuestionId], Answer] = {}
            # Keep prior practice dates when a student revises an answer another day.
            # Same-day edits of the same answer count as a single question.
            by_day: dict[date, dict[VersionedRef[QuestionId], datetime]] = {}
            for ans in raw_answers:
                submitted = _to_vn_datetime(ans.submitted_at)
                day_answers = by_day.setdefault(submitted.date(), {})
                day_answers[ans.question_ref] = max(
                    submitted, day_answers.get(ans.question_ref, submitted)
                )
                prev = latest_answers.get(ans.question_ref)
                if prev is None or ans.revision > prev.revision:
                    latest_answers[ans.question_ref] = ans
            for day, submissions in by_day.items():
                answers_by_day[day] = answers_by_day.get(day, 0) + len(submissions)

            if session.state is SessionState.IN_PROGRESS:
                answered_refs = set(latest_answers.keys())
                for q_ref in session.question_refs:
                    if q_ref not in answered_refs:
                        attempting_candidate_ids.add(q_ref.id)
                        if q_ref.id not in difficulty_by_id:
                            if q_ref not in question_cache:
                                question_cache[q_ref] = self._content_repo.get_question(q_ref)
                            q_obj = question_cache[q_ref]
                            if q_obj is not None:
                                difficulty_by_id[q_ref.id] = (
                                    q_obj.difficulty
                                    if q_obj.difficulty in DIFFICULTY_ORDER
                                    else "applied"
                                )

            session_evaluated_count = 0
            session_has_pending = False
            results_unlocked = _session_results_unlocked(
                session,
                answered_count=len(latest_answers),
            )

            for q_ref, ans in latest_answers.items():
                total_answered += 1
                unique_question_ids.add(q_ref.id)

                if q_ref not in question_cache:
                    question_cache[q_ref] = self._content_repo.get_question(q_ref)
                question = question_cache[q_ref]
                if question is not None and q_ref.id not in difficulty_by_id:
                    difficulty_by_id[q_ref.id] = (
                        question.difficulty
                        if question.difficulty in DIFFICULTY_ORDER
                        else "applied"
                    )

                if _is_code_answer(ans, question):
                    code_count += 1
                else:
                    essay_count += 1

                a_dt = _to_vn_datetime(ans.submitted_at)
                a_date = a_dt.date()
                if seven_days_ago <= a_date <= today_vn:
                    answered_last_7_days += 1

                if not results_unlocked:
                    continue

                latest_eval = self._evaluation_repo.get_latest_evaluation_for_answer(ans.ref)
                if latest_eval is None:
                    if session.state is not SessionState.EXPIRED:
                        pending_evaluations_count += 1
                        session_has_pending = True
                    continue

                if latest_eval.status in (EvaluationStatus.PENDING, EvaluationStatus.PROCESSING):
                    if session.state is not SessionState.EXPIRED:
                        pending_evaluations_count += 1
                        session_has_pending = True
                elif latest_eval.status is EvaluationStatus.COMPLETED:
                    if not goal or session.track == goal.track:
                        slug = canonical_catalog_slug(q_ref.id)
                        if slug not in last_results or a_dt > last_results[slug][0]:
                            gap = next((
                                check.criterion_id for check in latest_eval.criterion_checks
                                if check.status is CriterionStatus.UNMET and check.evidence
                            ), None)
                            last_results[slug] = (a_dt, gap)
                            if gap and goal:
                                retry_sources[slug] = (ans, RepracticeSource(
                                    session.id, ans.id, ans.revision, latest_eval.id, latest_eval.version, gap,
                                ))
                            if gap and not goal:
                                review_sources[slug] = (str(session.id), str(q_ref.id))
                    evaluated_answers_count += 1
                    session_evaluated_count += 1
                    if latest_eval.total_score is not None and latest_eval.maximum_score:
                        # Every answer contributes equally, regardless of its rubric scale.
                        ratio = latest_eval.total_score / latest_eval.maximum_score
                        normalized_score_sum += ratio
                        decidable_evaluations_count += 1
                        q_diff = difficulty_by_id.get(q_ref.id, "applied")
                        if q_diff in diff_score_sum:
                            diff_score_sum[q_diff] += ratio
                            diff_decidable_count[q_diff] += 1
                    else:
                        # Unresolved criteria stay distinct from zero.
                        unresolved_evaluations_count += 1

            ordinal = total_sessions - position if total_sessions > 1 else 1
            title, kind_label, created_label = _format_session_title(
                session,
                ordinal=ordinal,
            )
            is_active = session.state is SessionState.IN_PROGRESS
            has_summary = results_unlocked
            action_url = (
                f"/sessions/{session.id}/summary"
                if has_summary
                else f"/sessions/{session.id}"
            )
            raw_track = str(getattr(session, "track", "") or "")
            track_label = TRACK_LABELS.get(raw_track, "Python Backend")
            single_id = str(session.question_refs[0].id) if len(session.question_refs) == 1 else None

            if session_vn_dt is not None:
                raw_activity_events.append(
                    DashboardActivityEvent(
                        date_iso=session_vn_dt.date().isoformat(),
                        timestamp_iso=session_vn_dt.isoformat(),
                        event_type="session_started",
                        session_kind=session.session_kind,
                        question_id=single_id,
                        session_id=session.id,
                        title=title,
                        kind_label=kind_label,
                        track_label=track_label,
                        state=session.state,
                        action_url=action_url,
                        answers_count=len(latest_answers),
                        total_questions=len(session.question_refs),
                    )
                )

            for ans_date, submissions in by_day.items():
                raw_activity_events.append(
                    DashboardActivityEvent(
                        date_iso=ans_date.isoformat(),
                        timestamp_iso=max(submissions.values()).isoformat(),
                        event_type="answers_submitted",
                        session_kind=session.session_kind,
                        question_id=single_id,
                        session_id=session.id,
                        title=title,
                        kind_label=kind_label,
                        track_label=track_label,
                        state=session.state,
                        action_url=action_url,
                        answers_count=len(submissions),
                        total_questions=len(session.question_refs),
                    )
                )

            if position < recent_limit:
                recent_items.append(
                    DashboardSessionItem(
                        session_id=session.id,
                        session_kind=session.session_kind,
                        title=title,
                        kind_label=kind_label,
                        created_label=created_label,
                        track_label=track_label,
                        state=session.state,
                        current_index=session.current_index,
                        answered_count=len(latest_answers),
                        evaluated_count=session_evaluated_count,
                        total_questions=len(session.question_refs),
                        has_pending_evaluations=session_has_pending,
                        action_url=action_url,
                        action_label=(
                            "Tiếp tục phiên"
                            if is_active
                            else ("Xem tổng kết" if has_summary else "Xem trạng thái")
                        ),
                    )
                )

        rubric_average: float | None = (
            round(normalized_score_sum / decidable_evaluations_count * 100.0, 1)
            if decidable_evaluations_count > 0
            else None
        )

        # Collect prior calendar years that actually contain activity data.
        practice_days = activity.days
        progress = practice_progress(practice_days, today_vn, goal)
        all_activity_dates = practice_days | sessions_by_day.keys()
        available_years = tuple(
            sorted(
                {d.year for d in all_activity_dates if d.year < today_vn.year},
                reverse=True,
            )
        )

        selected_year = year if (year is not None and year < today_vn.year) else None
        heatmap_days: list[HeatmapDay] = []
        total_window = 0
        total_90d = 0

        recent_cutoff: date | None = None
        if selected_year is not None:
            window_start = date(selected_year, 1, 1)
            window_end = grid_end = date(selected_year, 12, 31)
        else:
            # Exclude the anniversary itself and clamp Feb 29 to Feb 28 in a non-leap year.
            prior_year = today_vn.year - 1
            anniversary_day = min(today_vn.day, monthrange(prior_year, today_vn.month)[1])
            anniversary = today_vn.replace(year=prior_year, day=anniversary_day)
            window_start = anniversary + timedelta(days=1)
            window_end = today_vn
            grid_end = today_vn + timedelta(days=6 - today_vn.weekday())
            recent_cutoff = today_vn - timedelta(days=HEATMAP_RECENT_DAYS - 1)

        for offset in range((grid_end - window_start).days + 1):
            day = window_start + timedelta(days=offset)
            is_future = day > window_end
            a_cnt = 0 if is_future else answers_by_day.get(day, 0)
            s_cnt = 0 if is_future else sessions_by_day.get(day, 0)
            total_cnt = a_cnt + s_cnt
            total_window += total_cnt
            if recent_cutoff is not None and recent_cutoff <= day <= window_end:
                total_90d += total_cnt
            heatmap_days.append(
                HeatmapDay(
                    date_iso=day.isoformat(),
                    weekday_index=day.weekday(),
                    count=total_cnt,
                    answers_count=a_cnt,
                    sessions_count=s_cnt,
                    level=_activity_level(a_cnt),
                    is_today=(day == today_vn),
                    is_future=is_future,
                    in_current_streak=bool(progress.streak_start and day >= progress.streak_start
                                           and day <= today_vn and day in practice_days),
                )
            )

        window_start_iso = window_start.isoformat()
        window_end_iso = window_end.isoformat()
        filtered_activity_events = tuple(
            sorted(
                (
                    ev
                    for ev in raw_activity_events
                    if window_start_iso <= ev.date_iso <= window_end_iso
                ),
                key=lambda ev: (ev.timestamp_iso, str(ev.session_id), ev.event_type),
                reverse=True,
            )
        )

        attempting_question_ids = attempting_candidate_ids - unique_question_ids
        total_by_diff: dict[str, int] = {d: 0 for d in DIFFICULTY_ORDER}
        family_difficulty_by_fid: dict[str, str] = {}
        for qid, q_obj in unique_approved_by_id.items():
            tier = q_obj.difficulty if q_obj.difficulty in total_by_diff else "applied"
            total_by_diff[tier] += 1
            fid = _family_id_for_question(qid)
            family_difficulty_by_fid.setdefault(fid, tier)

        question_family_total = len(family_difficulty_by_fid)

        solved_by_diff: dict[str, int] = {d: 0 for d in DIFFICULTY_ORDER}
        solved_family_tier: dict[str, str] = {}
        for qid in unique_question_ids:
            tier = difficulty_by_id.get(qid, "applied")
            if tier in solved_by_diff:
                solved_by_diff[tier] += 1
            fid = _family_id_for_question(qid)
            fam_tier = family_difficulty_by_fid.get(fid, tier)
            solved_family_tier.setdefault(fid, fam_tier)

        attempting_by_diff: dict[str, int] = {d: 0 for d in DIFFICULTY_ORDER}
        for qid in attempting_question_ids:
            tier = difficulty_by_id.get(qid, "applied")
            if tier in attempting_by_diff:
                attempting_by_diff[tier] += 1

        attempting_family_ids: set[str] = set()
        for qid in attempting_candidate_ids:
            fid = _family_id_for_question(qid)
            if fid not in solved_family_tier:
                attempting_family_ids.add(fid)

        family_total_by_diff: dict[str, int] = {d: 0 for d in DIFFICULTY_ORDER}
        for fam_tier in family_difficulty_by_fid.values():
            if fam_tier in family_total_by_diff:
                family_total_by_diff[fam_tier] += 1

        family_solved_by_diff: dict[str, int] = {d: 0 for d in DIFFICULTY_ORDER}
        for fam_tier in solved_family_tier.values():
            if fam_tier in family_solved_by_diff:
                family_solved_by_diff[fam_tier] += 1

        difficulty_breakdown = tuple(
            DifficultyProgress(
                difficulty=tier,
                solved=solved_by_diff[tier],
                total=total_by_diff[tier],
                attempting=attempting_by_diff[tier],
                decidable_evaluations_count=diff_decidable_count[tier],
                rubric_average_percent=(
                    round(diff_score_sum[tier] / diff_decidable_count[tier] * 100.0, 1)
                    if diff_decidable_count[tier] > 0
                    else None
                ),
                family_solved=family_solved_by_diff[tier],
                family_total=family_total_by_diff[tier],
            )
            for tier in DIFFICULTY_ORDER
        )

        suggestion = None
        if goal and self._goals and not resume_session_id:
            suggestion = self._goals.suggest(
                goal, language,
                answered={canonical_catalog_slug(qid) for qid in unique_question_ids},
                gaps={slug: gap for slug, (_, gap) in last_results.items() if gap},
                questions=approved_questions,
            )

            if suggestion and suggestion.reason == "retry" and suggestion.retry_criterion:
                prior, source = retry_sources[canonical_catalog_slug(suggestion.question_id)]
                if suggestion.question_id == prior.question_ref.id:
                    suggestion = replace(suggestion, repractice=source)

        kpis = DashboardKpis(
            answered_questions_total=total_answered,
            unique_questions_solved=len(unique_question_ids),
            question_bank_total=question_bank_total,
            essay_answered_count=essay_count,
            code_answered_count=code_count,
            answered_last_7_days=answered_last_7_days,
            rubric_average_percent=rubric_average,
            evaluated_answers_count=evaluated_answers_count,
            decidable_evaluations_count=decidable_evaluations_count,
            unresolved_evaluations_count=unresolved_evaluations_count,
            pending_evaluations_count=pending_evaluations_count,
            rubric_band_label=_rubric_band_label(
                rubric_average,
                pending_count=pending_evaluations_count,
                unresolved_count=unresolved_evaluations_count,
            ),
            current_streak_days=progress.current_streak,
            longest_streak_days=progress.longest_streak,
            streak_goal_days=goal.weekly_days if goal else 7,
            attempting_questions_count=len(attempting_question_ids),
            question_family_total=question_family_total,
            unique_families_solved=len(solved_family_tier),
            unique_families_attempting=len(attempting_family_ids),
            difficulty_breakdown=difficulty_breakdown,
        )

        heatmap = DashboardHeatmap(
            year=selected_year if selected_year is not None else today_vn.year,
            total_activities_52w=total_window,
            total_activities_90d=total_90d,
            days=tuple(heatmap_days),
            total_active_days_52w=sum(window_start <= day <= window_end for day in practice_days),
            total_active_days_90d=sum(
                window_end - timedelta(days=HEATMAP_RECENT_DAYS - 1) <= day <= window_end
                for day in practice_days
            ),
            selected_year=selected_year,
            available_years=available_years,
        )

        study = None
        if include_study and self._journey and owner_token_hash:
            try:
                study = self._journey.dashboard(owner_token_hash, goal, activity)
            except RepositoryError:
                study = {"state": "unavailable"}

        if not goal and not resume_session_id and (not study or study["state"] == "empty"):
            # Review a concrete assessed answer without guessing a technology for a new session.
            latest = max(((when, slug) for slug, (when, gap) in last_results.items() if gap), default=None)
            if latest:
                session_id, question_id = review_sources[latest[1]]
                card = get_card_copy(question_id, language)
                study = {"state": "empty", "review": {"session_id": session_id, "title": card[0] if card else None}}

        return DashboardSummary(
            study=study,
            generated_at=now_vn,
            demo_mode_label=self._demo_mode_label,
            resume_session_id=resume_session_id,
            has_pending_evaluations=(pending_evaluations_count > 0),
            kpis=kpis,
            heatmap=heatmap,
            recent_sessions=tuple(recent_items),
            history_total=total_sessions,
            goal=goal,
            progress=progress,
            suggestion=suggestion,
            has_diagnostic=any(
                s.session_kind is SessionKind.DIAGNOSTIC
                and s.state in (SessionState.COMPLETED, SessionState.IN_PROGRESS)
                for s in sessions
            ),
            activity_events=filtered_activity_events,
        )


__all__ = [
    "DIFFICULTY_ORDER",
    "DashboardActivityEvent",
    "DashboardHeatmap",
    "DashboardKpis",
    "DashboardService",
    "DashboardSessionItem",
    "DashboardSummary",
    "DifficultyProgress",
    "HeatmapDay",
]
