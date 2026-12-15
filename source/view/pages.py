"""Server-rendered page routes for the interview practice flow."""

from __future__ import annotations

import inspect
from datetime import timedelta, timezone
import json
from pathlib import Path
import re
from secrets import token_urlsafe
from urllib.parse import parse_qs

from fastapi import APIRouter, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from jinja2 import Environment, FileSystemLoader, select_autoescape, pass_context
from pydantic import ValidationError

from source.Control.auth_controller import AuthController
from source.Control.badge_controller import BadgeController
from source.Control.competency_profile_controller import CompetencyProfileController
from source.Control.question_controller import QuestionController
from source.Control.dashboard_controller import DashboardController
from source.Control.practice_goal_controller import PracticeGoalController
from source.Control.decision_replay_controller import (
    ChooseReplayOptionRequest,
    CustomReplayBranchRequest,
    DecisionReplayController,
    RewindReplayRequest,
    SelectReplayNodeRequest,
)
from source.Control.interview_controller import (
    ApiControllerError,
    InterviewController,
    OWNER_COOKIE_NAME,
    SessionTiming,
    apply_owner_cookie,
    ensure_owner_cookie_token,
)
from source.Control.job_analysis_controller import (
    CreateJobAnalysisRequest,
    JobAnalysisController,
    JobAnalysisDetailDTO,
    filter_jd_setup_priority_skills,
)
from source.Control.schemas import (
    CreateSessionRequest,
    NextQuestionRequest,
    RecordSessionElapsedRequest,
    SaveDraftRequest,
    SessionViewDTO,
    SubmitAnswerRequest,
)
from source.Control.saved_evaluation_controller import SavedEvaluationController
from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import AnswerId
from source.Model.ids import SessionId
from source.Model.interview import SessionKind, session_can_open_results
from source.view.i18n import asset_v, get_current_lang, t, tr, ui_catalogs, ui_error
from source.Control.localization_controller import localized_bank, present

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
MAX_SETUP_FORM_BODY_BYTES = 8 * 1024
MAX_SETUP_FORM_FIELDS = 8
MAX_ANSWER_FORM_BODY_BYTES = 256 * 1024
MAX_JD_FORM_BODY_BYTES = 512 * 1024
MAX_ANSWER_FORM_FIELDS = 8
VIETNAM_TZ = timezone(timedelta(hours=7))

TRACK_LABELS = {
    "java_backend": "Java Backend",
    "python_backend": "Python Backend",
}
LEVEL_LABELS = {
    "intern": "Intern",
    "fresher": "Fresher",
    "intern_fresher": "Intern / Fresher",
}


def _session_state_value(session_dto) -> str:
    raw = getattr(session_dto, "state", "")
    return str(getattr(raw, "value", raw) or "").lower()


def _session_can_open_results(session_dto) -> bool:
    return session_can_open_results(
        getattr(session_dto, "state", ""),
        session_dto.progress.answered_count,
        session_dto.progress.total_questions,
    )


def _supports_split_session_levels() -> bool:
    try:
        CreateSessionRequest(level="fresher")
        return True
    except ValidationError:
        return False


def _format_duration_label(total_seconds: int, *, is_en: bool) -> str:
    """Format cumulative interview duration in a readable Vietnamese or English string."""
    safe = max(0, int(total_seconds))
    hours = safe // 3600
    minutes = (safe % 3600) // 60
    seconds = safe % 60
    if is_en:
        if hours > 0:
            parts = [f"{hours}h"]
            if minutes > 0:
                parts.append(f"{minutes}m")
            if seconds > 0:
                parts.append(f"{seconds}s")
            return " ".join(parts)
        if minutes > 0:
            return f"{minutes}m {seconds}s" if seconds > 0 else f"{minutes}m"
        return f"{seconds}s"
    if hours > 0:
        parts = [f"{hours} giờ"]
        if minutes > 0:
            parts.append(f"{minutes} phút")
        if seconds > 0:
            parts.append(f"{seconds} giây")
        return " ".join(parts)
    if minutes > 0:
        return f"{minutes} phút {seconds} giây" if seconds > 0 else f"{minutes} phút"
    return f"{seconds} giây"


def _parse_optional_elapsed(raw_value: str) -> int | None:
    text = raw_value.strip()
    if not text:
        return None
    try:
        parsed = int(text)
    except ValueError:
        return None
    return max(0, min(parsed, 86400))


def _format_session_display(
    session_dto,
    *,
    timing: SessionTiming | None,
    index: int | None = None,
) -> dict[str, str]:
    """Build learner-friendly labels while keeping technical IDs secondary."""
    is_en = get_current_lang() == "en"
    is_practice = (
        str(session_dto.session_id).startswith("session.practice.")
        or session_dto.progress.total_questions == 1
    )
    raw_track = str(getattr(session_dto, "track", "") or "python_backend")
    raw_level = str(getattr(session_dto, "level", "") or "intern_fresher")
    track_label = TRACK_LABELS.get(raw_track, "Backend")
    level_label = LEVEL_LABELS.get(raw_level, "Intern / Fresher")
    if is_en:
        kind_label = "Targeted practice" if is_practice else "Mock interview session"
    else:
        kind_label = "Lượt luyện bổ trợ" if is_practice else "Phiên luyện phỏng vấn"
    if getattr(session_dto, "session_kind", None) == "diagnostic":
        kind_label = t("goal.diagnostic")
    subtitle = "" if is_practice else f"{track_label} · {level_label}"
    ordinal = f" #{index}" if index is not None else ""
    default_title = f"{kind_label}{ordinal}"
    raw_custom = str(getattr(session_dto, "custom_title", "") or "").strip()
    short_title = raw_custom or default_title
    started = timing.started_at.astimezone(VIETNAM_TZ) if timing and timing.started_at else None
    duration_label = ""
    duration_seconds: int | None = None
    if timing is not None:
        if timing.elapsed is not None:
            duration_seconds = max(0, int(timing.elapsed.total_seconds()))
            duration_label = _format_duration_label(duration_seconds, is_en=is_en)
        else:
            duration_seconds = max(0, int(timing.elapsed_seconds))
            duration_label = _format_duration_label(duration_seconds, is_en=is_en)
    elif hasattr(session_dto, "elapsed_seconds"):
        duration_seconds = max(0, int(session_dto.elapsed_seconds or 0))
        duration_label = _format_duration_label(duration_seconds, is_en=is_en)
    return {
        "short_title": short_title,
        "default_title": default_title,
        "custom_title": raw_custom,
        "track_label": track_label,
        "level_label": level_label,
        "ordinal": str(index) if index is not None else "",
        "subtitle": subtitle,
        "started_label": started.strftime("%d/%m/%Y %H:%M") if started else "",
        "started_iso": started.isoformat() if started else "",
        "started_ts": str(int(started.timestamp() * 1000)) if started else "",
        "duration_label": duration_label,
        "duration_seconds": str(duration_seconds) if duration_seconds is not None else "",
    }


def _build_session_labels(
    controller: InterviewController,
    sessions,
    *,
    owner_token: str | None,
) -> dict[str, dict[str, str]]:
    timings = controller.list_session_timing_for_owner(owner_token=owner_token)
    total = len(sessions)
    labels: dict[str, dict[str, str]] = {}
    for position, item in enumerate(sessions):
        # Assign chronological ordinal (oldest = #1) when newest-first ordering is used.
        ordinal = total - position if total > 1 else 1
        labels[str(item.session_id)] = _format_session_display(
            item,
            timing=timings.get(item.session_id),
            index=ordinal,
        )
    return labels


def create_template_environment() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    env.globals["t"] = t
    env.globals["tr"] = tr
    # A locale-dependent filter must not be constant-folded into cached templates.
    @pass_context
    def translate_for_request(context, text):
        return tr(text)
    env.filters["tr"] = translate_for_request
    env.globals["current_lang"] = get_current_lang
    env.globals["ui_catalogs"] = ui_catalogs
    env.globals["ui_error"] = ui_error
    env.globals["asset_v"] = asset_v
    return env


def _first_form_value(parsed: dict[str, list[str]], key: str, default: str) -> str:
    values = parsed.get(key)
    if not values:
        return default
    return values[0].strip()


