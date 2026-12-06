"""Tests for badge-earned notifications, SQLite migration, and localization."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
import sqlite3

from source.Model.badge import BADGE_CATALOG, BadgeAward
from source.Model.ids import QuestionId, RubricId, SessionId, VersionedRef
from source.Model.interview import Session, SessionState
from source.Model.notification import NotificationCategory
from source.Model.repositories.badge_repository import (
    InMemoryBadgeRepository,
    SQLiteBadgeRepository,
)
from source.Model.repositories.notification_repository import (
    MemoryNotificationRepository,
    NotificationRepository,
)
from source.service.badge_service import BadgeService
from source.service.notification_service import NotificationService
from source.view.i18n import set_current_lang
from source.view.notification_pages import _localize_notification_text


class _StubSessionRepo:
    def __init__(self, sessions: list[Session]) -> None:
        self._sessions = sessions

    def list_sessions_by_owner(self, owner_token_hash: str) -> list[Session]:
        return [s for s in self._sessions if s.owner_token_hash == owner_token_hash]

    def list_answers_for_session(self, session_id: SessionId) -> list:
        return []


class _StubEvaluationRepo:
    def get_completed_evaluation_for_answer(self, answer_ref):
        return None


class _StubContentRepo:
    def get_question(self, ref):
        return None


class _StubLearningPathRepo:
    def get_active_plan(self, owner_token_hash: str):
        return None


class _StubProfileService:
    class _Report:
        skills = ()

    def build_progression(self, owner_token_hash: str):
        return self._Report()


class _FailingNotificationService(NotificationService):
    def record_badge_earned(self, owner_token_hash: str, badge) -> bool:
        raise RuntimeError("notification store offline")


def _completed_session(owner_hash: str) -> Session:
    return Session(
        id=SessionId("session.badge-test-1"),
        owner_token_hash=owner_hash,
        role="Backend Intern",
        level="intern",
        language="vi",
        state=SessionState.COMPLETED,
        question_refs=(VersionedRef(QuestionId("q.1"), 1),),
        created_at=datetime.now(UTC),
    )


def test_badge_read_emits_notification_once_per_earned_badge() -> None:
    owner_hash = "owner-hash-1"
    notification_repo = MemoryNotificationRepository()
    notification_service = NotificationService(notification_repo)
    service = BadgeService(
        badge_repository=InMemoryBadgeRepository(),
        content_repository=_StubContentRepo(),
        session_repository=_StubSessionRepo([_completed_session(owner_hash)]),
        evaluation_repository=_StubEvaluationRepo(),
        learning_path_repository=_StubLearningPathRepo(),
        competency_profile_service=_StubProfileService(),
        notification_service=notification_service,
    )

    first_collection = service.read(owner_hash)
    second_collection = service.read(owner_hash)

    assert first_collection.earned_count == 1
    assert second_collection.earned_count == 1

    notifications = notification_service.list_for_owner(
        owner_hash, category=NotificationCategory.BADGE
    )
    assert len(notifications) == 1
    note = notifications[0]
    assert note.category is NotificationCategory.BADGE
    assert note.event_key == "badge:first-session:earned"
    assert note.title == "Nhận huy hiệu mới: Hoàn thành phiên đầu"
    assert "XP" not in note.message
    assert "Hoàn thành phiên đầu" in note.message
    assert note.target_url == "/badges#badge-title-first-session"

    counts = notification_service.counts_for_owner(owner_hash)
    assert counts["badge"] == 1
    assert counts["unread"] == 1


def test_award_completed_session_emits_notification_once() -> None:
    owner_hash = "owner-hash-2"
    notification_repo = MemoryNotificationRepository()
    notification_service = NotificationService(notification_repo)
    service = BadgeService(
        badge_repository=InMemoryBadgeRepository(),
        content_repository=_StubContentRepo(),
        session_repository=_StubSessionRepo([_completed_session(owner_hash)]),
        evaluation_repository=_StubEvaluationRepo(),
        learning_path_repository=_StubLearningPathRepo(),
        competency_profile_service=_StubProfileService(),
        notification_service=notification_service,
    )

    service.award_completed_session(owner_hash)
    service.award_completed_session(owner_hash)

    notifications = notification_service.list_for_owner(
        owner_hash, category=NotificationCategory.BADGE
    )
    assert len(notifications) == 1
    assert notifications[0].event_key == "badge:first-session:earned"


def test_notification_failure_does_not_block_badge_award() -> None:
    owner_hash = "owner-hash-3"
    badge_repo = InMemoryBadgeRepository()
    failing_notifications = _FailingNotificationService(MemoryNotificationRepository())
    service = BadgeService(
        badge_repository=badge_repo,
        content_repository=_StubContentRepo(),
        session_repository=_StubSessionRepo([_completed_session(owner_hash)]),
        evaluation_repository=_StubEvaluationRepo(),
        learning_path_repository=_StubLearningPathRepo(),
        competency_profile_service=_StubProfileService(),
        notification_service=failing_notifications,
    )

    collection = service.read(owner_hash)
    assert collection.earned_count == 1
    assert len(badge_repo.list_awards(owner_hash)) == 1


def test_sqlite_notification_repository_migrates_legacy_check_constraint(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy-notifications.sqlite3"
    with sqlite3.connect(db_path) as conn, conn:
        conn.execute(
            """CREATE TABLE notifications (
                id TEXT PRIMARY KEY,
                owner_token_hash TEXT NOT NULL,
                event_key TEXT NOT NULL,
                category TEXT NOT NULL CHECK (category IN ('interview', 'assessment', 'account')),
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                target_url TEXT NOT NULL,
                created_at TEXT NOT NULL,
                read_at TEXT,
                UNIQUE (owner_token_hash, event_key)
            )"""
        )
        conn.execute(
            """INSERT INTO notifications (
                id, owner_token_hash, event_key, category, title, message, target_url, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "notification.legacy1",
                "owner-legacy",
                "account:welcome:v1",
                "account",
                "Hoàn thiện hồ sơ cá nhân",
                "Thêm thông tin học tập.",
                "/auth/account",
                datetime.now(UTC).isoformat(),
            ),
        )

    repo = NotificationRepository(db_path)
    service = NotificationService(repo)
    first_badge = next(item for item in BADGE_CATALOG if item.id == "first-answer")
    assert service.record_badge_earned("owner-legacy", first_badge) is True

    all_notes = service.list_for_owner("owner-legacy")
    assert len(all_notes) == 2
    assert {n.category for n in all_notes} == {
        NotificationCategory.ACCOUNT,
        NotificationCategory.BADGE,
    }
    counts = service.counts_for_owner("owner-legacy")
    assert counts["account"] == 1
    assert counts["badge"] == 1
    assert counts["total"] == 2


