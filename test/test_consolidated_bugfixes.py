"""Regression suite for cross-branch consolidation, security, and contract bug fixes."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from fastapi.testclient import TestClient

from source.config import ProviderMode, Settings, load_settings
from source.Control.interview_controller import OWNER_COOKIE_NAME, hash_owner_token
from source.main import create_app
from source.Model.competency_profile import (
    CompetencyProfileEntry,
    RecentCriterionScore,
)
from source.Model.decision_replay import ReplayRun, ReplayTreeNode
from source.Model.evaluation import (
    AnswerRevisionRef,
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
)
from source.Model.ids import AnswerId, CriterionId, EvaluationId, QuestionId, SessionId, SkillId
from source.Model.interview import Answer, EvaluationTiming, Session, SessionState
from source.Model.job_posting import JobAnalysisRecord, JobPosting
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.interfaces import (
    CriterionObservation,
    InterpretationBatch,
)
from source.service.question_bank_service import QuestionBankService
from test.fixtures.session_flow import (
    complete_session,
    ensure_authenticated_client,
    wait_for_evaluation_queue,
)


def _make_sqlite_app(tmp_path: Path, db_name: str, interpreter: object | None = None):
    return create_app(
        settings=load_settings(
            {
                "EVALUATION_PROVIDER": "fixture",
                "DATABASE_PATH": str(tmp_path / db_name),
            }
        ),
        interpreter=interpreter or FixtureProvider(),
    )


def test_account_register_prevents_cross_account_hijack_and_claims_all_anonymous_artifacts(
    tmp_path: Path,
) -> None:
    """Registering Account B while signed into Account A must never steal Account A's data."""
    app = _make_sqlite_app(tmp_path, "auth_hijack_guard.sqlite3")

    with TestClient(app) as shared_browser:
        # 1. Register Account A and create session, profile, JD analysis, and replay run.
        reg_a = shared_browser.post(
            "/auth/register",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Learner Alpha",
                "email": "alpha@example.test",
                "password": "Local-Fixture-Only-9753!",
                "password_confirm": "Local-Fixture-Only-9753!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg_a.status_code == 303
        session_id_a, _ = complete_session(
            shared_browser,
            first_answer_text="Câu trả lời của Alpha.",
            submission_prefix="alpha-flow",
        )
        wait_for_evaluation_queue(app)

        jd_a = shared_browser.post(
            "/api/jd-analyses",
            json={"raw_text": "Yêu cầu Python, PostgreSQL transaction và pytest."},
        )
        assert jd_a.status_code == 201
        replay_a = shared_browser.post(
            "/api/replays/cases/case.c03.inventory_race.v1/runs"
        )
        assert replay_a.status_code == 201

        assert shared_browser.get("/api/dashboard").json()["history_total"] == 1
        assert len(shared_browser.get("/api/profile").json()["entries"]) >= 1
        assert len(shared_browser.get("/api/jd-analyses").json()["analyses"]) == 1

        # 2. Without logging out first, Account B registers in the same browser!
        reg_b = shared_browser.post(
            "/auth/register",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Learner Beta",
                "email": "beta@example.test",
                "password": "Local-Fixture-Only-8642!",
                "password_confirm": "Local-Fixture-Only-8642!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg_b.status_code == 303

        # Account B starts completely clean — zero stolen sessions, profile, or JD analyses!
        assert shared_browser.get("/api/dashboard").json()["history_total"] == 0
        assert shared_browser.get("/api/profile").json()["entries"] == []
        assert shared_browser.get("/api/jd-analyses").json()["analyses"] == []
        assert (
            shared_browser.get(
                f"/api/replays/runs/{replay_a.json()['run_id']}"
            ).status_code
            == 403
        )

        # 3. Account A logs back in and still owns every single record!
        login_a = shared_browser.post(
            "/auth/login",
            headers={"Origin": "http://testserver"},
            data={
                "email": "alpha@example.test",
                "password": "Local-Fixture-Only-9753!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert login_a.status_code == 303
        dash_a = shared_browser.get("/api/dashboard").json()
        assert dash_a["history_total"] == 1
        assert dash_a["recent_sessions"][0]["session_id"] == session_id_a
        assert len(shared_browser.get("/api/profile").json()["entries"]) >= 1
        assert len(shared_browser.get("/api/jd-analyses").json()["analyses"]) == 1
        assert (
            shared_browser.get(
                f"/api/replays/runs/{replay_a.json()['run_id']}"
            ).status_code
            == 200
        )

    # 4. Genuine pre-auth anonymous browser token DOES claim session, JD, replay, and profile.
    anon_token = "legacy_anon_browser_cookie_token"
    anon_hash = hash_owner_token(anon_token)
    now = datetime.now(UTC)
    repo = app.state.container.session_repo
    approved_q = app.state.container.content_repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )[0]
    repo.create_session(
        Session(
            id=SessionId("session.anon.claim"),
            owner_token_hash=anon_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(approved_q.ref,),
            current_index=0,
            created_at=now,
            updated_at=now,
        )
    )
    repo.save_job_analysis(
        JobAnalysisRecord(
            posting=JobPosting(
                id="jd.anon.claim",
                owner_token_hash=anon_hash,
                raw_text="Cần Python.",
                collected_at=now,
                normalization_version="jd_rules/v1",
            )
        )
    )
    repo.save_replay_run(
        ReplayRun(
            id="replayrun.anon.claim",
            question_id=QuestionId("case.c03.inventory_race.v1"),
            question_version=1,
            owner_token_hash=anon_hash,
            root_node_id="root",
            active_node_id="root",
            visited_node_ids=("root",),
            nodes=(
                ReplayTreeNode(
                    id="root",
                    parent_id=None,
                    branch_label="Gốc",
                    depth=0,
                    origin="answer_start",
                    answer_alignment="unspecified",
                    title="Root",
                    situation="S",
                    consequence_summary="C",
                    system_impact="I",
                    tradeoff_note="T",
                    is_terminal=True,
                ),
            ),
            created_at=now,
            updated_at=now,
            title="Anon Replay",
            summary="Summary",
        )
    )
    anon_answer = Answer(
        id=AnswerId("answer.anon.1"),
        revision=1,
        session_id=SessionId("session.anon.claim"),
        question_ref=approved_q.ref,
        rubric_ref=approved_q.rubric_ref,
        text="Câu trả lời ẩn danh trước khi đăng ký.",
        submitted_at=now,
    )
    repo.save_answer(anon_answer)
    anon_rubric = app.state.container.content_repo.get_rubric(approved_q.rubric_ref)
    assert anon_rubric is not None
    repo.save_evaluation(
        EvaluationResult(
            id=EvaluationId("eval.anon.1"),
            version=1,
            status=EvaluationStatus.COMPLETED,
            answer_ref=anon_answer.ref,
            question_ref=approved_q.ref,
            rubric_ref=approved_q.rubric_ref,
            criterion_checks=tuple(
                CriterionCheck(
                    criterion_id=c.id,
                    status=CriterionStatus.UNMET,
                    score=0,
                    evidence=(),
                    explanation="Chưa đủ ý.",
                )
                for c in anon_rubric.criteria
            ),
            total_score=0,
            maximum_score=anon_rubric.maximum_score,
            evaluated_at=now,
        )
    )
    repo.update_session(
        Session(
            id=SessionId("session.anon.claim"),
            owner_token_hash=anon_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.COMPLETED,
            question_refs=(approved_q.ref,),
            current_index=1,
            created_at=now,
            updated_at=now,
        )
    )
    app.state.container.profile_service.refresh(anon_hash)

    with TestClient(app) as anon_browser:
        anon_browser.cookies.set(
            OWNER_COOKIE_NAME, anon_token, domain="testserver.local", path="/"
        )
        reg_c = anon_browser.post(
            "/auth/register",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Learner Gamma",
                "email": "gamma@example.test",
                "password": "Local-Fixture-Only-7531!",
                "password_confirm": "Local-Fixture-Only-7531!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg_c.status_code == 303
        assert anon_browser.get("/api/dashboard").json()["history_total"] == 1
        assert len(anon_browser.get("/api/profile").json()["entries"]) >= 1
        assert len(anon_browser.get("/api/jd-analyses").json()["analyses"]) == 1
        assert (
            anon_browser.get("/api/replays/runs/replayrun.anon.claim").status_code
            == 200
        )


def test_evaluation_notifications_suppressed_until_all_questions_answered(
    tmp_path: Path,
) -> None:
    """In-progress background grading must not leak notifications before 4/4 completion."""
    app = _make_sqlite_app(tmp_path, "notif_gate.sqlite3")

    with TestClient(app) as client:
        owner_token = ensure_authenticated_client(client)
        owner_hash = hash_owner_token(owner_token)
        notif_service = app.state.container.notification_service

        session = client.post("/api/sessions", json={}).json()
        session_id = session["session_id"]

        # Answer Question 1 of 4 and wait for background evaluation to finish
        q0 = session["current_question"]
        sub0 = client.post(
            f"/api/sessions/{session_id}/answers",
            json={
                "question_id": q0["id"],
                "question_version": q0["version"],
                "client_submission_id": "notif-q0",
                "text": "Câu trả lời đầu tiên khi phiên đang diễn ra.",
            },
        )
        assert sub0.status_code == 201
        session = client.post(
            f"/api/sessions/{session_id}/next", json={"from_question_index": 0}
        ).json()
        wait_for_evaluation_queue(app)

        # Must have ZERO assessment notifications while session is still 1/4 in_progress!
        early_notifs = notif_service.list_for_owner(owner_hash)
        assert [n for n in early_notifs if n.category.value == "assessment"] == []

        # Complete remaining 3 questions
        for idx in range(1, 4):
            q = session["current_question"]
            assert client.post(
                f"/api/sessions/{session_id}/answers",
                json={
                    "question_id": q["id"],
                    "question_version": q["version"],
                    "client_submission_id": f"notif-q{idx}",
                    "text": f"Câu trả lời tiếp theo số {idx}.",
                },
            ).status_code == 201
            session = client.post(
                f"/api/sessions/{session_id}/next", json={"from_question_index": idx}
            ).json()

        assert session["state"] == "completed"
        wait_for_evaluation_queue(app)

        final_notifs = notif_service.list_for_owner(owner_hash)
        assessment_notifs = [n for n in final_notifs if n.category.value == "assessment"]
        interview_notifs = [n for n in final_notifs if n.category.value == "interview"]
        assert len(interview_notifs) == 1
        assert len(assessment_notifs) == 4


def test_seed_sync_backfills_missing_bilingual_questions_on_partial_sqlite_db(
    tmp_path: Path,
) -> None:
    """Existing SQLite databases with partial question catalogs auto-backfill to 88 questions."""
    import sqlite3

    db_path = tmp_path / "partial_legacy.sqlite3"
    pre_store = SQLiteRepositoryStore(db_path)
    QuestionBankService().import_seed(pre_store)
    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM questions WHERE language = 'en';")
        conn.commit()
    assert (
        len(
            pre_store.list_approved_questions(
                role="backend_developer", level="intern_fresher", language="en"
            )
        )
        == 0
    )

    # Opening create_app with full seed catalog automatically backfills all 88 questions!
    app = create_app(
        settings=Settings(
            provider=ProviderMode.FIXTURE,
            database_path=db_path,
            gemini_timeout_seconds=10.0,
        ),
        auto_seed=True,
    )
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        assert client.get("/api/questions").json()["total"] == 88
        assert client.get("/api/dashboard").json()["kpis"]["question_bank_total"] == 88
        en_replay = client.post(
            "/api/replays/cases/case.bt.idempotent_payment_webhook.en.v1/runs"
        )
        assert en_replay.status_code == 201


def test_setup_form_honors_guided_evaluation_timing_and_english_blueprint(
    tmp_path: Path,
) -> None:
    """HTML POST /setup preserves evaluation_timing=per_question and language=en."""
    app = _make_sqlite_app(tmp_path, "setup_guided_en.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        setup_html = client.get("/setup").text
        assert 'name="evaluation_timing"' in setup_html
        assert '<option value="en"' in setup_html

        created = client.post(
            "/setup",
            content=urlencode(
                {
                    "role": "backend_developer",
                    "level": "intern_fresher",
                    "language": "en",
                    "evaluation_timing": "per_question",
                }
            ),
            headers={"content-type": "application/x-www-form-urlencoded"},
            follow_redirects=False,
        )
        assert created.status_code == 303
        location = created.headers["location"]
        session_id = location.rsplit("/", 1)[-1]

        stored = app.state.container.session_repo.get_session(SessionId(session_id))
        assert stored is not None
        assert stored.language == "en"
        assert stored.evaluation_timing is EvaluationTiming.PER_QUESTION

        workspace_html = client.get(location).text
        assert "data-hints-locked" not in workspace_html
        assert "js-load-hint" in workspace_html


def test_profile_page_counts_unresolved_and_localizes_confidence_labels(
    tmp_path: Path,
) -> None:
    """GET /profile accurately counts insufficient_evidence entries and localizes confidence."""
    app = _make_sqlite_app(tmp_path, "profile_unresolved.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        complete_session(
            client,
            first_answer_text="xem file dinh kem",
            submission_prefix="unresolved-prof",
        )
        wait_for_evaluation_queue(app)

        profile_api = client.get("/api/profile").json()
        unresolved_entries = [
            e for e in profile_api["entries"] if e["state"] == "insufficient_evidence"
        ]
        assert len(unresolved_entries) >= 1

        html = client.get("/profile").text
        assert "Chưa đủ căn cứ để kết luận" in html
        assert (
            f'<p class="mvp-kpi-card__value">{len(unresolved_entries)}</p>'
            '<p class="mvp-kpi-card__label">Chưa đủ căn cứ (không tính 0 điểm)</p>'
            in html.replace("\n", "").replace("          ", "")
        )


def test_adaptive_probe_catches_scoring_error_and_failed_probe_preserves_quota(
    tmp_path: Path,
) -> None:
    """Out-of-range LLM expected_indexes marks probe FAILED cleanly without burning 1/1 quota."""

    class BadFollowUpInterpreter(FixtureProvider):
        def __init__(self) -> None:
            super().__init__()
            self.fail_next_probe = True

        def interpret(self, *, question, rubric, answer_text) -> InterpretationBatch:
            if len(rubric.criteria) == 1 and self.fail_next_probe:
                self.fail_next_probe = False
                criterion = rubric.criteria[0]
                return InterpretationBatch(
                    observations=(
                        CriterionObservation(
                            criterion_id=criterion.id,
                            status=CriterionStatus.MET,
                            quote=answer_text[:10],
                            start_offset=0,
                            end_offset=len(answer_text[:10]),
                            explanation="Out-of-bounds expected index.",
                            satisfied_expected_indexes=(999,),
                        ),
                    ),
                    prompt_version="bad-probe/v1",
                    model_id="bad-probe",
                )
            return super().interpret(
                question=question,
                rubric=rubric,
                answer_text=answer_text,
            )

    app = _make_sqlite_app(tmp_path, "probe_scoring_err.sqlite3", BadFollowUpInterpreter())
    with TestClient(app) as client:
        session_id, answers = complete_session(
            client,
            first_answer_text="xem file dinh kem",
            submission_prefix="probe-quota",
        )
        wait_for_evaluation_queue(app)
        ans0 = answers[0]["answer_id"]
        url = f"/api/sessions/{session_id}/answers/{ans0}/follow-up"

        plan_before = client.get(url).json()
        assert plan_before["can_probe"] is True

        # First attempt triggers ScoringError -> returns 201 with status == "failed" instead of 500
        first_try = client.post(
            url,
            json={
                "answer_revision": 1,
                "response_text": "Em kiểm tra điều kiện nguyên tử trong transaction.",
            },
        )
        assert first_try.status_code == 201
        assert first_try.json()["status"] == "failed"

        # Failed probe MUST NOT consume the 1/1 answer quota!
        plan_after_failure = client.get(url).json()
        assert plan_after_failure["can_probe"] is True
        assert plan_after_failure["answer_probes_used"] == 0

        # Second attempt succeeds and consumes the quota cleanly.
        second_try = client.post(
            url,
            json={
                "answer_revision": 1,
                "response_text": "Em kiểm tra điều kiện nguyên tử trong transaction trước khi trừ kho.",
            },
        )
        assert second_try.status_code == 201
        assert second_try.json()["status"] == "evaluated"

        plan_after_eval = client.get(url).json()
        assert plan_after_eval["can_probe"] is False
        assert plan_after_eval["answer_probes_used"] == 1


def test_reverse_proxy_x_forwarded_headers_accepted_by_csrf_origin_checks(
    tmp_path: Path,
) -> None:
    """Auth and notification POST forms accept matching X-Forwarded-Proto + X-Forwarded-Host."""
    app = _make_sqlite_app(tmp_path, "proxy_csrf.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)

        bad_notif = client.post(
            "/notifications/read-all",
            headers={
                "Origin": "https://evil.example.com",
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "interview.example.com",
            },
            follow_redirects=False,
        )
        assert bad_notif.status_code == 403

        good_notif = client.post(
            "/notifications/read-all",
            headers={
                "Origin": "https://interview.example.com",
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "interview.example.com",
            },
            follow_redirects=False,
        )
        assert good_notif.status_code == 303

        good_logout = client.post(
            "/auth/logout",
            headers={
                "Origin": "https://interview.example.com",
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "interview.example.com",
            },
            follow_redirects=False,
        )
        assert good_logout.status_code == 303
