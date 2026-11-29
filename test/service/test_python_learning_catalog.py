"""Tests for Python Backend Learning Catalog and Deterministic Planning."""
from pathlib import Path
import pytest

from source.Model.learning_path import LearningPlanRequest
from source.service.learning_path_service import LearningPathService


@pytest.fixture
def service():
    return LearningPathService()


def test_python_catalog_integrity(service):
    cat = service.get_catalog("python")
    assert cat.schema_version == "python-roadmap/1.0"
    assert len(cat.lessons) == 12
    assert len(cat.resources) >= 30
    assert len(cat.courses) == 5
    assert all(l.id.startswith("PY") for l in cat.lessons)
    assert all(len(l.units) >= 3 for l in cat.lessons)
    assert all(len(l.practices) >= 2 for l in cat.lessons)
    assert all(
        any(p.kind in {"guided_source", "official_assignment"} for p in l.practices)
        for l in cat.lessons
    )
    assert all(p.environment == "local" for l in cat.lessons for p in l.practices)
    assert set(cat.tracks.keys()) == {"foundation", "backend", "advanced"}


def test_python_plan_foundation_track(service):
    req = LearningPlanRequest(track="foundation", confirm_goal=True, hours_per_week=20, weeks=10)
    plan = service.plan(req, technology="python")
    assert plan["feasible"]
    assert plan["total_estimated_minutes"] == 180 + 240 + 240
    ids = [item["lesson_id"] for item in plan["ordered_lessons"]]
    assert ids == ["PY01", "PY02", "PY03"]
    # Check topological order
    assert ids.index("PY01") < ids.index("PY02") < ids.index("PY03")


def test_python_plan_advanced_track_prerequisites(service):
    req = LearningPlanRequest(track="advanced", confirm_goal=True, hours_per_week=40, weeks=20)
    plan = service.plan(req, technology="python")
    assert plan["feasible"]
    ids = [item["lesson_id"] for item in plan["ordered_lessons"]]
    assert len(ids) == 12
    # Verify prerequisites
    for lid in ids:
        lesson = service.python_lessons[lid]
        for prereq in lesson.prerequisite_ids:
            assert ids.index(prereq) < ids.index(lid)
