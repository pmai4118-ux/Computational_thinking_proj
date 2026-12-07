"""Seed a synthetic interview history for the fixture-mode demo account."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta, timezone
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from source.Model.identity import hash_owner_token
from source.Model.interview import Answer, EvaluationTiming, SessionState
from source.Model.repositories.account_repository import SQLiteAccountRepository
from source.Model.ids import AnswerId, SessionId
from source.Model.question import Question
from source.Model.repositories.interfaces import SessionRepository
from source.config import ConfigurationError, ProviderMode, load_settings
from source.Control.schemas import CreateSessionRequest
from source.main import create_app


VIETNAM_OFFSET = timedelta(hours=7)
STANDARD_SESSION_DAYS_AGO = (27, 25, 23, 20, 17, 14, 7, 2)
PRACTICE_DAYS_AGO = (4, 1)
BADGE_DAYS_AGO = {
    "first-answer": 27,
    "first-evaluation": 27,
    "first-session": 27,
    "evidence-answer": 25,
    "weekly-rhythm": 23,
    "persistent-practice": 14,
    "topic-explorer": 17,
    "rising-skill": 2,
}
ANSWER_TEXT = {
    "programming_knowledge": (
        "Em xác định hợp đồng đầu vào trước, sau đó kiểm tra kiểu dữ liệu và giá trị biên. "
        "Với tham số mutable mặc định, em dùng None rồi tạo danh sách riêng trong hàm để "
        "giữa hai lần gọi không dùng chung trạng thái. Em viết kiểm thử cho lần gọi đầu, "
        "lần gọi lặp lại và dữ liệu rỗng."
    ),
    "technical_case": (
        "Em bảo vệ tính nhất quán bằng một transaction có khóa ghi trước khi đọc trạng thái. "
        "Nếu bước cập nhật thất bại thì rollback cả transaction, không để lại bản ghi một phần. "
        "Em kiểm thử hai request đồng thời, retry cùng mã idempotency và xác nhận chỉ có một "
        "kết quả được lưu."
    ),
    "algorithm_explanation": (
        "Em nêu invariant trước vòng lặp rồi giải thích cách mỗi bước giữ invariant đó. "
        "Với bài toán tìm cặp tổng, em lưu các giá trị đã thấy trong hash map và kiểm tra "
        "phần bù trước khi thêm phần tử hiện tại. Cách này chạy O(n) thời gian, O(n) bộ nhớ. "
        "Em cũng kiểm thử phần tử trùng và trường hợp không có đáp án."
    ),
    "ai_code_review": (
        "Em so sánh thay đổi với hợp đồng hiện có trước khi nhận xét. Rủi ro chính là xử lý "
        "lỗi giữa chừng có thể làm retry tạo dữ liệu trùng hoặc làm mất bản nháp. Em đề nghị "
        "kiểm tra quyền sở hữu, tính idempotent và rollback bằng test hồi quy. Kết luận cần "
        "dựa trên code path và kết quả test, không chỉ dựa vào tên hàm."
    ),
}
WEAK_ANSWER = "Em chưa rõ cách xử lý mục này."


def _activity_time(days_ago: int, minute_offset: int = 0) -> datetime:
    local_day = datetime.now(timezone(VIETNAM_OFFSET)).date() - timedelta(days=days_ago)
    local_time = time(hour=9, minute=minute_offset)
    local_value = datetime.combine(local_day, local_time).replace(
        tzinfo=timezone(VIETNAM_OFFSET)
    )
    return local_value.astimezone(UTC)


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def _save_activity_date(
    database_path: Path,
    session_id: SessionId,
    created_at: datetime,
) -> None:
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE sessions SET created_at=?, updated_at=? WHERE id=?",
            (_iso(created_at), _iso(created_at + timedelta(minutes=30)), str(session_id)),
        )


def _write_saved_answer(
    repository: SessionRepository,
    *,
    session_id: SessionId,
    answer_id: AnswerId,
    question: Question,
    text: str,
    submitted_at: datetime,
    submission_id: str,
) -> Answer:
    answer = Answer(
        id=answer_id,
        revision=1,
        session_id=session_id,
        question_ref=question.ref,
        rubric_ref=question.rubric_ref,
        text=text,
        submitted_at=submitted_at,
        client_submission_id=submission_id,
    )
    stored, _replayed = repository.save_answer(answer)
    return stored


def _answer_text(category: str, *, first_session: bool) -> str:
    return WEAK_ANSWER if first_session else ANSWER_TEXT.get(category, ANSWER_TEXT["technical_case"])


def seed_demo_showcase() -> dict[str, object]:
    settings = load_settings()
    if settings.provider is not ProviderMode.FIXTURE:
        raise ConfigurationError("Set EVALUATION_PROVIDER=fixture before seeding demo history.")
    if not settings.demo_account_email or not settings.demo_account_password:
        raise ConfigurationError(
            "Set DEMO_ACCOUNT_EMAIL and DEMO_ACCOUNT_PASSWORD before seeding demo history."
        )

    database_path = settings.database_path.resolve()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    account_repository = SQLiteAccountRepository(database_path)
    app = create_app(settings=settings)
    container = app.state.container
    try:
        account = account_repository.find_by_email(settings.demo_account_email)
        if account is None:
            raise RuntimeError("The configured fixture account was not provisioned.")
        authenticated_account, owner_token = container.auth_controller.authenticate(
            settings.demo_account_email,
            settings.demo_account_password.get_secret_value(),
            "127.0.0.1",
        )
        if authenticated_account.account_id != account.account_id:
            raise RuntimeError("The configured fixture credentials resolved to another account.")
        owner_hash = hash_owner_token(owner_token)
        existing_sessions = container.session_repo.list_sessions_by_owner(owner_hash)
        if existing_sessions:
            raise RuntimeError(
                "The configured demo account already has sessions in this database. "
                "Choose a fresh demo DATABASE_PATH to avoid changing existing history."
            )

        answers_by_session: list[tuple[SessionId, tuple[AnswerId, ...]]] = []
        created_sessions: list[SessionId] = []
        for index, days_ago in enumerate(STANDARD_SESSION_DAYS_AGO, start=1):
            session_dto = container.interview_controller.create_session(
                CreateSessionRequest(
                    role="backend_developer",
                    level="intern_fresher",
                    language="vi",
                    evaluation_timing=EvaluationTiming.AFTER_SESSION,
                    target_question_count=6,
                ),
                owner_token=owner_token,
            )
            session_id = SessionId(session_dto.session_id)
            session = container.session_repo.get_session(session_id)
            if session is None:
                raise RuntimeError(f"Could not reload seeded session {session_id}.")
            created_at = _activity_time(days_ago)
            created_sessions.append(session_id)

            session_answers: list[AnswerId] = []
            for question_index, question_ref in enumerate(session.question_refs):
                question = container.content_repo.get_question(question_ref)
                if question is None:
                    raise RuntimeError(f"Missing approved question {question_ref}.")
                answer_id = AnswerId(f"answer.demo.{index:02d}.{question_index + 1:02d}")
                answer = _write_saved_answer(
                    container.session_repo,
                    session_id=session_id,
                    answer_id=answer_id,
                    question=question,
                    text=_answer_text(question.category, first_session=index == 1),
                    submitted_at=created_at + timedelta(minutes=3 * question_index),
                    submission_id=f"demo-session-{index:02d}-q{question_index + 1:02d}",
                )
                session_answers.append(answer.id)
                advanced = container.session_repo.advance_session(session_id, question_index)
                if advanced.state is SessionState.COMPLETED:
                    break

            _save_activity_date(database_path, session_id, created_at)
            answers_by_session.append((session_id, tuple(session_answers)))

        for practice_index, (days_ago, category) in enumerate(
            zip(PRACTICE_DAYS_AGO, ("programming_knowledge", "technical_case")),
            start=1,
        ):
            candidates = container.content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language="vi",
            )
            question = next(
                (item for item in candidates if item.category == category),
                None,
            )
            if question is None:
                raise RuntimeError(f"No approved practice question for {category}.")
            session = container.question_controller.create_practice_session(
                question_id=str(question.id),
                owner_token=owner_token,
                evaluation_timing=EvaluationTiming.AFTER_SESSION,
            )
            created_at = _activity_time(days_ago)
            answer = _write_saved_answer(
                container.session_repo,
                session_id=session.id,
                answer_id=AnswerId(f"answer.demo.practice.{practice_index:02d}"),
                question=question,
                text=ANSWER_TEXT[category],
                submitted_at=created_at + timedelta(minutes=4),
                submission_id=f"demo-practice-{practice_index:02d}",
            )
            container.session_repo.advance_session(session.id, 0)
            _save_activity_date(database_path, session.id, created_at)
            created_sessions.append(session.id)
            answers_by_session.append((session.id, (answer.id,)))

        for session_id, answer_ids in answers_by_session:
            for answer_id in answer_ids:
                answer = container.session_repo.get_latest_answer(answer_id)
                if answer is None:
                    raise RuntimeError(f"Could not reload seeded answer {answer_id}.")
                container.evaluation_service.evaluate_saved_answer(answer.ref)

        _shift_evaluation_times(database_path, answers_by_session)
        container.profile_service.refresh(owner_hash)
        badges = container.badge_service.read(owner_hash)
        _shift_badge_times(database_path, owner_hash)
        _shift_notification_times(database_path, owner_hash, account.account_id)
        return {
            "email": account.email,
            "display_name": account.display_name,
            "session_count": len(created_sessions),
            "interview_sessions": len(STANDARD_SESSION_DAYS_AGO),
            "skill_practice_sessions": len(PRACTICE_DAYS_AGO),
            "answer_count": sum(len(answer_ids) for _, answer_ids in answers_by_session),
            "earned_badges": tuple(
                str(item.definition.id) for item in badges.badges if item.earned_at is not None
            ),
            "database_path": str(database_path),
        }
    finally:
        container.evaluation_queue.shutdown()
        container.badge_service.close()
        container.decision_replay_service.shutdown()


def _shift_evaluation_times(
    database_path: Path,
    answers_by_session: list[tuple[SessionId, tuple[AnswerId, ...]]],
) -> None:
    with sqlite3.connect(database_path) as connection:
        for _session_id, answer_ids in answers_by_session:
            for answer_id in answer_ids:
                submitted = _answer_time_for_id(connection, answer_id)
                connection.execute(
                    "UPDATE evaluations SET evaluated_at=? WHERE answer_id=? AND answer_revision=1",
                    (_iso(submitted + timedelta(minutes=2)), str(answer_id)),
                )


def _answer_time_for_id(connection: sqlite3.Connection, answer_id: AnswerId) -> datetime:
    row = connection.execute("SELECT submitted_at FROM answers WHERE id=?", (str(answer_id),)).fetchone()
    if row is None:
        raise RuntimeError(f"Missing demo answer {answer_id}.")
    return datetime.fromisoformat(row[0])


def _shift_badge_times(database_path: Path, owner_hash: str) -> None:
    with sqlite3.connect(database_path) as connection:
        for badge_id, days_ago in BADGE_DAYS_AGO.items():
            connection.execute(
                "UPDATE badge_awards SET earned_at=? WHERE owner_token_hash=? AND badge_id=?",
                (_iso(_activity_time(days_ago)), owner_hash, badge_id),
            )


def _shift_notification_times(
    database_path: Path,
    owner_hash: str,
    account_id: str,
) -> None:
    with sqlite3.connect(database_path) as connection:
        first_activity = connection.execute(
            "SELECT MIN(created_at) FROM sessions WHERE owner_token_hash=?",
            (owner_hash,),
        ).fetchone()[0]
        if first_activity is None:
            return
        connection.execute(
            "UPDATE accounts SET created_at=? WHERE id=?",
            (first_activity, account_id),
        )
        connection.execute(
            "UPDATE notifications SET created_at=? "
            "WHERE owner_token_hash=? AND event_key='account:welcome:v1'",
            (first_activity, owner_hash),
        )

        session_rows = connection.execute(
            "SELECT id, created_at FROM sessions WHERE owner_token_hash=?",
            (owner_hash,),
        ).fetchall()
        for session_id, created_at in session_rows:
            latest_evaluation = connection.execute(
                "SELECT MAX(e.evaluated_at) FROM evaluations AS e "
                "JOIN answers AS a ON a.id=e.answer_id AND a.revision=e.answer_revision "
                "WHERE a.session_id=?",
                (session_id,),
            ).fetchone()[0]
            notification_time = latest_evaluation or created_at
            connection.execute(
                "UPDATE notifications SET created_at=? "
                "WHERE owner_token_hash=? AND event_key LIKE ?",
                (notification_time, owner_hash, f"session:{session_id}:%"),
            )

        for badge_id, days_ago in BADGE_DAYS_AGO.items():
            connection.execute(
                "UPDATE notifications SET created_at=? "
                "WHERE owner_token_hash=? AND event_key=?",
                (
                    _iso(_activity_time(days_ago)),
                    owner_hash,
                    f"badge:{badge_id}:earned",
                ),
            )


if __name__ == "__main__":
    summary = seed_demo_showcase()
    print(f"Demo account: {summary['email']} ({summary['display_name']})")
    print(f"Sessions: {summary['session_count']} total, {summary['interview_sessions']} interviews, "
          f"{summary['skill_practice_sessions']} skill practices")
    print(f"Saved answers: {summary['answer_count']}")
    print(f"Earned badges: {', '.join(summary['earned_badges'])}")
    print(f"Database: {summary['database_path']}")
