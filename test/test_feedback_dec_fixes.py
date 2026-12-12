"""Regression tests for December feedback fixes:
1. Java Backend track adapts prompts, code snippets, coding box, rubrics, and hints to Java 17 (never Python code).
2. Verbatim submitted answer preservation & full question prompt/code/constraints display (including pending/failed states).
3. Automatic JD default title derivation from header, explicit prefixes, company-first headers, or extracted JD stack/topics.
4. Concrete component-based study-time decomposition, sub-item completion deduction, and competency calibration in LearningPathService.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from source.Model.competency_profile import CompetencyState
from source.Model.decision_replay import BlindSpotKind, ReplayBlindSpotTag
from source.Model.ids import QuestionId, SkillId
from source.Model.learning_path import LearningPlanRequest
from source.config import load_settings
from source.main import create_app
from source.service.java_track_adapter import adapt_question_for_track, adapt_rubric_for_track
from source.service.jd_preprocessor import preprocess_linkedin_jd
from source.service.learning_path_service import (
    LearningPathService,
    decompose_lesson_base_minutes,
)
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.jd_provider import FixtureJDPrepAdvisor
from test.fixtures.session_flow import (
    ensure_authenticated_client,
    wait_for_evaluation_queue,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _fixture_app(tmp_path: Path, db_name: str):
    return create_app(
        settings=load_settings(
            {
                "EVALUATION_PROVIDER": "fixture",
                "DATABASE_PATH": str(tmp_path / db_name),
            }
        ),
        interpreter=FixtureProvider(),
        jd_advisor=FixtureJDPrepAdvisor(),
    )


def _authenticated_client(app) -> TestClient:
    client = TestClient(app)
    ensure_authenticated_client(client)
    return client


def test_java_backend_track_adapts_every_question_to_java_and_never_exposes_python_code(
    tmp_path: Path,
) -> None:
    app = _fixture_app(tmp_path, "java_track.sqlite3")
    client = _authenticated_client(app)

    # Check every single VI & EN question in the 96-question catalog when adapted for java_backend.
    detail_list = client.get("/api/questions?language=all").json()["questions"]
    assert len(detail_list) >= 96

    # Verify via InterviewService repository directly across all 96 questions.
    from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore

    store = SQLiteRepositoryStore(tmp_path / "java_track.sqlite3")
    for lang in ("vi", "en"):
        qs = store.list_approved_questions(
            role="backend_developer", level="intern_fresher", language=lang
        )
        assert len(qs) >= 48
        for raw_q in qs:
            adapted = adapt_question_for_track(raw_q, "java_backend")
            assert adapted.id == raw_q.id
            assert adapted.code_language != "python", f"{adapted.id} still has python code_language"
            if adapted.coding_config is not None:
                assert adapted.coding_config.language in ("java", "sql"), (
                    f"{adapted.id} coding_config still uses {adapted.coding_config.language}"
                )
            if adapted.code:
                assert "def " not in adapted.code, f"{adapted.id} still contains Python 'def '"
                assert "import sqlite3" not in adapted.code
                assert "from fastapi" not in adapted.code
                assert "from collections import" not in adapted.code
            assert "fastapi" not in adapted.prompt.lower(), f"{adapted.id} prompt mentions FastAPI"
            assert "sqlalchemy" not in adapted.prompt.lower(), f"{adapted.id} prompt mentions SQLAlchemy"
            for constraint in adapted.constraints:
                assert "python 3.11" not in constraint.lower(), f"{adapted.id} constraint mentions Python 3.11"
                assert "cpython" not in constraint.lower(), f"{adapted.id} constraint mentions CPython"

            rubric = store.get_rubric(raw_q.rubric_ref)
            assert rubric is not None
            adapted_rubric = adapt_rubric_for_track(rubric, "java_backend", language=lang)
            assert [c.id for c in adapted_rubric.criteria] == [c.id for c in rubric.criteria]

    # End-to-end HTTP Java Backend session check
    created = client.post(
        "/api/sessions",
        json={
            "role": "backend_developer",
            "level": "fresher",
            "language": "vi",
            "track": "java_backend",
        },
    )
    assert created.status_code == 201, created.text
    sess = created.json()
    sid = sess["session_id"]
    assert sess["track"] == "java_backend"
    first_q = sess["current_question"]
    assert first_q["code_language"] != "python"
    if first_q["coding_config"] is not None:
        assert first_q["coding_config"]["language"] in ("java", "sql")

    ws_html = client.get(f"/sessions/{sid}").text
    assert "Java Backend" in ws_html
    assert 'data-coding-lang="python"' not in ws_html

    # Hint endpoint with track=java_backend adapts Python terms to Java
    hints_resp = client.get(f"/api/questions/{first_q['id']}/hints?track=java_backend")
    assert hints_resp.status_code == 200
    for h in hints_resp.json():
        assert "FastAPI" not in h["content"]
        assert "SQLAlchemy" not in h["content"]


def test_submitted_answer_is_verbatim_and_prompt_constraints_render_across_views(
    tmp_path: Path,
) -> None:
    app = _fixture_app(tmp_path, "verbatim.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)

        created = client.post(
            "/api/sessions",
            json={
                "role": "backend_developer",
                "level": "intern",
                "language": "vi",
                "track": "java_backend",
            },
        ).json()
        sid = created["session_id"]
        q = created["current_question"]

        verbatim_answer = (
            "# Phân tích gốc của sinh viên:\n"
            "1. Biến user_id * order_id và _internal_state_ giữ nguyên dấu gạch dưới.\n"
            "- Dùng **PreparedStatement** và `BigDecimal` để an toàn.\n"
            "```java\n"
            "PreparedStatement ps = conn.prepareStatement(\"SELECT 1\");\n"
            "```"
        )
        sub = client.post(
            f"/api/sessions/{sid}/answers",
            json={
                "question_id": q["id"],
                "question_version": q["version"],
                "client_submission_id": "subm-verbatim-001",
                "text": verbatim_answer,
            },
        )
        assert sub.status_code == 201, sub.text
        ans_id = sub.json()["answer"]["answer_id"]
        assert sub.json()["answer"]["text"] == verbatim_answer

        ended = client.post(f"/api/sessions/{sid}/end", json={"reason": "student_requested"})
        assert ended.status_code == 200
        wait_for_evaluation_queue(app)

        summary_data = client.get(f"/api/sessions/{sid}/summary").json()
        first_outcome = summary_data["outcomes"][0]
        assert first_outcome["answer_text"] == verbatim_answer
        assert first_outcome["question_prompt"] == q["prompt"]
        assert isinstance(first_outcome["question_constraints"], list)

        read_eval = client.get(f"/api/sessions/{sid}/answers/{ans_id}/evaluations/1")
        assert read_eval.status_code == 200, read_eval.text
        eval_payload = read_eval.json()["result"]
        assert eval_payload["answer_text"] == verbatim_answer
        assert eval_payload["question_prompt"] == q["prompt"]
        assert isinstance(eval_payload["question_constraints"], list)

        result_html = client.get(f"/sessions/{sid}/answers/{ans_id}/result?revision=1").text
        assert "Xem đề bài, ràng buộc" in result_html
        assert "Câu trả lời gốc" in result_html

    # Static check on answer_document.js, replay.js, & evidence.js verbatim contracts
    ans_doc_js = (REPO_ROOT / "source/view/static/js/answer_document.js").read_text(encoding="utf-8")
    assert "answer-document__verbatim" in ans_doc_js
    assert 'createElement("h3")' not in ans_doc_js
    assert 'createElement("strong")' not in ans_doc_js
    assert ".hidden = true" not in ans_doc_js

    replay_js = (REPO_ROOT / "source/view/static/js/replay.js").read_text(encoding="utf-8")
    assert "answer-document__verbatim" in replay_js
    assert "replay-answer-code" not in replay_js

    evidence_js = (REPO_ROOT / "source/view/static/js/evidence.js").read_text(encoding="utf-8")
    assert "showAnswerOnlyMode(true);" in evidence_js


def test_jd_auto_derives_default_title_from_header_prefix_company_first_or_body_topics(
    tmp_path: Path,
) -> None:
    # 1. Explicit prefix ("Vị trí tuyển dụng: ...")
    pre_explicit = preprocess_linkedin_jd(
        "Vị trí tuyển dụng: Lập trình viên Java Spring Boot (Fresher)\n"
        "Yêu cầu:\n- Thành thạo Java 17, Spring Boot, PostgreSQL"
    )
    assert pre_explicit.metadata.inferred_title == "Lập trình viên Java Spring Boot (Fresher)"

    # 2. Company-first 2-line header
    pre_company_first = preprocess_linkedin_jd(
        "FPT Software · TP. Hồ Chí Minh\n"
        "Java Backend Developer Intern\n"
        "Mô tả công việc:\n- Phát triển REST API với Spring Boot và SQL"
    )
    assert pre_company_first.metadata.inferred_company == "FPT Software"
    assert pre_company_first.metadata.inferred_title == "Java Backend Developer Intern"

    # 3. Bullet/body-only JD with NO header line -> posting.title remains None, display_title auto-derived!
    app = _fixture_app(tmp_path, "jd_titles.sqlite3")
    client = _authenticated_client(app)
    body_only_jd = (
        "Yêu cầu công việc:\n"
        "- Sinh viên năm cuối hoặc Fresher có 0-1 năm kinh nghiệm phát triển hệ thống.\n"
        "- Nắm vững Java 17, Spring Boot, PostgreSQL, Redis và Docker.\n"
        "- Hiểu biết về REST API và JWT authentication."
    )
    resp = client.post(
        "/api/jd-analyses",
        json={"raw_text": body_only_jd, "ai_mode": "deterministic_only"},
    )
    assert resp.status_code == 201, resp.text
    detail = resp.json()
    assert detail["title"] is None
    assert detail["display_title"]
    assert "Java Backend" in detail["display_title"]
    assert "Bản phân tích JD chưa đặt tiêu đề" not in detail["display_title"]

    jd_html = client.get(f"/jd/{detail['analysis_id']}").text
    assert detail["display_title"] in jd_html
    assert "Bản phân tích JD chưa đặt tiêu đề" not in jd_html


def test_jd_sessions_always_receive_distinct_skill_grounded_titles(tmp_path: Path) -> None:
    app = _fixture_app(tmp_path, "jd_unique_titles.sqlite3")
    client = _authenticated_client(app)

    # 1. Three different JDs with the EXACT same generic heading ("Backend Developer")
    # must receive distinct skill-based titles (Gemini/ChatGPT style).
    jds_same_role = [
        (
            "Backend Developer\n"
            "Yêu cầu:\n- Thành thạo Python, FastAPI, PostgreSQL, Redis caching và rate limiting.\n"
        ),
        (
            "Backend Developer\n"
            "Yêu cầu:\n- Thành thạo Java 17, Spring Boot, Kafka message queue và MySQL.\n"
        ),
        (
            "Backend Developer\n"
            "Yêu cầu:\n- Kinh nghiệm bảo mật OAuth2, JWT, tối ưu SQL Indexing và Kubernetes.\n"
        ),
    ]
    created_distinct = []
    for raw in jds_same_role:
        r = client.post(
            "/api/jd-analyses",
            json={"raw_text": raw, "ai_mode": "deterministic_only"},
        )
        assert r.status_code == 201, r.text
        created_distinct.append(r.json())

    distinct_titles = [item["display_title"] for item in created_distinct]
    assert len(set(distinct_titles)) == 3, f"Expected 3 unique titles, got: {distinct_titles}"
    assert all("·" in t for t in distinct_titles), f"Expected skill-enriched titles: {distinct_titles}"

    # 2. Repeated identical JDs with inline AI enrichment -> clean (#2), (#3) suffixes,
    # while the earlier session's title stays unchanged!
    same_jd = (
        "Vị trí: Backend Engineer\n"
        "- Xây dựng REST API với FastAPI và PostgreSQL transaction.\n"
        "- Đóng gói Docker và viết unit test bằng pytest.\n"
    )
    r_dup1 = client.post(
        "/api/jd-analyses",
        json={"raw_text": same_jd, "ai_mode": "inline"},
    )
    r_dup2 = client.post(
        "/api/jd-analyses",
        json={"raw_text": same_jd, "ai_mode": "inline"},
    )
    r_dup3 = client.post(
        "/api/jd-analyses",
        json={"raw_text": same_jd, "ai_mode": "inline"},
    )
    assert r_dup1.status_code == 201 and r_dup2.status_code == 201 and r_dup3.status_code == 201
    t1 = r_dup1.json()["display_title"]
    t2 = r_dup2.json()["display_title"]
    t3 = r_dup3.json()["display_title"]
    assert len({t1, t2, t3}) == 3, f"Duplicate titles for repeated JD: {(t1, t2, t3)}"
    assert t2 == f"{t1} (#2)"
    assert t3 == f"{t1} (#3)"

    # 3. Verify GET /api/jd-analyses returns strictly unique titles across ALL 6 sessions
    # and matches each detail page HTML heading!
    listed = client.get("/api/jd-analyses").json()["analyses"]
    assert len(listed) == 6
    listed_titles = [item["display_title"] for item in listed]
    assert len(set(listed_titles)) == 6, f"Collision in JD history list: {listed_titles}"

    # Verify the first duplicate kept its original base title unchanged even after dup2 & dup3!
    listed_by_id = {item["analysis_id"]: item["display_title"] for item in listed}
    assert listed_by_id[r_dup1.json()["analysis_id"]] == t1
    assert listed_by_id[r_dup2.json()["analysis_id"]] == t2
    assert listed_by_id[r_dup3.json()["analysis_id"]] == t3

    # Verify HTML sidebar & detail header display the exact disambiguated display_title (NOT raw inferred_title)
    html_dup2 = client.get(f"/jd/{r_dup2.json()['analysis_id']}").text
    assert t2 in html_dup2
    assert t1 in html_dup2
    assert t3 in html_dup2

    # 4. Non-deterministic real-AI workflow wording on an exact duplicate JD must STILL use (#2)
    from dataclasses import replace as dc_replace
    from source.Model.job_posting import JDAIEnrichment, JDWorkflowItem
    from source.service.job_analysis_service import resolve_unique_jd_titles

    owner_recs = list(app.state.container.job_analysis_service.list_owner_analyses(
        owner_token_hash=app.state.container.job_analysis_service._job_repo.get_job_analysis(
            r_dup1.json()["analysis_id"]
        ).posting.owner_token_hash
    ))
    dup1_rec = next(r for r in owner_recs if r.posting.id == r_dup1.json()["analysis_id"])
    dup2_rec = next(r for r in owner_recs if r.posting.id == r_dup2.json()["analysis_id"])
    assert dup1_rec.ai_enrichment is not None and dup2_rec.ai_enrichment is not None
    dup2_different_ai = dc_replace(
        dup2_rec,
        ai_enrichment=JDAIEnrichment(
            role_summary=dup2_rec.ai_enrichment.role_summary,
            seniority_note=dup2_rec.ai_enrichment.seniority_note,
            workflows=(
                JDWorkflowItem(
                    task_title="Xây dựng và kiểm soát dữ liệu API bằng Python cực kỳ chi tiết",
                    evidence_quote="REST API",
                    start_offset=0,
                    end_offset=8,
                ),
            ),
            topic_guidance=dup2_rec.ai_enrichment.topic_guidance,
            model_id="gemini-4-hydrogen-medium",
            prompt_version="test",
            generated_at=dup2_rec.ai_enrichment.generated_at,
        ),
    )
    resolved_nondet = resolve_unique_jd_titles([dup1_rec, dup2_different_ai], preferred_language="vi")
    assert resolved_nondet[dup2_rec.posting.id] == f"{resolved_nondet[dup1_rec.posting.id]} (#2)"


def test_learning_path_duration_decomposes_components_deducts_subitems_and_calibrates_by_competency() -> None:
    svc = LearningPathService()

    # 1. Exact component decomposition across every Python & Java catalog lesson
    for catalog in (svc.python_catalog, svc.catalog):
        for lesson in catalog.lessons:
            decomp = decompose_lesson_base_minutes(lesson)
            assert (
                sum(decomp["unit_minutes"].values())
                + sum(decomp["practice_minutes"].values())
                + decomp["verification_base_minutes"]
                == lesson.estimated_minutes
            )

    # 2. Sub-item completion deducts exact component minutes
    py01 = svc.python_lessons["PY01"]
    py01_decomp = decompose_lesson_base_minutes(py01)
    first_unit_id = py01.units[0].id
    first_prac_id = py01.practices[0].id
    expected_deduction = (
        py01_decomp["unit_minutes"][first_unit_id]
        + py01_decomp["practice_minutes"][first_prac_id]
    )

    partial_plan = svc.plan(
        LearningPlanRequest(
            technology="python",
            track="foundation",
            mode="full_track",
            confirm_goal=True,
        ),
        completed_item_keys=(f"unit:{first_unit_id}", f"practice:{first_prac_id}"),
    )
    py01_planned = next(x for x in partial_plan["ordered_lessons"] if x["lesson_id"] == "PY01")
    assert py01_planned["estimated_minutes"] == py01.estimated_minutes - expected_deduction
    assert py01_planned["duration_breakdown"]["completed_deduction_minutes"] == expected_deduction

    # Refreshing progress dynamically updates total_estimated_minutes & feasibility
    refreshed = svc.refresh_saved_plan_progress(
        plan_payload=partial_plan,
        completed_item_keys=(f"lesson:PY01",),
        language="python",
    )
    assert refreshed["total_estimated_minutes"] == 240 + 240
    assert refreshed["feasibility"]["remaining_estimated_minutes"] == 480

    # 3. Competency calibration: severe gap + replay blind spot (1.15x), prerequisite bridge (0.75x), strength refresher (0.50x)
    entries = [
        SimpleNamespace(
            skill_id="skill.programming.code_semantics",
            state=CompetencyState.OBSERVED_STRENGTH,
            selection_priority=0.1,
            criterion_type="behavior_explanation",
        ),
        SimpleNamespace(
            skill_id="skill.backend.data_consistency",
            state=CompetencyState.NEEDS_PRACTICE,
            selection_priority=0.9,
            criterion_type="invariant_preservation",
        ),
    ]
    blind_spots = (
        ReplayBlindSpotTag(
            code=BlindSpotKind.SPLIT_TRANSACTION_BOUNDARY,
            label_vi="Tách rời ranh giới giao dịch",
            evidence_summary="Tách 2 transaction.",
            question_id=QuestionId("case.c03.inventory_race.v1"),
            target_skill_ids=(SkillId("skill.backend.data_consistency"),),
            suggested_topic_ids=("topic.db.transactions_concurrency_locks",),
        ),
    )
    calibrated = svc.plan(
        LearningPlanRequest(
            technology="python",
            track="advanced",
            mode="personalized",
            confirm_goal=True,
            hours_per_week=10,
            weeks=8,
        ),
        entries,
        replay_blind_spots=blind_spots,
    )
    by_id = {item["lesson_id"]: item for item in calibrated["ordered_lessons"]}
    # PY06 has severe rubric gap (0.9) + replay blind spot -> 1.15x deep_remediation (> 300 base)
    assert by_id["PY06"]["duration_breakdown"]["calibration_mode"] == "deep_remediation"
    assert by_id["PY06"]["estimated_minutes"] > by_id["PY06"]["catalog_estimated_minutes"]
    # PY01 is pulled in as prerequisite AND learner has OBSERVED_STRENGTH on code_semantics -> 0.50x refresher (< 180 base)
    assert by_id["PY01"]["duration_breakdown"]["calibration_mode"] == "strength_refresher"
    assert by_id["PY01"]["estimated_minutes"] < by_id["PY01"]["catalog_estimated_minutes"]


def test_java_backend_hints_and_learning_path_duration_js_have_no_regressions(
    tmp_path: Path,
) -> None:
    import re

    app = _fixture_app(tmp_path, "java_hints.sqlite3")
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        questions = client.get("/api/questions?language=all").json()["questions"]
        assert len(questions) >= 96
        leak_pattern = re.compile(
            r"python|cpython|fastapi|sqlalchemy|pydantic|\bGIL\b|__eq__|__hash__|"
            r"__init__|__exit__|\bfetchone\b|sqlite3|\bpytest\b|\bunittest\b|"
            r"hashCode\(\)\s*=\s*None|@dataclass|\bdict\[|\basyncio\b",
            re.I,
        )
        for q in questions:
            resp = client.get(f"/api/questions/{q['id']}/hints?track=java_backend")
            assert resp.status_code == 200
            for hint in resp.json():
                combined = f"{hint.get('title', '')}\n{hint.get('content', '')}"
                assert not leak_pattern.search(combined), (
                    f"{q['id']} L{hint.get('level')} leaked Python term: {combined}"
                )

    lp_js = (REPO_ROOT / "source/view/static/js/learning_path.js").read_text(encoding="utf-8")
    assert "itemProgress" not in lp_js
    assert "itemChecks.has" in lp_js
    assert "unitIsChecked" in lp_js
