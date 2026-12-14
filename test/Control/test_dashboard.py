"""Acceptance tests for the real-time Dashboard page (/dashboard) and API (/api/dashboard)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from source.config import ProviderMode, Settings
from source.Control.interview_controller import OWNER_COOKIE_NAME, hash_owner_token
from source.main import create_app
from source.Model.evaluation import (
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
    Evidence,
)
from source.Model.ids import AnswerId, CriterionId, EvaluationId, QuestionId, RubricId, SessionId, VersionedRef
from source.Model.interview import Answer, EvaluationTiming, Session, SessionState
from source.service import content_localization_service
from source.service.dashboard_service import DashboardService, _format_session_title
from test.fixtures.repositories import InMemoryRepositoryStore
from test.fixtures.session_flow import ensure_authenticated_client


def _make_app(tmp_path: Path):
    store = InMemoryRepositoryStore()
    settings = Settings(
        provider=ProviderMode.FIXTURE,
        database_path=tmp_path / "dashboard_unused.sqlite3",
        gemini_timeout_seconds=10.0,
    )
    app = create_app(
        settings=settings,
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
        auto_seed=True,
    )
    return app, store


def test_dashboard_empty_state_top_navigation_and_three_card_layout(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path)

    with TestClient(app) as client:
        registered = client.post("/auth/register", headers={"Origin": "http://testserver"}, data={
            "display_name": "Kiểm tra điều hướng",
            "email": "navigation@example.test",
            "password": "Local-Fixture-Only-2026!",
            "password_confirm": "Local-Fixture-Only-2026!",
            "next": "/",
        })
        assert registered.status_code == 200
        home = client.get("/")
        assert home.status_code == 200
        assert 'id="app-sidebar"' not in home.text
        navigation = home.text.split('id="app-navigation">', 1)[1].split("</nav>", 1)[0]
        assert 'href="/"' not in navigation
        dash_idx = navigation.index('href="/dashboard"')
        interview_idx = navigation.index('href="/interview"')
        assert dash_idx < interview_idx
        assert "Hôm nay" in navigation

        # Dashboard SSR page
        page = client.get("/dashboard")
        assert page.status_code == 200
        assert "no-store" in page.headers.get("cache-control", "")
        assert 'href="/dashboard" aria-current="page"' in page.text
        assert "data-dash-stats-card" in page.text
        assert "data-dash-ring-trigger" in page.text
        assert "dash-progress-tabs" not in page.text
        assert "dash-tab-rubric" not in page.text
        assert "dash-panel-rubric" not in page.text
        assert "data-dash-ring-rubric-view" not in page.text
        assert "Nền tảng" in page.text
        assert "Vận dụng" in page.text
        assert "Trung bình" in page.text
        assert "Nâng cao" in page.text
        assert "Chưa có câu hỏi" in page.text
        from source.service.question_bank_service import QuestionBankService
        seed_qs = QuestionBankService().validate()[0].questions
        expected_total = len(seed_qs)
        expected_families = sum(1 for q in seed_qs if q.language == "vi")
        expected_foundational_fams = sum(1 for q in seed_qs if q.language == "vi" and q.difficulty == "foundational")
        expected_applied_fams = sum(1 for q in seed_qs if q.language == "vi" and q.difficulty == "applied")

        assert f'<span data-dash-q-total>{expected_families}</span>' in page.text
        assert f'data-diff-total>{expected_foundational_fams}<' in page.text
        assert f'data-diff-total>{expected_applied_fams}<' in page.text
        assert 'data-diff-total>0<' not in page.text
        assert "dash-kpi-card" not in page.text
        assert "Nhịp luyện tập tuần này" not in page.text
        assert "dash-heatmap-card" in page.text
        assert "dash-history-card" not in page.text
        assert "dash-stats-footer" not in page.text
        assert "dash-ring-bottom" not in page.text
        assert "dash-hm-stats" not in page.text
        assert "dash-heatmap-readout" not in page.text
        assert 'value="90d"' not in page.text
        assert "dash-activity-section" in page.text
        assert "data-dash-hm4w-grid" in page.text
        assert "data-dash-activity-host" in page.text
        assert page.text.index("data-dash-hm4w-grid") < page.text.index("data-dash-activity-host")
        assert 'id="dash-year-modal"' in page.text
        assert "Gamification" not in page.text
        # Public translation catalogs contain arbitrary key hashes; inspect the
        # visible page rather than matching digits inside its JSON bootstrap.
        import re
        visible_html = re.sub(r"<script\b[^>]*>.*?</script>", "", page.text, flags=re.S)
        assert "420" not in visible_html

        # Dashboard JSON API empty state
        api_resp = client.get("/api/dashboard")
        assert api_resp.status_code == 200
        assert "no-store" in api_resp.headers.get("cache-control", "")
        payload = api_resp.json()
        assert payload["resume_session_id"] is None
        assert payload["history_total"] == 0
        assert payload["recent_sessions"] == []
        assert payload["kpis"]["unique_questions_solved"] == 0
        assert payload["kpis"]["question_bank_total"] == expected_total
        assert payload["kpis"]["question_family_total"] == expected_families
        assert payload["kpis"]["unique_families_solved"] == 0
        assert payload["kpis"]["unique_families_attempting"] == 0
        assert payload["kpis"]["attempting_questions_count"] == 0
        breakdown = payload["kpis"]["difficulty_breakdown"]
        assert [b["difficulty"] for b in breakdown] == ["foundational", "applied", "intermediate", "advanced"]
        assert sum(b["total"] for b in breakdown) == payload["kpis"]["question_bank_total"] == expected_total
        assert sum(b["solved"] for b in breakdown) == 0
        assert [b["family_total"] for b in breakdown] == [expected_foundational_fams, expected_applied_fams, 0, 0]
        assert sum(b["family_total"] for b in breakdown) == payload["kpis"]["question_family_total"] == expected_families
        assert sum(b["family_solved"] for b in breakdown) == 0
        assert payload["kpis"]["rubric_average_percent"] is None
        assert payload["kpis"]["current_streak_days"] == 0
        assert payload["kpis"]["longest_streak_days"] == 0
        heatmap_days = payload["heatmap"]["days"]
        assert sum(not day["is_future"] for day in heatmap_days) in (365, 366)
        assert heatmap_days[-1]["weekday_index"] == 6
        assert payload["heatmap"]["total_activities_52w"] == 0
        assert payload["heatmap"]["total_active_days_52w"] == 0
        assert payload["heatmap"]["selected_year"] is None
        assert payload["heatmap"]["available_years"] == []
        assert payload["activity_events"] == []


def test_dashboard_updates_in_real_time_across_session_lifecycle_and_isolates_owners(
    tmp_path: Path,
) -> None:
    app, _ = _make_app(tmp_path)

    with TestClient(app) as owner, TestClient(app) as stranger:
        ensure_authenticated_client(owner)
        ensure_authenticated_client(stranger)
        # 1. Start a session and answer the first question (with a code block)
        created = owner.post(
            "/api/sessions",
            json={
                "role": "backend_developer",
                "level": "intern_fresher",
                "language": "vi",
                "evaluation_timing": "after_session",
            },
        )
        assert created.status_code == 201
        session_data = created.json()
        session_id = session_data["session_id"]
        q1 = session_data["current_question"]

        sub = owner.post(
            f"/api/sessions/{session_id}/answers",
            json={
                "question_id": q1["id"],
                "question_version": q1["version"],
                "client_submission_id": "dash-sub-1",
                "text": "Giải thích chi tiết cách xử lý:\n\n```python\ndef solve(x):\n    return x\n```",
            },
        )
        assert sub.status_code == 201

        # Owner immediately sees live KPIs, today's heatmap activity, contribution events, and resume link
        live = owner.get("/api/dashboard").json()
        assert live["resume_session_id"] == session_id
        assert live["history_total"] == 1
        assert len(live["recent_sessions"]) == 1
        assert live["recent_sessions"][0]["state"] == "in_progress"
        assert live["kpis"]["answered_questions_total"] == 1
        assert live["kpis"]["unique_questions_solved"] == 1
        assert live["kpis"]["attempting_questions_count"] >= 1
        assert sum(b["solved"] for b in live["kpis"]["difficulty_breakdown"]) == 1
        assert live["kpis"]["experience_points"] == 10
        assert live["kpis"]["code_answered_count"] == 1
        assert live["kpis"]["current_streak_days"] == 1
        assert live["kpis"]["longest_streak_days"] == 1
        assert live["heatmap"]["total_activities_52w"] >= 2
        assert live["heatmap"]["total_active_days_52w"] == 1
        today_cells = [d for d in live["heatmap"]["days"] if d["is_today"]]
        assert len(today_cells) == 1
        assert today_cells[0]["answers_count"] == 1
        assert today_cells[0]["sessions_count"] == 1
        assert today_cells[0]["level"] >= 1
        session_event_types = {
            ev["event_type"] for ev in live["activity_events"] if ev["session_id"] == session_id
        }
        assert session_event_types == {"session_started", "answers_submitted"}

        # Stranger browser stays completely isolated
        stranger_data = stranger.get("/api/dashboard").json()
        assert stranger_data["history_total"] == 0
        assert stranger_data["kpis"]["answered_questions_total"] == 0
        assert stranger_data["resume_session_id"] is None


def test_dashboard_service_keeps_unresolved_distinct_from_zero_and_computes_streaks(
    tmp_path: Path,
) -> None:
    app, store = _make_app(tmp_path)
    del app

    owner_hash = "owner-hash-streak-test"
    approved = store.list_approved_questions(
        role="backend_developer",
        level="intern_fresher",
        language="vi",
    )
    q1, q2 = approved[0], approved[1]

    base_now = datetime(2026, 11, 29, 7, 0, tzinfo=UTC)  # 14:00 VN time
    day_minus_2 = base_now - timedelta(days=2)
    day_minus_1 = base_now - timedelta(days=1)

    sess = Session(
        id=SessionId("session.dash.streak"),
        owner_token_hash=owner_hash,
        role="backend_developer",
        level="intern_fresher",
        language="vi",
        state=SessionState.IN_PROGRESS,
        question_refs=(q1.ref, q2.ref),
        current_index=0,
        created_at=day_minus_2,
        updated_at=base_now,
        evaluation_timing=EvaluationTiming.AFTER_SESSION,
    )
    store.create_session(sess)

    ans1 = Answer(
        id=AnswerId("answer.dash.1"),
        revision=1,
        session_id=sess.id,
        question_ref=q1.ref,
        rubric_ref=q1.rubric_ref,
        text="Câu trả lời đầy đủ bằng chứng cho câu 1.",
        submitted_at=day_minus_1,
        client_submission_id="sub-dash-1",
    )
    ans2 = Answer(
        id=AnswerId("answer.dash.2"),
        revision=1,
        session_id=sess.id,
        question_ref=q2.ref,
        rubric_ref=q2.rubric_ref,
        text="Câu trả lời ngắn cho câu 2.",
        submitted_at=base_now,
        client_submission_id="sub-dash-2",
    )
    store.save_answer(ans1)
    store.advance_session(sess.id, 0)
    store.save_answer(ans2)
    store.advance_session(sess.id, 1)

    # ans1: decidable 4/4 (100%)
    eval1 = EvaluationResult(
        id=EvaluationId("eval.dash.1"),
        version=1,
        status=EvaluationStatus.COMPLETED,
        answer_ref=ans1.ref,
        question_ref=q1.ref,
        rubric_ref=q1.rubric_ref,
        criterion_checks=(
            CriterionCheck(
                criterion_id=CriterionId("crit.1"),
                status=CriterionStatus.MET,
                score=4,
                evidence=(Evidence(answer_ref=ans1.ref, observation="Đạt đầy đủ."),),
                explanation="Đạt yêu cầu.",
            ),
        ),
        total_score=4,
        maximum_score=4,
        evaluated_at=day_minus_1,
    )
    # ans2: completed with insufficient_evidence -> total_score=None (must NOT count as 0!)
    eval2 = EvaluationResult(
        id=EvaluationId("eval.dash.2"),
        version=1,
        status=EvaluationStatus.COMPLETED,
        answer_ref=ans2.ref,
        question_ref=q2.ref,
        rubric_ref=q2.rubric_ref,
        criterion_checks=(
            CriterionCheck(
                criterion_id=CriterionId("crit.2"),
                status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                score=None,
                evidence=(Evidence(answer_ref=ans2.ref, observation="Chưa nêu rõ chi tiết."),),
                explanation="Chưa đủ căn cứ đánh giá.",
                unresolved_reason="Thiếu bằng chứng trực tiếp trong bài làm.",
            ),
        ),
        total_score=None,
        maximum_score=4,
        evaluated_at=base_now,
    )
    store.save_evaluation(eval1)
    store.save_evaluation(eval2)

    service = DashboardService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
    )
    summary = service.build(owner_token_hash=owner_hash, now=base_now)

    assert summary.kpis.rubric_average_percent == 100.0
    assert summary.kpis.decidable_evaluations_count == 1
    assert summary.kpis.unresolved_evaluations_count == 1
    assert summary.kpis.evaluated_answers_count == 2
    # Submissions count even when rubric evidence remains unresolved.
    assert summary.kpis.current_streak_days == 2
    assert summary.kpis.longest_streak_days == 2
    assert summary.kpis.streak_goal_days == 7
    assert summary.heatmap.total_active_days_52w == 2
    assert summary.heatmap.total_active_days_90d == 2


@pytest.mark.parametrize("scores, expected", [((6, 0), 50.0), ((3, 6), 62.5), ((0, 0), 0.0)])
def test_dashboard_accuracy_normalizes_each_answer_before_averaging(
    tmp_path: Path, scores: tuple[int, int], expected: float,
) -> None:
    _, store = _make_app(tmp_path)
    questions = store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    )[:2]
    now = datetime(2026, 11, 29, 7, 0, tzinfo=UTC)
    session = Session(
        id=SessionId("session.dash.mixed-scales"),
        owner_token_hash="owner-mixed-scales",
        role="backend_developer", level="intern_fresher", language="vi",
        state=SessionState.IN_PROGRESS,
        question_refs=tuple(q.ref for q in questions), current_index=0,
        created_at=now, updated_at=now,
        evaluation_timing=EvaluationTiming.AFTER_SESSION,
    )
    store.create_session(session)
    for index, (question, score, maximum) in enumerate(zip(questions, scores, (6, 8))):
        answer = Answer(
            id=AnswerId(f"answer.mixed.{index}"), revision=1, session_id=session.id,
            question_ref=question.ref, rubric_ref=question.rubric_ref,
            text="Bài trả lời kiểm thử thang điểm.", submitted_at=now,
            client_submission_id=f"submission.mixed.{index}",
        )
        store.save_answer(answer)
        store.advance_session(session.id, index)
        store.save_evaluation(EvaluationResult(
            id=EvaluationId(f"evaluation.mixed.{index}"), version=1,
            status=EvaluationStatus.COMPLETED,
            answer_ref=answer.ref, question_ref=question.ref, rubric_ref=question.rubric_ref,
            criterion_checks=(CriterionCheck(
                criterion_id=CriterionId(f"criterion.mixed.{index}"),
                status=CriterionStatus.UNMET if score == 0 else CriterionStatus.MET,
                score=score,
                evidence=(Evidence(answer_ref=answer.ref, observation="Bằng chứng kiểm thử."),),
                explanation="Kết quả tất định dùng để kiểm thử tổng hợp.",
            ),),
            total_score=score, maximum_score=maximum, evaluated_at=now,
        ))
    summary = DashboardService(
        content_repo=store, session_repo=store, evaluation_repo=store,
    ).build(owner_token_hash=session.owner_token_hash, now=now)
    assert summary.kpis.rubric_average_percent == expected
    assert summary.kpis.decidable_evaluations_count == 2


def test_dashboard_recent_sessions_caps_at_ten(tmp_path: Path) -> None:
    _, store = _make_app(tmp_path)
    questions = store.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    )[:1]
    now = datetime(2026, 12, 5, 7, 0, tzinfo=UTC)
    owner_hash = "owner-ten-sessions"
    for idx in range(12):
        sess = Session(
            id=SessionId(f"session.cap.{idx:02d}"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.COMPLETED,
            question_refs=(questions[0].ref,),
            current_index=0,
            created_at=now - timedelta(hours=12 - idx),
            updated_at=now - timedelta(hours=12 - idx),
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(sess)

    summary = DashboardService(
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
    ).build(owner_token_hash=owner_hash, now=now)

    assert summary.history_total == 12
    assert len(summary.recent_sessions) == 10
    assert str(summary.recent_sessions[0].session_id) == "session.cap.11"
    assert str(summary.recent_sessions[-1].session_id) == "session.cap.02"


def test_dashboard_ended_early_unlocks_summary_and_counts_evaluated_answers(
    tmp_path: Path,
) -> None:
    app, store = _make_app(tmp_path)

    with TestClient(app) as owner:
        ensure_authenticated_client(owner)
        owner_token = owner.cookies.get(OWNER_COOKIE_NAME)
        assert owner_token is not None
        owner_hash = hash_owner_token(owner_token)

        approved = store.list_approved_questions(
            role="backend_developer",
            level="intern_fresher",
            language="vi",
        )
        foundational_q = next(q for q in approved if q.difficulty == "foundational")
        applied_q = next(q for q in approved if q.difficulty == "applied")
        extra_questions = [
            q for q in approved if q.id not in {foundational_q.id, applied_q.id}
        ][:2]
        assert len(extra_questions) == 2

        now = datetime(2026, 12, 5, 6, 30, tzinfo=UTC)
        sess = Session(
            id=SessionId("session.dash.ended-early"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(
                foundational_q.ref,
                applied_q.ref,
                extra_questions[0].ref,
                extra_questions[1].ref,
            ),
            current_index=0,
            created_at=now - timedelta(minutes=20),
            updated_at=now - timedelta(minutes=20),
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(sess)

        ans1 = Answer(
            id=AnswerId("answer.ended.1"),
            revision=1,
            session_id=sess.id,
            question_ref=foundational_q.ref,
            rubric_ref=foundational_q.rubric_ref,
            text="Trả lời câu nền tảng trước khi kết thúc sớm.",
            submitted_at=now - timedelta(minutes=15),
            client_submission_id="sub-ended-1",
        )
        store.save_answer(ans1)
        store.advance_session(sess.id, 0)

        ans2 = Answer(
            id=AnswerId("answer.ended.2"),
            revision=1,
            session_id=sess.id,
            question_ref=applied_q.ref,
            rubric_ref=applied_q.rubric_ref,
            text="Trả lời câu vận dụng trước khi kết thúc sớm.",
            submitted_at=now - timedelta(minutes=10),
            client_submission_id="sub-ended-2",
        )
        store.save_answer(ans2)
        store.advance_session(sess.id, 1)

        # End the 4-question session early after 2 answers (S6 flow)
        current_sess = store.get_session(sess.id)
        assert current_sess is not None
        store.update_session(
            replace(current_sess, state=SessionState.ENDED_EARLY, updated_at=now)
        )

        # Foundational: 3/4 (75.0%), Applied: 4/4 (100.0%) -> combined 87.5%
        store.save_evaluation(
            EvaluationResult(
                id=EvaluationId("eval.ended.1"),
                version=1,
                status=EvaluationStatus.COMPLETED,
                answer_ref=ans1.ref,
                question_ref=foundational_q.ref,
                rubric_ref=foundational_q.rubric_ref,
                criterion_checks=(
                    CriterionCheck(
                        criterion_id=CriterionId("crit.ended.1"),
                        status=CriterionStatus.MET,
                        score=3,
                        evidence=(Evidence(answer_ref=ans1.ref, observation="Đạt 3/4."),),
                        explanation="Đạt phần lớn yêu cầu.",
                    ),
                ),
                total_score=3,
                maximum_score=4,
                evaluated_at=now,
            )
        )
        store.save_evaluation(
            EvaluationResult(
                id=EvaluationId("eval.ended.2"),
                version=1,
                status=EvaluationStatus.COMPLETED,
                answer_ref=ans2.ref,
                question_ref=applied_q.ref,
                rubric_ref=applied_q.rubric_ref,
                criterion_checks=(
                    CriterionCheck(
                        criterion_id=CriterionId("crit.ended.2"),
                        status=CriterionStatus.MET,
                        score=4,
                        evidence=(Evidence(answer_ref=ans2.ref, observation="Đạt 4/4."),),
                        explanation="Đạt trọn vẹn yêu cầu.",
                    ),
                ),
                total_score=4,
                maximum_score=4,
                evaluated_at=now,
            )
        )

        from source.service.question_bank_service import QuestionBankService
        expected_total = len(QuestionBankService().validate()[0].questions)
        payload = owner.get("/api/dashboard").json()
        assert payload["resume_session_id"] is None
        assert payload["kpis"]["question_bank_total"] == expected_total
        assert payload["kpis"]["unique_questions_solved"] == 2
        assert payload["kpis"]["attempting_questions_count"] == 0
        assert payload["kpis"]["evaluated_answers_count"] == 2
        assert payload["kpis"]["decidable_evaluations_count"] == 2
        assert payload["kpis"]["unresolved_evaluations_count"] == 0
        assert payload["kpis"]["rubric_average_percent"] == 87.5
        assert payload["kpis"]["rubric_band_label"] == "Fresher Khá Giỏi"

        by_diff = {
            item["difficulty"]: item
            for item in payload["kpis"]["difficulty_breakdown"]
        }
        assert sum(item["total"] for item in by_diff.values()) == expected_total
        assert by_diff["foundational"]["solved"] == 1
        assert by_diff["foundational"]["decidable_evaluations_count"] == 1
        assert by_diff["foundational"]["rubric_average_percent"] == 75.0
        assert by_diff["applied"]["solved"] == 1
        assert by_diff["applied"]["decidable_evaluations_count"] == 1
        assert by_diff["applied"]["rubric_average_percent"] == 100.0

        assert len(payload["recent_sessions"]) == 1
        row = payload["recent_sessions"][0]
        assert row["state"] == "ended_early"
        assert row["answered_count"] == 2
        assert row["evaluated_count"] == 2
        assert row["total_questions"] == 4
        assert row["action_url"] == f"/sessions/{sess.id}/summary"
        assert row["action_label"] == "Xem tổng kết"


def test_dashboard_api_display_locale_en_has_no_vietnamese_leaks(
    tmp_path: Path,
) -> None:
    app, store = _make_app(tmp_path)

    with TestClient(app) as owner:
        ensure_authenticated_client(owner)
        owner_token = owner.cookies.get(OWNER_COOKIE_NAME)
        assert owner_token is not None
        owner_hash = hash_owner_token(owner_token)

        questions = store.list_approved_questions(
            role="backend_developer",
            level="intern_fresher",
            language="vi",
        )[:4]
        now = datetime.now(UTC)

        # 1. Dateless expired single-question session -> "Xem trạng thái" & "(1 câu hỏi)"
        expired_single = Session(
            id=SessionId("session.practice.dateless-expired"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.EXPIRED,
            question_refs=(questions[0].ref,),
            current_index=0,
            created_at=None,
            updated_at=None,
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(replace(expired_single, state=SessionState.IN_PROGRESS))
        store.save_draft(expired_single.id, expired_single.question_refs[0], "Saved before expiry", keep_in_history=True)
        store.update_session(expired_single)

        # 2. Dateless ended-early 4-question session with 1 evaluated answer -> "Xem tổng kết" & "(4 câu hỏi)"
        ended_dateless = Session(
            id=SessionId("session.dash.dateless-ended"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=tuple(q.ref for q in questions),
            current_index=0,
            created_at=None,
            updated_at=None,
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(ended_dateless)
        ans = Answer(
            id=AnswerId("answer.locale.1"),
            revision=1,
            session_id=ended_dateless.id,
            question_ref=questions[0].ref,
            rubric_ref=questions[0].rubric_ref,
            text="Bài trả lời kiểm thử đa ngôn ngữ.",
            submitted_at=now - timedelta(minutes=5),
            client_submission_id="sub-locale-1",
        )
        store.save_answer(ans)
        store.update_session(
            replace(
                store.get_session(ended_dateless.id),
                state=SessionState.ENDED_EARLY,
            )
        )
        store.save_evaluation(
            EvaluationResult(
                id=EvaluationId("eval.locale.1"),
                version=1,
                status=EvaluationStatus.COMPLETED,
                answer_ref=ans.ref,
                question_ref=questions[0].ref,
                rubric_ref=questions[0].rubric_ref,
                criterion_checks=(
                    CriterionCheck(
                        criterion_id=CriterionId("crit.locale.1"),
                        status=CriterionStatus.MET,
                        score=4,
                        evidence=(Evidence(answer_ref=ans.ref, observation="Đạt chuẩn."),),
                        explanation="Đạt tiêu chí.",
                    ),
                ),
                total_score=4,
                maximum_score=4,
                evaluated_at=now,
            )
        )

        # 3. Active session with timestamp -> "Tiếp tục phiên"
        active_sess = Session(
            id=SessionId("session.dash.locale-active"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(questions[1].ref, questions[2].ref),
            current_index=0,
            created_at=now,
            updated_at=now,
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(active_sess)
        store.save_draft(active_sess.id, active_sess.question_refs[0], "Saved session", keep_in_history=True)

        # Verify direct _format_session_title + content_localization_service.present(..., "en")
        title_four, _, _ = _format_session_title(ended_dateless, ordinal=2)
        title_one, _, _ = _format_session_title(expired_single, ordinal=1)
        presented_titles = content_localization_service.present(
            {"items": [{"title": title_four}, {"title": title_one}]},
            "en",
        )
        assert presented_titles["items"][0]["title"] == "Mock interview session #2 (4 questions)"
        assert presented_titles["items"][1]["title"] == "Targeted practice #1 (1 question)"

        # Verify GET /api/dashboard with X-Display-Locale: en
        en_resp = owner.get("/api/dashboard", headers={"X-Display-Locale": "en"})
        assert en_resp.status_code == 200
        assert en_resp.headers.get("content-language") == "en"
        assert "X-Display-Locale" in en_resp.headers.get("vary", "")

        en_payload = en_resp.json()
        assert en_payload["demo_mode_label"] == "Demonstration data"
        assert en_payload["kpis"]["rubric_band_label"] == "Strong fresher foundation"

        rows_by_id = {row["session_id"]: row for row in en_payload["recent_sessions"]}
        assert rows_by_id["session.dash.locale-active"]["action_label"] == "Continue session"
        assert rows_by_id["session.dash.locale-active"]["kind_label"] == "Mock interview session"
        assert rows_by_id["session.dash.dateless-ended"]["action_label"] == "View summary"
        assert rows_by_id["session.dash.dateless-ended"]["title"] == "Mock interview session #1 (4 questions)"
        assert rows_by_id["session.practice.dateless-expired"]["action_label"] == "View status"
        assert rows_by_id["session.practice.dateless-expired"]["kind_label"] == "Targeted practice"
        assert rows_by_id["session.practice.dateless-expired"]["title"] == "Targeted practice #2 (1 question)"

        assert len(en_payload["activity_events"]) >= 2
        assert not content_localization_service.VI_TEXT.search(
            json.dumps(en_payload, ensure_ascii=False)
        )

        # Raw API without X-Display-Locale preserves canonical Vietnamese labels
        vi_payload = owner.get("/api/dashboard").json()
        vi_rows = {row["session_id"]: row for row in vi_payload["recent_sessions"]}
        assert vi_payload["demo_mode_label"] == "Dữ liệu minh họa"
        assert vi_rows["session.practice.dateless-expired"]["action_label"] == "Xem trạng thái"
        assert vi_rows["session.dash.dateless-ended"]["action_label"] == "Xem tổng kết"


def test_dashboard_deduplicates_bilingual_family_progress_and_falls_back_for_synthetic_questions(
    tmp_path: Path,
) -> None:
    app, store = _make_app(tmp_path)

    with TestClient(app) as owner:
        ensure_authenticated_client(owner)
        owner_token = owner.cookies.get(OWNER_COOKIE_NAME)
        assert owner_token is not None
        owner_hash = hash_owner_token(owner_token)

        vi_questions = store.list_approved_questions(
            role="backend_developer",
            level="intern_fresher",
            language="vi",
        )
        en_questions = store.list_approved_questions(
            role="backend_developer",
            level="intern_fresher",
            language="en",
        )
        vi_q = next(q for q in vi_questions if str(q.id) == "review.c05.binary_search_precheck.v1")
        en_q = next(q for q in en_questions if str(q.id) == "review.c05.binary_search_precheck.en.v1")
        unsolved_q = next(q for q in vi_questions if q.id != vi_q.id)

        synthetic_q = replace(
            vi_q,
            id=QuestionId("prog.synthetic.custom_family_fallback.v1"),
            difficulty="foundational",
        )
        store.save_question(synthetic_q)

        now = datetime(2026, 12, 5, 8, 0, tzinfo=UTC)
        sess = Session(
            id=SessionId("session.dash.family-dedup"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(vi_q.ref, en_q.ref, synthetic_q.ref, unsolved_q.ref),
            current_index=0,
            created_at=now,
            updated_at=now,
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(sess)

        for idx, q_item in enumerate((vi_q, en_q, synthetic_q)):
            store.save_answer(
                Answer(
                    id=AnswerId(f"answer.family.{idx}"),
                    revision=1,
                    session_id=sess.id,
                    question_ref=q_item.ref,
                    rubric_ref=q_item.rubric_ref,
                    text="Câu trả lời kiểm thử gộp chủ đề song ngữ.",
                    submitted_at=now,
                    client_submission_id=f"sub-family-{idx}",
                )
            )
            store.advance_session(sess.id, idx)

        from source.service.question_bank_service import QuestionBankService
        seed_qs = QuestionBankService().validate()[0].questions
        base_total = len(seed_qs)
        base_families = sum(1 for q in seed_qs if q.language == "vi")
        payload = owner.get("/api/dashboard").json()
        kpis = payload["kpis"]
        # Seeded catalog + 1 synthetic approved question
        assert kpis["question_bank_total"] == base_total + 1
        assert kpis["question_family_total"] == base_families + 1
        # 3 distinct question IDs answered, but vi_q + en_q share 1 family -> 2 families solved!
        assert kpis["unique_questions_solved"] == 3
        assert kpis["unique_families_solved"] == 2
        assert kpis["unique_families_attempting"] == 1
        by_diff = {item["difficulty"]: item for item in kpis["difficulty_breakdown"]}
        assert sum(item["total"] for item in by_diff.values()) == base_total + 1
        assert sum(item["family_total"] for item in by_diff.values()) == base_families + 1
        assert sum(item["family_solved"] for item in by_diff.values()) == 2


@pytest.mark.parametrize(
    ("now", "expected_start"),
    [
        (datetime(2026, 12, 7, 7, tzinfo=UTC), datetime(2025, 12, 8, 7, tzinfo=UTC)),
        (datetime(2024, 2, 29, 7, tzinfo=UTC), datetime(2023, 3, 1, 7, tzinfo=UTC)),
    ],
)
def test_dashboard_past_year_includes_full_calendar_window(
    now: datetime, expected_start: datetime,
) -> None:
    store = InMemoryRepositoryStore()
    owner_hash = "owner-hash-date-boundaries"
    dates = {
        "outside-year": expected_start - timedelta(days=1),
        "first-day-in-year": expected_start,
        "outside-90-days": now - timedelta(days=90),
        "first-day-in-90-days": now - timedelta(days=89),
        "future": now + timedelta(days=1),
    }
    for name, created_at in dates.items():
        store.create_session(
            Session(
                id=SessionId(f"session.dash.{name}"),
                owner_token_hash=owner_hash,
                role="backend_developer",
                level="intern_fresher",
                language="vi",
                state=SessionState.COMPLETED,
                question_refs=(VersionedRef(QuestionId("question.dash.boundary"), 1),),
                created_at=created_at,
            )
        )
    service = DashboardService(
        content_repo=store, session_repo=store, evaluation_repo=store,
    )

    summary = service.build(owner_token_hash=owner_hash, now=now)

    assert summary.heatmap.days[0].date_iso == expected_start.date().isoformat()
    assert summary.heatmap.total_activities_52w == 3
    assert summary.heatmap.total_activities_90d == 1
    assert summary.heatmap.days[-1].weekday_index == 6
    assert [str(event.session_id) for event in summary.activity_events] == [
        "session.dash.first-day-in-90-days",
        "session.dash.outside-90-days",
        "session.dash.first-day-in-year",
    ]

    prior_year = expected_start.year
    historical = service.build(owner_token_hash=owner_hash, now=now, year=prior_year)
    prior_session_ids = {
        f"session.dash.{name}" for name, created_at in dates.items()
        if created_at.year == prior_year
    }

    assert historical.heatmap.days[0].date_iso == f"{prior_year}-01-01"
    assert historical.heatmap.days[-1].date_iso == f"{prior_year}-12-31"
    assert historical.heatmap.total_activities_52w == len(prior_session_ids)
    assert historical.heatmap.total_activities_90d == 0
    assert {str(event.session_id) for event in historical.activity_events} == prior_session_ids


def test_dashboard_year_filter_and_activity_events_for_prior_years(
    tmp_path: Path,
) -> None:
    app, store = _make_app(tmp_path)

    with TestClient(app) as owner:
        ensure_authenticated_client(owner)
        owner_token = owner.cookies.get(OWNER_COOKIE_NAME)
        assert owner_token is not None
        owner_hash = hash_owner_token(owner_token)

        questions = store.list_approved_questions(
            role="backend_developer",
            level="intern_fresher",
            language="vi",
        )[:2]
        now = datetime.now(UTC)
        prior_year = (now + timedelta(hours=7)).year - 1
        prior_ts = datetime(prior_year, 6, 15, 7, 0, tzinfo=UTC)

        prior_sess = Session(
            id=SessionId("session.dash.prior-year"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(questions[0].ref,),
            current_index=0,
            created_at=prior_ts,
            updated_at=prior_ts + timedelta(minutes=10),
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(prior_sess)
        store.save_answer(
            Answer(
                id=AnswerId("answer.dash.prior-year"),
                revision=1,
                session_id=prior_sess.id,
                question_ref=questions[0].ref,
                rubric_ref=questions[0].rubric_ref,
                text="Câu trả lời lưu trữ từ năm trước.",
                submitted_at=prior_ts + timedelta(minutes=5),
                client_submission_id="sub-prior-year-1",
            )
        )
        store.update_session(
            replace(
                store.get_session(prior_sess.id),
                state=SessionState.COMPLETED,
                updated_at=prior_ts + timedelta(minutes=10),
            )
        )

        current_sess = Session(
            id=SessionId("session.dash.current-year"),
            owner_token_hash=owner_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(questions[1].ref,),
            current_index=0,
            created_at=now,
            updated_at=now,
            evaluation_timing=EvaluationTiming.AFTER_SESSION,
        )
        store.create_session(current_sess)

        # Default "Past year" view exposes prior_year in available_years
        default_payload = owner.get("/api/dashboard").json()
        assert default_payload["heatmap"]["selected_year"] is None
        assert default_payload["heatmap"]["available_years"] == [prior_year]

        # SSR page renders the prior year option in the range selector (no 90d option)
        page = owner.get("/dashboard")
        assert page.status_code == 200
        assert f'value="{prior_year}"' in page.text
        assert 'value="90d"' not in page.text

        # Year-filtered request scopes heatmap and activity_events strictly to prior_year
        prior_payload = owner.get(f"/api/dashboard?year={prior_year}").json()
        assert prior_payload["heatmap"]["selected_year"] == prior_year
        assert prior_payload["heatmap"]["year"] == prior_year
        assert prior_payload["heatmap"]["available_years"] == [prior_year]
        assert len(prior_payload["heatmap"]["days"]) in (365, 366)
        assert prior_payload["heatmap"]["total_activities_52w"] == 2
        assert prior_payload["heatmap"]["total_active_days_52w"] == 1

        events = prior_payload["activity_events"]
        assert len(events) == 2
        assert all(ev["date"] == f"{prior_year}-06-15" for ev in events)
        assert [ev["event_type"] for ev in events] == ["answers_submitted", "session_started"]
        assert events[0]["timestamp"] >= events[1]["timestamp"]
