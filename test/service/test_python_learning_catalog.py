"""Tests for Python Backend 5-Stage Learning Catalog and Deterministic Planning."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from source.Model.competency_profile import CompetencyState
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


def test_python_catalog_five_prerequisite_stages_and_bridges(service):
    cat = service.get_catalog("python")
    phases = service.catalog_phases(cat)
    assert phases == [
        "Python nền tảng",
        "Web & Dữ liệu Backend",
        "Bất đồng bộ & Hiệu năng",
        "Kiểm thử và Chất lượng mã",
        "Đóng gói, Bảo mật và Vận hành",
    ]
    assert service.python_lessons["PY10"].phase == "Kiểm thử và Chất lượng mã"
    assert service.python_lessons["PY11"].phase == "Đóng gói, Bảo mật và Vận hành"
    assert service.python_lessons["PY12"].phase == "Đóng gói, Bảo mật và Vận hành"

    assert cat.topic_bridges["topic.caching.redis_rate_limiting"] == ("PY09",)
    assert cat.topic_bridges["topic.messaging.queues_webhooks_outbox"] == ("PY07",)
    assert cat.topic_bridges["topic.devops.docker_ci_deployment"] == ("PY11",)

    # Missing test_design on code_review_and_verification pulls PY10 without dragging PY11 Docker!
    entry = SimpleNamespace(
        skill_id="skill.engineering.code_review_and_verification",
        state=CompetencyState.NEEDS_PRACTICE,
        selection_priority=0.8,
        criterion_type="test_design",
    )
    req = LearningPlanRequest(
        technology="python",
        track="advanced",
        mode="confirmed_gaps",
        confirm_goal=True,
    )
    plan = service.plan(req, [entry])
    assert plan["confirmed_gap_lesson_ids"] == ["PY10"]
    assert "PY11" not in plan["target_lesson_ids"]
    assert len(plan["stages"]) == 5


def test_python_plan_foundation_track(service):
    req = LearningPlanRequest(mode="full_track", track="foundation", confirm_goal=True, hours_per_week=20, weeks=10)
    plan = service.plan(req, technology="python")
    assert plan["feasible"]
    assert plan["total_estimated_minutes"] == 180 + 240 + 240
    ids = [item["lesson_id"] for item in plan["ordered_lessons"]]
    assert ids == ["PY01", "PY02", "PY03"]
    assert ids.index("PY01") < ids.index("PY02") < ids.index("PY03")


def test_python_plan_advanced_track_prerequisites(service):
    req = LearningPlanRequest(mode="full_track", track="advanced", confirm_goal=True, hours_per_week=40, weeks=20)
    plan = service.plan(req, technology="python")
    assert plan["feasible"]
    ids = [item["lesson_id"] for item in plan["ordered_lessons"]]
    assert len(ids) == 12
    for lid in ids:
        lesson = service.python_lessons[lid]
        for prereq in lesson.prerequisite_ids:
            assert ids.index(prereq) < ids.index(lid)
