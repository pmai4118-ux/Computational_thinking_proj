"""Accessible web pages for account registration, sign-in, and sign-out."""

from __future__ import annotations

from datetime import datetime
from functools import partial
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from fastapi import APIRouter, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from source.Control.auth_controller import (
    AccountExistsError,
    AuthController,
    AuthError,
    AuthenticationFailed,
    EmailSuggestionError,
    LoginRateLimited,
)
from source.Control.badge_controller import BadgeController
from source.Control.dashboard_controller import DashboardController
from source.Control.interview_controller import (
    OWNER_COOKIE_MAX_AGE,
    OWNER_COOKIE_NAME,
    port_owner_cookie_name,
)
from source.Model.account import Account
from source.Model.candidate_profile import CandidateProfile
from source.view.i18n import get_current_lang
from source.view.badge_pages import pinned_badge_payload
from source.view.pages import create_template_environment
from source.view.request_checks import same_origin as _same_origin

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
MAX_AUTH_BODY = 32 * 1024
PENDING_REG_COOKIE_NAME = "interview_pending_reg"
CAREER_STAGE_LABELS = {
    "intern": "Sinh viên thực tập",
    "fresher": "Mới tốt nghiệp",
    "junior": "Kỹ sư Junior",
}


def normalize_ui_next_path(path: str, query: str = "") -> str:
    """Normalize any candidate path (including POST-only and /api/* routes) to a safe GET UI page."""
    if not isinstance(path, str) or not path:
        return "/dashboard"
    raw_path = path
    raw_query = query.lstrip("?") if isinstance(query, str) else ""
    if "?" in raw_path and not raw_query:
        split = urlsplit(raw_path)
        if split.scheme or split.netloc:
            return "/dashboard"
        raw_path = split.path
        raw_query = split.query
    if (
        not raw_path.startswith("/")
        or raw_path.startswith("//")
        or "\\" in raw_path
        or "\r" in raw_path
        or "\n" in raw_path
        or "\r" in raw_query
        or "\n" in raw_query
    ):
        return "/dashboard"

    norm = raw_path.rstrip("/") or "/"

    if norm == "/learning-path":
        return "/dashboard"

    if norm == "/api" or norm.startswith("/api/"):
        if norm.startswith("/api/sessions/"):
            parts = [seg for seg in norm[len("/api/sessions/") :].split("/") if seg]
            if parts:
                sid = quote(parts[0], safe="._-")
                sub = parts[1] if len(parts) > 1 else ""
                if sub == "summary":
                    return f"/sessions/{sid}/summary"
                if sub == "exercises":
                    return f"/sessions/{sid}/exercises"
                if (
                    sub == "answers"
                    and len(parts) >= 4
                    and parts[3] in ("evaluate", "evaluations", "follow-up", "replay")
                ):
                    return f"/sessions/{sid}/review?" + urlencode({"answer_id": parts[2]})
                return f"/sessions/{sid}"
            return "/setup"
        if norm == "/api/sessions":
            return "/setup"
        if norm == "/api/questions" or norm.startswith("/api/questions/"):
            return "/question-bank"
        if norm == "/api/jd-analyses" or norm.startswith("/api/jd-analyses/"):
            return "/jd"
        if norm.startswith("/api/replays/runs/"):
            rest = norm[len("/api/replays/runs/") :].strip("/")
            run_id = rest.split("/", 1)[0] if rest else ""
            if run_id:
                return f"/replays/runs/{quote(run_id, safe='._-')}"
            return "/replays"
        if norm == "/api/replays" or norm.startswith("/api/replays/"):
            return "/replays"
        if norm == "/api/profile" or norm.startswith("/api/profile/"):
            return "/profile"
        return "/dashboard"

    if norm == "/auth" or norm.startswith("/auth/"):
        if norm == "/auth/account":
            return f"/auth/account?{raw_query}" if raw_query else "/auth/account"
        if norm.startswith("/auth/account/"):
            return "/auth/account"
        return "/dashboard"

    if norm.startswith("/notifications/"):
        return "/notifications"

    if norm == "/jd/analyze":
        return "/jd"

    if norm == "/setup/start":
        return "/setup"

    if norm.startswith("/sessions/"):
        parts = [seg for seg in norm[len("/sessions/") :].split("/") if seg]
        if len(parts) >= 4 and parts[1] == "answers":
            sid = quote(parts[0], safe="._-")
            tail = parts[3]
            if tail == "evaluate" or (len(parts) >= 5 and tail == "replay" and parts[4] == "start"):
                return f"/sessions/{sid}/review?" + urlencode({"answer_id": parts[2]})
        if len(parts) == 2 and parts[1] in ("answers", "end", "next", "draft"):
            sid = quote(parts[0], safe="._-")
            return f"/sessions/{sid}"

    if norm.startswith("/replays/"):
        parts = [seg for seg in norm[len("/replays/") :].split("/") if seg]
        if (len(parts) == 2 and parts[1] == "start") or (
            len(parts) == 3 and parts[0] == "cases" and parts[2] == "start"
        ):
            return "/replays"
        if len(parts) >= 3 and parts[0] == "runs":
            rid = quote(parts[1], safe="._-")
            return f"/replays/runs/{rid}"

    return f"{raw_path}?{raw_query}" if raw_query else raw_path