def test_badge_notification_english_localization() -> None:
    vi_title = "Nhận huy hiệu mới: Bắt đầu hành trình"
    vi_message = (
        "Bạn vừa mở khóa huy hiệu “Bắt đầu hành trình”. "
        "Mở bộ sưu tập huy hiệu để xem chi tiết."
    )
    set_current_lang("en")
    try:
        en_title, en_message = _localize_notification_text(vi_title, vi_message)
    finally:
        set_current_lang("vi")

    assert en_title == "New badge earned: Start the journey"
    assert en_message == (
        "You unlocked the “Start the journey” badge. "
        "Open your badge collection to view details."
    )


def test_sqlite_badge_repository_migrates_legacy_xp_reward_column(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy-badges.sqlite3"
    earned_at = datetime.now(UTC)
    with sqlite3.connect(db_path) as conn, conn:
        conn.execute(
            """CREATE TABLE badge_awards (
                owner_token_hash TEXT NOT NULL,
                badge_id TEXT NOT NULL,
                xp_reward INTEGER NOT NULL CHECK (xp_reward > 0),
                earned_at TEXT NOT NULL,
                PRIMARY KEY (owner_token_hash, badge_id)
            )"""
        )
        conn.execute(
            """INSERT INTO badge_awards (owner_token_hash, badge_id, xp_reward, earned_at)
            VALUES (?, ?, ?, ?)""",
            ("owner-legacy", "first-answer", 20, earned_at.isoformat()),
        )

    repo = SQLiteBadgeRepository(db_path)
    assert repo.award_once(
        "owner-legacy", BadgeAward(badge_id="first-session", earned_at=earned_at)
    ) is True
    awards = repo.list_awards("owner-legacy")
    assert {award.badge_id for award in awards} == {"first-answer", "first-session"}
