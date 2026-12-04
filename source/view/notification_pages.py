"""Accessible notification-center pages for real learner and account events."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlencode, urlsplit

from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from source.Control.interview_controller import (
    OWNER_COOKIE_NAME,
    apply_owner_cookie,
    ensure_owner_cookie_token,
)
from source.Control.notification_controller import NotificationController
from source.Model.identity import hash_owner_token
from source.Model.notification import Notification, NotificationCategory
from source.view.pages import create_template_environment

MAX_NOTIFICATION_FORM_BYTES = 4096
VIETNAM_TZ = timezone(timedelta(hours=7))
CATEGORY_LABELS = {
    NotificationCategory.INTERVIEW: "Phỏng vấn",
    NotificationCategory.ASSESSMENT: "Đánh giá",
    NotificationCategory.ACCOUNT: "Tài khoản",
}
CATEGORY_ICONS = {
    NotificationCategory.INTERVIEW: "forum",
    NotificationCategory.ASSESSMENT: "fact_check",
    NotificationCategory.ACCOUNT: "manage_accounts",
}


def _same_origin(request: Request) -> bool:
    source = request.headers.get("origin") or request.headers.get("referer")
    if not source:
        return False
    parsed = urlsplit(source)
    base = urlsplit(str(request.base_url))
    if (parsed.scheme, parsed.netloc) == (base.scheme, base.netloc):
        return True
    fwd_proto = (request.headers.get("x-forwarded-proto") or "").split(",", 1)[0].strip().casefold()
    fwd_host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",", 1)[0].strip().casefold()
    return bool(fwd_proto and fwd_host and (parsed.scheme.casefold(), parsed.netloc.casefold()) == (fwd_proto, fwd_host))


async def _form_fields(request: Request) -> dict[str, str] | None:
    chunks: list[bytes] = []
    body_size = 0
    async for chunk in request.stream():
        body_size += len(chunk)
        if body_size > MAX_NOTIFICATION_FORM_BYTES:
            return None
        chunks.append(chunk)
    try:
        parsed = parse_qs(
            b"".join(chunks).decode("utf-8"), keep_blank_values=True, max_num_fields=6
        )
    except (UnicodeDecodeError, ValueError):
        return None
    return {key: values[0] for key, values in parsed.items() if values}


def _return_path(category: str, state: str, query: str) -> str:
    fields = {}
    if category in {value.value for value in NotificationCategory}:
        fields["category"] = category
    if state == "unread":
        fields["state"] = state
    if query:
        fields["q"] = query[:100]
    suffix = "?" + urlencode(fields) if fields else ""
    return "/notifications" + suffix


def _display_item(notification: Notification, now: datetime) -> dict[str, object]:
    local_time = notification.created_at.astimezone(VIETNAM_TZ)
    today = now.astimezone(VIETNAM_TZ).date()
    delta_seconds = max(0, int((now - notification.created_at).total_seconds()))
    if delta_seconds < 60:
        age_label = "Vừa xong"
    elif delta_seconds < 3600:
        age_label = f"{delta_seconds // 60} phút trước"
    elif delta_seconds < 86_400:
        age_label = f"{delta_seconds // 3600} giờ trước"
    else:
        age_label = local_time.strftime("%d/%m/%Y · %H:%M")
    if local_time.date() == today:
        group_label = "Hôm nay"
    elif local_time.date() == today - timedelta(days=1):
        group_label = "Hôm qua"
    else:
        group_label = local_time.strftime("%d/%m/%Y")
    return {
        "notification": notification,
        "category_label": CATEGORY_LABELS[notification.category],
        "category_icon": CATEGORY_ICONS[notification.category],
        "age_label": age_label,
        "group_label": group_label,
        "local_created_at": local_time.isoformat(),
    }


def build_notification_pages_router(controller: NotificationController) -> APIRouter:
    router = APIRouter(tags=["notifications"])

    @router.get("/notifications/unread-count")
    def unread_count(request: Request) -> JSONResponse:
        token = request.cookies.get(OWNER_COOKIE_NAME)
        count = controller.unread_count(hash_owner_token(token)) if token else 0
        return JSONResponse({"count": count}, headers={"Cache-Control": "no-store"})

    @router.get("/notifications", response_class=HTMLResponse)
    def notification_page(
        request: Request,
        category: str = "",
        state: str = "all",
        q: str = "",
    ) -> Response:
        owner_token, created_cookie = ensure_owner_cookie_token(
            request.cookies.get(OWNER_COOKIE_NAME)
        )
        owner_hash = hash_owner_token(owner_token)
        selected_category = None
        if category:
            try:
                selected_category = NotificationCategory(category)
            except ValueError:
                selected_category = None
        unread_only = state == "unread"
        search_query = q.strip()[:100]
        counts = controller.counts_for_owner(owner_hash)
        items = controller.list_for_owner(
            owner_hash,
            category=selected_category,
            unread_only=unread_only,
            query=search_query,
        )
        now = datetime.now(UTC)
        rendered_items = tuple(_display_item(item, now) for item in items)
        response = HTMLResponse(
            create_template_environment().get_template("notifications.html").render(
                nav_active="notifications",
                notifications=rendered_items,
                total_count=counts["total"],
                unread_count=counts["unread"],
                category_counts=counts,
                selected_category=selected_category.value if selected_category else "",
                selected_state="unread" if unread_only else "all",
                query=search_query,
                return_path=_return_path(
                    selected_category.value if selected_category else "",
                    "unread" if unread_only else "all",
                    search_query,
                ),
                category_labels={key.value: label for key, label in CATEGORY_LABELS.items()},
            )
        )
        if created_cookie:
            apply_owner_cookie(response, owner_token)
        return response

    @router.post("/notifications/read-all")
    async def mark_all_read(request: Request) -> Response:
        if not _same_origin(request):
            return HTMLResponse("Yêu cầu không hợp lệ.", status_code=status.HTTP_403_FORBIDDEN)
        form = await _form_fields(request)
        if form is None:
            return HTMLResponse(
                "Biểu mẫu quá lớn hoặc không hợp lệ.",
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )
        token = request.cookies.get(OWNER_COOKIE_NAME)
        if token:
            controller.mark_all_read(hash_owner_token(token))
        return RedirectResponse(
            _return_path(
                str(form.get("category", "")),
                str(form.get("state", "all")),
                str(form.get("q", "")),
            ),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    @router.post("/notifications/{notification_id}/read")
    async def mark_notification_read(notification_id: str, request: Request) -> Response:
        if not _same_origin(request):
            return HTMLResponse("Yêu cầu không hợp lệ.", status_code=status.HTTP_403_FORBIDDEN)
        form = await _form_fields(request)
        if form is None:
            return HTMLResponse(
                "Biểu mẫu quá lớn hoặc không hợp lệ.",
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )
        token = request.cookies.get(OWNER_COOKIE_NAME)
        if token:
            controller.mark_read(notification_id, hash_owner_token(token))
        return RedirectResponse(
            _return_path(
                str(form.get("category", "")),
                str(form.get("state", "all")),
                str(form.get("q", "")),
            ),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    @router.post("/notifications/{notification_id}/open")
    async def open_notification(notification_id: str, request: Request) -> Response:
        if not _same_origin(request):
            return HTMLResponse("Yêu cầu không hợp lệ.", status_code=status.HTTP_403_FORBIDDEN)
        token = request.cookies.get(OWNER_COOKIE_NAME)
        if not token:
            return RedirectResponse("/notifications", status_code=status.HTTP_303_SEE_OTHER)
        owner_hash = hash_owner_token(token)
        notification = controller.find_for_owner(notification_id, owner_hash)
        if notification is None:
            return RedirectResponse("/notifications", status_code=status.HTTP_303_SEE_OTHER)
        controller.mark_read(notification_id, owner_hash)
        return RedirectResponse(notification.target_url, status_code=status.HTTP_303_SEE_OTHER)

    return router


__all__ = ["build_notification_pages_router"]