def _safe_next(value: str | None, default: str = "/auth/account") -> str:
    if (
        not value
        or not isinstance(value, str)
        or not value.startswith("/")
        or value.startswith("//")
        or "\\" in value
        or "\r" in value
        or "\n" in value
    ):
        return default
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return default
    return normalize_ui_next_path(parsed.path, parsed.query)


async def _form(request: Request) -> dict[str, str]:
    body = await request.body()
    if len(body) > MAX_AUTH_BODY:
        raise AuthError("Biểu mẫu quá lớn. Hãy tải lại trang và thử lại.")
    try:
        parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True, max_num_fields=12)
    except (UnicodeDecodeError, ValueError) as error:
        raise AuthError("Biểu mẫu chưa hợp lệ. Hãy tải lại trang và thử lại.") from error
    return {key: values[0] for key, values in parsed.items() if values}


def _set_owner_cookie(response: Response, request: Request, token: str) -> None:
    response.headers["Cache-Control"] = "private, no-store"
    response.set_cookie(
        OWNER_COOKIE_NAME,
        token,
        max_age=OWNER_COOKIE_MAX_AGE,
        path="/",
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="lax",
    )


def _set_pending_cookie(
    response: Response, request: Request, token: str, *, max_age: int
) -> None:
    response.headers["Cache-Control"] = "private, no-store"
    response.set_cookie(
        PENDING_REG_COOKIE_NAME,
        token,
        max_age=max_age,
        path="/auth",
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="lax",
    )


def _clear_pending_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        PENDING_REG_COOKIE_NAME,
        path="/auth",
        secure=request.url.scheme == "https",
        httponly=True,
        samesite="lax",
    )


