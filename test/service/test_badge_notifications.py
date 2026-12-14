"""Tests for badge-earned notifications, SQLite migration, and localization."""

from __future__ import annotations

from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sqlite3
from threading import Event
from unittest.mock import Mock, call

import pytest

from source.Model.badge import BADGE_CATALOG, BadgeAward, BadgeCollection
from source.Model.evaluation import (
    AnswerRevisionRef,
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
    Evidence,
)
from source.Model.ids import (
    AnswerId,
    CriterionId,
    EvaluationId,
    QuestionId,
    RubricId,
    SessionId,
    VersionedRef,
)
from source.Model.interview import Answer, EvaluationTiming, Session, SessionState
from source.Model.notification import NotificationCategory
from source.Model.repositories.badge_repository import (
    InMemoryBadgeRepository,
    SQLiteBadgeRepository,
)
from source.Model.repositories.notification_repository import (
    MemoryNotificationRepository,
    NotificationRepository,
)
from source.config import load_settings
from source.main import create_app
from source.service.badge_service import BadgeService
from source.service.notification_service import NotificationService
from source.service.providers.fixture_provider import FixtureProvider
from source.view.i18n import set_current_lang
from source.view.notification_pages import _localize_notification_text
from test.fixtures.session_flow import wait_for_evaluation_queue
from test.Model.test_repository import _seed_question


class _StubSessionRepo:
    def __init__(self, sessions: list[Session], answers: tuple[Answer, ...] = ()) -> None:
        self._sessions = sessions
        self._answers = answers

    def list_sessions_by_owner(self, owner_token_hash: str) -> list[Session]:
        return [s for s in self._sessions if s.owner_token_hash == owner_token_hash]

    def list_history_sessions_by_owner(self, owner_token_hash: str) -> tuple[Session, ...]:
        return tuple(self.list_sessions_by_owner(owner_token_hash))

    def list_answers_for_session(self, session_id: SessionId) -> tuple[Answer, ...]:
        return tuple(answer for answer in self._answers if answer.session_id == session_id)


class _StubEvaluationRepo:
    def __init__(self, evaluations: tuple[EvaluationResult, ...] = ()) -> None:
        self._evaluations = {item.answer_ref: item for item in evaluations}

    def get_completed_evaluation_for_answer(self, answer_ref: AnswerRevisionRef) -> EvaluationResult | None:
        return self._evaluations.get(answer_ref)


class _StubContentRepo:
    def get_question(self, ref):
        return None


class _StubLearningPathRepo:
    def get_active_plan(self, owner_token_hash: str):
        return None


class _StubProfileService:
    class _Report:
        skills = ()

    def build_progression_from_activity(self, activity, evaluations):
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


def test_badges_reuse_history_and_completed_results_for_skill_progress(tmp_path: Path, monkeypatch) -> None:
    app = create_app(settings=load_settings({
        "EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "history.sqlite3"),
    }))
    container = app.state.container
    repo = container.session_repo
    question = repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    )[0]
    criterion = repo.get_rubric(question.rubric_ref).criteria[0]
    owner = "history-owner"
    start = datetime(2026, 12, 7, 3, tzinfo=UTC)
    answers = []
    for index, status in enumerate((CriterionStatus.UNMET, CriterionStatus.MET)):
        submitted = start + timedelta(days=index)
        session = replace(
            _completed_session(owner), id=SessionId(f"session.history.{index}"),
            state=SessionState.IN_PROGRESS, question_refs=(question.ref,), created_at=submitted,
        )
        repo.create_session(session)
        answer = Answer(
            id=AnswerId(f"answer.history.{index}"), revision=1, session_id=session.id,
            question_ref=question.ref, rubric_ref=question.rubric_ref,
            text="Synthetic answer", submitted_at=submitted,
        )
        repo.save_answer(answer)
        answers.append(answer)
        score = criterion.max_score if status is CriterionStatus.MET else 0
        repo.save_evaluation(EvaluationResult(
            id=EvaluationId(f"evaluation.history.{index}"), version=1, status=EvaluationStatus.COMPLETED,
            answer_ref=answer.ref, question_ref=question.ref, rubric_ref=question.rubric_ref,
            criterion_checks=(CriterionCheck(
                criterion_id=criterion.id, status=status, score=score, explanation="Synthetic evaluation",
                evidence=(Evidence(answer_ref=answer.ref, observation="Synthetic observation"),),
            ),),
            total_score=score, maximum_score=criterion.max_score, evaluated_at=submitted,
        ))
        if index == 0:
            repo.advance_session(session.id, 0)

    def rising_skill():
        return next(b for b in container.badge_service.read(owner).badges if b.definition.id == "rising-skill")

    # The second answer counts for days, but its score is still locked.
    assert rising_skill().progress == 0
    repo.update_session(replace(repo.get_session(answers[1].session_id), state=SessionState.ENDED_EARLY))
    reads = {}
    for name in ("list_history_sessions_by_owner", "list_sessions_by_owner",
                 "list_answers_for_session", "get_completed_evaluation_for_answer"):
        reads[name] = Mock(wraps=getattr(repo, name))
        monkeypatch.setattr(repo, name, reads[name])

    assert rising_skill().earned_at is not None
    reads["list_history_sessions_by_owner"].assert_called_once_with(owner)
    reads["list_sessions_by_owner"].assert_not_called()
    assert reads["list_answers_for_session"].call_count == len(answers)
    reads["list_answers_for_session"].assert_has_calls([call(a.session_id) for a in answers], any_order=True)
    assert reads["get_completed_evaluation_for_answer"].call_count == len(answers)
    reads["get_completed_evaluation_for_answer"].assert_has_calls([call(a.ref) for a in answers], any_order=True)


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


