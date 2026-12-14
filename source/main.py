"""Composition root and FastAPI application factory (F05)."""

from __future__ import annotations

from dataclasses import dataclass
from contextlib import asynccontextmanager
from http.cookies import SimpleCookie
from pathlib import Path
import inspect
import json
from urllib.parse import urlencode, urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from source.config import Settings, load_settings
from source.Control.auth_controller import AuthController
from source.Control.badge_controller import BadgeController
from source.Control.notification_controller import NotificationController
from source.Control.adaptive_probe_controller import (
    AdaptiveProbeController,
    build_adaptive_probe_router,
)
from source.Control.decision_replay_controller import (
    DecisionReplayController,
    build_decision_replay_router,
)
from source.Control.job_analysis_controller import (
    JobAnalysisController,
    build_job_analysis_router,
)
from source.Control.saved_evaluation_controller import (
    SavedEvaluationController,
    build_saved_evaluation_router,
)
from source.Control.competency_profile_controller import (
    CompetencyProfileController, build_competency_profile_router,
)
from source.Control.dashboard_controller import (
    DashboardController,
    build_dashboard_router,
)
from source.Control.learning_path_controller import LearningPathController, build_learning_path_router
from source.Control.exercise_controller import ExerciseController, build_exercise_router
from source.Control.question_controller import QuestionController, build_question_router
from source.Control.practice_goal_controller import PracticeGoalController
from source.Control.session_summary_controller import (
    SessionSummaryController,
    build_session_summary_router,
)
from source.Control.interview_controller import (
    OWNER_COOKIE_MAX_AGE,
    OWNER_COOKIE_NAME,
    InterviewController,
    build_interview_router,
    port_owner_cookie_name,
    register_api_exception_handlers,
)
from source.Model.repositories.interfaces import (
    CompetencyProfileRepository,
    ContentRepository,
    DecisionReplayRepository,
    EvaluationRepository,
    FollowUpProbeRepository,
    JobPostingRepository,
    SessionRepository,
)
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.Model.repositories.account_repository import (
    AccountRepository,
    MemoryAccountRepository,
    SQLiteAccountRepository,
)
from source.Model.repositories.badge_repository import (
    BadgeStore,
    InMemoryBadgeRepository,
    SQLiteBadgeRepository,
)
from source.Model.repositories.notification_repository import (
    MemoryNotificationRepository,
    NotificationRepository,
    NotificationStore,
)
from source.Model.repositories.memory_profile_repository import MemoryCompetencyProfileRepository
from source.Model.repositories.memory_feature_repositories import (
    MemoryDecisionReplayRepository,
    MemoryFollowUpProbeRepository,
    MemoryJobPostingRepository,
)
from source.Model.repositories.learning_path_repository import (
    InMemoryLearningPathRepository,
    LearningPathRepository,
    SQLiteLearningPathRepository,
)
from source.service.adaptive_probe_service import AdaptiveProbeService
from source.service.competency_profile_service import CompetencyProfileService
from source.service.dashboard_service import DashboardService
from source.service.practice_goal_service import PracticeGoalService
from source.service.decision_replay_service import DecisionReplayService
from source.service.diagnostic_selection_service import DiagnosticSelectionService
from source.service.evaluation_service import EvaluationService
from source.service.evaluation_queue import EvaluationQueue
from source.service.interview_service import InterviewService
from source.service.job_analysis_service import JobAnalysisService
from source.service.recommendation_service import RecommendationService
from source.service.session_report_service import SessionReportService
from source.service.learning_path_service import LearningPathService
from source.service.learning_journey import LearningJourney
from source.service.hint_service import HintService
from source.Model.identity import hash_owner_token
from source.service.auth_service import AuthService
from source.service.email_sender import EmailSender, SmtpEmailSender
from source.service.badge_service import BadgeService
from source.service.notification_service import NotificationService
from source.service.providers.factory import (
    create_evidence_interpreter,
    create_jd_prep_advisor,
    create_replay_simulator,
)
from source.service.providers.interfaces import EvidenceInterpreter
from source.service.providers.jd_provider import JDPrepAdvisor
from source.service.providers.replay_provider import ReplaySimulator
from source.Control.localization_controller import localized_bank, present
from source.service.seed_loader import (
    load_seed_catalog_into_repository,
    sync_seed_catalog_if_needed,
)
from source.view.pages import build_pages_router
from source.view.learning_pages import build_learning_pages_router
from source.view.auth_pages import build_auth_pages_router, normalize_ui_next_path
from source.view.badge_pages import build_badge_pages_router
from source.view.goal_pages import build_goal_pages_router
from source.view.i18n import (
    LANG_COOKIE_NAME,
    SUPPORTED_LANGUAGES,
    normalize_lang,
    reset_current_lang,
    set_current_lang,
)
from source.view.notification_pages import build_notification_pages_router
from source.Control.evaluation_controller import build_evaluation_router

