"""Create and query meaningful owner-scoped account and interview notifications."""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import quote
from uuid import uuid4

from source.Model.evaluation import EvaluationResult, EvaluationStatus
from source.Model.interview import Answer, Session, SessionState
from source.Model.notification import Notification, NotificationCategory
from source.Model.repositories.notification_repository import (
    NotificationRepository,
    NotificationStore,
)


class NotificationService:
    def __init__(self, repository: NotificationStore) -> None:
        self._repository = repository

    def list_for_owner(
        self,
        owner_token_hash: str,
        *,
        category: NotificationCategory | None = None,
        unread_only: bool = False,
        query: str = "",
    ) -> tuple[Notification, ...]:
        return self._repository.list_for_owner(
            owner_token_hash,
            category=category,
            unread_only=unread_only,
            query=query.strip()[:100],
        )

    def counts_for_owner(self, owner_token_hash: str) -> dict[str, int]:
        return self._repository.counts_for_owner(owner_token_hash)

    def unread_count(self, owner_token_hash: str) -> int:
        return self._repository.unread_count(owner_token_hash)

    def find_for_owner(self, notification_id: str, owner_token_hash: str) -> Notification | None:
        return self._repository.find_for_owner(notification_id, owner_token_hash)

    def mark_read(self, notification_id: str, owner_token_hash: str) -> bool:
        return self._repository.mark_read(
            notification_id, owner_token_hash, datetime.now(UTC)
        )

    def mark_all_read(self, owner_token_hash: str) -> int:
        return self._repository.mark_all_read(owner_token_hash, datetime.now(UTC))

    def transfer_owner(self, old_owner_hash: str, new_owner_hash: str) -> None:
        self._repository.transfer_owner(old_owner_hash, new_owner_hash)

    def record_account_created(self, owner_token_hash: str) -> None:
        self._record(
            owner_token_hash=owner_token_hash,
            event_key="account:welcome:v1",
            category=NotificationCategory.ACCOUNT,
            title="Hoàn thiện hồ sơ cá nhân",
            message="Thêm thông tin học tập và vị trí mục tiêu để chuẩn bị nội dung luyện tập.",
            target_url="/auth/account",
        )

    def record_password_changed(self, owner_token_hash: str) -> None:
        self._record(
            owner_token_hash=owner_token_hash,
            event_key=f"account:password-changed:{uuid4().hex}",
            category=NotificationCategory.ACCOUNT,
            title="Mật khẩu tài khoản đã thay đổi",
            message="Nếu bạn không tự đổi mật khẩu, hãy đổi lại ngay và đăng xuất khỏi trình duyệt hiện tại.",
            target_url="/auth/account#account-security",
        )

    def record_session_finished(self, session: Session) -> None:
        if session.state not in {SessionState.COMPLETED, SessionState.ENDED_EARLY}:
            return
        completed = session.state is SessionState.COMPLETED
        self._record(
            owner_token_hash=session.owner_token_hash,
            event_key=f"session:{session.id}:{session.state.value}",
            category=NotificationCategory.INTERVIEW,
            title="Phiên luyện phỏng vấn đã hoàn tất" if completed else "Phiên luyện phỏng vấn đã kết thúc",
            message=(
                "Mở tổng kết để xem lại tiến độ và các câu trả lời trong phiên."
                if completed else "Bạn có thể mở tổng kết để xem lại những câu đã trả lời."
            ),
            target_url=f"/sessions/{quote(str(session.id), safe='')}/summary",
        )

    def record_evaluation(self, session: Session, answer: Answer, result: EvaluationResult) -> None:
        if result.status is EvaluationStatus.COMPLETED:
            title = "Kết quả đánh giá đã sẵn sàng"
            message = "Mở phản hồi rubric để xem điểm và bằng chứng trong câu trả lời của bạn."
        elif result.status is EvaluationStatus.FAILED:
            title = "Đánh giá chưa hoàn tất"
            message = "Câu trả lời vẫn được lưu. Mở trạng thái đánh giá để xem liệu có thể thử lại."
        else:
            return
        answer_id = quote(str(answer.id), safe="")
        session_id = quote(str(session.id), safe="")
        self._record(
            owner_token_hash=session.owner_token_hash,
            event_key=f"evaluation:{answer.id}:{answer.revision}:{result.status.value}",
            category=NotificationCategory.ASSESSMENT,
            title=title,
            message=message,
            target_url=(
                f"/sessions/{session_id}/review?answer_id={answer_id}&revision={answer.revision}"
            ),
        )

    def _record(
        self,
        *,
        owner_token_hash: str,
        event_key: str,
        category: NotificationCategory,
        title: str,
        message: str,
        target_url: str,
    ) -> bool:
        return self._repository.add(
            Notification(
                notification_id=f"notification.{uuid4().hex}",
                owner_token_hash=owner_token_hash,
                event_key=event_key,
                category=category,
                title=title,
                message=message,
                target_url=target_url,
                created_at=datetime.now(UTC),
            )
        )


__all__ = ["NotificationService"]