def test_badge_results_only_appear_after_session_ends() -> None:
    owner_hash = "owner-hash-4"
    session = replace(_completed_session(owner_hash), state=SessionState.IN_PROGRESS)
    first = Answer(
        id=AnswerId("answer.badge-test"),
        revision=1,
        session_id=session.id,
        question_ref=session.question_refs[0],
        rubric_ref=VersionedRef(RubricId("rubric.badge-test"), 1),
        text="Ví dụ",
        submitted_at=datetime.now(UTC),
    )
    revised = replace(first, revision=2, text="Ví dụ đã sửa")

    def evaluation(answer: Answer, score: int) -> EvaluationResult:
        return EvaluationResult(
            id=EvaluationId(f"eval.{answer.id}-{answer.revision}"),
            version=1,
            status=EvaluationStatus.COMPLETED,
            answer_ref=answer.ref,
            question_ref=answer.question_ref,
            rubric_ref=answer.rubric_ref,
            criterion_checks=(CriterionCheck(
                criterion_id=CriterionId("criterion.badge-test"),
                status=CriterionStatus.MET if score else CriterionStatus.UNMET,
                score=score,
                evidence=(Evidence(answer.ref, quote="Ví dụ", start_offset=0, end_offset=5),),
                explanation="Ví dụ được chấm theo tiêu chí.",
            ),),
            total_score=score,
            maximum_score=1,
        )

    # Two separate submissions to the same question can each improve.
    other_session = replace(session, id=SessionId("session.badge-test-2"))
    other = replace(first, id=AnswerId("answer.other"), session_id=other_session.id)
    other_revised = replace(other, revision=2, text=revised.text)
    sessions = [session, other_session]
    notification_service = NotificationService(MemoryNotificationRepository())
    service = BadgeService(
        badge_repository=InMemoryBadgeRepository(),
        content_repository=_StubContentRepo(),
        session_repository=_StubSessionRepo(sessions, (first, revised, other, other_revised)),
        evaluation_repository=_StubEvaluationRepo((
            evaluation(first, 0), evaluation(revised, 1), evaluation(other, 0), evaluation(other_revised, 1),
        )),
        learning_path_repository=_StubLearningPathRepo(),
        competency_profile_service=_StubProfileService(),
        notification_service=notification_service,
    )

    progress = service.read(owner_hash)
    assert {item.definition.id for item in progress.badges if item.is_earned} == {"first-answer"}
    assert notification_service.counts_for_owner(owner_hash)["badge"] == 1

    sessions[0] = replace(session, state=SessionState.ENDED_EARLY)
    progress = service.read(owner_hash)
    assert {item.definition.id for item in progress.badges if item.is_earned} == {
        "first-answer", "first-evaluation", "evidence-answer", "improved-revision",
    }
    assert notification_service.counts_for_owner(owner_hash)["badge"] == 4
    assert next(b for b in progress.badges if b.definition.id == "improved-revision").level_progress == 1

    sessions[1] = replace(other_session, state=SessionState.COMPLETED)
    progress = service.read(owner_hash)
    assert next(b for b in progress.badges if b.definition.id == "improved-revision").level_progress == 2


def test_badge_refresh_reconciles_again_if_activity_arrives_during_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = BadgeService(
        badge_repository=InMemoryBadgeRepository(),
        content_repository=_StubContentRepo(),
        session_repository=_StubSessionRepo([]),
        evaluation_repository=_StubEvaluationRepo(),
        learning_path_repository=_StubLearningPathRepo(),
        competency_profile_service=_StubProfileService(),
    )
    first_read_started = Event()
    release_first_read = Event()
    read_owners: list[str] = []

    def read(owner_token_hash: str) -> BadgeCollection:
        read_owners.append(owner_token_hash)
        if len(read_owners) == 1:
            first_read_started.set()
            release_first_read.wait(timeout=5)
        return BadgeCollection((), 0)

    monkeypatch.setattr(service, "read", read)
    try:
        service.refresh_after_activity("owner-1")
        assert first_read_started.wait(timeout=5)
        service.refresh_after_activity("owner-1")
        service.refresh_after_activity("owner-1")
        service.refresh_after_activity("owner-2")
    finally:
        release_first_read.set()
        service.close()
    assert read_owners.count("owner-1") == 2
    assert read_owners.count("owner-2") == 1