STATIC_DIR = Path(__file__).resolve().parent / "view" / "static"


class _RevalidatingStaticFiles(StaticFiles):
    """Serve static assets directly with 200 OK and Cache-Control: no-store, max-age=0."""

    def is_not_modified(self, response_headers, request_headers) -> bool:
        return False

    def file_response(
        self,
        full_path,
        stat_result,
        scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(
            full_path,
            stat_result,
            scope,
            status_code=status_code,
        )
        response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        for conditional_header in ("etag", "last-modified"):
            if conditional_header in response.headers:
                del response.headers[conditional_header]
        return response


@dataclass(frozen=True, slots=True)
class AppContainer:
    """Wired application dependencies exposed for inspection and route handlers."""

    settings: Settings
    content_repo: ContentRepository
    session_repo: SessionRepository
    evaluation_repo: EvaluationRepository
    profile_repo: CompetencyProfileRepository
    learning_path_repo: LearningPathRepository
    interpreter: EvidenceInterpreter
    jd_advisor: JDPrepAdvisor
    diagnostic_service: DiagnosticSelectionService
    interview_service: InterviewService
    evaluation_service: EvaluationService
    evaluation_queue: EvaluationQueue
    profile_service: CompetencyProfileService
    profile_controller: CompetencyProfileController
    interview_controller: InterviewController
    saved_evaluation_controller: SavedEvaluationController
    recommendation_service: RecommendationService
    report_service: SessionReportService
    exercise_controller: ExerciseController
    session_summary_controller: SessionSummaryController
    job_analysis_service: JobAnalysisService
    job_analysis_controller: JobAnalysisController
    adaptive_probe_service: AdaptiveProbeService
    adaptive_probe_controller: AdaptiveProbeController
    decision_replay_service: DecisionReplayService
    decision_replay_controller: DecisionReplayController
    learning_path_service: LearningPathService
    hint_service: HintService
    question_controller: QuestionController
    dashboard_service: DashboardService
    dashboard_controller: DashboardController
    goal_controller: PracticeGoalController
    badge_repo: BadgeStore
    badge_service: BadgeService
    badge_controller: BadgeController
    auth_controller: AuthController
    notification_repo: NotificationStore
    notification_service: NotificationService
    notification_controller: NotificationController


def create_app(
    *,
    settings: Settings | None = None,
    content_repo: ContentRepository | None = None,
    session_repo: SessionRepository | None = None,
    evaluation_repo: EvaluationRepository | None = None,
    profile_repo: CompetencyProfileRepository | None = None,
    job_repo: JobPostingRepository | None = None,
    replay_repo: DecisionReplayRepository | None = None,
    learning_path_repo: LearningPathRepository | None = None,
    interpreter: EvidenceInterpreter | None = None,
    jd_advisor: JDPrepAdvisor | None = None,
    replay_simulator: ReplaySimulator | None = None,
    email_sender: EmailSender | None = None,
    auto_seed: bool = True,
) -> FastAPI:
    """Configure and connect MVC-S layers at the composition boundary."""
    resolved_settings = settings or load_settings()

    default_store: SQLiteRepositoryStore | None = None
    if content_repo is None or session_repo is None or evaluation_repo is None:
        default_store = SQLiteRepositoryStore(resolved_settings.database_path)

    resolved_content_repo = content_repo if content_repo is not None else default_store
    resolved_session_repo = session_repo if session_repo is not None else default_store
    resolved_eval_repo = evaluation_repo if evaluation_repo is not None else default_store
    assert resolved_content_repo is not None
    assert resolved_session_repo is not None
    assert resolved_eval_repo is not None

    resolved_profile_repo = profile_repo
    if resolved_profile_repo is None:
        resolved_profile_repo = (
            resolved_session_repo if isinstance(resolved_session_repo, CompetencyProfileRepository)
            else default_store if default_store is not None
            else MemoryCompetencyProfileRepository()
        )
    resolved_job_repo: JobPostingRepository = (
        job_repo if job_repo is not None
        else resolved_session_repo if isinstance(resolved_session_repo, JobPostingRepository)
        else default_store if default_store is not None
        else MemoryJobPostingRepository()
    )
    resolved_probe_repo: FollowUpProbeRepository = (
        resolved_session_repo if isinstance(resolved_session_repo, FollowUpProbeRepository)
        else default_store if default_store is not None
        else MemoryFollowUpProbeRepository()
    )
    resolved_replay_repo: DecisionReplayRepository = (
        replay_repo if replay_repo is not None
        else resolved_session_repo if isinstance(resolved_session_repo, DecisionReplayRepository)
        else default_store if default_store is not None
        else MemoryDecisionReplayRepository()
    )
    resolved_learning_path_repo: LearningPathRepository = (
        learning_path_repo if learning_path_repo is not None
        else SQLiteLearningPathRepository(resolved_settings.database_path)
        if default_store is not None
        else InMemoryLearningPathRepository()
    )

    if auto_seed:
        sync_seed_catalog_if_needed(resolved_content_repo)

    resolved_interpreter = (
        interpreter if interpreter is not None else create_evidence_interpreter(resolved_settings)
    )
    resolved_jd_advisor = (
        jd_advisor if jd_advisor is not None else create_jd_prep_advisor(resolved_settings)
    )
    resolved_replay_simulator = (
        replay_simulator
        if replay_simulator is not None
        else create_replay_simulator(resolved_settings)
    )

    # Strict one-way service DAG:
    # Repositories -> CompetencyProfileService -> JobAnalysisService
    # -> DiagnosticSelectionService + InterviewService -> DecisionReplayService -> LearningPathService
    profile_service = CompetencyProfileService(
        content_repo=resolved_content_repo, session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo, profile_repo=resolved_profile_repo,
    )
    profile_controller = CompetencyProfileController(profile_service, resolved_content_repo)
    badge_repo: BadgeStore = (
        SQLiteBadgeRepository(resolved_settings.database_path)
        if default_store is not None
        else InMemoryBadgeRepository()
    )
    notification_repo: NotificationStore = (
        NotificationRepository(resolved_settings.database_path)
        if default_store is not None
        else MemoryNotificationRepository()
    )
    notification_service = NotificationService(notification_repo)
    notification_controller = NotificationController(notification_service)
    account_repository: AccountRepository = (
        SQLiteAccountRepository(resolved_settings.database_path)
        if default_store is not None
        else MemoryAccountRepository()
    )
    badge_service = BadgeService(
        account_repository=account_repository,
        replay_repository=resolved_replay_repo,
        badge_repository=badge_repo,
        content_repository=resolved_content_repo,
        session_repository=resolved_session_repo,
        evaluation_repository=resolved_eval_repo,
        learning_path_repository=resolved_learning_path_repo,
        competency_profile_service=profile_service,
        notification_service=notification_service,
    )
    badge_controller = BadgeController(badge_service)

    ja_kwargs: dict[str, object] = {
        "content_repo": resolved_content_repo,
        "job_repo": resolved_job_repo,
        "profile_service": profile_service,
        "jd_advisor": resolved_jd_advisor,
    }
    ja_sig_params = inspect.signature(JobAnalysisService.__init__).parameters
    ja_accepts_var_kw = any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in ja_sig_params.values()
    )
    if "session_repo" in ja_sig_params or ja_accepts_var_kw:
        ja_kwargs["session_repo"] = resolved_session_repo
    if "evaluation_repo" in ja_sig_params or ja_accepts_var_kw:
        ja_kwargs["evaluation_repo"] = resolved_eval_repo
    job_analysis_service = JobAnalysisService(**ja_kwargs)
    job_analysis_controller = JobAnalysisController(job_analysis_service)

    diagnostic_service = DiagnosticSelectionService(content_repo=resolved_content_repo)
    interview_service = InterviewService(
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        profile_service=profile_service,
        notification_service=notification_service,
        badge_service=badge_service,
        diagnostic_service=diagnostic_service,
        job_repo=resolved_job_repo,
        jd_seed_resolver=job_analysis_service.get_session_seed,
    )
    evaluation_service = EvaluationService(
        evaluation_repo=resolved_eval_repo, session_repo=resolved_session_repo,
        content_repo=resolved_content_repo, interpreter=resolved_interpreter,
        profile_service=profile_service,
        notification_service=notification_service,
        badge_service=badge_service,
    )
    evaluation_queue = EvaluationQueue(evaluation_service, resolved_session_repo)
    interview_controller = InterviewController(
        interview_service=interview_service,
        demo_mode_label=resolved_settings.demo_label,
        evaluation_queue=evaluation_queue,
    )

    saved_evaluation_controller = SavedEvaluationController(
        interview_controller, evaluation_service, evaluation_queue
    )
    recommendation_service = RecommendationService(
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        interview_service=interview_service,
    )
    report_service = SessionReportService(
        interview_service=interview_service,
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        recommendation_service=recommendation_service,
    )
    exercise_controller = ExerciseController(
        service=recommendation_service,
        interview_controller=interview_controller,
        demo_mode_label=resolved_settings.demo_label,
    )
    session_summary_controller = SessionSummaryController(
        interview_controller=interview_controller,
        recommendation_service=recommendation_service,
        report_service=report_service,
    )
    hint_service = HintService(interpreter=resolved_interpreter)
    question_controller = QuestionController(
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        hint_service=hint_service,
        interview_service=interview_service,
    )
    email_cfg = resolved_settings.email_verification
    resolved_email_sender: EmailSender | None = email_sender
    if (
        resolved_email_sender is None
        and email_cfg.smtp_username
        and email_cfg.smtp_password
    ):
        resolved_email_sender = SmtpEmailSender(
            host=email_cfg.smtp_host,
            port=email_cfg.smtp_port,
            username=email_cfg.smtp_username,
            password=email_cfg.smtp_password.get_secret_value(),
            from_email=email_cfg.smtp_from_email,
            use_tls=email_cfg.smtp_use_tls,
            timeout_seconds=email_cfg.smtp_timeout_seconds,
        )
    auth_service = AuthService(
        account_repository,
        signing_key=(
            resolved_settings.auth_secret_key.get_secret_value()
            if resolved_settings.auth_secret_value_present
            else None
        )
        if hasattr(resolved_settings, "auth_secret_value_present")
        else (
            resolved_settings.auth_secret_key.get_secret_value()
            if resolved_settings.auth_secret_key else None
        ),
        key_file=(
            resolved_settings.database_path.parent / ".auth_signing.key"
            if default_store is not None
            else None
        ),
        notification_service=notification_service,
        email_sender=resolved_email_sender,
        require_email_verification=email_cfg.require_email_otp,
        otp_ttl_minutes=email_cfg.otp_ttl_minutes,
        otp_resend_cooldown_seconds=email_cfg.otp_resend_cooldown_seconds,
    )
    if resolved_settings.demo_account_email and resolved_settings.demo_account_password:
        auth_service.ensure_demo_account(
            resolved_settings.demo_account_email,
            resolved_settings.demo_account_password.get_secret_value(),
        )
    auth_controller = AuthController(auth_service)

    adaptive_probe_service = AdaptiveProbeService(
        interview_service=interview_service,
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        probe_repo=resolved_probe_repo,
        evaluation_service=evaluation_service,
        interpreter=resolved_interpreter,
    )
    adaptive_probe_controller = AdaptiveProbeController(
        interview_controller=interview_controller,
        probe_service=adaptive_probe_service,
    )
    decision_replay_service = DecisionReplayService(
        replay_repo=resolved_replay_repo,
        content_repo=resolved_content_repo,
        interview_service=interview_service,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        simulator=resolved_replay_simulator,
        badge_refresh=badge_service.refresh_after_activity,
    )
    decision_replay_controller = DecisionReplayController(
        decision_replay_service,
        interview_controller=interview_controller,
    )

    def _resolve_learning_seed(analysis_id: str, owner_token_hash: str) -> dict[str, object]:
        return job_analysis_service.get_learning_seed(analysis_id, owner_token_hash).to_dict()

    learning_path_service = LearningPathService(
        content_repo=resolved_content_repo,
        replay_repo=resolved_replay_repo,
        evaluation_repo=resolved_eval_repo,
        learning_path_repo=resolved_learning_path_repo,
        jd_seed_resolver=_resolve_learning_seed,
    )
    def goal_owner_hash(account_id: str) -> str:
        account = account_repository.find_by_id(account_id)
        if account is None:
            raise ValueError("Unknown practice goal owner")
        return hash_owner_token(auth_service.owner_token(account))

    goal_service = PracticeGoalService(
        account_repository, resolved_content_repo, goal_owner_hash,
        badge_refresh=badge_service.refresh_after_activity,
    )
    goal_service.start_tracking_existing_goals()
    goal_controller = PracticeGoalController(goal_service)
    journey = LearningJourney(learning_path_service, goal_service, resolved_session_repo)
    learning_controller = LearningPathController(learning_path_service, profile_service, journey=journey)
    dashboard_service = DashboardService(
        journey=journey,
        goal_service=goal_service,
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        demo_mode_label=resolved_settings.demo_label,
    )
    dashboard_controller = DashboardController(dashboard_service)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            evaluation_queue.shutdown()
            badge_service.close()
            decision_replay_service.shutdown()

    app = FastAPI(
        title="interviewUS — Luyện phỏng vấn kỹ thuật Backend",
        version="0.1.0",
        lifespan=lifespan,
    )

    public_account_paths = {
        "/health",
        "/auth/login",
        "/auth/register",
        "/auth/verify-email",
        "/auth/verify-email/resend",
        "/auth/verify-email/status",
        "/auth/verify-email/cancel",
        "/auth/me",
        "/favicon.ico",
    }
    public_page_paths = {"/", "/question-bank"}

    def is_public_question_read(request: Request, path: str) -> bool:
        if request.method != "GET":
            return False
        if path == "/api/questions":
            return True
        question_preview = path.removeprefix("/api/questions/").split("/")
        return (
            path.startswith("/api/questions/")
            and len(question_preview) == 2
            and bool(question_preview[0])
            and question_preview[1] == "preview"
        )

    def _should_clear_invalid_account_cookie(
        owner_token: str | None,
        response: Response,
        cookie_name: str = OWNER_COOKIE_NAME,
    ) -> bool:
        if not owner_token or not owner_token.strip().startswith("account_"):
            return False
        cookie_prefix = f"{cookie_name.lower()}="
        has_replacement_cookie = any(
            key.lower() == b"set-cookie"
            and value.decode("latin-1").lstrip().lower().startswith(cookie_prefix)
            for key, value in response.raw_headers
        )
        return not has_replacement_cookie

    @app.middleware("http")
    async def bind_ui_language(request: Request, call_next):
        query_lang = request.query_params.get("lang")
        cookie_lang = request.cookies.get(LANG_COOKIE_NAME)
        active_lang = normalize_lang(
            query_lang if query_lang and query_lang.strip().casefold() in SUPPORTED_LANGUAGES else cookie_lang
        )
        token = set_current_lang(active_lang)
        try:
            response = await call_next(request)
        finally:
            reset_current_lang(token)
        if response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Content-Language"] = active_lang
            vary = response.headers.get("Vary", "")
            vary_parts = {v.strip().casefold() for v in vary.split(",") if v.strip()}
            if "cookie" not in vary_parts:
                response.headers["Vary"] = ", ".join(filter(None, [vary, "Cookie"]))
        if query_lang and query_lang.strip().casefold() in SUPPORTED_LANGUAGES:
            response.set_cookie(
                LANG_COOKIE_NAME,
                active_lang,
                max_age=31536000,
                path="/",
                samesite="lax",
                secure=request.url.scheme == "https",
            )
        return response

    @app.middleware("http")
    async def localized_presentation(request: Request, call_next):
        # This adapter runs after authorization, and transforms responses only.
        # Requests, repositories, scoring and evidence input are never rewritten.
        response = await call_next(request)
        locale = (request.headers.get("x-display-locale") or "").strip().casefold()
        if (locale not in SUPPORTED_LANGUAGES or response.status_code >= 400
            or not request.url.path.startswith("/api/")
            or request.url.path == "/api/learning-paths/catalog"
            or not response.headers.get("content-type", "").startswith("application/json")):
            return response
        body = b"".join([chunk async for chunk in response.body_iterator])
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            unchanged = Response(body, status_code=response.status_code, background=response.background)
            unchanged.raw_headers = response.raw_headers
            return unchanged
        if response.status_code == 200 and request.url.path == "/api/questions" and isinstance(payload, dict) and "questions" in payload:
            payload = localized_bank(payload, locale)
        else:
            payload = present(payload, locale)
        localized = JSONResponse(payload, status_code=response.status_code, background=response.background)
        # Preserve repeated headers (especially Set-Cookie) and replace body metadata.
        vary = [part.strip() for part in response.headers.get("vary", "").split(",") if part.strip()]
        if "x-display-locale" not in {part.casefold() for part in vary}:
            vary.append("X-Display-Locale")
        localized.raw_headers = [
            (key, value) for key, value in response.raw_headers
            if key.lower() not in {b"content-length", b"content-language", b"vary"}
        ] + [
            (b"content-length", str(len(localized.body)).encode("ascii")),
            (b"content-language", locale.encode("ascii")),
            (b"vary", ", ".join(vary).encode("latin-1")),
        ]
        return localized

    def _is_same_origin_url(request: Request, candidate_url: str) -> bool:
        parsed = urlsplit(candidate_url)
        if not parsed.scheme and not parsed.netloc:
            return True
        base = urlsplit(str(request.base_url))
        if (parsed.scheme.casefold(), parsed.netloc.casefold()) == (
            base.scheme.casefold(),
            base.netloc.casefold(),
        ):
            return True
        fwd_proto = (request.headers.get("x-forwarded-proto") or "").split(",", 1)[0].strip().casefold()
        fwd_host = (
            request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
        ).split(",", 1)[0].strip().casefold()
        return bool(
            fwd_proto
            and fwd_host
            and (parsed.scheme.casefold(), parsed.netloc.casefold()) == (fwd_proto, fwd_host)
        )

    def _is_referer_usable_ui_path(ref_path: str) -> bool:
        if (
            not ref_path
            or not ref_path.startswith("/")
            or ref_path.startswith("//")
            or "\\" in ref_path
        ):
            return False
        norm = ref_path.rstrip("/") or "/"
        if norm == "/api" or norm.startswith("/api/"):
            return False
        if norm in (
            "/auth",
            "/auth/login",
            "/auth/register",
            "/auth/verify-email",
            "/auth/verify-email/resend",
            "/auth/verify-email/status",
            "/auth/verify-email/cancel",
            "/auth/logout",
            "/auth/me",
        ):
            return False
        if norm.startswith(
            (
                "/auth/login/",
                "/auth/register/",
                "/auth/verify-email/",
                "/auth/logout/",
                "/auth/me/",
            )
        ):
            return False
        if norm == "/notifications/unread-count":
            return False
        return True

    def _resolve_login_next_path(request: Request, *, is_json_api: bool) -> str:
        path = request.url.path
        prefer_referer = (
            request.method not in ("GET", "HEAD")
            or is_json_api
            or path == "/notifications/unread-count"
        )
        if prefer_referer:
            referer = request.headers.get("referer")
            if referer and _is_same_origin_url(request, referer):
                ref = urlsplit(referer)
                ref_path = ref.path or ""
                if _is_referer_usable_ui_path(ref_path):
                    return normalize_ui_next_path(ref_path, ref.query)
        return normalize_ui_next_path(path, request.url.query)

    @app.middleware("http")
    async def require_account(request: Request, call_next):
        path = request.url.path
        if path == "/static" or path.startswith("/static/"):
            return await call_next(request)

        port_cookie = port_owner_cookie_name(request)
        shared_token = request.cookies.get(OWNER_COOKIE_NAME)
        port_token = request.cookies.get(port_cookie) if port_cookie else None
        request.state.raw_shared_owner_cookie = shared_token
        request.state.raw_port_owner_cookie = port_token

        port_account = auth_controller.account_for_owner_token(port_token) if port_token else None
        if port_account is not None:
            account = port_account
            owner_token = port_token
            promote_port_cookie = False
        else:
            shared_account = (
                auth_controller.account_for_owner_token(shared_token) if shared_token else None
            )
            if shared_account is not None:
                account = shared_account
                owner_token = shared_token
                promote_port_cookie = bool(port_cookie and port_token != shared_token)
            else:
                account = None
                promote_port_cookie = False
                if port_token and not port_token.strip().startswith("account_"):
                    owner_token = port_token
                elif shared_token and not shared_token.strip().startswith("account_"):
                    owner_token = shared_token
                else:
                    owner_token = port_token if port_token is not None else shared_token

        merged_cookies = dict(request.cookies)
        if owner_token is not None:
            merged_cookies[OWNER_COOKIE_NAME] = owner_token
        else:
            merged_cookies.pop(OWNER_COOKIE_NAME, None)
        non_cookie_headers = [
            (hdr_k, hdr_v)
            for hdr_k, hdr_v in request.scope.get("headers", [])
            if hdr_k.lower() != b"cookie"
        ]
        if merged_cookies:
            cookie_header_value = "; ".join(f"{k}={v}" for k, v in merged_cookies.items())
            non_cookie_headers.append((b"cookie", cookie_header_value.encode("latin-1")))
        request.scope["headers"] = non_cookie_headers
        if hasattr(request, "_headers"):
            delattr(request, "_headers")
        request._cookies = merged_cookies

        def _sync_port_cookie_if_needed(response: Response) -> None:
            if port_cookie is None:
                return
            port_cookie_prefix = f"{port_cookie.lower()}="
            owner_cookie_prefix = f"{OWNER_COOKIE_NAME.lower()}="
            mirrored_token: str | None = None
            for header_key, header_val in response.raw_headers:
                if header_key.lower() != b"set-cookie":
                    continue
                raw_cookie = header_val.decode("latin-1").lstrip()
                lowered_cookie = raw_cookie.lower()
                if lowered_cookie.startswith(port_cookie_prefix):
                    return
                if lowered_cookie.startswith(owner_cookie_prefix):
                    parsed_cookie = SimpleCookie()
                    try:
                        parsed_cookie.load(raw_cookie)
                    except Exception:
                        parsed_cookie = SimpleCookie()
                    morsel = parsed_cookie.get(OWNER_COOKIE_NAME)
                    if morsel is not None:
                        candidate_val = morsel.value
                        max_age_raw = str(morsel["max-age"]).strip()
                        if candidate_val and max_age_raw != "0":
                            if account is None or candidate_val.startswith("account_"):
                                mirrored_token = candidate_val
                        else:
                            mirrored_token = None
            if mirrored_token:
                response.set_cookie(
                    port_cookie,
                    mirrored_token,
                    max_age=OWNER_COOKIE_MAX_AGE if mirrored_token.startswith("account_") else None,
                    path="/",
                    httponly=True,
                    samesite="lax",
                    secure=request.url.scheme == "https",
                )
                return
            if promote_port_cookie and owner_token:
                response.set_cookie(
                    port_cookie,
                    owner_token,
                    max_age=OWNER_COOKIE_MAX_AGE,
                    path="/",
                    httponly=True,
                    samesite="lax",
                    secure=request.url.scheme == "https",
                )

        def _clear_invalid_port_or_shared_cookie(response: Response) -> None:
            if port_cookie is None:
                if _should_clear_invalid_account_cookie(shared_token, response, OWNER_COOKIE_NAME):
                    response.delete_cookie(
                        OWNER_COOKIE_NAME,
                        path="/",
                        httponly=True,
                        samesite="lax",
                        secure=request.url.scheme == "https",
                    )
            else:
                if _should_clear_invalid_account_cookie(port_token, response, port_cookie):
                    response.delete_cookie(
                        port_cookie,
                        path="/",
                        httponly=True,
                        samesite="lax",
                        secure=request.url.scheme == "https",
                    )

        if account is not None:
            request.state.account_id = account.account_id
            response = await call_next(request)
            response.headers["Cache-Control"] = "private, no-store"
            existing_vary = response.headers.get("Vary", "")
            if "cookie" not in existing_vary.casefold():
                response.headers["Vary"] = f"{existing_vary}, Cookie" if existing_vary else "Cookie"
            _sync_port_cookie_if_needed(response)
            return response

        public_read = (
            path in public_account_paths
            or (request.method == "GET" and path in public_page_paths)
            or is_public_question_read(request, path)
        )
        if public_read:
            response = await call_next(request)
            _sync_port_cookie_if_needed(response)
            _clear_invalid_port_or_shared_cookie(response)
            return response

        accept_header = request.headers.get("accept", "").casefold()
        is_json_api = (
            path.startswith("/api/") or "application/json" in accept_header
            or path in {"/badges/pin", "/badges/celebrations/ack"}
        )
        next_path = _resolve_login_next_path(request, is_json_api=is_json_api)
        login_url = "/auth/login?" + urlencode({"next": next_path})
        if is_json_api:
            response = JSONResponse(
                {"detail": "Đăng nhập để tiếp tục.", "login_url": login_url},
                status_code=401,
                headers={"Cache-Control": "no-store"},
            )
        else:
            response = RedirectResponse(login_url, status_code=303)
            response.headers["Cache-Control"] = "no-store"
        _clear_invalid_port_or_shared_cookie(response)
        return response

    app.state.container = AppContainer(
        settings=resolved_settings,
        content_repo=resolved_content_repo,
        session_repo=resolved_session_repo,
        evaluation_repo=resolved_eval_repo,
        profile_repo=resolved_profile_repo,
        learning_path_repo=resolved_learning_path_repo,
        interpreter=resolved_interpreter,
        jd_advisor=resolved_jd_advisor,
        diagnostic_service=diagnostic_service,
        interview_service=interview_service,
        evaluation_service=evaluation_service,
        evaluation_queue=evaluation_queue,
        profile_service=profile_service,
        profile_controller=profile_controller,
        interview_controller=interview_controller,
        saved_evaluation_controller=saved_evaluation_controller,
        recommendation_service=recommendation_service,
        report_service=report_service,
        exercise_controller=exercise_controller,
        session_summary_controller=session_summary_controller,
        job_analysis_service=job_analysis_service,
        job_analysis_controller=job_analysis_controller,
        adaptive_probe_service=adaptive_probe_service,
        adaptive_probe_controller=adaptive_probe_controller,
        decision_replay_service=decision_replay_service,
        decision_replay_controller=decision_replay_controller,
        learning_path_service=learning_path_service,
        hint_service=hint_service,
        question_controller=question_controller,
        dashboard_service=dashboard_service,
        dashboard_controller=dashboard_controller,
        goal_controller=goal_controller,
        badge_repo=badge_repo,
        badge_service=badge_service,
        badge_controller=badge_controller,
        auth_controller=auth_controller,
        notification_repo=notification_repo,
        notification_service=notification_service,
        notification_controller=notification_controller,
    )

    register_api_exception_handlers(app)
    app.mount("/static", _RevalidatingStaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(build_interview_router(interview_controller))
    app.include_router(build_saved_evaluation_router(saved_evaluation_controller))
    app.include_router(build_exercise_router(exercise_controller))
    app.include_router(build_session_summary_router(session_summary_controller))
    app.include_router(build_competency_profile_router(profile_controller))
    app.include_router(build_dashboard_router(dashboard_controller))
    app.include_router(build_job_analysis_router(job_analysis_controller))
    app.include_router(build_adaptive_probe_router(adaptive_probe_controller))
    app.include_router(build_decision_replay_router(decision_replay_controller))
    app.include_router(
        build_learning_path_router(
            learning_path_service,
            profile_service,
            journey=journey,
            questions=question_controller,
            controller=learning_controller,
            badge_refresh=badge_controller.refresh_after_activity,
        )
    )
    app.include_router(build_learning_pages_router())
    app.include_router(build_question_router(question_controller))
    app.include_router(build_auth_pages_router(auth_controller, dashboard_controller, badge_controller))
    app.include_router(build_badge_pages_router(badge_controller))
    app.include_router(build_goal_pages_router(goal_controller, dashboard_controller, question_controller))
    app.include_router(build_notification_pages_router(notification_controller, badge_controller))
    app.include_router(
        build_pages_router(
            interview_controller,
            saved_evaluation_controller,
            profile_controller=profile_controller,
            job_analysis_controller=job_analysis_controller,
            decision_replay_controller=decision_replay_controller,
            question_controller=question_controller,
            dashboard_controller=dashboard_controller,
            auth_controller=auth_controller,
            goal_controller=goal_controller,
            badge_controller=badge_controller,
        )
    )

    @app.get("/health", tags=["system"])
    def health_check() -> dict[str, str | None]:
        return {
            "status": "ok",
            "provider": resolved_settings.provider.value,
            "demo_mode_label": resolved_settings.demo_label,
        }

    app.include_router(build_evaluation_router(saved_evaluation_controller))
    return app


__all__ = ["AppContainer", "STATIC_DIR", "create_app"]


if __name__ == "__main__":
    from source.view.evaluation_cli import run

    raise SystemExit(run())