def _setup_payload_too_large(controller: InterviewController) -> HTMLResponse:
    html = create_template_environment().get_template("setup.html").render(
        demo_mode_label=controller.demo_mode_label,
        selected_role="backend_developer",
        selected_track="python_backend",
        selected_level="intern_fresher",
        selected_language=get_current_lang(),
        selected_timing="after_session",
        jd_analysis_id="",
        field_errors={},
        error_message="Yêu cầu thiết lập quá lớn hoặc có quá nhiều trường.",
        recovery_action="Vui lòng tải lại trang và chỉ gửi các lựa chọn trên biểu mẫu.",
    )
    return HTMLResponse(content=html, status_code=status.HTTP_413_CONTENT_TOO_LARGE)


async def _read_body_with_limit(request: Request, *, max_bytes: int) -> bytes | None:
    """Read at most ``max_bytes``, including for chunked requests."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > max_bytes:
                return None
        except ValueError:
            return None

    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


async def _read_setup_body_with_limit(request: Request) -> bytes | None:
    return await _read_body_with_limit(request, max_bytes=MAX_SETUP_FORM_BODY_BYTES)


_JD_TRIM_EDGE_CHARS = " \t\r\n,;:.\"'“”‘’"
_JD_OPEN_BRACKETS = "([{"
_JD_CLOSE_BRACKETS = ")]}"
_JD_BRACKET_PAIRS = {"(": ")", "[": "]", "{": "}"}


def _trim_jd_span(raw: str, start: int, end: int) -> tuple[int, int]:
    """Trim leading/trailing whitespace, punctuation, and unmatched parentheses from a highlight span."""
    s = max(0, start)
    e = min(len(raw), end)
    while s < e and raw[s] in _JD_TRIM_EDGE_CHARS:
        s += 1
    while e > s and raw[e - 1] in _JD_TRIM_EDGE_CHARS:
        e -= 1

    changed = True
    while changed and s < e:
        changed = False
        # Strip wrapping bracket pairs like "( Big-O )" or "(Big-O)"
        if raw[s] in _JD_BRACKET_PAIRS and raw[e - 1] == _JD_BRACKET_PAIRS[raw[s]]:
            inner = raw[s + 1 : e - 1]
            # Only unwrap if inner brackets remain balanced
            depth = 0
            balanced = True
            open_ch, close_ch = raw[s], raw[e - 1]
            for ch in inner:
                if ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth < 0:
                        balanced = False
                        break
            if balanced and depth == 0:
                s += 1
                e -= 1
                changed = True
        # Strip unmatched leading open bracket like "(PostgreSQL"
        if s < e and raw[s] in _JD_OPEN_BRACKETS:
            open_ch = raw[s]
            close_ch = _JD_BRACKET_PAIRS[open_ch]
            if raw[s:e].count(open_ch) > raw[s:e].count(close_ch):
                s += 1
                changed = True
        # Strip unmatched trailing close bracket like "PostgreSQL)"
        if s < e and raw[e - 1] in _JD_CLOSE_BRACKETS:
            close_ch = raw[e - 1]
            open_ch = next(k for k, v in _JD_BRACKET_PAIRS.items() if v == close_ch)
            if raw[s:e].count(close_ch) > raw[s:e].count(open_ch):
                e -= 1
                changed = True
        while s < e and raw[s] in _JD_TRIM_EDGE_CHARS:
            s += 1
            changed = True
        while e > s and raw[e - 1] in _JD_TRIM_EDGE_CHARS:
            e -= 1
            changed = True
    return s, e


def _compute_jd_out_of_scope_summary(detail: JobAnalysisDetailDTO) -> tuple[int, str]:
    """Synchronize header summary_note out-of-scope count with Section 3's rendered items."""
    prep = getattr(detail, "preparation_pack", None)
    out_items = list(getattr(prep, "out_of_scope_items", None) or ()) if prep else []
    out_labels = {
        str(getattr(term, "term_label", "") or getattr(term, "topic_label", "") or getattr(term, "label", ""))
        for term in out_items
    }
    extra_unmatched = [
        ut for ut in (getattr(detail, "unmatched_terms", None) or ())
        if getattr(ut, "term_label", "") not in out_labels
    ]
    total_out_count = len(out_items) + len(extra_unmatched)
    note = str(getattr(detail, "summary_note", "") or "")
    if prep is not None and total_out_count != len(out_items):
        note = re.sub(
            r"và \d+ chủ đề ngoài phạm vi bộ câu hỏi hiện tại\.",
            f"và {total_out_count} chủ đề ngoài phạm vi bộ câu hỏi hiện tại.",
            note,
        )
    return total_out_count, note


def _build_jd_highlight_segments(detail: JobAnalysisDetailDTO) -> list[dict[str, object]]:
    """Slice raw JD text into non-overlapping highlighted and plain segments for safe rendering."""
    raw = detail.raw_text
    prep = getattr(detail, "preparation_pack", None)
    out_ranges: list[tuple[int, int, str]] = []
    if prep is not None:
        for item in getattr(prep, "out_of_scope_items", None) or ():
            lbl = str(getattr(item, "topic_label", "") or getattr(item, "label", "") or tr("Ngoài phạm vi"))
            for ev in getattr(item, "evidence", None) or ():
                s, e = _trim_jd_span(raw, ev.start_offset, ev.end_offset)
                if s < e:
                    out_ranges.append((s, e, f"{lbl} ({tr('ngoài phạm vi')})"))
    for term in getattr(detail, "unmatched_terms", None) or ():
        s, e = _trim_jd_span(raw, term.start_offset, term.end_offset)
        if s < e:
            out_ranges.append((s, e, f"{term.term_label} ({tr('ngoài phạm vi')})"))

    def _overlaps_out_of_scope(s: int, e: int) -> str | None:
        for os_start, os_end, os_label in out_ranges:
            if s < os_end and e > os_start:
                return os_label
        return None

    spans: list[tuple[int, int, str, str]] = []
    explicit_spans = getattr(detail, "highlight_spans", None)
    if explicit_spans:
        for sp in explicit_spans:
            s, e = _trim_jd_span(raw, sp.start_offset, sp.end_offset)
            if s >= e:
                continue
            kind = str(getattr(sp, "highlight_kind", "in_scope") or "in_scope")
            topic = str(getattr(sp, "topic_label", "") or getattr(sp, "label", "") or tr("Kỹ năng trích xuất"))
            os_lbl = _overlaps_out_of_scope(s, e)
            if os_lbl is not None:
                kind = "out_of_scope"
                topic = os_lbl
            spans.append((s, e, topic, kind))
        for os_start, os_end, os_label in out_ranges:
            if not any(s < os_end and e > os_start for s, e, _, _ in spans):
                spans.append((os_start, os_end, os_label, "out_of_scope"))
    else:
        for gap in detail.skill_gaps:
            for ev in gap.evidence:
                s, e = _trim_jd_span(raw, ev.start_offset, ev.end_offset)
                if s < e:
                    os_lbl = _overlaps_out_of_scope(s, e)
                    spans.append(
                        (s, e, os_lbl or gap.skill_label, "out_of_scope" if os_lbl else "in_scope")
                    )
        for os_start, os_end, os_label in out_ranges:
            if not any(s < os_end and e > os_start for s, e, _, _ in spans):
                spans.append((os_start, os_end, os_label, "out_of_scope"))
    spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))

    segments: list[dict[str, object]] = []
    cursor = 0
    for start, end, label, kind in spans:
        if start < cursor or end > len(raw) or start >= end:
            continue
        if start > cursor:
            segments.append({"text": raw[cursor:start], "highlighted": False, "label": "", "kind": ""})
        segments.append({"text": raw[start:end], "highlighted": True, "label": label, "kind": kind})
        cursor = end
    if cursor < len(raw):
        segments.append({"text": raw[cursor:], "highlighted": False, "label": "", "kind": ""})
    return segments


def _get_jd_detail_localized(
    ja_controller: JobAnalysisController,
    analysis_id: str,
    *,
    owner_token: str | None,
    preferred_language: str | None = None,
) -> JobAnalysisDetailDTO:
    lang = preferred_language or ("en" if get_current_lang() == "en" else "vi")
    get_kwargs: dict[str, object] = {"owner_token": owner_token}
    try:
        sig_params = inspect.signature(ja_controller.get).parameters
        accepts_var_kw = any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig_params.values()
        )
    except (TypeError, ValueError):
        sig_params = {}
        accepts_var_kw = False
    if "preferred_language" in sig_params or accepts_var_kw:
        get_kwargs["preferred_language"] = lang
    return ja_controller.get(analysis_id, **get_kwargs)


