"""Catalog/plan endpoints do not disclose another anonymous owner's profile."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from source.Control.interview_controller import OWNER_COOKIE_NAME, hash_owner_token
from source.Model.competency_profile import CompetencyState
from source.Model.repositories.interfaces import RepositoryError
from source.config import load_settings
from source.main import create_app
from test.fixtures.session_flow import ensure_authenticated_client


@pytest.fixture
def app(tmp_path):
    return create_app(settings=load_settings({"EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "learning.sqlite3")}))


def test_catalog_page_markdown_and_confirmed_plan(app):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        assert client.get("/learning-path").status_code == 200
        data = client.get("/api/learning-paths/catalog").json()
        assert len(data["lessons"]) == 24
        md = client.get("/api/learning-paths/markdown")
        assert md.status_code == 200 and "text/markdown" in md.headers["content-type"]
        assert "JB24" in md.text and "MIT" in md.text
        assert client.post("/api/learning-paths/plan", json={}).status_code == 422
        good = client.post("/api/learning-paths/plan", json={"confirm_goal": True, "hours_per_week": 1, "weeks": 1})
        assert good.status_code == 200 and not good.json()["feasible"]
        assert good.json()["available_minutes"] == 60
        assert client.post("/api/learning-paths/plan", json={"confirm_goal":True,"target_lesson_ids":["unknown"]}).status_code == 422


def test_profile_is_read_only_for_cookie_owner_and_cannot_be_spoofed_in_payload(app):
    entry = SimpleNamespace(skill_id="skill.backend.data_consistency",state=CompetencyState.NEEDS_PRACTICE,selection_priority=0.5,criterion_type="failure_analysis")
    with TestClient(app) as a, TestClient(app) as b:
        token_a = ensure_authenticated_client(a)
        ensure_authenticated_client(b)
        app.state.container.profile_service.refresh = Mock(side_effect=lambda owner: (entry,) if owner == hash_owner_token(token_a) else ())
        payload = {"confirm_goal":True,"mode":"confirmed_gaps"}
        assert a.post("/api/learning-paths/plan",json=payload).json()["target_lesson_ids"] == ["JB15"]
        assert b.post("/api/learning-paths/plan",json=payload).json()["confirmed_gap_lesson_ids"] == []
        assert b.post("/api/learning-paths/plan",json={**payload,"owner_token":token_a}).status_code == 422
        assert a.post("/api/learning-paths/plan",json={**payload,"use_profile":False}).json()["confirmed_gap_lesson_ids"] == []


def test_profile_read_failure_preserves_explicit_goal_and_returns_fallback_plan(app):
    app.state.container.profile_service.refresh = Mock(side_effect=RepositoryError("unavailable"))
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        response = client.post("/api/learning-paths/plan",json={"confirm_goal":True,"target_lesson_ids":["JB03"]})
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
        # No lesson IDs to infer from: the selected language must reach the service.
        response = client.post(f"/api/learning-paths/plan?language={language}", json={
            "track": "foundation", "confirm_goal": True, "hours_per_week": 20, "weeks": 10,
            "target_lesson_ids": [], "completed_lesson_ids": [],
        })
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
        response = client.post("/api/learning-paths/plan?language=java", json={
            "confirm_goal": True, "target_lesson_ids": ["PY01"],
        })
        assert response.status_code == 422
        assert client.get("/api/learning-paths/catalog?language=unknown").status_code == 422
        assert client.post("/api/learning-paths/plan?language=unknown", json={"confirm_goal": True}).status_code == 422


def test_python_learning_plan_and_markdown_export(app):
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        cat = client.get("/api/learning-paths/catalog?track=python").json()
        assert cat["schema_version"] == "python-roadmap/1.0"
        md = client.get("/api/learning-paths/markdown?track=python")
        assert md.status_code == 200 and "PY01" in md.text and "PY12" in md.text

        plan = client.post(
            "/api/learning-paths/plan",
            json={"technology": "python", "track": "backend", "confirm_goal": True, "hours_per_week": 10, "weeks": 12},
        )
        assert plan.status_code == 200
        body = plan.json()
        assert body["catalog_version"] == cat["version"]
        assert body["ordered_lessons"][0]["lesson_id"].startswith("PY")
        assert all(item["lesson_id"].startswith("PY") for item in body["ordered_lessons"])
