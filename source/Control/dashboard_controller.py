"""Controller and `/api/dashboard` router exposing live Dashboard metrics."""

from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from source.Control.interview_controller import OWNER_COOKIE_NAME, hash_owner_token
from source.Control.localization_controller import present, translate
from source.Control.schemas import RepracticeSourceDTO, SessionState as SchemaSessionState
from source.service.dashboard_service import DashboardService, DashboardSummary


class DifficultyProgressDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    difficulty: str
    solved: int = Field(ge=0)
    total: int = Field(ge=0)
    attempting: int = Field(default=0, ge=0)
    decidable_evaluations_count: int = Field(default=0, ge=0)
    rubric_average_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    family_solved: int = Field(default=0, ge=0)
    family_total: int = Field(default=0, ge=0)


class DashboardKpisDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    answered_questions_total: int = Field(ge=0)
    experience_points: int = Field(ge=0)
    unique_questions_solved: int = Field(ge=0)
    question_bank_total: int = Field(ge=0)
    essay_answered_count: int = Field(ge=0)
    code_answered_count: int = Field(ge=0)
    answered_last_7_days: int = Field(ge=0)
    rubric_average_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    evaluated_answers_count: int = Field(ge=0)
    decidable_evaluations_count: int = Field(ge=0)
    unresolved_evaluations_count: int = Field(ge=0)
    pending_evaluations_count: int = Field(ge=0)
    rubric_band_label: str
    current_streak_days: int = Field(ge=0)
    longest_streak_days: int = Field(ge=0)
    streak_goal_days: int = Field(ge=1)
    attempting_questions_count: int = Field(default=0, ge=0)
    question_family_total: int = Field(default=0, ge=0)
    unique_families_solved: int = Field(default=0, ge=0)
    unique_families_attempting: int = Field(default=0, ge=0)
    difficulty_breakdown: tuple[DifficultyProgressDTO, ...] = ()


class HeatmapDayDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    date: str
    weekday_index: int = Field(ge=0, le=6)
    count: int = Field(ge=0)
    answers_count: int = Field(ge=0)
    sessions_count: int = Field(ge=0)
    level: int = Field(ge=0, le=4)
    is_today: bool
    is_future: bool
    in_current_streak: bool


class DashboardHeatmapDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    year: int
    total_activities_52w: int = Field(ge=0)
    total_activities_90d: int = Field(ge=0)
    days: tuple[HeatmapDayDTO, ...] = ()
    total_active_days_52w: int = Field(default=0, ge=0)
    total_active_days_90d: int = Field(default=0, ge=0)
    selected_year: int | None = None
    available_years: tuple[int, ...] = ()


class DashboardActivityEventDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    date: str
    timestamp: str
    event_type: str
    session_kind: str
    question_id: str | None
    session_id: str
    title: str
    kind_label: str
    track_label: str
    state: SchemaSessionState
    action_url: str
    answers_count: int = Field(ge=0)
    total_questions: int = Field(ge=1)


class DashboardSessionItemDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    session_kind: str
    title: str
    kind_label: str
    created_label: str
    track_label: str
    state: SchemaSessionState
    current_index: int = Field(ge=0)
    answered_count: int = Field(ge=0)
    evaluated_count: int = Field(ge=0)
    total_questions: int = Field(ge=1)
    has_pending_evaluations: bool
    action_url: str
    action_label: str