def _list_jd_history_localized(
    ja_controller: JobAnalysisController,
    *,
    owner_token: str | None,
    preferred_language: str,
) -> tuple[object, ...]:
    lang = "en" if preferred_language == "en" else "vi"
    kwargs: dict[str, object] = {"owner_token": owner_token}
    try:
        sig_params = inspect.signature(ja_controller.list_for_owner).parameters
        accepts_var_kw = any(
            p.kind is inspect.Parameter.VAR_KEYWORD for p in sig_params.values()
        )
    except (TypeError, ValueError):
        sig_params = {}
        accepts_var_kw = False
    if "preferred_language" in sig_params or accepts_var_kw:
        kwargs["preferred_language"] = lang
    return ja_controller.list_for_owner(**kwargs).analyses


_JD_TITLE_INTERN_RE = re.compile(r"\b(?:internship|intern|thực\s+tập\s+sinh|thực\s+tập)\b", re.I)
_JD_TITLE_FRESHER_RE = re.compile(r"\b(?:fresher|entry[- ]level|new\s+grad(?:uate)?)\b", re.I)
_JD_TITLE_JUNIOR_RE = re.compile(r"\bjunior\b", re.I)
_JD_TITLE_SENIOR_RE = re.compile(r"\b(?:senior|mid[- ]senior|tech\s+lead)\b", re.I)


def _resolve_jd_level(display_title: str, detected_seniority: str) -> tuple[str, str | None]:
    """Derive `(session_level, ticket_level_label)` strictly from JD title and detected seniority."""
    title = (display_title or "").strip()
    has_intern = bool(_JD_TITLE_INTERN_RE.search(title))
    has_fresher = bool(_JD_TITLE_FRESHER_RE.search(title))
    if has_intern and has_fresher:
        return ("fresher", "Intern / Fresher")
    if has_fresher:
        return ("fresher", "Fresher")
    if has_intern:
        return ("intern", "Intern")
    if _JD_TITLE_JUNIOR_RE.search(title):
        return ("fresher", "Junior")
    if _JD_TITLE_SENIOR_RE.search(title):
        low = title.casefold()
        return ("fresher", "Senior" if ("senior" in low and "mid" not in low) else "Mid / Senior")

    sen = (detected_seniority or "").strip().casefold()
    if sen == "intern_fresher" or ("intern" in sen and "fresher" in sen):
        return ("fresher", "Intern / Fresher")
    if "intern" in sen:
        return ("intern", "Intern")
    if "fresher" in sen or "entry" in sen:
        return ("fresher", "Fresher")
    if "junior" in sen:
        return ("fresher", "Junior")
    if "senior" in sen or "mid" in sen:
        return ("fresher", "Mid / Senior")
    return ("fresher", None)


def _extract_jd_setup_context(detail: JobAnalysisDetailDTO) -> dict[str, object]:
    is_en = get_current_lang() == "en"
    meta = detail.detected_metadata
    pack = detail.preparation_pack
    display_title = (
        detail.display_title
        or detail.title
        or (meta.inferred_title if meta is not None else None)
        or ("Job Description" if is_en else "Bản mô tả công việc (JD)")
    ).strip()
    display_company = (
        detail.company
        or (meta.inferred_company if meta is not None else None)
        or ""
    ).strip()
    if pack is not None and pack.recommended_track in ("java_backend", "python_backend"):
        rec_track = pack.recommended_track
    elif meta is not None and meta.primary_stack == "java":
        rec_track = "java_backend"
    else:
        rec_track = "python_backend"

    raw_seniority = (
        pack.session_seed.detected_seniority
        if pack is not None and pack.session_seed is not None
        else (meta.detected_seniority if meta is not None else "unspecified")
    ) or "unspecified"

    priority_skill_items = filter_jd_setup_priority_skills(
        detail,
        track=rec_track,
        language="en" if is_en else "vi",
    )
    priority_skills: tuple[str, ...] = tuple(item["label"] for item in priority_skill_items)

    return {
        "analysis_id": detail.analysis_id,
        "display_title": display_title,
        "display_company": display_company,
        "recommended_track": rec_track,
        "detected_seniority": raw_seniority,
        "priority_skills": priority_skills,
        "priority_skill_items": priority_skill_items,
    }


