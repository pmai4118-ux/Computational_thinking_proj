"""Accessible notification-center pages for real learner and account events."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
import re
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
from source.view.i18n import get_current_lang, t
from source.view.pages import create_template_environment

MAX_NOTIFICATION_FORM_BYTES = 4096
VIETNAM_TZ = timezone(timedelta(hours=7))
CATEGORY_LABEL_KEYS = {
    NotificationCategory.INTERVIEW: "notif.cat.interview",
    NotificationCategory.ASSESSMENT: "notif.cat.assessment",
    NotificationCategory.ACCOUNT: "notif.cat.account",
    NotificationCategory.BADGE: "notif.cat.badge",
}
CATEGORY_ICONS = {
    NotificationCategory.INTERVIEW: "forum",
    NotificationCategory.ASSESSMENT: "fact_check",
    NotificationCategory.ACCOUNT: "manage_accounts",
    NotificationCategory.BADGE: "workspace_premium",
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


_EN_NOTIFICATION_TEXT = {
    "Hoàn thiện hồ sơ cá nhân": "Complete your profile",
    "Thêm thông tin học tập và vị trí mục tiêu để chuẩn bị nội dung luyện tập.": "Add your education and target role to personalize practice content.",
    "Mật khẩu tài khoản đã thay đổi": "Account password changed",
    "Nếu bạn không tự đổi mật khẩu, hãy đổi lại ngay và đăng xuất khỏi trình duyệt hiện tại.": "If you did not make this change, update your password immediately and sign out.",
    "Phiên luyện phỏng vấn đã hoàn tất": "Interview session completed",
    "Phiên luyện phỏng vấn đã kết thúc": "Interview session ended",
    "Phiên luyện phỏng vấn đã kết thúc sớm": "Interview session ended early",
    "Mở tổng kết để xem lại tiến độ và các câu trả lời trong phiên.": "Open the summary to review your progress and answers in this session.",
    "Các câu chưa nộp được ghi nhận là chưa trả lời. Mở tổng kết để xem các câu đã nộp.": "Unsubmitted questions are recorded as unanswered. Open the summary to review your submitted answers.",
    "Bạn có thể mở tổng kết để xem lại những câu đã trả lời.": "You can open the summary to review the questions you answered.",
    "Kết quả đánh giá đã sẵn sàng": "Evaluation results ready",
    "Mở phản hồi rubric để xem điểm và bằng chứng trong câu trả lời của bạn.": "Open rubric feedback to review your score and evidence quotes.",
    "Kết quả đánh giá phiên đã sẵn sàng": "Session evaluation results ready",
    "Mở tổng kết phiên để xem nhận xét và bằng chứng cho các câu đã nộp.": "Open the session summary to review feedback and evidence for your submitted answers.",
    "Đánh giá phiên chưa hoàn tất toàn bộ": "Session evaluation partially incomplete",
    "Câu trả lời gốc vẫn được lưu nguyên vẹn. Mở tổng kết phiên để thử đánh giá lại.": "Your original answers are preserved intact. Open the session summary to retry evaluation.",
    "Đánh giá chưa hoàn tất": "Evaluation incomplete",
    "Câu trả lời vẫn được lưu. Mở trạng thái đánh giá để xem liệu có thể thử lại.": "Your saved answer is preserved. Open evaluation status to see if you can retry.",
    "Đánh giá câu trả lời hoàn tất": "Answer evaluation completed",
    "Đánh giá câu trả lời chưa thành công": "Answer evaluation failed",
    "Kết quả rubric và bằng chứng đã sẵn sàng để bạn xem lại.": "Your rubric score and evidence quotes are ready to review.",
    "Câu trả lời đã lưu vẫn được giữ nguyên. Bạn có thể mở lại để thử đánh giá.": "Your saved answer is preserved. Open it to retry evaluation.",
}


_VI_TO_EN_BADGE_TITLES = {
    "Ngọn lửa bền bỉ": "Keep the flame alive",
    "Bền bỉ mỗi tuần": "Week after week",
    "Giữ lời cam kết": "Keep your commitment",
    "Chinh phục câu hỏi": "Question explorer",
    "Khám phá quyết định": "Decision explorer",
    "Bạc": "Silver", "Vàng": "Gold", "Kim cương": "Diamond",
    "Bắt đầu hành trình": "Start the journey",
    "Được đánh giá": "First evaluation",
    "Hoàn thành phiên đầu": "First session complete",
    "Giữ nhịp học": "Keep a steady rhythm",
    "Chăm chỉ luyện tập": "Practice consistently",
    "Bền bỉ luyện tập": "Practice consistently",
    "Trả lời có căn cứ": "Answer with evidence",
    "Sửa bài tiến bộ": "Improve your answer",
    "Khám phá chủ đề": "Explore different topics",
    "Năng lực đang lên": "Growing capability",
    "Hoàn thành một chặng": "Complete a learning stage",
}
_VI_BADGE_MESSAGE_RE = re.compile(
    r"^Bạn vừa mở khóa huy hiệu “([^”]+)”(?: \(\+\d+ XP\))?\. Mở bộ sưu tập huy hiệu để xem chi tiết\.$"
)


def _localize_notification_text(title: str, message: str) -> tuple[str, str]:
    if get_current_lang() != "en":
        return title, message
    if title.startswith("Nhận huy hiệu mới: "):
        vi_name = title.removeprefix("Nhận huy hiệu mới: ")
        en_name = " · ".join(_VI_TO_EN_BADGE_TITLES.get(part, part) for part in vi_name.split(" · "))
        localized_title = f"New badge earned: {en_name}"
        match = _VI_BADGE_MESSAGE_RE.match(message)
        if match:
            msg_en_name = " · ".join(_VI_TO_EN_BADGE_TITLES.get(part, part) for part in match.group(1).split(" · "))
            localized_message = (
                f"You unlocked the “{msg_en_name}” badge. "
                "Open your badge collection to view details."
            )
            return localized_title, localized_message
        return localized_title, message
    return (
        _EN_NOTIFICATION_TEXT.get(title, title),
        _EN_NOTIFICATION_TEXT.get(message, message),
    )


def _display_item(notification: Notification, now: datetime) -> dict[str, object]:
    local_time = notification.created_at.astimezone(VIETNAM_TZ)
    today = now.astimezone(VIETNAM_TZ).date()
    delta_seconds = max(0, int((now - notification.created_at).total_seconds()))
    if delta_seconds < 60:
        age_label = t("notif.just_now")
    elif delta_seconds < 3600:
        age_label = t("notif.minutes_ago", n=delta_seconds // 60)
    elif delta_seconds < 86_400:
        age_label = t("notif.hours_ago", n=delta_seconds // 3600)
    else:
        age_label = local_time.strftime("%d/%m/%Y · %H:%M")
    if local_time.date() == today:
        group_label = t("notif.today")
    elif local_time.date() == today - timedelta(days=1):
        group_label = t("notif.yesterday")
    else:
        group_label = local_time.strftime("%d/%m/%Y")
    display_title, display_message = _localize_notification_text(
        notification.title, notification.message
    )
    return {
        "notification": notification,
        "title": display_title,
        "message": display_message,
        "category_label": t(CATEGORY_LABEL_KEYS[notification.category]),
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
                category_labels={key.value: t(label_key) for key, label_key in CATEGORY_LABEL_KEYS.items()},
            )
        )
        if created_cookie:
            apply_owner_cookie(response, owner_token)
        return response

    @router.post("/notifications/read-all")
    async def mark_all_read(request: Request) -> Response:
        if not _same_origin(request):
            return HTMLResponse(t("notif.invalid_request"), status_code=status.HTTP_403_FORBIDDEN)
        form = await _form_fields(request)
        if form is None:
            return HTMLResponse(
                t("notif.invalid_form"),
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
            return HTMLResponse(t("notif.invalid_request"), status_code=status.HTTP_403_FORBIDDEN)
        form = await _form_fields(request)
        if form is None:
            return HTMLResponse(
                t("notif.invalid_form"),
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
            return HTMLResponse(t("notif.invalid_request"), status_code=status.HTTP_403_FORBIDDEN)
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
