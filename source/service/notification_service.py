"""Create and query meaningful owner-scoped account and interview notifications."""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import quote
from uuid import uuid4

from source.Model.badge import BadgeDefinition
from source.Model.evaluation import EvaluationResult, EvaluationStatus
from source.Model.ids import QuestionId, VersionedRef
from source.Model.interview import Answer, Session, SessionKind, SessionState
from source.Model.notification import Notification, NotificationCategory
from source.Model.repositories.interfaces import EvaluationRepository, SessionRepository
from source.Model.repositories.notification_repository import (
    NotificationRepository,
    NotificationStore,
)


_BADGE_TITLES_VI: dict[str, str] = {
    "daily-streak": "Ngọn lửa bền bỉ",
    "weekly-streak": "Bền bỉ mỗi tuần",
    "goal-weeks": "Giữ lời cam kết",
    "question-explorer": "Chinh phục câu hỏi",
    "replay-explorer": "Khám phá quyết định",
    "first-answer": "Bắt đầu hành trình",
    "first-evaluation": "Được đánh giá",
    "first-session": "Hoàn thành phiên đầu",
    "weekly-rhythm": "Giữ nhịp học",
    "persistent-practice": "Chăm chỉ luyện tập",
    "evidence-answer": "Trả lời có căn cứ",
    "improved-revision": "Sửa bài tiến bộ",
    "topic-explorer": "Khám phá chủ đề",
    "rising-skill": "Năng lực đang lên",
    "learning-milestone": "Hoàn thành một chặng",
}


class NotificationService:
    def __init__(
        self,
        repository: NotificationStore,
        *,
        session_repo: SessionRepository | None = None,
        evaluation_repo: EvaluationRepository | None = None,
    ) -> None:
        self._repository = repository
        self._session_repo = session_repo
        self._evaluation_repo = evaluation_repo

    def bind_assessment_repos(
        self,
        *,
        session_repo: SessionRepository,
        evaluation_repo: EvaluationRepository | None = None,
    ) -> None:
        """Attach session/evaluation stores so multi-question grading notifies once per session."""
        if self._session_repo is None:
            self._session_repo = session_repo
        if self._evaluation_repo is None and evaluation_repo is not None:
            self._evaluation_repo = evaluation_repo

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
            title=(
                "Phiên luyện phỏng vấn đã hoàn tất"
                if completed
                else "Phiên luyện phỏng vấn đã kết thúc sớm"
            ),
            message=(
                "Mở tổng kết để xem lại tiến độ và các câu trả lời trong phiên."
                if completed
                else "Các câu chưa nộp được ghi nhận là chưa trả lời. Mở tổng kết để xem các câu đã nộp."
            ),
            target_url=f"/sessions/{quote(str(session.id), safe='')}/summary",
        )

    def record_evaluation(self, session: Session, answer: Answer, result: EvaluationResult) -> None:
        """Emit session-level assessment notifications without per-question spam (P0-02)."""
        if session.state not in {SessionState.COMPLETED, SessionState.ENDED_EARLY}:
            return
        if result.status not in {EvaluationStatus.COMPLETED, EvaluationStatus.FAILED}:
            return

        session_id_enc = quote(str(session.id), safe="")
        is_single_practice = (
            len(session.question_refs) == 1
            or session.session_kind is SessionKind.PRACTICE_SINGLE
        )

        if is_single_practice:
            answer_id_enc = quote(str(answer.id), safe="")
            if result.status is EvaluationStatus.COMPLETED:
                title = "Kết quả đánh giá đã sẵn sàng"
                message = "Mở phản hồi rubric để xem điểm và bằng chứng trong câu trả lời của bạn."
            else:
                title = "Đánh giá chưa hoàn tất"
                message = "Câu trả lời vẫn được lưu. Mở trạng thái đánh giá để xem liệu có thể thử lại."
            self._record(
                owner_token_hash=session.owner_token_hash,
                event_key=f"session:{session.id}:assessment:v{result.version}:{result.status.value}",
                category=NotificationCategory.ASSESSMENT,
                title=title,
                message=message,
                target_url=(
                    f"/sessions/{session_id_enc}/review?answer_id={answer_id_enc}&revision={answer.revision}"
                ),
            )
            return

        # Multi-question session: wait until every submitted answer in the session has reached
        # a terminal evaluation state, then emit a single session-level notification.
        has_failed = result.status is EvaluationStatus.FAILED
        version_sum = result.version
        if self._session_repo is not None and self._evaluation_repo is not None:
            latest_by_q: dict[VersionedRef[QuestionId], Answer] = {}
            for item in self._session_repo.list_answers_for_session(session.id):
                if item.question_ref not in session.question_refs:
                    continue
                prev = latest_by_q.get(item.question_ref)
                if prev is None or item.revision > prev.revision:
                    latest_by_q[item.question_ref] = item
            if not latest_by_q:
                return
            has_failed = False
            version_sum = 0
            for saved_ans in latest_by_q.values():
                ev = self._evaluation_repo.get_latest_evaluation_for_answer(saved_ans.ref)
                if ev is None or ev.status not in {
                    EvaluationStatus.COMPLETED,
                    EvaluationStatus.FAILED,
                }:
                    return
                if ev.status is EvaluationStatus.FAILED:
                    has_failed = True
                version_sum += ev.version

        if has_failed:
            title = "Đánh giá phiên chưa hoàn tất toàn bộ"
            message = "Câu trả lời gốc vẫn được lưu nguyên vẹn. Mở tổng kết phiên để thử đánh giá lại."
            outcome_key = f"partial_failure:v{version_sum}"
        else:
            title = "Kết quả đánh giá phiên đã sẵn sàng"
            message = "Mở tổng kết phiên để xem nhận xét và bằng chứng cho các câu đã nộp."
            outcome_key = "completed"

        self._record(
            owner_token_hash=session.owner_token_hash,
            event_key=f"session:{session.id}:assessment:{outcome_key}",
            category=NotificationCategory.ASSESSMENT,
            title=title,
            message=message,
            target_url=f"/sessions/{session_id_enc}/summary",
        )

    def record_badge_earned(
        self, owner_token_hash: str, badge: BadgeDefinition, *, level: int = 1,
    ) -> bool:
        badge_name = _BADGE_TITLES_VI.get(badge.id, badge.id)
        if level > 1:
            badge_name += " · " + ("Đồng", "Bạc", "Vàng", "Kim cương")[level - 1]
        badge_anchor = quote(badge.id, safe="")
        return self._record(
            owner_token_hash=owner_token_hash,
            event_key=f"badge:{badge.award_key(level)}:earned",
            category=NotificationCategory.BADGE,
            title=f"Nhận huy hiệu mới: {badge_name}",
            message=(
                f"Bạn vừa mở khóa huy hiệu “{badge_name}”. "
                "Mở bộ sưu tập huy hiệu để xem chi tiết."
            ),
            target_url=f"/badges#badge-title-{badge_anchor}",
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


__all__ = ["NotificationRepository", "NotificationService"]