class PracticeGoalDTO(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    track: str
    level: str
    weekly_days: int = Field(ge=1, le=7)
    pending_days: int | None = Field(default=None, ge=1, le=7)
    pending_from: date | None = None


class PracticeProgressDTO(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    active_days: int = Field(ge=0, le=7)
    available_days: int = Field(ge=0, le=7)
    remaining_days: int | None = Field(ge=0, le=7)
    percent: int | None = Field(ge=0, le=100)
    week_share_percent: int = Field(ge=0, le=100)
    daily_level: int = Field(ge=0, le=4)
    days_to_next_level: int | None = Field(ge=1)
    current_week_streak: int = Field(ge=0)
    longest_week_streak: int = Field(ge=0)
    practiced_today: bool
    next_monday: date


class PracticeSuggestionDTO(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    question_id: str
    title: str | None
    reason: str
    retry_criterion: str | None
    repractice: RepracticeSourceDTO | None = None


class DashboardResponseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    generated_at: datetime
    demo_mode_label: str | None = None
    resume_session_id: str | None = None
    has_pending_evaluations: bool
    goal: PracticeGoalDTO | None
    progress: PracticeProgressDTO
    suggestion: PracticeSuggestionDTO | None
    has_diagnostic: bool
    study: dict | None = None
    kpis: DashboardKpisDTO
    heatmap: DashboardHeatmapDTO
    recent_sessions: tuple[DashboardSessionItemDTO, ...] = ()
    history_total: int = Field(ge=0)
    activity_events: tuple[DashboardActivityEventDTO, ...] = ()


def _to_dto(summary: DashboardSummary) -> DashboardResponseDTO:
    return DashboardResponseDTO(
        generated_at=summary.generated_at,
        demo_mode_label=summary.demo_mode_label,
        resume_session_id=str(summary.resume_session_id) if summary.resume_session_id else None,
        has_pending_evaluations=summary.has_pending_evaluations,
        goal=PracticeGoalDTO.model_validate(summary.goal) if summary.goal else None,
        progress=PracticeProgressDTO.model_validate(summary.progress),
        suggestion=(
            PracticeSuggestionDTO.model_validate(summary.suggestion) if summary.suggestion else None
        ),
        has_diagnostic=summary.has_diagnostic,
        study=summary.study,
        kpis=DashboardKpisDTO(
            answered_questions_total=summary.kpis.answered_questions_total,
            experience_points=summary.kpis.experience_points,
            unique_questions_solved=summary.kpis.unique_questions_solved,
            question_bank_total=summary.kpis.question_bank_total,
            essay_answered_count=summary.kpis.essay_answered_count,
            code_answered_count=summary.kpis.code_answered_count,
            answered_last_7_days=summary.kpis.answered_last_7_days,
            rubric_average_percent=summary.kpis.rubric_average_percent,
            evaluated_answers_count=summary.kpis.evaluated_answers_count,
            decidable_evaluations_count=summary.kpis.decidable_evaluations_count,
            unresolved_evaluations_count=summary.kpis.unresolved_evaluations_count,
            pending_evaluations_count=summary.kpis.pending_evaluations_count,
            rubric_band_label=summary.kpis.rubric_band_label,
            current_streak_days=summary.kpis.current_streak_days,
            longest_streak_days=summary.kpis.longest_streak_days,
            streak_goal_days=summary.kpis.streak_goal_days,
            attempting_questions_count=summary.kpis.attempting_questions_count,
            question_family_total=summary.kpis.question_family_total,
            unique_families_solved=summary.kpis.unique_families_solved,
            unique_families_attempting=summary.kpis.unique_families_attempting,
            difficulty_breakdown=tuple(
                DifficultyProgressDTO(
                    difficulty=item.difficulty,
                    solved=item.solved,
                    total=item.total,
                    attempting=item.attempting,
                    decidable_evaluations_count=item.decidable_evaluations_count,
                    rubric_average_percent=item.rubric_average_percent,
                    family_solved=item.family_solved,
                    family_total=item.family_total,
                )
                for item in summary.kpis.difficulty_breakdown
            ),
        ),
        heatmap=DashboardHeatmapDTO(
            year=summary.heatmap.year,
            total_activities_52w=summary.heatmap.total_activities_52w,
            total_activities_90d=summary.heatmap.total_activities_90d,
            total_active_days_52w=summary.heatmap.total_active_days_52w,
            total_active_days_90d=summary.heatmap.total_active_days_90d,
            selected_year=summary.heatmap.selected_year,
            available_years=summary.heatmap.available_years,
            days=tuple(
                HeatmapDayDTO(
                    date=day.date_iso,
                    weekday_index=day.weekday_index,
                    count=day.count,
                    answers_count=day.answers_count,
                    sessions_count=day.sessions_count,
                    level=day.level,
                    is_today=day.is_today,
                    is_future=day.is_future,
                    in_current_streak=day.in_current_streak,
                )
                for day in summary.heatmap.days
            ),
        ),
        recent_sessions=tuple(
            DashboardSessionItemDTO(
                session_id=str(item.session_id),
                session_kind=item.session_kind.value,
                title=item.title,
                kind_label=item.kind_label,
                created_label=item.created_label,
                track_label=item.track_label,
                state=SchemaSessionState(item.state.value),
                current_index=item.current_index,
                answered_count=item.answered_count,
                evaluated_count=item.evaluated_count,
                total_questions=item.total_questions,
                has_pending_evaluations=item.has_pending_evaluations,
                action_url=item.action_url,
                action_label=item.action_label,
            )
            for item in summary.recent_sessions
        ),
        history_total=summary.history_total,
        activity_events=tuple(
            DashboardActivityEventDTO(
                date=ev.date_iso,
                timestamp=ev.timestamp_iso,
                event_type=ev.event_type,
                session_kind=ev.session_kind.value,
                question_id=ev.question_id,
                session_id=str(ev.session_id),
                title=ev.title,
                kind_label=ev.kind_label,
                track_label=ev.track_label,
                state=SchemaSessionState(ev.state.value),
                action_url=ev.action_url,
                answers_count=ev.answers_count,
                total_questions=ev.total_questions,
            )
            for ev in summary.activity_events
        ),
    )


class DashboardController:
    """Coordinates live Dashboard reads for server-rendered and JSON endpoints."""

    def __init__(self, service: DashboardService) -> None:
        self._service = service

    def read(
        self,
        owner_token: str | None,
        *,
        account_id: str | None = None,
        locale: str | None = None,
        year: int | None = None,
        include_study: bool = True,
    ) -> DashboardResponseDTO:
        owner_hash = (
            hash_owner_token(owner_token.strip())
            if owner_token and owner_token.strip()
            else None
        )
        summary = self._service.build(
            owner_token_hash=owner_hash, year=year, account_id=account_id, include_study=include_study,
            language="en" if (locale or "").casefold() == "en" else "vi",
        )
        dto = _to_dto(summary)
        normalized_locale = (locale or "").strip().casefold()
        if normalized_locale in ("vi", "en"):
            localized = present(dto.model_dump(mode="python"), normalized_locale)
            if isinstance(localized, dict) and localized.get("demo_mode_label"):
                localized["demo_mode_label"] = translate(
                    str(localized["demo_mode_label"]),
                    normalized_locale,
                    assessment=True,
                )
            return DashboardResponseDTO.model_validate(localized)
        return dto


def build_dashboard_router(controller: DashboardController) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["dashboard"])

    @router.get("/dashboard", response_model=DashboardResponseDTO)
    def read_dashboard(
        request: Request,
        response: Response,
        year: int | None = Query(default=None, ge=2000, le=2100),
        include_study: bool = True,
    ) -> DashboardResponseDTO:
        response.headers["Cache-Control"] = "no-store"
        locale = (request.headers.get("x-display-locale") or "").strip().casefold() or None
        return controller.read(
            request.cookies.get(OWNER_COOKIE_NAME),
            account_id=getattr(request.state, "account_id", None),
            locale=locale,
            year=year, include_study=include_study,
        )

    return router


__all__ = [
    "DashboardActivityEventDTO",
    "DashboardController",
    "DashboardHeatmapDTO",
    "DashboardKpisDTO",
    "DashboardResponseDTO",
    "DashboardSessionItemDTO",
    "DifficultyProgressDTO",
    "HeatmapDayDTO",
    "build_dashboard_router",
]
