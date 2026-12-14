"""Catalog, plan, active-plan, and progress persistence endpoint tests with owner isolation."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from source.config import load_settings
from source.Control.interview_controller import hash_owner_token
from source.main import create_app
from source.Model.competency_profile import CompetencyState
from source.Model.repositories.interfaces import RepositoryError
from source.Model.repositories.learning_path_repository import SQLiteLearningPathRepository
from test.fixtures.session_flow import ensure_authenticated_client


@pytest.fixture
def app(tmp_path):
    return create_app(
        settings=load_settings({
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "learning.sqlite3"),
        })
    )


def test_catalog_page_markdown_and_confirmed_plan(app):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        old_page = client.get("/learning-path?language=java&configure=1", follow_redirects=False)
        assert old_page.status_code == 303
        assert old_page.headers["location"] == "/dashboard"
        data = client.get("/api/learning-paths/catalog").json()
        assert len(data["lessons"]) == 24
        md = client.get("/api/learning-paths/markdown")
        assert md.status_code == 200 and "text/markdown" in md.headers["content-type"]
        assert "JB24" in md.text and "MIT" in md.text
        assert client.post("/api/learning-paths/plan", json={}).status_code == 422
        good = client.post(
            "/api/learning-paths/plan",
            json={"confirm_goal": True, "technology": "java", "hours_per_week": 1, "weeks": 1},
        )
        assert good.status_code == 200 and not good.json()["feasible"]
        assert good.json()["available_minutes"] == 60
        assert "feasibility" in good.json()
        # The environment setup lesson has no reviewed question about installing a JDK.
        assert [t["kind"] for t in good.json()["daily_tasks"]] == ["reading", "exercise"]
        assert len(good.json()["stages"]) == 5
        assert (
            client.post(
                "/api/learning-paths/plan",
                json={"confirm_goal": True, "target_lesson_ids": ["unknown"]},
            ).status_code
            == 422
        )


def test_profile_is_read_only_for_cookie_owner_and_cannot_be_spoofed_in_payload(app):
    entry = SimpleNamespace(
        skill_id="skill.backend.data_consistency",
        state=CompetencyState.NEEDS_PRACTICE,
        selection_priority=0.5,
        criterion_type="failure_analysis",
    )
    with TestClient(app) as a, TestClient(app) as b:
        token_a = ensure_authenticated_client(a)
        ensure_authenticated_client(b)
        app.state.container.profile_service.refresh = Mock(
            side_effect=lambda owner: (entry,) if owner == hash_owner_token(token_a) else ()
        )
        payload = {"confirm_goal": True, "mode": "confirmed_gaps", "technology": "java"}
        assert a.post("/api/learning-paths/plan", json=payload).json()["target_lesson_ids"] == [
            "JB15"
        ]
        assert (
            b.post("/api/learning-paths/plan", json=payload).json()["confirmed_gap_lesson_ids"]
            == []
        )
        assert (
            b.post(
                "/api/learning-paths/plan", json={**payload, "owner_token": token_a}
            ).status_code
            == 422
        )
        assert (
            a.post(
                "/api/learning-paths/plan?preview=true", json={**payload, "use_profile": False}
            ).json()["confirmed_gap_lesson_ids"]
            == []
        )


def test_profile_read_failure_preserves_explicit_goal_and_returns_fallback_plan(app):
    app.state.container.profile_service.refresh = Mock(side_effect=RepositoryError("unavailable"))
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        response = client.post(
            "/api/learning-paths/plan",
            json={"confirm_goal": True, "target_lesson_ids": ["JB03"]},
        )
        assert response.status_code == 200
        assert response.json()["target_lesson_ids"] == ["JB03"]
        assert any("Chưa đọc được hồ sơ" in warning for warning in response.json()["warnings"])


@pytest.mark.parametrize("language,prefix,count", [("python", "PY", 12), ("java", "JB", 24)])
def test_selected_language_controls_catalog_plan_and_markdown(app, language, prefix, count):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        catalog = client.get(f"/api/learning-paths/catalog?language={language}").json()
        assert len(catalog["lessons"]) == count
        assert all(lesson["id"].startswith(prefix) for lesson in catalog["lessons"])
        response = client.post(
            f"/api/learning-paths/plan?language={language}",
            json={
                "track": "foundation",
                "confirm_goal": True,
                "hours_per_week": 20,
                "weeks": 10,
                "target_lesson_ids": [],
                "completed_lesson_ids": [],
            },
        )
        assert response.status_code == 200
        plan = response.json()
        assert plan["catalog_version"] == catalog["version"]
        assert plan["ordered_lessons"]
        assert all(item["lesson_id"].startswith(prefix) for item in plan["ordered_lessons"])
        markdown = client.get(f"/api/learning-paths/markdown?language={language}")
        assert markdown.status_code == 200
        assert f"{language}-backend-roadmap.md" in markdown.headers["content-disposition"]
        assert f"{prefix}01" in markdown.text
        assert ("PY01" if language == "java" else "JB01") not in markdown.text


def test_language_rejects_mixed_lesson_ids_and_unknown_languages(app):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        response = client.post(
            "/api/learning-paths/plan?language=java",
            json={
                "confirm_goal": True,
                "target_lesson_ids": ["PY01"],
            },
        )
        assert response.status_code == 422
        assert client.get("/api/learning-paths/catalog?language=unknown").status_code == 422
        assert (
            client.post(
                "/api/learning-paths/plan?language=unknown", json={"confirm_goal": True}
            ).status_code
            == 422
        )


def test_python_learning_plan_and_markdown_export(app):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        cat = client.get("/api/learning-paths/catalog?track=python").json()
        assert cat["schema_version"] == "python-roadmap/1.0"
        md = client.get("/api/learning-paths/markdown?track=python")
        assert md.status_code == 200 and "PY01" in md.text and "PY12" in md.text

        plan = client.post(
            "/api/learning-paths/plan",
            json={
                "technology": "python",
                "track": "backend",
                "confirm_goal": True,
                "hours_per_week": 10,
                "weeks": 12,
            },
        )
        assert plan.status_code == 200
        body = plan.json()
        assert body["catalog_version"] == cat["version"]
        assert body["ordered_lessons"][0]["lesson_id"].startswith("PY")
        assert all(item["lesson_id"].startswith("PY") for item in body["ordered_lessons"])


def test_active_plan_and_progress_endpoints_backward_compatible_without_repo_and_persist_with_sqlite(
    tmp_path: Path,
):
    db_file = tmp_path / "learning-persist.sqlite3"
    local_app = create_app(
        settings=load_settings({
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(db_file),
        })
    )

    with TestClient(local_app) as client_a, TestClient(local_app) as client_b:
        ensure_authenticated_client(client_a)
        ensure_authenticated_client(client_b)

        # 1. Backward-compatible when repo is None
        local_app.state.container.learning_path_service.learning_path_repo = None
        empty_active = client_a.get("/api/learning-paths/active").json()
        assert empty_active["has_active_plan"] is False
        assert empty_active["active_plan"] is None

        no_repo_prog = client_a.put(
            "/api/learning-paths/progress",
            json={"language": "python", "item_key": "unit:PY01-u1", "completed": True},
        )
        assert no_repo_prog.status_code == 200
        assert no_repo_prog.json()["persisted"] is False

        # 2. Attach SQLiteLearningPathRepository -> full active plan & progress persistence per owner!
        sqlite_lp_repo = SQLiteLearningPathRepository(db_file)
        local_app.state.container.learning_path_service.attach_dependencies(
            learning_path_repo=sqlite_lp_repo,
            content_repo=local_app.state.container.content_repo,
            replay_repo=local_app.state.container.session_repo,
            evaluation_repo=local_app.state.container.evaluation_repo,
        )

        created = client_a.post(
            "/api/learning-paths/plan",
            json={
                "technology": "python",
                "track": "backend",
                "confirm_goal": True,
                "hours_per_week": 6,
                "target_deadline_date": "2026-12-20",
                "reference_date": "2026-12-06",
            },
        )
        assert created.status_code == 200
        created_data = created.json()
        assert created_data["plan_id"].startswith("lplan.")
        first_task_key = created_data["daily_tasks"][0]["item_key"]

        # GET /api/learning-paths/active returns saved plan for client_a, while client_b sees none!
        active_a = client_a.get("/api/learning-paths/active?language=python").json()
        assert active_a["has_active_plan"] is True
        assert active_a["plan_id"] == created_data["plan_id"]
        assert active_a["active_plan"]["daily_tasks_summary"]["completed_count"] == 0

        active_b = client_b.get("/api/learning-paths/active?language=python").json()
        assert active_b["has_active_plan"] is False

        # PUT /api/learning-paths/progress marks daily task item done and refreshes active plan!
        toggled = client_a.put(
            "/api/learning-paths/progress",
            json={"language": "python", "item_key": first_task_key, "completed": True},
        )
        assert toggled.status_code == 200
        toggled_body = toggled.json()
        assert toggled_body["persisted"] is True
        assert first_task_key in toggled_body["completed_item_keys"]
        assert toggled_body["active_plan"]["daily_tasks_summary"]["completed_count"] == 1

        # Reject invalid lesson key on progress endpoint
        bad_key = client_a.put(
            "/api/learning-paths/progress",
            json={"language": "python", "item_key": "lesson:JB99", "completed": True},
        )
        assert bad_key.status_code == 422


def test_neutral_basis_owner_scoped_jd_and_deterministic_preview(app):
    base = "/api/learning-paths"
    with TestClient(app) as client, TestClient(app) as other:
        ensure_authenticated_client(client)
        ensure_authenticated_client(other)
        assert client.get(base + "/active").json()["language"] is None
        assert client.get(base + "/basis").json()["criteria"] == []
        assert client.put(base + "/progress", json={"item_key": "unit:PY01-u1"}).status_code == 422
        assert client.post(base + "/plan?preview=true", json={}).status_code == 422
        raw = (
            "Backend Engineer\nResponsibilities:\n- Use Redis for caching.\n"
            "Requirements:\n- SQL transactions and Kubernetes\nNice to have:\n- Docker and Java"
        )
        response = client.post("/api/jd-analyses", json={"raw_text": raw, "ai_mode": "deterministic_only"})
        assert response.status_code == 201
        job = response.json()
        assert job["learning_path_cta_url"] == ""
        query = {"jd_analysis_id": job["analysis_id"]}
        assert other.get(base + "/basis", params=query).status_code == 404
        assert other.post(base + "/plan?preview=true&language=java", json=query).status_code == 404
        basis = client.get(base + "/basis", params=query).json()
        assert basis["language"] is None
        assert client.post(base + "/plan?preview=true", json=query).status_code == 422
        rows = {r["evidence_quote"]: r for r in basis["requirements"]}
        assert rows["Redis"]["requirement_tier"] == "unknown"
        assert rows["Docker"]["requirement_tier"] == "nice_to_have"
        assert rows["Kubernetes"]["requirement_tier"] == "must_have"
        assert rows["Kubernetes"]["lesson_ids"] == []
        assert rows["SQL"]["lesson_ids"]
        for row in rows.values():
            assert raw[row["start_offset"]:row["end_offset"]] == row["evidence_quote"]
        url = base + "/plan?preview=true&language=python"
        req = {**query, "weeks": 1, "hours_per_week": 1}
        first = client.post(url, json=req).json()
        second = client.post(url, json=req).json()
        assert first["mode"] == "personalized"
        assert first["schedule"] == second["schedule"]
        assert first["preview_key"] == second["preview_key"]
        assert first["shortfall_minutes"] == sum(i["remaining_minutes"] for i in first["ordered_lessons"]) > 0
        assert "PY09" not in first["target_lesson_ids"]
        assert {"PY06", "PY11"} <= set(first["target_lesson_ids"])
        assert not client.get(base + "/active").json()["has_active_plan"]


def test_plan_retains_progress_and_rejects_stale_or_unreviewed_replacement(app):
    url = "/api/learning-paths/plan?language=python"
    active_url = "/api/learning-paths/active"
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        original = client.post(url, json={"confirm_goal": True, "target_lesson_ids": ["PY03"]}).json()
        for lid in ["PY01", "PY11"]:
            progress = {"language": "python", "plan_id": original["plan_id"],
                        "item_key": "lesson:" + lid, "completed": True}
            assert client.put("/api/learning-paths/progress", json=progress).status_code == 200
        before = client.get(active_url).json()
        assert before["study"]["finished_count"] == 1 and before["study"]["lesson_count"] == 3
        req = {"target_lesson_ids": ["PY04"], "confirm_goal": True}
        preview = client.post(url + "&preview=true", json=req).json()
        assert client.get(active_url).json() == before
        assert client.post(url, json=req).status_code == 409
        entry = SimpleNamespace(skill_id="skill.backend.data_consistency", criterion_type="failure_analysis",
                                state=CompetencyState.INSUFFICIENT_EVIDENCE, selection_priority=0.0)
        app.state.container.profile_service.refresh = Mock(return_value=(entry,))
        apply = url + "&preview_key="
        assert client.post(apply + preview["preview_key"], json=req).status_code == 409
        assert client.get(active_url).json() == before
        fresh = client.post(url + "&preview=true", json=req).json()
        saved = client.post(apply + fresh["preview_key"], json=req).json()
        assert saved["plan_id"] != before["plan_id"]
        assert saved["completed_lesson_ids"] == ["PY01", "PY11"]
        assert "PY01" not in {item["lesson_id"] for item in saved["ordered_lessons"]}
        assert client.get(active_url).json()["study"] == client.get("/api/dashboard").json()["study"]


@pytest.mark.parametrize("negation", ["not required", "is not necessary"])
def test_mixed_jd_tiers_are_local_to_the_quoted_clause(app, negation):
    raw = (
        "Backend developer\nRequirements:\n"
        "- Python required, Java optional, SQL mandatory; Redis is a plus.\n"
        f"- Docker {negation}; Kubernetes is required."
    )
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        job = client.post("/api/jd-analyses", json={"raw_text": raw, "ai_mode": "deterministic_only"}).json()
        query = {"jd_analysis_id": job["analysis_id"]}
        basis = client.get("/api/learning-paths/basis", params=query).json()
        assert basis["language"] == basis["required_technology"] == "python"
        rows = {r["evidence_quote"]: r for r in basis["requirements"]}
        for quote, tier in (("SQL", "must_have"), ("Redis", "nice_to_have"),
                            ("Docker", "unknown"), ("Kubernetes", "must_have")):
            row = rows[quote]
            assert row["requirement_tier"] == tier
            assert raw[row["start_offset"]:row["end_offset"]] == quote
        plan = client.post("/api/learning-paths/plan?preview=true", json=query).json()
        assert plan["basis"] == basis
        assert plan["language"] == "python"
        assert not any("Docker”" in reason for item in plan["ordered_lessons"] for reason in item["reasons"])


def test_new_catalog_requires_new_preview_and_migrates_only_compatible_lessons(app, monkeypatch):
    service = app.state.container.learning_path_service
    base = "/api/learning-paths"
    url = base + "/plan?language=python"
    req = {"target_lesson_ids": ["PY03"], "confirm_goal": True}
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        old = client.post(url, json=req).json()
        progress = {"language": "python", "plan_id": old["plan_id"], "catalog_version": old["catalog_version"],
                    "completed_item_keys": ["lesson:PY01", "unit:PY02-u1", "practice:PY02-p1", "PY11"]}
        assert client.put(base + "/progress", json=progress).status_code == 200
        stale = client.post(url + "&preview=true", json=req).json()
        cat = service.python_catalog
        new_version = cat.model_copy(update={
            "version": "vNext", "lessons": tuple(item for item in cat.lessons if item.id != "PY11"),
        })
        monkeypatch.setattr(service, "python_catalog", new_version)
        before = client.get(base + "/active").json()
        assert before["study"]["state"] == "outdated"
        assert before["settings"]["target_lesson_ids"] == ["PY03"]
        assert before["completed_item_keys"] == ["lesson:PY01"]
        assert client.get("/api/dashboard").json()["study"] == before["study"]
        apply = url + "&preview_key="
        assert client.post(apply + stale["preview_key"], json=req).status_code == 409
        assert client.put(base + "/progress", json=progress).status_code == 409
        # With a valid key and no version, the old plan ID alone must still block the write.
        without_version = {"language": "python", "plan_id": old["plan_id"], "item_key": "lesson:PY02"}
        assert client.put(base + "/progress", json=without_version).status_code == 409
        fresh = client.post(url + "&preview=true", json=req).json()
        assert fresh["replaces_plan"] and fresh["completed_lesson_ids"] == ["PY01"]
        assert client.get(base + "/active").json() == before
        saved = client.post(apply + fresh["preview_key"], json=req).json()
        assert saved["plan_id"] != old["plan_id"]
        assert saved["catalog_version"] == "vNext"
        active = client.get(base + "/active").json()
        assert active["completed_item_keys"] == ["lesson:PY01"]
        assert active["study"]["lesson_id"] == "PY02"
        assert client.get("/api/dashboard").json()["study"] == active["study"]


def test_resume_without_a_plan_keeps_the_language_unset(app):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        session = client.post("/api/sessions", json={}).json()
        question = session["current_question"]
        session_id = session["session_id"]
        assert client.put(f"/api/sessions/{session_id}/draft", json={
            "question_id": question["id"], "question_version": question["version"],
            "text": "Synthetic work in progress.", "keep_in_history": True,
        }).status_code == 200
        active = client.get("/api/learning-paths/active").json()
        assert active["resume_session_id"] == session_id
        assert active["language"] is None and active["study"]["state"] == "empty"
        assert client.get("/api/dashboard").json()["resume_session_id"] == session_id
