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

        # Complete remaining questions in the session
        total_q = session["progress"]["total_questions"]
        for idx in range(1, total_q):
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
        assert len(assessment_notifs) == 1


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
        expected_total = len(QuestionBankService().validate()[0].questions)
        assert expected_total >= 96
        assert client.get("/api/questions").json()["total"] == expected_total
        assert client.get("/api/dashboard").json()["kpis"]["question_bank_total"] == expected_total
        en_replay = client.post(
            "/api/replays/cases/case.bt.pagination_limit_offset.en.v1/runs"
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
    import re

    app = _make_sqlite_app(tmp_path, "profile_unresolved.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        created = client.post(
            "/api/sessions",
            json={"blueprint_id": "blueprint.backend_intern_fresher.fixed_four"},
        ).json()
        sid = created["session_id"]
        curr = created
        for idx in range(curr["progress"]["total_questions"]):
            q = curr["current_question"]
            text = "xem file dinh kem" if idx == 0 else f"Synthetic answer for question {idx}."
            assert client.post(
                f"/api/sessions/{sid}/answers",
                json={
                    "question_id": q["id"],
                    "question_version": q["version"],
                    "client_submission_id": f"unresolved-prof-{idx}",
                    "text": text,
                },
            ).status_code == 201
            curr = client.post(
                f"/api/sessions/{sid}/next", json={"from_question_index": idx}
            ).json()
        wait_for_evaluation_queue(app)

        profile_api = client.get("/api/profile").json()
        unresolved_entries = [
            e for e in profile_api["entries"] if e["state"] == "insufficient_evidence"
        ]
        assert len(unresolved_entries) >= 1

        html = client.get("/profile").text
        assert "Chưa đủ căn cứ để kết luận" in html
        compact = re.sub(r">\s+<", "><", html)
        assert (
            f'<p class="mvp-kpi-card__value">{len(unresolved_entries)}</p>'
            '<p class="mvp-kpi-card__label">Chưa đủ căn cứ (không tính 0 điểm)</p>'
            in compact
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


def test_middleware_preserves_anonymous_cookie_and_never_deletes_fresh_auth_cookie(
    tmp_path: Path,
) -> None:
    """RFC 6265 browsers process Set-Cookie sequentially: login/register must never append Max-Age=0."""
    app = _make_sqlite_app(tmp_path, "cookie_rfc6265.sqlite3")
    anon_token = "pre_auth_anon_browser_token_123"
    anon_hash = hash_owner_token(anon_token)
    now = datetime.now(UTC)
    q0 = app.state.container.content_repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )[0]
    app.state.container.session_repo.create_session(
        Session(
            id=SessionId("session.anon.real.flow"),
            owner_token_hash=anon_hash,
            role="backend_developer",
            level="intern_fresher",
            language="vi",
            state=SessionState.IN_PROGRESS,
            question_refs=(q0.ref,),
            current_index=0,
            created_at=now,
            updated_at=now,
        )
    )
    app.state.container.session_repo.save_draft(
        SessionId("session.anon.real.flow"),
        q0.ref,
        "Saved pre-auth draft",
        keep_in_history=True,
    )

    with TestClient(app) as client:
        # 1. Stale/invalid account_* cookie IS purged on public GET when not replaced.
        stale_home = client.get(
            "/", headers={"Cookie": f"{OWNER_COOKIE_NAME}=account_dead.bad_sig"}
        )
        assert stale_home.status_code == 200
        stale_cookies = stale_home.headers.get_list("set-cookie")
        assert any("Max-Age=0" in h for h in stale_cookies)

        # 2. Pre-auth anonymous cookie MUST survive GET /, GET /question-bank, GET /auth/register!
        for public_path in ("/", "/question-bank", "/auth/register"):
            res = client.get(
                public_path, headers={"Cookie": f"{OWNER_COOKIE_NAME}={anon_token}"}
            )
            assert res.status_code == 200
            assert not any(
                "Max-Age=0" in h for h in res.headers.get_list("set-cookie")
            ), f"{public_path} wiped anonymous cookie before registration!"

        # 3. POST /auth/register with anonymous cookie emits ONLY the new account cookie (never Max-Age=0)
        reg = client.post(
            "/auth/register",
            headers={
                "Origin": "http://testserver",
                "Cookie": f"{OWNER_COOKIE_NAME}={anon_token}",
            },
            data={
                "display_name": "Real Browser User",
                "email": "real.browser@example.test",
                "password": "Local-Fixture-Only-9753!",
                "password_confirm": "Local-Fixture-Only-9753!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg.status_code == 303
        reg_set_cookies = reg.headers.get_list("set-cookie")
        assert len(reg_set_cookies) == 1
        assert "account_" in reg_set_cookies[0]
        assert "Max-Age=0" not in reg_set_cookies[0]

        # 4. POST /auth/login with a stale account_* cookie also emits ONLY the fresh account cookie!
        login = client.post(
            "/auth/login",
            headers={
                "Origin": "http://testserver",
                "Cookie": f"{OWNER_COOKIE_NAME}=account_stale.invalid_sig",
            },
            data={
                "email": "real.browser@example.test",
                "password": "Local-Fixture-Only-9753!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert login.status_code == 303
        login_set_cookies = login.headers.get_list("set-cookie")
        assert len(login_set_cookies) == 1
        assert "account_" in login_set_cookies[0]
        assert "Max-Age=0" not in login_set_cookies[0]

        # And the anonymous session was claimed!
        dash = client.get("/api/dashboard").json()
        assert dash["history_total"] == 1
        assert dash["recent_sessions"][0]["session_id"] == "session.anon.real.flow"


def test_dashboard_and_replays_hide_mid_session_scores_until_all_questions_answered(
    tmp_path: Path,
) -> None:
    """In-progress background evaluations must never leak scores via /dashboard or /replays."""
    app = _make_sqlite_app(tmp_path, "no_score_leak.sqlite3")
    long_answer = (
        "Tôi xác định rõ giả định môi trường đa instance, bảo vệ bất biến dữ liệu bằng "
        "giao dịch nguyên tử tại cơ sở dữ liệu và viết kiểm thử đồng thời xác nhận kết quả."
    )

    from source.Model.ids import VersionedRef
    content_repo = app.state.container.content_repo

    def _answer_for(q_dto: dict) -> str:
        q_obj = content_repo.get_question(VersionedRef(QuestionId(q_dto["id"]), int(q_dto["version"])))
        assert q_obj is not None
        rubric = content_repo.get_rubric(q_obj.rubric_ref)
        assert rubric is not None
        parts = [f"{crit.label}: {' '.join(crit.expected_evidence)}" for crit in rubric.criteria]
        return " ".join(parts) + " Đồng thời viết unit test pytest kiểm thử biên xác minh kết quả."

    with TestClient(app) as client:
        ensure_authenticated_client(client)
        session = client.post(
            "/api/sessions", json={"evaluation_timing": "after_session"}
        ).json()
        sid = session["session_id"]

        total_q = session["progress"]["total_questions"]
        mid_count = 4 if total_q > 4 else 2

        # Answer first mid_count questions (including technical_case) while leaving session in_progress
        for idx in range(mid_count):
            q = session["current_question"]
            sub = client.post(
                f"/api/sessions/{sid}/answers",
                json={
                    "question_id": q["id"],
                    "question_version": q["version"],
                    "client_submission_id": f"leak-check-{idx}",
                    "text": _answer_for(q),
                },
            )
            assert sub.status_code == 201
            nxt = client.post(
                f"/api/sessions/{sid}/next", json={"from_question_index": idx}
            )
            assert nxt.status_code == 200
            session = nxt.json()

        # Background queue finishes grading in storage while session is still in_progress
        wait_for_evaluation_queue(app)

        dash_mid = client.get("/api/dashboard").json()
        assert dash_mid["kpis"]["answered_questions_total"] == mid_count
        assert dash_mid["kpis"]["rubric_average_percent"] is None
        assert dash_mid["kpis"]["evaluated_answers_count"] == 0
        assert dash_mid["kpis"]["decidable_evaluations_count"] == 0
        assert dash_mid["kpis"]["pending_evaluations_count"] == 0
        assert dash_mid["recent_sessions"][0]["evaluated_count"] == 0

        replays_mid = client.get("/api/replays").json()
        assert len(replays_mid["eligible_answers"]) >= 1
        locked_item = replays_mid["eligible_answers"][0]
        assert locked_item["eligible"] is False
        assert locked_item["total_score"] is None
        assert locked_item["maximum_score"] is None
        assert locked_item["evaluation_status"] == "pending"
        assert "Điểm gốc:" not in client.get("/replays").text

        # Complete remaining questions
        for idx in range(mid_count, total_q):
            q = session["current_question"]
            sub = client.post(
                f"/api/sessions/{sid}/answers",
                json={
                    "question_id": q["id"],
                    "question_version": q["version"],
                    "client_submission_id": f"leak-check-{idx}",
                    "text": _answer_for(q),
                },
            )
            assert sub.status_code == 201
            nxt = client.post(
                f"/api/sessions/{sid}/next", json={"from_question_index": idx}
            )
            assert nxt.status_code == 200
            session = nxt.json()

        wait_for_evaluation_queue(app)

        dash_done = client.get("/api/dashboard").json()
        assert dash_done["kpis"]["evaluated_answers_count"] == total_q
        assert dash_done["kpis"]["rubric_average_percent"] == 100.0
        assert dash_done["recent_sessions"][0]["evaluated_count"] == total_q

        replays_done = client.get("/api/replays").json()
        ready_item = replays_done["eligible_answers"][0]
        assert ready_item["eligible"] is True
        assert ready_item["total_score"] is not None
        assert "Điểm gốc:" in client.get("/replays").text

        summary_done = client.get(f"/api/sessions/{sid}/summary").json()
        assert summary_done["scored_points_total"] is not None
        assert summary_done["scored_points_maximum"] is not None
        assert summary_done["scored_points_total"] == summary_done["scored_points_maximum"]


def test_bilingual_english_end_to_end_expired_links_and_repeated_profile_icon(
    tmp_path: Path,
) -> None:
    """Verify full English session flow, expired incomplete links, prompt language, and profile icon."""
    from dataclasses import replace

    from source.service.hint_service import HintService
    from source.service.prompts import HintPromptBuilder, InterpretationPromptBuilder

    app = _make_sqlite_app(tmp_path, "english_e2e.sqlite3")
    with TestClient(app) as client:
        owner_token = ensure_authenticated_client(client)

        # 1. Incomplete expired English session shows English in /history and links to /sessions/{id}
        exp_setup = client.post(
            "/setup",
            content=urlencode(
                {
                    "role": "backend_developer",
                    "level": "intern_fresher",
                    "language": "en",
                    "evaluation_timing": "after_session",
                }
            ),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            follow_redirects=False,
        )
        assert exp_setup.status_code == 303
        exp_sid = exp_setup.headers["location"].removeprefix("/sessions/")
        exp_sess = client.get(f"/api/sessions/{exp_sid}").json()
        q_exp = exp_sess["current_question"]
        client.post(
            f"/api/sessions/{exp_sid}/answers",
            json={
                "question_id": q_exp["id"],
                "question_version": q_exp["version"],
                "client_submission_id": "exp-en-0",
                "text": "Initial answer before expiry.",
            },
        )
        wait_for_evaluation_queue(app)
        stored_exp = app.state.container.session_repo.get_session(SessionId(exp_sid))
        assert stored_exp is not None
        app.state.container.session_repo.update_session(
            replace(stored_exp, state=SessionState.EXPIRED)
        )

        history_html = client.get("/history").text
        assert "English" in history_html
        assert f'href="/sessions/{exp_sid}">Xem trạng thái</a>' in history_html
        dash_exp = client.get("/api/dashboard").json()
        assert dash_exp["recent_sessions"][0]["action_url"] == f"/sessions/{exp_sid}"
        assert dash_exp["recent_sessions"][0]["action_label"] == "Xem trạng thái"
        assert dash_exp["kpis"]["evaluated_answers_count"] == 0

        # 2. Complete TWO full English sessions so CompetencyProfile reaches EvidenceConfidence.REPEATED!
        for round_idx in range(2):
            en_sess = client.post(
                "/api/sessions",
                json={"language": "en", "evaluation_timing": "per_question"},
            ).json()
            sid = en_sess["session_id"]
            for q_idx in range(en_sess["progress"]["total_questions"]):
                q = en_sess["current_question"]
                assert q["language"] == "en"
                sub = client.post(
                    f"/api/sessions/{sid}/answers",
                    json={
                        "question_id": q["id"],
                        "question_version": q["version"],
                        "client_submission_id": f"en-r{round_idx}-q{q_idx}",
                        "text": (
                            "We enforce database-level transaction isolation, preserve caller contracts, "
                            "and verify edge cases with deterministic concurrency tests. 🚀\n\n"
                            "```python\ndef verify():\n    assert True\n```"
                        ),
                    },
                )
                assert sub.status_code == 201
                en_sess = client.post(
                    f"/api/sessions/{sid}/next", json={"from_question_index": q_idx}
                ).json()
            wait_for_evaluation_queue(app)

        summary_page = client.get(f"/sessions/{sid}/summary")
        assert summary_page.status_code == 200
        exercises_page = client.get(f"/sessions/{sid}/exercises")
        assert exercises_page.status_code == 200

        # Start Decision Replay from the completed English technical_case answer
        summary_json = client.get(f"/api/sessions/{sid}/summary").json()
        en_case = next(
            o for o in summary_json["outcomes"] if o["category"] == "technical_case"
        )
        replay_start = client.post(
            f"/sessions/{sid}/answers/{en_case['answer_ref']['id']}/replay/start?revision={en_case['answer_ref']['revision']}",
            follow_redirects=False,
        )
        assert replay_start.status_code == 303

        # Profile page renders verified_user icon for repeated observations
        profile_html = client.get("/profile").text
        assert "Quan sát lặp lại ổn định" in profile_html
        assert "verified_user" in profile_html

        # Prompt builders & HintService fallback propagate English language metadata
        en_q = app.state.container.content_repo.list_approved_questions(
            role="backend_developer", level="intern_fresher", language="en"
        )[0]
        en_rubric = app.state.container.content_repo.get_rubric(en_q.rubric_ref)
        assert en_rubric is not None
        assert '"language": "en"' in InterpretationPromptBuilder().build_user_data_json(
            question=en_q, rubric=en_rubric, answer_text="Sample answer"
        )
        assert '"language": "en"' in HintPromptBuilder().build_user_data_json(
            question=en_q, rubric=en_rubric, requested_levels=(1,)
        )
        empty_hs = HintService(hints_path=tmp_path / "nonexistent_hints.json")
        fb_hint = empty_hs.generate_ai_hint(
            str(en_q.id), level=1, question=en_q, rubric=en_rubric
        )
        assert fb_hint.source == "fallback"
        assert "Hint Level 1" in fb_hint.title
        del owner_token


def test_api_401_login_url_uses_ui_page_instead_of_api_endpoint_and_safe_next_blocks_api(
    tmp_path: Path,
) -> None:
    """Prevent 401 -> /auth/login?next=/api/.../draft -> 405 Method Not Allowed after sign-in."""
    from source.view.auth_pages import _safe_next, normalize_ui_next_path

    assert _safe_next("/api/sessions/session.123/draft") == "/sessions/session.123"
    assert _safe_next("/api") == "/dashboard"
    assert _safe_next("/notifications/unread-count") == "/notifications"
    assert _safe_next("/auth/logout") == "/dashboard"
    assert _safe_next("/auth/login") == "/dashboard"
    assert _safe_next("/auth/register") == "/dashboard"
    assert _safe_next("/auth/account") == "/auth/account"
    assert _safe_next("/auth/account/profile") == "/auth/account"
    assert _safe_next("/auth/account/password") == "/auth/account"
    assert _safe_next("/sessions/session.123") == "/sessions/session.123"
    assert (
        normalize_ui_next_path("/sessions/s1/answers/a1/evaluate")
        == "/sessions/s1/review?answer_id=a1"
    )
    assert (
        normalize_ui_next_path("/sessions/s1/answers/a1/replay/start")
        == "/sessions/s1/review?answer_id=a1"
    )
    assert normalize_ui_next_path("/sessions/s1/answers") == "/sessions/s1"
    assert normalize_ui_next_path("/sessions/s1/end") == "/sessions/s1"
    assert normalize_ui_next_path("/replays/q1/start") == "/replays"
    assert normalize_ui_next_path("/replays/runs/r1/choose") == "/replays/runs/r1"
    assert normalize_ui_next_path("/jd/analyze") == "/jd"
    assert normalize_ui_next_path("/learning-path", "configure=1") == "/dashboard"
    assert normalize_ui_next_path("/api/learning-paths/active") == "/dashboard"
    assert normalize_ui_next_path("/setup/start") == "/setup"

    app = _make_sqlite_app(tmp_path, "auth-401-next.sqlite3")
    with TestClient(app) as guest:
        # 1. With same-origin Referer on PUT /api/sessions/{id}/draft -> next points to Referer UI path + query
        with_referer = guest.put(
            "/api/sessions/session.demo123/draft",
            headers={"Referer": "http://testserver/sessions/session.demo123?lang=vi"},
            json={"question_id": "q1", "question_version": 1, "text": "wallet_id"},
        )
        assert with_referer.status_code == 401
        assert (
            with_referer.json()["login_url"]
            == "/auth/login?next=%2Fsessions%2Fsession.demo123%3Flang%3Dvi"
        )

        # 2. Without Referer -> intelligent route mapping still maps to /sessions/{id}, never /api/...
        without_referer = guest.put(
            "/api/sessions/session.demo123/draft",
            json={"question_id": "q1", "question_version": 1, "text": "wallet_id"},
        )
        assert without_referer.status_code == 401
        assert without_referer.json()["login_url"] == "/auth/login?next=%2Fsessions%2Fsession.demo123"

        # 3. Other background JSON endpoints map cleanly to their UI counterparts
        notif_unauth = guest.get(
            "/notifications/unread-count",
            headers={
                "Accept": "application/json",
                "Referer": "http://testserver/question-bank",
            },
        )
        assert notif_unauth.status_code == 401
        assert notif_unauth.json()["login_url"] == "/auth/login?next=%2Fquestion-bank"

        jd_unauth = guest.post("/api/jd-analyses", json={"raw_text": "Python SQL"})
        assert jd_unauth.status_code == 401
        assert jd_unauth.json()["login_url"] == "/auth/login?next=%2Fjd"


def test_public_guest_flow_dark_mode_no_purple_and_word_boundary_fixture_quotes(
    tmp_path: Path,
) -> None:
    """Verify guest discovery on / and /question-bank, 0% purple tokens, HTML hygiene, and word-safe quotes."""
    app = _make_sqlite_app(tmp_path, "guest-flow-v2.sqlite3")
    with TestClient(app) as client:
        # 1. Unauthenticated home keeps the practice CTA and omits the removed question-bank CTA.
        home_guest = client.get("/")
        assert home_guest.status_code == 200
        assert 'class="btn btn--primary v2-home-cta-primary" href="/auth/login?next=%2Fsetup"' in home_guest.text
        assert 'class="btn btn--secondary v2-home-cta-secondary"' not in home_guest.text

        # 2. Unauthenticated /question-bank hides auth-gated Sidebar & Mobile Tabbar items
        qb_guest = client.get("/question-bank")
        assert qb_guest.status_code == 200
        sidebar_nav = qb_guest.text.split('id="app-navigation"', 1)[1].split("</nav>", 1)[0]
        assert 'href="/"' in sidebar_nav
        assert 'href="/question-bank"' in sidebar_nav
        for auth_only_href in ('href="/dashboard"', 'href="/setup"', 'href="/replays"', 'href="/jd"', 'href="/profile"'):
            assert auth_only_href not in sidebar_nav
        assert 'class="v2-mobile-tabbar"' not in qb_guest.text
        assert 'class="v2-mobile-subnav"' not in qb_guest.text

        # 3. Register page copy accurately describes the 4 registration fields
        reg_page = client.get("/auth/register")
        assert reg_page.status_code == 200
        # V3 shows the four fields themselves (no summary sentence), so assert the controls.
        for field_name in ("display_name", "email", "password", "password_confirm"):
            assert f'name="{field_name}"' in reg_page.text
        assert "chỉ hỏi email và mật khẩu" not in reg_page.text

        # 4. Authenticated /question-bank restores the active sidebar destinations
        ensure_authenticated_client(client)
        qb_auth = client.get("/question-bank")
        auth_sidebar_nav = qb_auth.text.split('id="app-navigation"', 1)[1].split("</nav>", 1)[0]
        assert auth_sidebar_nav.count("<a ") == 8
        assert 'href="/jd"' in auth_sidebar_nav
        assert 'href="/learning-path' not in qb_auth.text
        assert 'class="v2-mobile-tabbar"' in qb_auth.text

        # 5. Profile page does not expose raw English "verified_user" to screen readers
        profile_resp = client.get("/profile")
        assert profile_resp.status_code == 200
        assert '<span class="sr-only">verified_user</span>' not in profile_resp.text

    # 6. FixtureProvider cuts synthesized quotes at word boundaries while preserving offset invariant
    repo_root = Path(__file__).resolve().parents[1]
    catalog_rubric = next(iter(app.state.container.content_repo.list_approved_questions(role="backend_developer", level="intern_fresher", language="vi")))
    rubric = app.state.container.content_repo.get_rubric(catalog_rubric.rubric_ref)
    assert rubric is not None
    # Construct answer where character index 80 lands right inside "Request" ("... và Requ")
    prefix_76 = "Em dùng khóa giao dịch bi quan SELECT FOR UPDATE trên dòng wallet_id và "
    answer_mid_word = prefix_76 + "Request đồng thời thứ hai phải chờ commit xong mới đọc số dư."
    assert not answer_mid_word[80].isspace()
    batch = FixtureProvider().interpret(
        question=catalog_rubric,
        rubric=rubric,
        answer_text=answer_mid_word,
    )
    for obs in batch.observations:
        assert obs.quote is not None and obs.start_offset is not None and obs.end_offset is not None
        assert len(obs.quote) == obs.end_offset - obs.start_offset
        assert answer_mid_word[obs.start_offset : obs.end_offset] == obs.quote
        assert not obs.quote.endswith("Requ")
        assert obs.end_offset == len(answer_mid_word) or answer_mid_word[obs.end_offset].isspace()

    # 7. Zero purple/violet hex values in CSS/SVG (while allowing V3 dark Editorial Cobalt #7C93FF / #1E2547)
    # and no body <link> in session_history partial
    forbidden_purple = (
        "#98aaff",
        "#a6b6ff",
        "#9baeff",
        "#506fd0",
        "#333f78",
        "#8b5cf6",
        "#7c3aed",
        "#a855f7",
        "#9333ea",
        "#6d28d9",
        "#c084fc",
    )
    for rel_file in (
        "source/view/static/css/theme.css",
        "source/view/static/css/tokens.css",
        "source/view/static/css/dashboard.css",
        "source/view/static/css/features.css",
        "source/view/static/img/interviewus-symbol-inverse.svg",
        "source/view/static/img/favicon.svg",
    ):
        raw = (repo_root / rel_file).read_text(encoding="utf-8").lower()
        for hex_code in forbidden_purple:
            assert hex_code not in raw, f"Forbidden purple hex {hex_code} found in {rel_file}"
    assert "#213a8f" in (repo_root / "source/view/static/css/tokens.css").read_text(encoding="utf-8").lower()
    assert "#7c93ff" in (repo_root / "source/view/static/css/theme.css").read_text(encoding="utf-8").lower()

    history_partial = (repo_root / "source/view/templates/partials/session_history.html").read_text(encoding="utf-8")
    assert '<link rel="stylesheet"' not in history_partial


def test_post_forms_expired_cookie_redirect_to_safe_get_pages_and_preserve_next_on_auth_error(
    tmp_path: Path,
) -> None:
    """Expired cookies on POST forms never produce 405 targets, and auth errors keep ?next=."""
    app = _make_sqlite_app(tmp_path, "post-405-guard.sqlite3")

    with TestClient(app) as client:
        # 1. Expired cookie on POST /auth/account/profile -> 303 to /auth/login?next=%2Fauth%2Faccount
        expired_headers = {"Cookie": f"{OWNER_COOKIE_NAME}=account_expired.bad_sig"}
        prof_post = client.post(
            "/auth/account/profile",
            headers={**expired_headers, "Origin": "http://testserver"},
            data={"display_name": "Minh Anh", "career_stage": "intern"},
            follow_redirects=False,
        )
        assert prof_post.status_code == 303
        assert prof_post.headers["location"] == "/auth/login?next=%2Fauth%2Faccount"

        # Same with Referer: /auth/account MUST be allowed in Referer resolution!
        prof_post_ref = client.post(
            "/auth/account/profile",
            headers={
                **expired_headers,
                "Origin": "http://testserver",
                "Referer": "http://testserver/auth/account",
            },
            data={"display_name": "Minh Anh", "career_stage": "intern"},
            follow_redirects=False,
        )
        assert prof_post_ref.status_code == 303
        assert prof_post_ref.headers["location"] == "/auth/login?next=%2Fauth%2Faccount"

        # 2. Other POST-only routes redirect to safe GET UI routes instead of POST-only endpoints
        post_cases = [
            ("/auth/account/password", "/auth/login?next=%2Fauth%2Faccount"),
            ("/auth/logout", "/auth/login?next=%2Fdashboard"),
            ("/notifications/read-all", "/auth/login?next=%2Fnotifications"),
            ("/sessions/session.xyz/answers", "/auth/login?next=%2Fsessions%2Fsession.xyz"),
            (
                "/sessions/session.xyz/answers/ans.1/evaluate",
                "/auth/login?next=%2Fsessions%2Fsession.xyz%2Freview%3Fanswer_id%3Dans.1",
            ),
            (
                "/sessions/session.xyz/answers/ans.1/replay/start",
                "/auth/login?next=%2Fsessions%2Fsession.xyz%2Freview%3Fanswer_id%3Dans.1",
            ),
            ("/replays/case.c03.inventory_race.v1/start", "/auth/login?next=%2Freplays"),
            ("/replays/runs/run.123/choose", "/auth/login?next=%2Freplays%2Fruns%2Frun.123"),
        ]
        for post_path, expected_login_loc in post_cases:
            res = client.post(post_path, headers=expired_headers, follow_redirects=False)
            assert res.status_code == 303, f"Unexpected status for {post_path}"
            assert res.headers["location"] == expected_login_loc, f"Mismatch for {post_path}"

        # 3. Register an account, then test mistyping password on /auth/login?next=/setup?jd_analysis_id=jd.1
        reg = client.post(
            "/auth/register",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Auth Next User",
                "email": "next.preserve@example.test",
                "password": "Local-Fixture-Only-9753!",
                "password_confirm": "Local-Fixture-Only-9753!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg.status_code == 303

    with TestClient(app) as fresh:
        target_next = "/setup?track=java_backend"
        bad_login = fresh.post(
            "/auth/login",
            headers={"Origin": "http://testserver"},
            data={
                "email": "next.preserve@example.test",
                "password": "Wrong-Password-123!",
                "next": target_next,
            },
            follow_redirects=False,
        )
        assert bad_login.status_code == 401
        assert f'name="next" value="{target_next}"' in bad_login.text
        assert "novalidate" in bad_login.text

        # Second attempt with right password uses the preserved next_url!
        good_login = fresh.post(
            "/auth/login",
            headers={"Origin": "http://testserver"},
            data={
                "email": "next.preserve@example.test",
                "password": "Local-Fixture-Only-9753!",
                "next": target_next,
            },
            follow_redirects=False,
        )
        assert good_login.status_code == 303
        assert good_login.headers["location"] == target_next

        # Register error also preserves next_url (and blocks /auth/logout -> /dashboard)
        bad_reg = fresh.post(
            "/auth/register",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Dup",
                "email": "next.preserve@example.test",
                "password": "A-12345678!",
                "password_confirm": "B-87654321!",
                "next": "/jd",
            },
            follow_redirects=False,
        )
        assert bad_reg.status_code == 400
        assert 'name="next" value="/jd"' in bad_reg.text


def test_setup_context_aware_from_candidate_profile_and_jd_analysis_plus_shell_demo_scope(
    tmp_path: Path,
) -> None:
    """Verify /setup profile Intern 6-q default, JD context card, and shell demo chip / nav labels."""
    import re

    app = _make_sqlite_app(tmp_path, "setup-context-jd.sqlite3")

    with TestClient(app) as client, TestClient(app) as stranger:
        ensure_authenticated_client(client)
        ensure_authenticated_client(stranger)

        # 1. Update candidate profile to Intern + Java Backend target position
        save_prof = client.post(
            "/auth/account/profile",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Intern Student",
                "career_stage": "intern",
                "target_position": "Java Backend Intern",
            },
            follow_redirects=False,
        )
        assert save_prof.status_code == 303

        setup_intern = client.get("/setup")
        assert setup_intern.status_code == 200
        assert re.search(r'<option\b[^>]*value="java_backend"[^>]*selected', setup_intern.text)
        assert re.search(r'<option\b[^>]*value="intern"[^>]*selected', setup_intern.text)
        assert '<dd id="summary-count-text">6</dd>' in setup_intern.text
        assert re.search(r'<li\b[^>]*id="slot-preview-7"[^>]*\bhidden\b', setup_intern.text)

        # 2. Create a JD analysis for Python Fresher and open /setup?jd_analysis_id=...
        jd_res = client.post(
            "/api/jd-analyses",
            json={
                "title": "Python Backend Fresher",
                "company": "Acme FinTech",
                "raw_text": (
                    "Tuyển Python Backend Fresher làm việc với FastAPI, PostgreSQL transaction, "
                    "SELECT FOR UPDATE, tối ưu truy vấn SQL và kiểm thử pytest."
                ),
            },
        )
        assert jd_res.status_code == 201
        jd_id = jd_res.json()["analysis_id"]

        setup_jd_vi = client.get(f"/setup?jd_analysis_id={jd_id}")
        assert setup_jd_vi.status_code == 200
        assert "data-jd-setup-card" in setup_jd_vi.text
        assert "Python Backend Fresher" in setup_jd_vi.text
        assert "Acme FinTech" in setup_jd_vi.text
        assert "Phiên 7 câu ưu tiên theo JD" in setup_jd_vi.text
        assert f'href="/jd/{jd_id}"' in setup_jd_vi.text
        assert 'href="/setup"' in setup_jd_vi.text
        assert re.search(r'<option\b[^>]*value="python_backend"[^>]*selected', setup_jd_vi.text)

        setup_jd_en = client.get(f"/setup?jd_analysis_id={jd_id}&lang=en")
        assert setup_jd_en.status_code == 200
        assert "7-question JD-focused session" in setup_jd_en.text
        assert "View JD analysis" in setup_jd_en.text
        assert "Detach JD" in setup_jd_en.text
        # Mobile & desktop replay nav labels unified on "Decision Replay" in English
        assert "Decision Replay" in setup_jd_en.text
        # Sidebar account title does not carry data-i18n="header.account" overwrite
        assert 'data-session-owner-title data-i18n="header.account"' not in setup_jd_en.text
        # AI pages keep .v2-top-demo-row with honest DB-vs-fixture tooltip
        assert 'class="v2-top-demo-row"' in setup_jd_en.text
        assert "saved to the real database" in setup_jd_en.text

        # Non-AI management pages hide .v2-top-demo-row
        for non_ai_path in ("/auth/account", "/question-bank", "/history", "/notifications"):
            page_html = client.get(non_ai_path).text
            assert 'class="v2-top-demo-row"' not in page_html, f"Demo row leaked on {non_ai_path}"

        # Foreign user cannot load another user's JD metadata on /setup
        stranger_setup = stranger.get(f"/setup?jd_analysis_id={jd_id}")
        assert stranger_setup.status_code == 200
        assert "Acme FinTech" not in stranger_setup.text
        assert "data-jd-setup-card" not in stranger_setup.text


def test_multi_port_cookie_isolation_prevents_spontaneous_logout(tmp_path: Path) -> None:
    """Ports on 127.0.0.1 isolate session cookies, upgrade legacy cookies, and never wipe peer ports."""
    import sqlite3
    from source.Control.interview_controller import port_owner_cookie_name

    dir_8111 = tmp_path / "instance_8111"
    dir_8100 = tmp_path / "instance_8100"
    dir_8111.mkdir(parents=True, exist_ok=True)
    dir_8100.mkdir(parents=True, exist_ok=True)

    app_8111 = _make_sqlite_app(dir_8111, "interview_8111.sqlite3")
    app_8100 = _make_sqlite_app(dir_8100, "interview_8100.sqlite3")

    key_8111 = (dir_8111 / ".auth_signing.key").read_bytes()
    key_8100 = (dir_8100 / ".auth_signing.key").read_bytes()
    assert len(key_8111) >= 32 and len(key_8100) >= 32
    assert key_8111 != key_8100

    # Verify SQLite WAL mode and 15000ms busy_timeout on file-backed repositories
    with sqlite3.connect(dir_8111 / "interview_8111.sqlite3") as check_conn:
        journal_mode = check_conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(journal_mode).lower() == "wal"
    with app_8111.state.container.session_repo._connect() as repo_conn:
        assert repo_conn.execute("PRAGMA busy_timeout;").fetchone()[0] == 15000
    with app_8111.state.container.learning_path_repo._connect() as lp_conn:
        assert lp_conn.execute("PRAGMA busy_timeout;").fetchone()[0] == 15000
    with app_8111.state.container.notification_repo._connect() as notif_conn:
        assert notif_conn.execute("PRAGMA busy_timeout;").fetchone()[0] == 15000

    with (
        TestClient(app_8111, base_url="http://127.0.0.1:8111") as client_8111,
        TestClient(app_8100, base_url="http://127.0.0.1:8100") as client_8100,
    ):
        # 1. Registering and logging in on :8111 sets BOTH interview_owner_id and interview_owner_id_8111
        reg_8111 = client_8111.post(
            "/auth/register",
            headers={"Origin": "http://127.0.0.1:8111"},
            data={
                "display_name": "Port 8111 Learner",
                "email": "port8111@example.test",
                "password": "Local-Fixture-Only-8111!",
                "password_confirm": "Local-Fixture-Only-8111!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg_8111.status_code == 303
        reg_cookies = reg_8111.headers.get_list("set-cookie")
        assert any(c.startswith(f"{OWNER_COOKIE_NAME}=account_") for c in reg_cookies)
        assert any(c.startswith(f"{OWNER_COOKIE_NAME}_8111=account_") for c in reg_cookies)
        assert not any("Max-Age=0" in c for c in reg_cookies)

        login_8111 = client_8111.post(
            "/auth/login",
            headers={"Origin": "http://127.0.0.1:8111"},
            data={
                "email": "port8111@example.test",
                "password": "Local-Fixture-Only-8111!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert login_8111.status_code == 303
        login_cookies = login_8111.headers.get_list("set-cookie")
        assert any(c.startswith(f"{OWNER_COOKIE_NAME}=account_") for c in login_cookies)
        assert any(c.startswith(f"{OWNER_COOKIE_NAME}_8111=account_") for c in login_cookies)

        token_8111 = client_8111.cookies.get(f"{OWNER_COOKIE_NAME}_8111")
        assert token_8111 and token_8111.startswith("account_")
        assert client_8111.cookies.get(OWNER_COOKIE_NAME) == token_8111

        # Register an independent account on :8100 with its own distinct signing key
        reg_8100 = client_8100.post(
            "/auth/register",
            headers={"Origin": "http://127.0.0.1:8100"},
            data={
                "display_name": "Port 8100 Learner",
                "email": "port8100@example.test",
                "password": "Local-Fixture-Only-8100!",
                "password_confirm": "Local-Fixture-Only-8100!",
                "next": "/dashboard",
            },
            follow_redirects=False,
        )
        assert reg_8100.status_code == 303
        token_8100 = client_8100.cookies.get(f"{OWNER_COOKIE_NAME}_8100")
        assert token_8100 and token_8100.startswith("account_")
        assert token_8100 != token_8111
        assert app_8111.state.container.auth_controller.account_for_owner_token(token_8100) is None

        # 2a. Simulate an older worktree server deleting shared interview_owner_id from browser jar
        client_8111.cookies.clear()
        client_8111.cookies.set(
            f"{OWNER_COOKIE_NAME}_8111", token_8111, domain="127.0.0.1", path="/"
        )
        assert client_8111.get("/dashboard", follow_redirects=False).status_code == 200
        assert client_8111.get("/auth/me").json()["authenticated"] is True
        assert (
            client_8111.get(
                "/notifications/unread-count", headers={"Accept": "application/json"}
            ).status_code
            == 200
        )
        assert (
            client_8111.post(
                "/api/jd-analyses",
                json={"raw_text": "Backend Python FastAPI PostgreSQL transaction pytest."},
            ).status_code
            == 201
        )
        assert client_8111.get("/replays", follow_redirects=False).status_code == 200

        # 2b. Simulate :8100 overwriting shared interview_owner_id with account_<other>.<sig_8100>
        client_8111.cookies.set(
            OWNER_COOKIE_NAME, token_8100, domain="127.0.0.1", path="/"
        )
        assert client_8111.get("/dashboard", follow_redirects=False).status_code == 200
        me_8111 = client_8111.get("/auth/me").json()
        assert me_8111["authenticated"] is True
        assert me_8111["email"] == "port8111@example.test"
        assert (
            client_8111.get(
                "/notifications/unread-count", headers={"Accept": "application/json"}
            ).status_code
            == 200
        )
        assert (
            client_8111.post(
                "/api/jd-analyses",
                json={"raw_text": "Java Spring Boot SQL transaction isolation."},
            ).status_code
            == 201
        )
        assert len(client_8111.get("/api/jd-analyses").json()["analyses"]) == 2
        assert client_8111.get("/replays", follow_redirects=False).status_code == 200

        # 3. Legacy session auto-upgrade: ONLY Cookie: interview_owner_id=<valid_8111_token>
        with TestClient(app_8111, base_url="http://127.0.0.1:8111") as legacy_8111:
            upgraded = legacy_8111.get(
                "/dashboard",
                headers={"Cookie": f"{OWNER_COOKIE_NAME}={token_8111}"},
                follow_redirects=False,
            )
            assert upgraded.status_code == 200
            upgraded_cookies = upgraded.headers.get_list("set-cookie")
            assert any(
                c.startswith(f"{OWNER_COOKIE_NAME}_8111={token_8111}") for c in upgraded_cookies
            )

        # 4. Mutual non-destruction: hitting :8111/ with ONLY :8100's shared cookie never emits Max-Age=0
        with TestClient(app_8111, base_url="http://127.0.0.1:8111") as visitor_from_8100:
            home_res = visitor_from_8100.get(
                "/",
                headers={"Cookie": f"{OWNER_COOKIE_NAME}={token_8100}"},
            )
            assert home_res.status_code == 200
            home_cookies = home_res.headers.get_list("set-cookie")
            assert not any(
                c.startswith(f"{OWNER_COOKIE_NAME}=") and "Max-Age=0" in c for c in home_cookies
            )

            dash_res = visitor_from_8100.get(
                "/dashboard",
                headers={"Cookie": f"{OWNER_COOKIE_NAME}={token_8100}"},
                follow_redirects=False,
            )
            assert dash_res.status_code == 303
            dash_cookies = dash_res.headers.get_list("set-cookie")
            assert not any(
                c.startswith(f"{OWNER_COOKIE_NAME}=") and "Max-Age=0" in c for c in dash_cookies
            )

        # 5. Clean port logout on :8111 clears interview_owner_id_8111 while preserving :8100's shared cookie
        assert client_8111.cookies.get(OWNER_COOKIE_NAME) == token_8100
        assert client_8111.cookies.get(f"{OWNER_COOKIE_NAME}_8111") == token_8111
        logout_8111 = client_8111.post(
            "/auth/logout",
            headers={"Origin": "http://127.0.0.1:8111"},
            follow_redirects=False,
        )
        assert logout_8111.status_code == 303
        logout_cookies = logout_8111.headers.get_list("set-cookie")
        assert any(
            c.startswith(f"{OWNER_COOKIE_NAME}_8111=") and "Max-Age=0" in c for c in logout_cookies
        )
        assert not any(c.startswith(f"{OWNER_COOKIE_NAME}=") for c in logout_cookies)

        # :8111 is now cleanly logged out while token_8100 remains valid on :8100
        assert client_8111.get("/auth/me").json() == {"authenticated": False}
        assert client_8111.get("/dashboard", follow_redirects=False).status_code == 303
        assert (
            client_8100.get(
                "/dashboard",
                headers={"Cookie": f"{OWNER_COOKIE_NAME}={token_8100}"},
                follow_redirects=False,
            ).status_code
            == 200
        )
    del port_owner_cookie_name