@pytest.mark.parametrize("evaluation_before_finish", [False, True])
def test_finished_and_evaluated_session_awards_badges_without_a_catalog_read(
    tmp_path: Path, evaluation_before_finish: bool,
) -> None:
    app = create_app(
        settings=load_settings({
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "badges.sqlite3"),
        }),
        interpreter=FixtureProvider(),
        auto_seed=False,
    )
    container = app.state.container
    now = datetime.now(UTC)
    question, _ = _seed_question(container.content_repo, now)
    owner_hash = "owner-session-wiring"
    session = replace(
        _completed_session(owner_hash),
        state=SessionState.IN_PROGRESS,
        question_refs=(question.ref,),
        created_at=now,
        evaluation_timing=(
            EvaluationTiming.PER_QUESTION if evaluation_before_finish
            else EvaluationTiming.AFTER_SESSION
        ),
    )
    container.session_repo.create_session(session)
    submitted = container.interview_service.submit_answer(
        session_id=session.id,
        owner_token_hash=owner_hash,
        question_ref=question.ref,
        text="Atomic update and rollback.",
        client_submission_id="badge-wiring-submission",
    )

    def submit_evaluation() -> None:
        container.evaluation_queue.enqueue(submitted.answer.ref)
        wait_for_evaluation_queue(app)
        result = container.evaluation_repo.get_completed_evaluation_for_answer(
            submitted.answer.ref
        )
        assert result is not None and result.status is EvaluationStatus.COMPLETED

    try:
        if evaluation_before_finish:
            submit_evaluation()
            assert container.badge_repo.list_awards(owner_hash) == ()

        snapshot = container.interview_service.get_owned_session(
            session_id=session.id, owner_token_hash=owner_hash,
        )
        assert snapshot.session.state is SessionState.COMPLETED
        assert "first-session" in {
            award.badge_id for award in container.badge_repo.list_awards(owner_hash)
        }

        if not evaluation_before_finish:
            # Drain the finish-triggered refresh before grading can add its result.
            container.badge_service._executor.submit(lambda: None).result(timeout=5)
            assert "first-evaluation" not in {
                award.badge_id for award in container.badge_repo.list_awards(owner_hash)
            }
            submit_evaluation()
    finally:
        container.evaluation_queue.shutdown()
        container.badge_service.close()
        container.decision_replay_service.shutdown()

    assert {"first-session", "first-evaluation"} <= {
        award.badge_id for award in container.badge_repo.list_awards(owner_hash)
    }
    notices = container.notification_service.list_for_owner(
        owner_hash, category=NotificationCategory.BADGE,
    )
    assert {"badge:first-session:earned", "badge:first-evaluation:earned"} <= {
        notice.event_key for notice in notices
    }


@pytest.mark.parametrize("has_stale_migration", [False, True])
def test_sqlite_notification_repository_migrates_legacy_check_constraint(
    tmp_path: Path, has_stale_migration: bool,
) -> None:
    db_path = tmp_path / "legacy-notifications.sqlite3"
    with closing(sqlite3.connect(db_path)) as conn, conn:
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
        if has_stale_migration:
            conn.execute("CREATE TABLE notifications__migrated (id TEXT PRIMARY KEY)")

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


def test_session_assessment_notification_english_localization() -> None:
    set_current_lang("en")
    try:
        title, message = _localize_notification_text(
            "Kết quả đánh giá phiên đã sẵn sàng",
            "Mở tổng kết phiên để xem nhận xét và bằng chứng cho các câu đã nộp.",
        )
        early_title, early_message = _localize_notification_text(
            "Phiên luyện phỏng vấn đã kết thúc sớm",
            "Các câu chưa nộp được ghi nhận là chưa trả lời. Mở tổng kết để xem các câu đã nộp.",
        )
    finally:
        set_current_lang("vi")

    assert title == "Session evaluation results ready"
    assert "session summary" in message.lower()
    assert early_title == "Interview session ended early"
    assert "unanswered" in early_message.lower()


@pytest.mark.parametrize("has_stale_migration", [False, True])
def test_sqlite_badge_repository_migrates_legacy_xp_reward_column(
    tmp_path: Path, has_stale_migration: bool,
) -> None:
    db_path = tmp_path / "legacy-badges.sqlite3"
    earned_at = datetime.now(UTC)
    with closing(sqlite3.connect(db_path)) as conn, conn:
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
        if has_stale_migration:
            conn.execute("CREATE TABLE badge_awards__migrated (badge_id TEXT NOT NULL)")

    repo = SQLiteBadgeRepository(db_path)
    assert repo.award_once(
        "owner-legacy", BadgeAward(badge_id="first-session", earned_at=earned_at)
    ) is True
    awards = repo.list_awards("owner-legacy")
    assert {award.badge_id for award in awards} == {"first-answer", "first-session"}