def _account_response(
    request: Request,
    controller: AuthController,
    account: Account,
    *,
    dashboard_controller: DashboardController | None = None,
    badge_controller: BadgeController | None = None,
    profile: CandidateProfile | None = None,
    profile_values: dict[str, str] | None = None,
    profile_error: str | None = None,
    password_error: str | None = None,
    profile_saved: bool = False,
    password_changed: bool = False,
    code: int = 200,
) -> HTMLResponse:
    current_profile = profile or controller.candidate_profile(account.account_id)
    token = request.cookies.get(OWNER_COOKIE_NAME)
    pinned = badge_controller.get_pinned_badge(token) if badge_controller else None
    dashboard = dashboard_controller.read(
        request.cookies.get(OWNER_COOKIE_NAME), account_id=account.account_id, locale=get_current_lang(),
        include_study=False,
    ) if dashboard_controller else None
    values = profile_values or {
        "display_name": account.display_name,
        "phone": current_profile.phone,
        "linkedin_url": current_profile.linkedin_url,
        "github_url": current_profile.github_url,
        "university": current_profile.university,
        "major": current_profile.major,
        "graduation_year": str(current_profile.graduation_year or ""),
        "semester": str(current_profile.semester or ""),
        "career_stage": current_profile.career_stage,
        "target_position": current_profile.target_position,
    }
    response = HTMLResponse(
        create_template_environment().get_template("account.html").render(
            nav_active="auth",
            dashboard=dashboard,
            pinned_badge=pinned,
            earned_badges_count=badge_controller.earned_count(token) if badge_controller and not pinned else 0,
            goal_saved=request.query_params.get("goal_saved") == "1",
            email=account.email,
            display_name=account.display_name or account.email.split("@", 1)[0],
            created_at=account.created_at.date().isoformat(),
            profile=current_profile,
            values=values,
            profile_error=profile_error,
            password_error=password_error,
            profile_saved=profile_saved,
            password_changed=password_changed,
            current_year=datetime.now().year,
            career_stage_labels=CAREER_STAGE_LABELS,
        ),
        status_code=code,
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response


def _render_auth(
    request: Request,
    controller: AuthController,
    *,
    mode: str,
    error_message: str | None = None,
    status_message: str | None = None,
    email_suggestion: str | None = None,
    delivery_bounced: bool = False,
    display_name: str = "",
    email: str = "",
    cooldown_seconds: int = 0,
    otp_ttl_minutes: int | None = None,
    next_url: str = "/auth/account",
    code: int = 200,
) -> HTMLResponse:
    template = create_template_environment().get_template("auth.html")
    response = HTMLResponse(
        template.render(
            nav_active="auth",
            public_auth_page=True,
            mode=mode,
            display_name=display_name,
            email=email,
            error_message=error_message,
            status_message=status_message,
            email_suggestion=email_suggestion,
            delivery_bounced=delivery_bounced,
            cooldown_seconds=max(0, int(cooldown_seconds)),
            otp_ttl_minutes=otp_ttl_minutes or controller.otp_ttl_minutes,
            email_verification_required=controller.email_verification_required,
            next_url=_safe_next(next_url),
        ),
        status_code=code,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def build_auth_pages_router(
    controller: AuthController, dashboard_controller: DashboardController | None = None,
    badge_controller: BadgeController | None = None,
) -> APIRouter:
    router = APIRouter(tags=["account"])
    render_account = partial(
        _account_response, dashboard_controller=dashboard_controller, badge_controller=badge_controller
    )

    @router.get("/auth/me")
    def auth_me(request: Request) -> JSONResponse:
        account = controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME))
        if account is None:
            return JSONResponse(
                {"authenticated": False}, headers={"Cache-Control": "no-store"}
            )
        name = (account.display_name or account.email.split("@", 1)[0]).strip() or "Người dùng"
        token = request.cookies.get(OWNER_COOKIE_NAME)
        return JSONResponse(
            {
                "authenticated": True,
                "pinned_badge": pinned_badge_payload(badge_controller.get_pinned_badge(token)) if badge_controller else None,
                "display_name": name,
                "initial": name[:1].upper(),
                "email": account.email,
            },
            headers={"Cache-Control": "private, no-store"},
        )

    @router.get("/auth/login", response_class=HTMLResponse)
    def login_page(request: Request, next: str | None = None) -> Response:
        if controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME)):
            return RedirectResponse(
                _safe_next(next, default="/auth/account"), status_code=status.HTTP_303_SEE_OTHER
            )
        return _render_auth(request, controller, mode="login", next_url=next or "/auth/account")

    @router.get("/auth/register", response_class=HTMLResponse)
    def register_page(
        request: Request,
        next: str | None = None,
        display_name: str | None = None,
        email: str | None = None,
    ) -> Response:
        if controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME)):
            return RedirectResponse(
                _safe_next(next, default="/auth/account"), status_code=status.HTTP_303_SEE_OTHER
            )
        clean_name = "".join(ch for ch in (display_name or "") if ord(ch) >= 32).strip()[:100]
        clean_email = "".join(ch for ch in (email or "") if ord(ch) >= 32).strip()[:254]
        return _render_auth(
            request,
            controller,
            mode="register",
            display_name=clean_name,
            email=clean_email,
            next_url=next or "/auth/account",
        )

    @router.post("/auth/register", response_class=HTMLResponse)
    async def register(request: Request) -> Response:
        if not _same_origin(request):
            return _render_auth(
                request,
                controller,
                mode="register",
                error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.",
                next_url=_safe_next(request.query_params.get("next"), default="/auth/account"),
                code=403,
            )
        try:
            form = await _form(request)
            if form.get("password", "") != form.get("password_confirm", ""):
                raise AuthError("Hai mật khẩu chưa trùng khớp.")
            if controller.email_verification_required:
                pending_token, _, _ = await run_in_threadpool(
                    controller.start_registration_verification,
                    form.get("display_name", ""),
                    form.get("email", ""),
                    form.get("password", ""),
                    request.cookies.get(OWNER_COOKIE_NAME),
                    language=get_current_lang(),
                )
                safe_next = _safe_next(form.get("next"))
                verify_url = "/auth/verify-email?" + urlencode({"next": safe_next})
                response = RedirectResponse(verify_url, status_code=status.HTTP_303_SEE_OTHER)
                _set_pending_cookie(
                    response,
                    request,
                    pending_token,
                    max_age=max(controller.otp_ttl_minutes * 60, 3600),
                )
                return response
            account, owner_token = controller.register(
                form.get("display_name", ""), form.get("email", ""), form.get("password", ""),
                request.cookies.get(OWNER_COOKIE_NAME),
            )
        except AccountExistsError:
            return _render_auth(
                request,
                controller,
                mode="register",
                error_message="Email này đã có tài khoản. Hãy đăng nhập.",
                display_name=form.get("display_name", "") if "form" in locals() else "",
                email=form.get("email", "") if "form" in locals() else "",
                next_url=_safe_next(
                    form.get("next") if "form" in locals() else request.query_params.get("next"),
                    default="/auth/account",
                ),
                code=409,
            )
        except AuthError as error:
            return _render_auth(
                request,
                controller,
                mode="register",
                error_message=str(error),
                email_suggestion=(
                    error.suggested_email if isinstance(error, EmailSuggestionError) else None
                ),
                display_name=form.get("display_name", "") if "form" in locals() else "",
                email=form.get("email", "") if "form" in locals() else "",
                next_url=_safe_next(
                    form.get("next") if "form" in locals() else request.query_params.get("next"),
                    default="/auth/account",
                ),
                code=400,
            )
        destination = _safe_next(form.get("next"))
        if destination in ("/", "/dashboard", "/auth/account", "/setup", "/interview"):
            destination = "/goals"
        response = RedirectResponse(destination, status_code=status.HTTP_303_SEE_OTHER)
        _set_owner_cookie(response, request, owner_token)
        return response

    @router.get("/auth/verify-email", response_class=HTMLResponse)
    def verify_email_page(
        request: Request,
        next: str | None = None,
        resent: str | None = None,
    ) -> Response:
        if controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME)):
            return RedirectResponse(
                _safe_next(next, default="/auth/account"), status_code=status.HTTP_303_SEE_OTHER
            )
        pending_token = request.cookies.get(PENDING_REG_COOKIE_NAME)
        pending_info = controller.get_pending_registration_status(pending_token)
        if pending_info is None:
            register_url = "/auth/register?" + urlencode(
                {"next": _safe_next(next, default="/auth/account")}
            )
            response = RedirectResponse(register_url, status_code=status.HTTP_303_SEE_OTHER)
            _clear_pending_cookie(response, request)
            return response
        status_message = (
            "Đã gửi mã xác nhận mới tới email của bạn." if resent == "1" else None
        )
        return _render_auth(
            request,
            controller,
            mode="verify",
            email=pending_info.email,
            status_message=status_message,
            delivery_bounced=pending_info.delivery_bounced,
            cooldown_seconds=pending_info.cooldown_seconds,
            next_url=next or "/auth/account",
        )

    @router.get("/auth/verify-email/status")
    async def verify_email_status(request: Request) -> JSONResponse:
        pending_token = request.cookies.get(PENDING_REG_COOKIE_NAME)
        payload = await run_in_threadpool(
            controller.check_registration_delivery_status, pending_token
        )
        return JSONResponse(payload, headers={"Cache-Control": "private, no-store"})

    @router.post("/auth/verify-email/cancel")
    async def verify_email_cancel(request: Request) -> Response:
        pending_token = request.cookies.get(PENDING_REG_COOKIE_NAME)
        next_target = _safe_next(request.query_params.get("next"), default="/auth/account")
        if _same_origin(request):
            try:
                form = await _form(request)
                next_target = _safe_next(form.get("next"), default=next_target)
            except AuthError:
                pass
            cancelled = controller.cancel_pending_registration(pending_token)
        else:
            cancelled = None
        params: dict[str, str] = {"next": next_target}
        if cancelled is not None:
            saved_name, saved_email = cancelled
            if saved_name:
                params["display_name"] = saved_name
            if saved_email:
                params["email"] = saved_email
        response = RedirectResponse(
            "/auth/register?" + urlencode(params),
            status_code=status.HTTP_303_SEE_OTHER,
        )
        _clear_pending_cookie(response, request)
        return response

    @router.post("/auth/verify-email", response_class=HTMLResponse)
    async def verify_email_submit(request: Request) -> Response:
        pending_token = request.cookies.get(PENDING_REG_COOKIE_NAME)
        pending_info = controller.get_pending_registration_status(pending_token)
        if not _same_origin(request):
            if pending_info is not None:
                return _render_auth(
                    request,
                    controller,
                    mode="verify",
                    email=pending_info.email,
                    delivery_bounced=pending_info.delivery_bounced,
                    cooldown_seconds=pending_info.cooldown_seconds,
                    error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.",
                    next_url=_safe_next(
                        request.query_params.get("next"), default="/auth/account"
                    ),
                    code=403,
                )
            return _render_auth(
                request,
                controller,
                mode="register",
                error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.",
                next_url=_safe_next(request.query_params.get("next"), default="/auth/account"),
                code=403,
            )
        try:
            form = await _form(request)
            _, owner_token = controller.verify_registration_otp(
                pending_token, form.get("code", "")
            )
        except AccountExistsError:
            response = _render_auth(
                request,
                controller,
                mode="login",
                error_message="Email này đã có tài khoản. Hãy đăng nhập.",
                email=pending_info.email if pending_info is not None else "",
                next_url=_safe_next(
                    form.get("next") if "form" in locals() else request.query_params.get("next"),
                    default="/auth/account",
                ),
                code=409,
            )
            _clear_pending_cookie(response, request)
            return response
        except AuthError as error:
            next_candidate = (
                form.get("next") if "form" in locals() else request.query_params.get("next")
            )
            refreshed = controller.get_pending_registration_status(pending_token)
            if refreshed is None:
                response = _render_auth(
                    request,
                    controller,
                    mode="register",
                    error_message=str(error),
                    next_url=_safe_next(next_candidate, default="/auth/account"),
                    code=400,
                )
                _clear_pending_cookie(response, request)
                return response
            return _render_auth(
                request,
                controller,
                mode="verify",
                email=refreshed.email,
                delivery_bounced=refreshed.delivery_bounced,
                cooldown_seconds=refreshed.cooldown_seconds,
                error_message=str(error),
                next_url=_safe_next(next_candidate, default="/auth/account"),
                code=400,
            )

        destination = _safe_next(form.get("next"))
        if destination in ("/", "/dashboard", "/auth/account", "/setup", "/interview"):
            destination = "/goals"
        response = RedirectResponse(destination, status_code=status.HTTP_303_SEE_OTHER)
        _set_owner_cookie(response, request, owner_token)
        _clear_pending_cookie(response, request)
        return response

    @router.post("/auth/verify-email/resend", response_class=HTMLResponse)
    async def verify_email_resend(request: Request) -> Response:
        pending_token = request.cookies.get(PENDING_REG_COOKIE_NAME)
        pending_info = controller.get_pending_registration_status(pending_token)
        if not _same_origin(request):
            if pending_info is not None:
                return _render_auth(
                    request,
                    controller,
                    mode="verify",
                    email=pending_info.email,
                    delivery_bounced=pending_info.delivery_bounced,
                    cooldown_seconds=pending_info.cooldown_seconds,
                    error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.",
                    next_url=_safe_next(
                        request.query_params.get("next"), default="/auth/account"
                    ),
                    code=403,
                )
            return _render_auth(
                request,
                controller,
                mode="register",
                error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.",
                next_url=_safe_next(request.query_params.get("next"), default="/auth/account"),
                code=403,
            )
        try:
            form = await _form(request)
            await run_in_threadpool(
                controller.resend_registration_otp,
                pending_token,
                language=get_current_lang(),
            )
        except AccountExistsError:
            response = _render_auth(
                request,
                controller,
                mode="login",
                error_message="Email này đã có tài khoản. Hãy đăng nhập.",
                email=pending_info.email if pending_info is not None else "",
                next_url=_safe_next(
                    form.get("next") if "form" in locals() else request.query_params.get("next"),
                    default="/auth/account",
                ),
                code=409,
            )
            _clear_pending_cookie(response, request)
            return response
        except AuthError as error:
            next_candidate = (
                form.get("next") if "form" in locals() else request.query_params.get("next")
            )
            refreshed = controller.get_pending_registration_status(pending_token)
            if refreshed is None:
                response = _render_auth(
                    request,
                    controller,
                    mode="register",
                    error_message=str(error),
                    next_url=_safe_next(next_candidate, default="/auth/account"),
                    code=400,
                )
                _clear_pending_cookie(response, request)
                return response
            return _render_auth(
                request,
                controller,
                mode="verify",
                email=refreshed.email,
                delivery_bounced=refreshed.delivery_bounced,
                cooldown_seconds=refreshed.cooldown_seconds,
                error_message=str(error),
                next_url=_safe_next(next_candidate, default="/auth/account"),
                code=429 if "thời gian chờ" in str(error) else 400,
            )

        safe_next = _safe_next(form.get("next"))
        verify_url = "/auth/verify-email?" + urlencode({"next": safe_next, "resent": "1"})
        return RedirectResponse(verify_url, status_code=status.HTTP_303_SEE_OTHER)

    @router.post("/auth/login", response_class=HTMLResponse)
    async def login(request: Request) -> Response:
        if not _same_origin(request):
            return _render_auth(
                request,
                controller,
                mode="login",
                error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.",
                next_url=_safe_next(request.query_params.get("next"), default="/auth/account"),
                code=403,
            )
        try:
            form = await _form(request)
            _, owner_token = controller.authenticate(
                form.get("email", ""), form.get("password", ""),
                request.client.host if request.client else None,
            )
        except (AuthenticationFailed, LoginRateLimited, AuthError) as error:
            return _render_auth(
                request,
                controller,
                mode="login",
                error_message=str(error),
                email=form.get("email", "") if "form" in locals() else "",
                next_url=_safe_next(
                    form.get("next") if "form" in locals() else request.query_params.get("next"),
                    default="/auth/account",
                ),
                code=429 if isinstance(error, LoginRateLimited) else 401,
            )
        response = RedirectResponse(_safe_next(form.get("next")), status_code=status.HTTP_303_SEE_OTHER)
        _set_owner_cookie(response, request, owner_token)
        return response

    @router.get("/auth/account", response_class=HTMLResponse)
    def account_page(
        request: Request,
        profile_saved: bool = False,
        password_changed: bool = False,
    ) -> Response:
        account = controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME))
        if account is None:
            return RedirectResponse(
                "/auth/login?next=%2Fauth%2Faccount", status_code=status.HTTP_303_SEE_OTHER
            )
        return render_account(
            request,
            controller,
            account,
            profile_saved=profile_saved,
            password_changed=password_changed,
        )

    @router.post("/auth/account/profile", response_class=HTMLResponse)
    async def save_account_profile(request: Request) -> Response:
        account = controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME))
        if account is None:
            return RedirectResponse(
                "/auth/login?next=%2Fauth%2Faccount", status_code=status.HTTP_303_SEE_OTHER
            )
        if not _same_origin(request):
            return render_account(
                request, controller, account,
                profile_error="Yêu cầu không hợp lệ. Hãy tải lại trang và thử lại.", code=403,
            )
        try:
            form = await _form(request)
            controller.update_candidate_profile(
                account.account_id,
                display_name=form.get("display_name", ""),
                phone=form.get("phone", ""),
                linkedin_url=form.get("linkedin_url", ""),
                github_url=form.get("github_url", ""),
                university=form.get("university", ""),
                major=form.get("major", ""),
                graduation_year=form.get("graduation_year", ""),
                semester=form.get("semester", ""),
                career_stage=form.get("career_stage", ""),
                target_position=form.get("target_position", ""),
            )
        except AuthError as error:
            values = {
                key: form.get(key, "") for key in (
                    "display_name", "phone", "linkedin_url", "github_url", "university",
                    "major", "graduation_year", "semester", "career_stage", "target_position",
                )
            } if "form" in locals() else None
            return render_account(
                request, controller, account, profile_values=values,
                profile_error=str(error), code=400,
            )
        return RedirectResponse(
            "/auth/account?profile_saved=1", status_code=status.HTTP_303_SEE_OTHER
        )

    @router.post("/auth/account/password", response_class=HTMLResponse)
    async def change_account_password(request: Request) -> Response:
        account = controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME))
        if account is None:
            return RedirectResponse(
                "/auth/login?next=%2Fauth%2Faccount", status_code=status.HTTP_303_SEE_OTHER
            )
        if not _same_origin(request):
            return render_account(
                request, controller, account,
                password_error="Yêu cầu không hợp lệ. Hãy tải lại trang và thử lại.", code=403,
            )
        try:
            form = await _form(request)
            if form.get("new_password", "") != form.get("password_confirm", ""):
                raise AuthError("Hai mật khẩu mới chưa trùng khớp.")
            controller.change_password(
                account.account_id,
                form.get("current_password", ""),
                form.get("new_password", ""),
            )
        except AuthError as error:
            return render_account(
                request, controller, account, password_error=str(error), code=400,
            )
        return RedirectResponse(
            "/auth/account?password_changed=1", status_code=status.HTTP_303_SEE_OTHER
        )

    @router.post("/auth/logout")
    async def logout(request: Request) -> Response:
        if not _same_origin(request):
            return RedirectResponse("/auth/account", status_code=status.HTTP_303_SEE_OTHER)
        response = RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        secure = request.url.scheme == "https"
        port_cookie = port_owner_cookie_name(request)
        if port_cookie:
            response.delete_cookie(
                port_cookie, path="/", httponly=True, samesite="lax", secure=secure
            )
            raw_shared = getattr(
                request.state, "raw_shared_owner_cookie", request.cookies.get(OWNER_COOKIE_NAME)
            )
            if (
                not raw_shared
                or not raw_shared.strip().startswith("account_")
                or controller.account_for_owner_token(raw_shared) is not None
            ):
                response.delete_cookie(
                    OWNER_COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=secure
                )
        else:
            response.delete_cookie(
                OWNER_COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=secure
            )
        return response

    return router


__all__ = ["build_auth_pages_router", "normalize_ui_next_path"]