def build_pages_router(
    controller: InterviewController,
    evaluation_controller: SavedEvaluationController | None = None,
    profile_controller: CompetencyProfileController | None = None,
    job_analysis_controller: JobAnalysisController | None = None,
    decision_replay_controller: DecisionReplayController | None = None,
    question_controller: QuestionController | None = None,
    dashboard_controller: DashboardController | None = None,
    goal_controller: PracticeGoalController | None = None,
    auth_controller: AuthController | None = None,
    badge_controller: BadgeController | None = None,
) -> APIRouter:
    """Mount practice pages and retained server-rendered evaluation routes."""
    router = APIRouter(tags=["pages"])
    env = create_template_environment()
    class _LiveTemplate:
        """Look up Jinja templates lazily so child templates never desync from base.html."""

        def __init__(self, template_env: Environment, name: str) -> None:
            self._env = template_env
            self._name = name

        def render(self, **context: object) -> str:
            for key in ("session", "sessions", "report", "rows", "summary", "history", "grouped_entries", "dashboard"):
                if key in context:
                    context[key] = present(context[key], get_current_lang())
            return self._env.get_template(self._name).render(**context)

    welcome_template = _LiveTemplate(env, "welcome.html")
    dashboard_template = _LiveTemplate(env, "dashboard.html")
    interview_intro_template = _LiveTemplate(env, "interview_intro.html")
    setup_template = _LiveTemplate(env, "setup.html")
    history_template = _LiveTemplate(env, "history.html")
    result_template = _LiveTemplate(env, "evaluation_result.html")
    workspace_template = _LiveTemplate(env, "workspace.html")
    answer_review_template = _LiveTemplate(env, "answer_review.html")
    summary_template = _LiveTemplate(env, "summary.html")
    exercise_template = _LiveTemplate(env, "exercise.html")
    profile_template = _LiveTemplate(env, "profile.html")
    jd_template = _LiveTemplate(env, "jd_analysis.html")
    replay_template = _LiveTemplate(env, "decision_replay.html")
    question_bank_template = _LiveTemplate(env, "question_bank.html")
    badges_template = _LiveTemplate(env, "badges.html")

    criterion_type_labels = {
        "behavior_explanation": "Giải thích hành vi của mã",
        "contract_preservation": "Giữ hợp đồng & hành vi bên gọi",
        "test_design": "Thiết kế ca kiểm thử",
        "failure_analysis": "Phân tích lỗi & tranh chấp",
        "invariant_preservation": "Bảo vệ bất biến dữ liệu",
        "correctness_argument": "Lập luận tính đúng đắn",
        "complexity_analysis": "Phân tích độ phức tạp",
    }
    trend_labels = {
        "improving": "Đang tiến bộ",
        "stable": "Ổn định",
        "declining": "Cần lưu ý",
        "insufficient_history": "Mới quan sát 1 lần",
    }
    confidence_labels = {
        "limited": "Mới quan sát 1 lần (bằng chứng còn ít)",
        "mixed": "Kết quả chưa đồng đều qua các phiên",
        "repeated": "Quan sát lặp lại ổn định",
        "consistent": "Quan sát lặp lại ổn định",
        "unresolved": "Chưa đủ căn cứ để kết luận",
    }

    def history_context(request: Request, *, recent_only: bool) -> dict[str, object]:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        sessions = controller.list_sessions_for_owner(owner_token=owner_token)
        labels = _build_session_labels(controller, sessions, owner_token=owner_token)
        resume = None
        visible = sessions
        if recent_only:
            # The active session has its own action, even if newer sessions have closed.
            resume = next((s for s in sessions if s.state.value == "in_progress"), None)
            visible = tuple(s for s in sessions[:3] if s is not resume)
        return {
            "sessions": visible,
            "resume_session": resume,
            "session_labels": labels,
            "history_total": len(sessions),
            "history_is_full": not recent_only,
        }

    @router.get("/", response_class=HTMLResponse)
    def welcome_page(request: Request) -> HTMLResponse:
        return HTMLResponse(welcome_template.render(
            demo_mode_label=controller.demo_mode_label,
            account_authenticated=bool(getattr(request.state, "account_id", None)),
        ))

    @router.get("/question-bank", response_class=HTMLResponse)
    def question_bank_page(request: Request) -> HTMLResponse:
        questions_data = (
            question_controller.list_questions(owner_token=request.cookies.get(OWNER_COOKIE_NAME) if getattr(request.state, "account_id", None) else None)
            if question_controller is not None
            else {"total": 0, "questions": [], "categories": []}
        )
        questions_data = localized_bank(questions_data, get_current_lang())
        return HTMLResponse(
            question_bank_template.render(
                demo_mode_label=controller.demo_mode_label,
                nav_active="question_bank",
                questions_data=questions_data,
                account_authenticated=bool(getattr(request.state, "account_id", None)),
            )
        )

    @router.get("/dashboard", response_class=HTMLResponse)
    def dashboard_page(request: Request) -> HTMLResponse:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        if dashboard_controller is None:
            return HTMLResponse(
                "Trang Tổng quan chưa được cấu hình.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        dashboard_dto = dashboard_controller.read(
            owner_token, account_id=getattr(request.state, "account_id", None),
            locale=get_current_lang(), include_study=False,
        )
        html = dashboard_template.render(
            demo_mode_label=controller.demo_mode_label,
            dashboard=dashboard_dto,
            display_name=_resolve_account_display_name(request, owner_token),
            initial_dashboard_json=_safe_inline_json(dashboard_dto.model_dump_json()),
            goal_saved=request.query_params.get("goal_saved") == "1",
            practice_error=request.query_params.get("practice_error") == "1",
        )
        response = HTMLResponse(content=html)
        response.headers["Cache-Control"] = "no-store"
        return response

    def practice_context(owner_token: str | None) -> dict[str, object]:
        entries = profile_controller.read(owner_token).entries if profile_controller else ()
        gaps = [entry for entry in entries if entry.state.value == "needs_practice"]
        return {
            "adaptive_counts": {
                "strength": sum(1 for e in entries if e.state.value == "observed_strength"),
                "practice": len(gaps),
            },
            "practice_gaps": gaps,
            "criterion_type_labels": criterion_type_labels,
            "skill_labels": profile_controller.skill_labels() if gaps and profile_controller else {},
        }

    @router.get("/interview", response_class=HTMLResponse)
    def interview_intro_page(request: Request) -> HTMLResponse:
        return HTMLResponse(interview_intro_template.render(
            demo_mode_label=controller.demo_mode_label,
            **practice_context(request.cookies.get(OWNER_COOKIE_NAME)),
            **history_context(request, recent_only=True),
        ))

    @router.get("/history", response_class=HTMLResponse)
    def history_page(request: Request) -> HTMLResponse:
        return HTMLResponse(history_template.render(
            demo_mode_label=controller.demo_mode_label,
            **history_context(request, recent_only=False),
        ))

    @router.get("/profile", response_class=HTMLResponse)
    def profile_page(request: Request) -> HTMLResponse:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        if profile_controller is None:
            from source.Control.schemas import CompetencyProfileResponseDTO

            profile_dto = CompetencyProfileResponseDTO(
                message="Hồ sơ năng lực chưa được cấu hình."
            )
            labels: dict[str, str] = {}
        else:
            profile_dto = profile_controller.read(owner_token)
            labels = profile_controller.skill_labels()

        grouped: dict[str, list[object]] = {}
        for entry in profile_dto.entries:
            grouped.setdefault(str(entry.skill_id), []).append(entry)
        grouped_entries = [
            {
                "skill_id": skill_id,
                "skill_label": labels.get(skill_id, skill_id),
                "entries": entries,
            }
            for skill_id, entries in grouped.items()
        ]
        counts = {
            "strength": sum(1 for e in profile_dto.entries if e.state.value == "observed_strength"),
            "practice": sum(1 for e in profile_dto.entries if e.state.value == "needs_practice"),
            "unresolved": sum(1 for e in profile_dto.entries if e.state.value == "insufficient_evidence"),
        }
        html = profile_template.render(
            demo_mode_label=controller.demo_mode_label,
            pinned_badge=badge_controller.get_pinned_badge(owner_token) if badge_controller else None,
            profile=profile_dto,
            grouped_entries=grouped_entries,
            counts=counts,
            criterion_type_labels=criterion_type_labels,
            trend_labels=trend_labels,
            confidence_labels=confidence_labels,
        )
        return HTMLResponse(content=html)

    @router.get("/badges", response_class=HTMLResponse)
    def badges_page(request: Request) -> HTMLResponse:
        if badge_controller is None:
            return HTMLResponse(
                "Trang huy hiệu chưa được cấu hình.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        badge_collection = badge_controller.read(
            request.cookies.get(OWNER_COOKIE_NAME)
        )
        return HTMLResponse(
            badges_template.render(
                demo_mode_label=controller.demo_mode_label,
                badge_collection=badge_collection,
                earned_date_labels={
                    b.definition.id: tuple(
                        dt.astimezone(VIETNAM_TZ).strftime("%d/%m/%Y") if dt else None
                        for dt in b.level_dates
                    )
                    for b in badge_collection.badges
                },
                # Keep previously awarded milestones accessible from old notifications.
                badges=[
                    badge for badge in badge_collection.badges
                    if badge.definition.id != "learning-milestone" or badge.is_earned
                ],
            )
        )

    def _resolve_account_display_name(request: Request, owner_token: str | None) -> str:
        resolved_auth = auth_controller or getattr(
            getattr(request.app.state, "container", None), "auth_controller", None
        )
        if resolved_auth is None or not owner_token:
            return ""
        account = resolved_auth.account_for_owner_token(owner_token)
        if account is None:
            return ""
        return (account.display_name or account.email.split("@", 1)[0]).strip()

    def _resolve_candidate_profile(request: Request, owner_token: str | None):
        resolved_auth = auth_controller or getattr(
            getattr(request.app.state, "container", None), "auth_controller", None
        )
        if resolved_auth is None or not owner_token:
            return None
        account = resolved_auth.account_for_owner_token(owner_token)
        if account is None:
            return None
        return resolved_auth.candidate_profile(account.account_id)

    def _load_owned_jd_setup_context(
        raw_jd_id: str | None, owner_token: str | None
    ) -> tuple[str, dict[str, object] | None]:
        clean_id = (raw_jd_id or "").strip()
        if not clean_id or job_analysis_controller is None:
            return "", None
        try:
            detail = _get_jd_detail_localized(
                job_analysis_controller,
                clean_id,
                owner_token=owner_token,
                preferred_language=get_current_lang(),
            )
        except ApiControllerError:
            return "", None
        return detail.analysis_id, _extract_jd_setup_context(detail)

    @router.get("/setup", response_class=HTMLResponse)
    def setup_page(
        request: Request,
        mode: str | None = Query(None),
        track: str | None = Query(None),
        level: str | None = Query(None),
        jd_analysis_id: str | None = Query(None),
    ) -> HTMLResponse:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        account_id = getattr(request.state, "account_id", None)
        goal = goal_controller.read(account_id) if goal_controller and account_id else None
        cand_profile = None if goal else _resolve_candidate_profile(request, owner_token)
        defaults = goal or PracticeGoalController.profile_defaults(cand_profile)
        resolved_jd_id, jd_context = _load_owned_jd_setup_context(jd_analysis_id, owner_token)

        is_diagnostic = mode == "diagnostic"
        jd_level_label: str | None = None

        if jd_context is not None and not is_diagnostic:
            chosen_track = str(jd_context["recommended_track"])
            chosen_level, jd_level_label = _resolve_jd_level(
                str(jd_context["display_title"]),
                str(jd_context["detected_seniority"]),
            )
        else:
            if track in ("java_backend", "python_backend"):
                chosen_track = track
            elif jd_context is not None:
                chosen_track = str(jd_context["recommended_track"])
            else:
                chosen_track = defaults.track

            if level in ("intern", "fresher", "intern_fresher"):
                chosen_level = level
            elif jd_context is not None:
                chosen_level, jd_level_label = _resolve_jd_level(
                    str(jd_context["display_title"]),
                    str(jd_context["detected_seniority"]),
                )
            elif goal or (cand_profile and cand_profile.career_stage):
                chosen_level = defaults.level
            else:
                chosen_level = "intern_fresher"

        html = setup_template.render(
            demo_mode_label=controller.demo_mode_label,
            selected_role="backend_developer",
            selected_track=chosen_track,
            selected_level=chosen_level,
            selected_language=get_current_lang(),
            selected_timing="after_session",
            jd_analysis_id=resolved_jd_id,
            jd_context=jd_context,
            jd_level_label=jd_level_label,
            field_errors={},
            is_diagnostic=is_diagnostic,
            **practice_context(owner_token),
        )
        return HTMLResponse(content=html)

    @router.post("/setup", response_model=None)
    async def submit_setup_page(request: Request) -> Response:
        body = await _read_setup_body_with_limit(request)
        if body is None:
            return _setup_payload_too_large(controller)
        try:
            parsed = parse_qs(
                body.decode("utf-8", errors="replace"),
                keep_blank_values=True,
                max_num_fields=MAX_SETUP_FORM_FIELDS,
            )
        except ValueError:
            return _setup_payload_too_large(controller)
        role = _first_form_value(parsed, "role", "backend_developer")
        track = _first_form_value(parsed, "track", "python_backend")
        raw_level = _first_form_value(parsed, "level", "intern_fresher")
        language = _first_form_value(parsed, "language", "vi")
        evaluation_timing = _first_form_value(parsed, "evaluation_timing", "after_session")
        session_kind = _first_form_value(parsed, "session_kind", "standard")
        jd_analysis_id = _first_form_value(parsed, "jd_analysis_id", "")
        excluded_jd_topic_ids = tuple(
            dict.fromkeys(
                part.strip()
                for val in parsed.get("excluded_jd_topic_ids", [])
                for part in val.split(",")
                if part and part.strip()
            )
        )

        effective_level = raw_level
        if raw_level in ("intern", "fresher") and not _supports_split_session_levels():
            effective_level = "intern_fresher"

        token, created_new = ensure_owner_cookie_token(
            request.cookies.get(OWNER_COOKIE_NAME)
        )
        form_kwargs: dict[str, object] = {
            "role": role,
            "level": effective_level,
            "language": language,
            "owner_token": token,
            "evaluation_timing": evaluation_timing,
        }
        try:
            sig_params = inspect.signature(controller.create_session_from_form).parameters
            accepts_var_kw = any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig_params.values()
            )
        except (TypeError, ValueError):
            sig_params = {}
            accepts_var_kw = False
        if "track" in sig_params or accepts_var_kw:
            form_kwargs["track"] = track
        if "session_kind" in sig_params or accepts_var_kw:
            form_kwargs["session_kind"] = session_kind
        if session_kind == "diagnostic" and ("target_question_count" in sig_params or accepts_var_kw):
            form_kwargs["target_question_count"] = 6
        if jd_analysis_id and ("jd_analysis_id" in sig_params or accepts_var_kw):
            form_kwargs["jd_analysis_id"] = jd_analysis_id
        if excluded_jd_topic_ids and ("excluded_jd_topic_ids" in sig_params or accepts_var_kw):
            form_kwargs["excluded_jd_topic_ids"] = excluded_jd_topic_ids

        try:
            created = await run_in_threadpool(
                controller.create_session_from_form,
                **form_kwargs,
            )
        except ApiControllerError as error:
            _, err_jd_context = _load_owned_jd_setup_context(jd_analysis_id, token)
            err_jd_level_label = (
                _resolve_jd_level(
                    str(err_jd_context["display_title"]),
                    str(err_jd_context["detected_seniority"]),
                )[1]
                if err_jd_context is not None
                else None
            )
            html = setup_template.render(
                demo_mode_label=controller.demo_mode_label,
                selected_role=role,
                selected_track=track,
                selected_level=raw_level,
                selected_language=language,
                selected_timing=evaluation_timing,
                jd_analysis_id=jd_analysis_id,
                jd_context=err_jd_context,
                jd_level_label=err_jd_level_label,
                is_diagnostic=(session_kind == "diagnostic"),
                field_errors=error.payload.field_errors,
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
                **practice_context(token),
            )
            return HTMLResponse(content=html, status_code=error.status_code)

        redirect = RedirectResponse(
            url=f"/sessions/{created.session_id}",
            status_code=status.HTTP_303_SEE_OTHER,
        )
        apply_owner_cookie(redirect, token)
        return redirect

    def _get_owned_session_page_data(
        session_id: str,
        request: Request,
    ):
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            session_dto = controller.get_session(
                SessionId(session_id),
                owner_token=owner_token,
            )
        except ApiControllerError as error:
            html = interview_intro_template.render(
                demo_mode_label=controller.demo_mode_label,
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
                **history_context(request, recent_only=True),
            )
            return None, HTMLResponse(content=html, status_code=error.status_code)

        return session_dto, None

    def _render_workspace(session: SessionViewDTO, **context: object) -> str:
        # Older one-question sessions may have been migrated with kind `standard`.
        is_practice = (
            session.session_kind == SessionKind.PRACTICE_SINGLE
            or session.session_id.startswith("session.practice.")
            or session.progress.total_questions == 1
        )
        question_language = get_current_lang() if is_practice else session.language
        return workspace_template.render(
            demo_mode_label=controller.demo_mode_label,
            session=session,
            workspace_question=present(session.current_question, question_language),
            question_language=question_language,
            is_practice=is_practice,
            **context,
        )

    @router.get("/sessions/{session_id}", response_class=HTMLResponse)
    def session_workspace_page(session_id: str, request: Request) -> HTMLResponse:
        session_dto, error_response = _get_owned_session_page_data(session_id, request)
        if error_response is not None:
            return error_response
        if _session_can_open_results(session_dto) and _session_state_value(session_dto) != "expired":
            return RedirectResponse(url=f"/sessions/{session_id}/summary", status_code=303)
        if session_dto.progress.answered_count >= session_dto.progress.total_questions:
            return RedirectResponse(url=f"/sessions/{session_id}/summary", status_code=303)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        timing = controller.get_session_timing(SessionId(session_id), owner_token=owner_token)
        html = _render_workspace(
            session_dto,
            session_started_at=timing.started_at.isoformat() if timing and timing.started_at else "",
            session_elapsed_seconds=(
                timing.elapsed_seconds
                if timing is not None
                else int(getattr(session_dto, "elapsed_seconds", 0) or 0)
            ),
            submission_id=token_urlsafe(16),
            answer_text=session_dto.current_draft or "",
        )
        return HTMLResponse(content=html)

    @router.post("/sessions/{session_id}/answers", response_model=None)
    async def submit_answer_page(session_id: str, request: Request) -> Response:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        body = await _read_body_with_limit(request, max_bytes=MAX_ANSWER_FORM_BODY_BYTES)
        parsed: dict[str, list[str]] | None = None
        if body is not None:
            try:
                parsed = parse_qs(
                    body.decode("utf-8", errors="replace"),
                    keep_blank_values=True,
                    max_num_fields=MAX_ANSWER_FORM_FIELDS,
                )
            except ValueError:
                parsed = None
        if parsed is None:
            session_dto, error_response = await run_in_threadpool(
                _get_owned_session_page_data, session_id, request
            )
            if error_response is not None:
                return error_response
            html = _render_workspace(
                session_dto,
                submission_id=token_urlsafe(16),
                answer_text=session_dto.current_draft or "",
                error_message="Yêu cầu gửi câu trả lời quá lớn hoặc có quá nhiều trường.",
                recovery_action="Vui lòng rút gọn nội dung (tối đa 20.000 ký tự) rồi gửi lại.",
            )
            return HTMLResponse(content=html, status_code=status.HTTP_413_CONTENT_TOO_LARGE)

        question_id = _first_form_value(parsed, "question_id", "")
        question_version = _first_form_value(parsed, "question_version", "")
        submission_id = _first_form_value(parsed, "client_submission_id", "")
        raw_text = parsed.get("text", [""])[0]
        raw_code = parsed.get("code_text", [""])[0]
        raw_code_lang = _first_form_value(parsed, "code_language", "").strip()
        if raw_code.strip():
            fence_lang = raw_code_lang or ""
            code_block = f"```{fence_lang}\n{raw_code.rstrip()}\n```"
            answer_text = f"{raw_text.rstrip()}\n\n{code_block}" if raw_text.strip() else code_block
        else:
            answer_text = raw_text
        action = _first_form_value(parsed, "action", "")
        elapsed_seconds = _parse_optional_elapsed(_first_form_value(parsed, "elapsed_seconds", ""))
        if action in ("save_exit", "continue_saved"):
            session_dto, error_response = await run_in_threadpool(_get_owned_session_page_data, session_id, request)
            if error_response is not None:
                return error_response
            if session_dto.current_answer:
                if action == "save_exit":
                    if elapsed_seconds is not None:
                        await run_in_threadpool(
                            controller.record_elapsed,
                            SessionId(session_id),
                            RecordSessionElapsedRequest(elapsed_seconds=elapsed_seconds),
                            owner_token=owner_token,
                        )
                    return RedirectResponse(url="/interview", status_code=303)
                current = await run_in_threadpool(
                    controller.next_question, SessionId(session_id),
                    NextQuestionRequest(
                        from_question_index=session_dto.progress.current_index,
                        elapsed_seconds=elapsed_seconds,
                    ), owner_token=owner_token,
                )
                suffix = "/summary" if current.progress.answered_count == current.progress.total_questions else ""
                return RedirectResponse(url=f"/sessions/{session_id}{suffix}", status_code=303)
        if action == "save_exit":
            try:
                await run_in_threadpool(
                    controller.save_draft, SessionId(session_id),
                    SaveDraftRequest(
                        question_id=question_id,
                        question_version=int(question_version),
                        text=answer_text,
                        keep_in_history=True,
                        elapsed_seconds=elapsed_seconds,
                    ),
                    owner_token=owner_token,
                )
                return RedirectResponse(url="/interview", status_code=status.HTTP_303_SEE_OTHER)
            except (ApiControllerError, ValidationError, ValueError) as error:
                session_dto, error_response = await run_in_threadpool(_get_owned_session_page_data, session_id, request)
                if error_response is not None:
                    return error_response
                html = _render_workspace(
                    session_dto,
                    session_elapsed_seconds=elapsed_seconds if elapsed_seconds is not None else int(getattr(session_dto, "elapsed_seconds", 0) or 0),
                    submission_id=submission_id or token_urlsafe(16), answer_text=answer_text,
                    error_message="Chưa lưu được bản nháp.",
                    recovery_action="Nội dung vẫn ở ô trả lời; hãy thử lại.",
                )
                return HTMLResponse(content=html, status_code=error.status_code if isinstance(error, ApiControllerError) else 422)
        try:
            payload = SubmitAnswerRequest(
                question_id=question_id,
                question_version=int(question_version),
                client_submission_id=submission_id,
                text=answer_text,
                elapsed_seconds=elapsed_seconds,
            )
            saved = await run_in_threadpool(
                controller.submit_answer,
                SessionId(session_id),
                payload,
                owner_token=owner_token,
            )
        except (ApiControllerError, ValidationError, ValueError) as error:
            session_dto, error_response = await run_in_threadpool(
                _get_owned_session_page_data, session_id, request
            )
            if error_response is not None:
                return error_response
            if isinstance(error, ApiControllerError):
                message = error.payload.message
                recovery = error.payload.recovery_action
                code = error.status_code
            else:
                message = "Câu trả lời chưa hợp lệ (không được để trống và tối đa 20.000 ký tự)."
                recovery = "Giữ nguyên bản nháp tại ô nhập và chỉnh sửa nội dung trước khi gửi lại."
                code = status.HTTP_422_UNPROCESSABLE_CONTENT
            html = _render_workspace(
                session_dto,
                submission_id=submission_id or token_urlsafe(16),
                answer_text=answer_text,
                error_message=message,
                recovery_action=recovery,
            )
            return HTMLResponse(content=html, status_code=code)

        current = await run_in_threadpool(controller.get_session, SessionId(session_id), owner_token=owner_token)
        if current.current_answer and current.current_answer.answer_id == saved.answer.answer_id:
            current = await run_in_threadpool(
                controller.next_question, SessionId(session_id),
                NextQuestionRequest(from_question_index=current.progress.current_index), owner_token=owner_token,
            )
        destination = "summary" if current.progress.answered_count == current.progress.total_questions else ""
        return RedirectResponse(url=f"/sessions/{session_id}" + (f"/{destination}" if destination else ""), status_code=303)

    @router.get("/sessions/{session_id}/answers/{answer_id}/result", response_model=None)
    def evaluation_result_page(
        session_id: str, answer_id: str, request: Request, revision: int = Query(default=1, ge=1),
    ) -> HTMLResponse:
        session_dto, error_response = _get_owned_session_page_data(session_id, request)
        if error_response is not None:
            return error_response
        if not _session_can_open_results(session_dto):
            return RedirectResponse(url=f"/sessions/{session_id}", status_code=303)
        if evaluation_controller is None:
            return HTMLResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            report = evaluation_controller.read(
                SessionId(session_id),
                AnswerRevisionRef(AnswerId(answer_id), revision),
                request.cookies.get(OWNER_COOKIE_NAME),
            )
        except ApiControllerError as error:
            html = result_template.render(
                demo_mode_label=controller.demo_mode_label,
                session_id=session_id,
                answer_id=answer_id,
                revision=revision,
                report=None,
                rows=(),
                can_retry=error.payload.retryable,
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
            )
            return HTMLResponse(content=html, status_code=error.status_code)
        rows = tuple(zip(report.result.criterion_checks, report.feedback_items, strict=True))
        html = result_template.render(
            demo_mode_label=controller.demo_mode_label,
            session_id=session_id,
            answer_id=answer_id,
            revision=revision,
            report=report,
            rows=rows,
        )
        return HTMLResponse(content=html)

    @router.post("/sessions/{session_id}/answers/{answer_id}/evaluate", response_model=None)
    def retry_evaluation_page(
        session_id: str, answer_id: str, request: Request, revision: int = Query(default=1, ge=1),
    ) -> Response:
        session_dto, error_response = _get_owned_session_page_data(session_id, request)
        if error_response is not None:
            return error_response
        if not _session_can_open_results(session_dto):
            return RedirectResponse(url=f"/sessions/{session_id}", status_code=303)
        if evaluation_controller is None:
            return HTMLResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            evaluation_controller.evaluate(
                SessionId(session_id),
                AnswerRevisionRef(AnswerId(answer_id), revision),
                request.cookies.get(OWNER_COOKIE_NAME),
            )
        except ApiControllerError as error:
            html = result_template.render(
                demo_mode_label=controller.demo_mode_label,
                session_id=session_id,
                answer_id=answer_id,
                revision=revision,
                report=None,
                rows=(),
                can_retry=error.payload.retryable,
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
            )
            return HTMLResponse(content=html, status_code=error.status_code)
        return RedirectResponse(
            url=f"/sessions/{session_id}/answers/{answer_id}/result?revision={revision}",
            status_code=status.HTTP_303_SEE_OTHER,
        )
    @router.get("/sessions/{session_id}/review", response_class=HTMLResponse)
    def answer_review_page(session_id: str, request: Request) -> HTMLResponse:
        session_dto, error_response = _get_owned_session_page_data(session_id, request)
        if error_response is not None:
            return error_response
        if not _session_can_open_results(session_dto):
            return RedirectResponse(url=f"/sessions/{session_id}", status_code=303)
        answer_id = request.query_params.get("answer_id")
        answer_revision = request.query_params.get("revision")
        current_answer = session_dto.current_answer
        if current_answer is not None:
            if not answer_id:
                answer_id = str(current_answer.answer_id)
            if not answer_revision and answer_id == str(current_answer.answer_id):
                answer_revision = str(current_answer.revision)
        html = answer_review_template.render(
            demo_mode_label=controller.demo_mode_label,
            session=session_dto,
            answer_id=answer_id,
            answer_revision=answer_revision,
        )
        return HTMLResponse(content=html)

    @router.get("/sessions/{session_id}/summary", response_class=HTMLResponse)
    def session_summary_page(session_id: str, request: Request) -> HTMLResponse:
        session_dto, error_response = _get_owned_session_page_data(session_id, request)
        if error_response is not None:
            return error_response
        if not _session_can_open_results(session_dto):
            return RedirectResponse(url=f"/sessions/{session_id}", status_code=303)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        timing = controller.get_session_timing(
            SessionId(session_id),
            owner_token=owner_token,
        )
        html = summary_template.render(
            demo_mode_label=controller.demo_mode_label,
            today_streak_days=(
                badge_controller.today_streak_for_session(owner_token, session_dto.session_id)
                if badge_controller else None
            ),
            session=session_dto,
            session_display=_format_session_display(
                session_dto,
                timing=timing,
            ),
        )
        return HTMLResponse(content=html)

    @router.get("/sessions/{session_id}/exercises", response_class=HTMLResponse)
    def session_exercises_page(session_id: str, request: Request) -> HTMLResponse:
        session_dto, error_response = _get_owned_session_page_data(session_id, request)
        if error_response is not None:
            return error_response
        if not _session_can_open_results(session_dto):
            return RedirectResponse(url=f"/sessions/{session_id}", status_code=303)
        html = exercise_template.render(
            demo_mode_label=controller.demo_mode_label,
            session=session_dto,
            exercise_id=request.query_params.get("exercise_id"),
            skill_id=request.query_params.get("skill_id"),
        )
        return HTMLResponse(content=html)

    @router.get("/jd", response_class=HTMLResponse)
    def jd_index_page(request: Request) -> HTMLResponse:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        history = (
            _list_jd_history_localized(
                job_analysis_controller,
                owner_token=owner_token,
                preferred_language=get_current_lang(),
            )
            if job_analysis_controller is not None
            else ()
        )
        html = jd_template.render(
            demo_mode_label=controller.demo_mode_label,
            history=history,
            detail=None,
            highlighted_segments=(),
            form_values={},
        )
        return HTMLResponse(content=html)

    @router.post("/jd", response_model=None)
    async def submit_jd_page(request: Request) -> Response:
        if job_analysis_controller is None:
            return HTMLResponse("Tính năng phân tích JD chưa được cấu hình.", status_code=503)
        body = await _read_body_with_limit(request, max_bytes=MAX_JD_FORM_BODY_BYTES)
        if body is None:
            html = jd_template.render(
                demo_mode_label=controller.demo_mode_label,
                history=_list_jd_history_localized(
                    job_analysis_controller,
                    owner_token=request.cookies.get(OWNER_COOKIE_NAME),
                    preferred_language=get_current_lang(),
                ),
                detail=None,
                highlighted_segments=(),
                form_values={},
                error_message="Nội dung JD gửi lên vượt quá giới hạn dung lượng.",
                recovery_action="Hãy rút gọn văn bản JD xuống dưới 30.000 ký tự và thử lại.",
            )
            return HTMLResponse(content=html, status_code=status.HTTP_413_CONTENT_TOO_LARGE)
        parsed = parse_qs(
            body.decode("utf-8", errors="replace"),
            keep_blank_values=True,
            max_num_fields=12,
        )
        form_values = {
            "raw_text": _first_form_value(parsed, "raw_text", ""),
            "title": _first_form_value(parsed, "title", ""),
            "company": _first_form_value(parsed, "company", ""),
            "source_url": _first_form_value(parsed, "source_url", ""),
            "published_at": _first_form_value(parsed, "published_at", ""),
        }
        token, created_new = ensure_owner_cookie_token(request.cookies.get(OWNER_COOKIE_NAME))
        try:
            payload = CreateJobAnalysisRequest(
                raw_text=form_values["raw_text"],
                title=form_values["title"] or None,
                company=form_values["company"] or None,
                source_url=form_values["source_url"] or None,
                published_at=form_values["published_at"] or None,
                preferred_language="en" if get_current_lang() == "en" else "vi",
            )
            created = await run_in_threadpool(
                job_analysis_controller.create, payload, owner_token=token
            )
        except (ValidationError, ApiControllerError) as error:
            msg = (
                error.payload.message
                if isinstance(error, ApiControllerError)
                else "Vui lòng nhập nội dung mô tả công việc hợp lệ trước khi phân tích."
            )
            html = jd_template.render(
                demo_mode_label=controller.demo_mode_label,
                history=_list_jd_history_localized(
                    job_analysis_controller,
                    owner_token=token,
                    preferred_language=get_current_lang(),
                ),
                detail=None,
                highlighted_segments=(),
                form_values=form_values,
                error_message=msg,
                recovery_action="Kiểm tra lại nội dung JD hoặc đường dẫn nguồn rồi gửi lại.",
            )
            resp = HTMLResponse(content=html, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)
            if created_new:
                apply_owner_cookie(resp, token)
            return resp
        redirect = RedirectResponse(
            url=f"/jd/{created.analysis_id}", status_code=status.HTTP_303_SEE_OTHER
        )
        if created_new:
            apply_owner_cookie(redirect, token)
        return redirect

    @router.get("/jd/{analysis_id}", response_class=HTMLResponse)
    def jd_detail_page(analysis_id: str, request: Request) -> HTMLResponse:
        if job_analysis_controller is None:
            return HTMLResponse("Tính năng phân tích JD chưa được cấu hình.", status_code=503)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        history = _list_jd_history_localized(
            job_analysis_controller,
            owner_token=owner_token,
            preferred_language=get_current_lang(),
        )
        try:
            detail = _get_jd_detail_localized(
                job_analysis_controller,
                analysis_id,
                owner_token=owner_token,
                preferred_language=get_current_lang(),
            )
        except ApiControllerError as error:
            html = jd_template.render(
                demo_mode_label=controller.demo_mode_label,
                history=history,
                detail=None,
                highlighted_segments=(),
                form_values={},
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
            )
            return HTMLResponse(content=html, status_code=error.status_code)
        total_out_count, synced_summary_note = _compute_jd_out_of_scope_summary(detail)
        html = jd_template.render(
            demo_mode_label=controller.demo_mode_label,
            history=history,
            detail=detail,
            jd_has_grounded_tiers=job_analysis_controller.has_grounded_requirement_tiers(
                detail.raw_text or ""
            ),
            jd_summary_note=present(synced_summary_note, get_current_lang()),
            jd_total_out_count=total_out_count,
            highlighted_segments=_build_jd_highlight_segments(detail),
            form_values={},
        )
        return HTMLResponse(content=html)

    def _safe_inline_json(raw_json: str) -> str:
        return (
            raw_json.replace("&", "\\u0026")
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029")
        )

    @router.get("/replays", response_class=HTMLResponse)
    def replays_index_page(request: Request) -> HTMLResponse:
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        hub = (
            decision_replay_controller.get_hub(
                owner_token=owner_token,
                language=get_current_lang(),
            )
            if decision_replay_controller is not None
            else None
        )
        html = replay_template.render(
            demo_mode_label=controller.demo_mode_label,
            eligible_answers=hub.eligible_answers if hub else (),
            cases=hub.cases if hub else (),
            recent_runs=hub.recent_runs if hub else (),
            active_run=None,
            initial_run_json="",
        )
        return HTMLResponse(content=html)

    @router.post("/replays/cases/{question_id}/start", response_model=None)
    @router.post("/replays/{question_id}/start", response_model=None)
    async def start_replay_page(question_id: str, request: Request) -> Response:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        token, created_new = ensure_owner_cookie_token(request.cookies.get(OWNER_COOKIE_NAME))
        try:
            run = await run_in_threadpool(
                decision_replay_controller.start_standalone_run,
                question_id,
                owner_token=token,
                async_generate=True,
            )
        except ApiControllerError as error:
            hub = decision_replay_controller.get_hub(
                owner_token=token,
                language=get_current_lang(),
            )
            html = replay_template.render(
                demo_mode_label=controller.demo_mode_label,
                eligible_answers=hub.eligible_answers,
                cases=hub.cases,
                recent_runs=hub.recent_runs,
                active_run=None,
                initial_run_json="",
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
            )
            return HTMLResponse(content=html, status_code=error.status_code)
        redirect = RedirectResponse(
            url=f"/replays/runs/{run.run_id}", status_code=status.HTTP_303_SEE_OTHER
        )
        if created_new:
            apply_owner_cookie(redirect, token)
        return redirect

    @router.get("/replays/runs/{run_id}", response_class=HTMLResponse)
    def replay_run_page(run_id: str, request: Request) -> HTMLResponse:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            active_run = decision_replay_controller.get_run(run_id, owner_token=owner_token)
        except ApiControllerError as error:
            hub = decision_replay_controller.get_hub(
                owner_token=owner_token,
                language=get_current_lang(),
            )
            html = replay_template.render(
                demo_mode_label=controller.demo_mode_label,
                eligible_answers=hub.eligible_answers,
                cases=hub.cases,
                recent_runs=hub.recent_runs,
                active_run=None,
                initial_run_json="",
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
            )
            return HTMLResponse(content=html, status_code=error.status_code)
        html = replay_template.render(
            demo_mode_label=controller.demo_mode_label,
            eligible_answers=(),
            cases=(),
            recent_runs=(),
            active_run=active_run,
            initial_run_json=_safe_inline_json(active_run.model_dump_json()),
        )
        return HTMLResponse(content=html)

    @router.post("/sessions/{session_id}/answers/{answer_id}/replay/start", response_model=None)
    async def start_answer_replay_page(
        session_id: str,
        answer_id: str,
        request: Request,
        revision: int = Query(default=1, ge=1),
        reuse_existing: int = Query(default=1),
    ) -> Response:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            run = await run_in_threadpool(
                decision_replay_controller.start_run_for_answer,
                SessionId(session_id),
                AnswerRevisionRef(AnswerId(answer_id), revision),
                owner_token=owner_token,
                reuse_existing=bool(reuse_existing),
                async_generate=True,
            )
        except ApiControllerError as error:
            hub = decision_replay_controller.get_hub(
                owner_token=owner_token,
                language=get_current_lang(),
            )
            html = replay_template.render(
                demo_mode_label=controller.demo_mode_label,
                eligible_answers=hub.eligible_answers,
                cases=hub.cases,
                recent_runs=hub.recent_runs,
                active_run=None,
                initial_run_json="",
                error_message=error.payload.message,
                recovery_action=error.payload.recovery_action,
            )
            return HTMLResponse(content=html, status_code=error.status_code)
        return RedirectResponse(
            url=f"/replays/runs/{run.run_id}", status_code=status.HTTP_303_SEE_OTHER
        )

    @router.post("/replays/runs/{run_id}/rewind", response_model=None)
    async def rewind_replay_page(run_id: str, request: Request) -> Response:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        body = await _read_body_with_limit(request, max_bytes=MAX_SETUP_FORM_BODY_BYTES)
        if body is None:
            return HTMLResponse("Yêu cầu quá lớn.", status_code=status.HTTP_413_CONTENT_TOO_LARGE)
        parsed = parse_qs(
            body.decode("utf-8", errors="replace"),
            keep_blank_values=True,
            max_num_fields=8,
        )
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            node_id = _first_form_value(parsed, "node_id", "") or _first_form_value(parsed, "checkpoint_id", "")
            payload = RewindReplayRequest(node_id=node_id)
            await run_in_threadpool(
                decision_replay_controller.rewind, run_id, payload, owner_token=owner_token
            )
        except (ValidationError, ApiControllerError) as error:
            msg = (
                error.payload.message
                if isinstance(error, ApiControllerError)
                else "Điểm rẽ tua lại không hợp lệ."
            )
            code = error.status_code if isinstance(error, ApiControllerError) else 422
            try:
                active_run = decision_replay_controller.get_run(run_id, owner_token=owner_token)
            except ApiControllerError:
                active_run = None
            hub = decision_replay_controller.get_hub(owner_token=owner_token, language=get_current_lang()) if active_run is None else None
            html = replay_template.render(
                demo_mode_label=controller.demo_mode_label,
                eligible_answers=hub.eligible_answers if hub else (),
                cases=hub.cases if hub else (),
                recent_runs=hub.recent_runs if hub else (),
                active_run=active_run,
                initial_run_json=_safe_inline_json(active_run.model_dump_json()) if active_run else "",
                error_message=msg,
            )
            return HTMLResponse(content=html, status_code=code)
        return RedirectResponse(
            url=f"/replays/runs/{run_id}", status_code=status.HTTP_303_SEE_OTHER
        )

    @router.post("/replays/runs/{run_id}/choose", response_model=None)
    async def choose_replay_option_page(run_id: str, request: Request) -> Response:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        body = await _read_body_with_limit(request, max_bytes=MAX_SETUP_FORM_BODY_BYTES)
        if body is None:
            return HTMLResponse("Yêu cầu quá lớn.", status_code=status.HTTP_413_CONTENT_TOO_LARGE)
        parsed = parse_qs(
            body.decode("utf-8", errors="replace"),
            keep_blank_values=True,
            max_num_fields=8,
        )
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            node_id = _first_form_value(parsed, "node_id", "") or _first_form_value(parsed, "checkpoint_id", "")
            payload = ChooseReplayOptionRequest(
                node_id=node_id,
                option_id=_first_form_value(parsed, "option_id", ""),
            )
            await run_in_threadpool(
                decision_replay_controller.choose, run_id, payload, owner_token=owner_token
            )
        except (ValidationError, ApiControllerError) as error:
            msg = (
                error.payload.message
                if isinstance(error, ApiControllerError)
                else "Lựa chọn gửi lên không hợp lệ."
            )
            code = error.status_code if isinstance(error, ApiControllerError) else 422
            try:
                active_run = decision_replay_controller.get_run(run_id, owner_token=owner_token)
            except ApiControllerError:
                active_run = None
            hub = decision_replay_controller.get_hub(owner_token=owner_token, language=get_current_lang()) if active_run is None else None
            html = replay_template.render(
                demo_mode_label=controller.demo_mode_label,
                eligible_answers=hub.eligible_answers if hub else (),
                cases=hub.cases if hub else (),
                recent_runs=hub.recent_runs if hub else (),
                active_run=active_run,
                initial_run_json=_safe_inline_json(active_run.model_dump_json()) if active_run else "",
                error_message=msg,
            )
            return HTMLResponse(content=html, status_code=code)
        return RedirectResponse(
            url=f"/replays/runs/{run_id}", status_code=status.HTTP_303_SEE_OTHER
        )

    @router.post("/replays/runs/{run_id}/select", response_model=None)
    async def select_replay_node_page(run_id: str, request: Request) -> Response:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        body = await _read_body_with_limit(request, max_bytes=MAX_SETUP_FORM_BODY_BYTES)
        if body is None:
            return HTMLResponse("Yêu cầu quá lớn.", status_code=status.HTTP_413_CONTENT_TOO_LARGE)
        parsed = parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True, max_num_fields=8)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            payload = SelectReplayNodeRequest(node_id=_first_form_value(parsed, "node_id", ""))
            await run_in_threadpool(
                decision_replay_controller.select_node, run_id, payload, owner_token=owner_token
            )
        except (ValidationError, ApiControllerError):
            pass
        return RedirectResponse(url=f"/replays/runs/{run_id}", status_code=status.HTTP_303_SEE_OTHER)

    @router.post("/replays/runs/{run_id}/custom-branch", response_model=None)
    async def custom_replay_branch_page(run_id: str, request: Request) -> Response:
        if decision_replay_controller is None:
            return HTMLResponse("Decision Replay chưa được cấu hình.", status_code=503)
        body = await _read_body_with_limit(request, max_bytes=MAX_SETUP_FORM_BODY_BYTES)
        if body is None:
            return HTMLResponse("Yêu cầu quá lớn.", status_code=status.HTTP_413_CONTENT_TOO_LARGE)
        parsed = parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True, max_num_fields=8)
        owner_token = request.cookies.get(OWNER_COOKIE_NAME)
        try:
            payload = CustomReplayBranchRequest(
                parent_node_id=_first_form_value(parsed, "parent_node_id", ""),
                proposal_text=_first_form_value(parsed, "proposal_text", ""),
            )
            await run_in_threadpool(
                decision_replay_controller.add_custom_branch, run_id, payload, owner_token=owner_token
            )
        except (ValidationError, ApiControllerError) as error:
            msg = (
                error.payload.message
                if isinstance(error, ApiControllerError)
                else "Phương án tự đề xuất không hợp lệ."
            )
            code = error.status_code if isinstance(error, ApiControllerError) else 422
            try:
                active_run = decision_replay_controller.get_run(run_id, owner_token=owner_token)
            except ApiControllerError:
                active_run = None
            hub = decision_replay_controller.get_hub(owner_token=owner_token, language=get_current_lang()) if active_run is None else None
            html = replay_template.render(
                demo_mode_label=controller.demo_mode_label,
                eligible_answers=hub.eligible_answers if hub else (),
                cases=hub.cases if hub else (),
                recent_runs=hub.recent_runs if hub else (),
                active_run=active_run,
                initial_run_json=_safe_inline_json(active_run.model_dump_json()) if active_run else "",
                error_message=msg,
            )
            return HTMLResponse(content=html, status_code=code)
        return RedirectResponse(url=f"/replays/runs/{run_id}", status_code=status.HTTP_303_SEE_OTHER)

    return router


__all__ = ["TEMPLATES_DIR", "build_pages_router", "create_template_environment"]
