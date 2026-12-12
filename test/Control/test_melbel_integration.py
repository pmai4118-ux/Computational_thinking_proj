"""End-to-end SQLite integration tests for the unified MelBel MVC-S composition root."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from source.config import load_settings
from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.main import create_app
from test.fixtures.session_flow import (
    ensure_authenticated_client,
    wait_for_evaluation_queue,
)


def _make_app(db_path: Path):
    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(db_path),
        }
    )
    return create_app(settings=settings)


def test_melbel_unified_dag_jd_diagnostic_s6_replay_and_learning_path_sqlite_roundtrip(
    tmp_path: Path,
) -> None:
    """Verify full cross-feature DAG & SQLite v4 round-trip across JD -> Diagnostic -> S6 -> Replay -> D10."""
    db_path = tmp_path / "melbel_e2e.sqlite3"
    app = _make_app(db_path)

    jd_text = (
        "Backend Developer Fresher (Python / FastAPI / PostgreSQL)\n"
        "Easy Apply · Over 100 applicants\n"
        "Must have:\n"
        "- Python, FastAPI, RESTful APIs, pagination, idempotency webhook.\n"
        "- PostgreSQL transactions, row locking, SQLAlchemy query performance.\n"
        "- Redis cache-aside & rate limiting, pytest unit/concurrency testing.\n"
        "Điểm cộng: Docker, CI/CD, Kubernetes, AWS.\n"
        "Phúc lợi: BHXH đầy đủ, lương tháng 13.\n"
    )

    with TestClient(app) as client:
        owner_token = ensure_authenticated_client(client)

        # 1. Analyze LinkedIn JD & verify D11 3-group preparation_pack + highlight_spans
        jd_res = client.post("/api/jd-analyses", json={"raw_text": jd_text})
        assert jd_res.status_code == 201
        jd_detail = jd_res.json()
        jd_id = jd_detail["analysis_id"]
        assert jd_detail["raw_text"] == jd_text
        assert jd_detail["title"] is None
        assert jd_detail["ai_prep_status"] == "completed"
        assert len(jd_detail["highlight_spans"]) >= 4
        prep = jd_detail["preparation_pack"]
        assert prep is not None
        assert len(prep["needs_training_items"]) >= 3
        assert len(prep["out_of_scope_items"]) >= 1

        jd_page = client.get(f"/jd/{jd_id}")
        assert jd_page.status_code == 200
        assert "1. Đã có căn cứ trong hồ sơ" in jd_page.text
        assert "2. Cần luyện thêm" in jd_page.text
        assert "topic." not in jd_page.text

        # 2. First multi-question session seeded with jd_analysis_id -> Diagnostic Mode B (7 Q)
        sess_res = client.post(
            "/api/sessions",
            json={
                "level": "fresher",
                "track": "python_backend",
                "language": "vi",
                "evaluation_timing": "after_session",
                "jd_analysis_id": jd_id,
            },
        )
        assert sess_res.status_code == 201
        sess = sess_res.json()
        sid = sess["session_id"]
        assert sess["session_kind"] == "diagnostic"
        assert sess["jd_analysis_id"] == jd_id
        assert sess["progress"]["total_questions"] == 7

        # Answer questions until we submit at least one technical_case, leaving remaining unanswered
        case_answer_id: str | None = None
        answered_so_far = 0
        while sess["current_question"] is not None and answered_so_far < 5:
            q = sess["current_question"]
            is_case = q["category"] == "technical_case"
            ans_body = (
                "Em kiểm tra điều kiện tại ứng dụng rồi mới trừ tồn kho ở câu lệnh sau mà chưa khóa dòng."
                if is_case
                else "Giải thích ngắn chưa đủ toàn bộ ý tiêu chí."
            )
            sub = client.post(
                f"/api/sessions/{sid}/answers",
                json={
                    "question_id": q["id"],
                    "question_version": q["version"],
                    "client_submission_id": f"melbel-e2e-{answered_so_far}",
                    "text": ans_body,
                },
            )
            assert sub.status_code == 201
            answered_so_far += 1
            if is_case:
                case_answer_id = sub.json()["answer"]["answer_id"]
            sess = client.post(
                f"/api/sessions/{sid}/next",
                json={"from_question_index": answered_so_far - 1},
            ).json()
            if case_answer_id is not None:
                break

        assert case_answer_id is not None
        assert answered_so_far < 7

        # 3. Trigger S6 Early End -> ENDED_EARLY, unanswered stay None (never 0)
        ended_res = client.post(
            f"/api/sessions/{sid}/end", json={"reason": "student_requested"}
        )
        assert ended_res.status_code == 200
        wait_for_evaluation_queue(app)

        summary = client.get(f"/api/sessions/{sid}/summary").json()
        assert summary["state"] == "ended_early"
        assert summary["total_question_count"] == 7
        unanswered = [o for o in summary["outcomes"] if o["answer_status"] == "unanswered"]
        assert len(unanswered) == 7 - answered_so_far
        assert all(o["total_score"] is None for o in unanswered)

        # 4. Run Decision Replay on the answered technical_case question from ENDED_EARLY session
        replay_res = client.post(
            f"/api/sessions/{sid}/answers/{case_answer_id}/replay"
        )
        assert replay_res.status_code in (200, 201)
        run_data = replay_res.json()
        run_id = run_data["run_id"]

        # 5. Create 5-stage personalized Learning Path combining Profile + JD + Replay blind spots
        plan_res = client.post(
            "/api/learning-paths/plan?language=python",
            json={
                "track": "backend",
                "mode": "confirmed_gaps",
                "hours_per_week": 4,
                "weeks": 2,
                "use_profile": True,
                "confirm_goal": True,
                "jd_analysis_id": jd_id,
            },
        )
        assert plan_res.status_code == 200
        plan = plan_res.json()
        assert plan["plan_id"].startswith("lplan.")
        assert [t["kind"] for t in plan["daily_tasks"]] == ["reading", "exercise"]
        assert all(t["lesson_id"] == "PY01" for t in plan["daily_tasks"])
        assert "feasibility" in plan
        assert "\u2192" not in str(plan)

        # Update progress using lesson_id payload (matching learning_path.js)
        prog_res = client.put(
            "/api/learning-paths/progress",
            json={"language": "python", "lesson_id": "PY01", "completed": True},
        )
        assert prog_res.status_code == 200
        assert prog_res.json()["persisted"] is True
        assert "lesson:PY01" in prog_res.json()["completed_item_keys"]

        cookie_val = owner_token

    # 6. Reopen fresh app against the same SQLite file to verify lossless persistence
    reopened_app = _make_app(db_path)
    with TestClient(reopened_app) as client2:
        client2.cookies.set(OWNER_COOKIE_NAME, cookie_val, domain="testserver.local", path="/")

        jd_reloaded = client2.get(f"/api/jd-analyses/{jd_id}")
        assert jd_reloaded.status_code == 200
        assert jd_reloaded.json()["ai_prep_status"] == "completed"
        assert jd_reloaded.json()["preparation_pack"]["role_summary"] == prep["role_summary"]

        replay_reloaded = client2.get(f"/api/replays/runs/{run_id}")
        assert replay_reloaded.status_code == 200
        assert replay_reloaded.json()["linked_evaluation_id"] is not None

        active_lp = client2.get("/api/learning-paths/active?language=python")
        assert active_lp.status_code == 200
        active_json = active_lp.json()
        assert active_json["has_active_plan"] is True
        assert "lesson:PY01" in active_json["completed_item_keys"]
        assert active_json["active_plan"]["ordered_lessons"]

        profile_page = client2.get("/profile")
        assert profile_page.status_code == 200
        assert "Chưa đủ dữ liệu xu hướng" in profile_page.text
