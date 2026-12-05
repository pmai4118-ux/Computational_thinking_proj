"""Accessible web pages for account registration, sign-in, and sign-out."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from source.Control.auth_controller import (
    AccountExistsError,
    AuthController,
    AuthError,
    AuthenticationFailed,
    LoginRateLimited,
)
from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.Model.account import Account
from source.Model.candidate_profile import CandidateProfile
from source.view.pages import create_template_environment

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
MAX_AUTH_BODY = 32 * 1024
OWNER_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
CAREER_STAGE_LABELS = {
    "intern": "Sinh viên thực tập",
    "fresher": "Mới tốt nghiệp",
    "junior": "Kỹ sư Junior",
}


def _safe_next(value: str | None) -> str:
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/auth/account"
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return "/auth/account"
    if (
        parsed.path == "/api"
        or parsed.path.startswith("/api/")
        or parsed.path == "/notifications/unread-count"
    ):
        return "/dashboard"
    return value


async def _form(request: Request) -> dict[str, str]:
    body = await request.body()
    if len(body) > MAX_AUTH_BODY:
        raise AuthError("Biểu mẫu quá lớn. Hãy tải lại trang và thử lại.")
    try:
        parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True, max_num_fields=12)
    except (UnicodeDecodeError, ValueError) as error:
        raise AuthError("Biểu mẫu chưa hợp lệ. Hãy tải lại trang và thử lại.") from error
    return {key: values[0] for key, values in parsed.items() if values}


def _same_origin(request: Request) -> bool:
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    source = origin or referer
    if not source:
        return False
    parsed = urlsplit(source)
    base = urlsplit(str(request.base_url))
    if (parsed.scheme, parsed.netloc) == (base.scheme, base.netloc):
        return True
    fwd_proto = (request.headers.get("x-forwarded-proto") or "").split(",", 1)[0].strip().casefold()
    fwd_host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",", 1)[0].strip().casefold()
    return bool(fwd_proto and fwd_host and (parsed.scheme.casefold(), parsed.netloc.casefold()) == (fwd_proto, fwd_host))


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


def _account_response(
    request: Request,
    controller: AuthController,
    account: Account,
    *,
    profile: CandidateProfile | None = None,
    profile_values: dict[str, str] | None = None,
    profile_error: str | None = None,
    password_error: str | None = None,
    profile_saved: bool = False,
    password_changed: bool = False,
    code: int = 200,
) -> HTMLResponse:
    current_profile = profile or controller.candidate_profile(account.account_id)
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
    display_name: str = "",
    email: str = "",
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
            next_url=_safe_next(next_url),
        ),
        status_code=code,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def build_auth_pages_router(controller: AuthController) -> APIRouter:
    router = APIRouter(tags=["account"])

    @router.get("/auth/me")
    def auth_me(request: Request) -> JSONResponse:
        account = controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME))
        if account is None:
            return JSONResponse(
                {"authenticated": False}, headers={"Cache-Control": "no-store"}
            )
        name = (account.display_name or account.email.split("@", 1)[0]).strip() or "Người dùng"
        return JSONResponse(
            {
                "authenticated": True,
                "display_name": name,
                "initial": name[:1].upper(),
                "email": account.email,
            },
            headers={"Cache-Control": "private, no-store"},
        )

    @router.get("/auth/login", response_class=HTMLResponse)
    def login_page(request: Request, next: str | None = None) -> Response:
        if controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME)):
            return RedirectResponse("/auth/account", status_code=status.HTTP_303_SEE_OTHER)
        return _render_auth(request, controller, mode="login", next_url=next or "/auth/account")

    @router.get("/auth/register", response_class=HTMLResponse)
    def register_page(request: Request, next: str | None = None) -> Response:
        if controller.account_for_owner_token(request.cookies.get(OWNER_COOKIE_NAME)):
            return RedirectResponse("/auth/account", status_code=status.HTTP_303_SEE_OTHER)
        return _render_auth(request, controller, mode="register", next_url=next or "/auth/account")

    @router.post("/auth/register", response_class=HTMLResponse)
    async def register(request: Request) -> Response:
        if not _same_origin(request):
            return _render_auth(request, controller, mode="register",
                                 error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.", code=403)
        try:
            form = await _form(request)
            if form.get("password", "") != form.get("password_confirm", ""):
                raise AuthError("Hai mật khẩu chưa trùng khớp.")
            account, owner_token = controller.register(
                form.get("display_name", ""), form.get("email", ""), form.get("password", ""),
                request.cookies.get(OWNER_COOKIE_NAME),
            )
        except AccountExistsError:
            return _render_auth(request, controller, mode="register",
                                 error_message="Email này đã có tài khoản. Hãy đăng nhập.",
                                 display_name=form.get("display_name", "") if "form" in locals() else "",
                                 email=form.get("email", "") if "form" in locals() else "", code=409)
        except AuthError as error:
            return _render_auth(request, controller, mode="register",
                                 error_message=str(error),
                                 display_name=form.get("display_name", "") if "form" in locals() else "",
                                 email=form.get("email", "") if "form" in locals() else "", code=400)
        response = RedirectResponse(_safe_next(form.get("next")), status_code=status.HTTP_303_SEE_OTHER)
        _set_owner_cookie(response, request, owner_token)
        return response

    @router.post("/auth/login", response_class=HTMLResponse)
    async def login(request: Request) -> Response:
        if not _same_origin(request):
            return _render_auth(request, controller, mode="login",
                                 error_message="Yêu cầu không hợp lệ. Hãy tải lại trang.", code=403)
        try:
            form = await _form(request)
            _, owner_token = controller.authenticate(
                form.get("email", ""), form.get("password", ""),
                request.client.host if request.client else None,
            )
        except (AuthenticationFailed, LoginRateLimited, AuthError) as error:
            return _render_auth(request, controller, mode="login",
                                 error_message=str(error),
                                 email=form.get("email", "") if "form" in locals() else "",
                                 code=429 if isinstance(error, LoginRateLimited) else 401)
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
            return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        return _account_response(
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
            return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        if not _same_origin(request):
            return _account_response(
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
            return _account_response(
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
            return RedirectResponse("/auth/login", status_code=status.HTTP_303_SEE_OTHER)
        if not _same_origin(request):
            return _account_response(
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
            return _account_response(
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
        response.delete_cookie(OWNER_COOKIE_NAME, path="/", httponly=True, samesite="lax",
                              secure=request.url.scheme == "https")
        return response

    return router


__all__ = ["build_auth_pages_router"]
