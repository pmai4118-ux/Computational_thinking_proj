"""Real prerequisite, 3-source priority, daily tasks, S9 deadline, and SQLite tests for Learning Path."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from source.Model.competency_profile import CompetencyState
from source.Model.decision_replay import BlindSpotKind, ReplayBlindSpotTag
from source.Model.ids import QuestionId, SkillId
from source.Model.learning_path import LearningPlanRequest, SavedLearningPlanRecord
from source.Model.repositories.learning_path_repository import (
    InMemoryLearningPathRepository,
    SQLiteLearningPathRepository,
)
from source.service.learning_path_export import catalog_markdown
from source.service.learning_path_service import LearningPathService


@pytest.fixture
def service():
    return LearningPathService()


def request(**kwargs):
    return LearningPlanRequest(confirm_goal=True, **kwargs)


def test_catalog_has_multiple_units_and_sourced_local_practices(service):
    assert len(service.catalog.lessons) == 24
    assert sum(len(l.units) for l in service.catalog.lessons) == 78
    assert sum(len(l.practices) for l in service.catalog.lessons) == 48
    assert all(len(l.units) >= 3 and len(l.practices) >= 2 for l in service.catalog.lessons)
    assert all(
        r.access == "free_reading" and r.url.startswith("https://")
        for r in service.catalog.resources
    )
    assert all(p.environment == "local" for l in service.catalog.lessons for p in l.practices)
    assert any(c.access == "paid_or_limited_preview" for c in service.catalog.courses)
    assert all(not c.java_specific for c in service.catalog.courses if c.id == "course-mit24")
    assert service.catalog.topic_bridges["topic.caching.redis_rate_limiting"] == ("JB19",)
    assert service.catalog.topic_bridges["topic.messaging.queues_webhooks_outbox"] == (
        "JB18",
        "JB20",
    )
    assert service.catalog.topic_bridges["topic.devops.docker_ci_deployment"] == ("JB21",)


def test_ordered_topological_sort_supports_both_python_and_java_catalogs(service):
    py_ordered = service._ordered({"PY04", "PY01", "PY03", "PY02"}, {"PY04": 80.0})
    assert py_ordered == ["PY01", "PY02", "PY03", "PY04"]

    jb_ordered = service._ordered({"JB03", "JB01", "JB02"}, {"JB03": 50.0})
    assert jb_ordered == ["JB01", "JB02", "JB03"]


def test_target_expands_prerequisites_and_orders_before_dependents(service):
    plan = service.plan(request(target_lesson_ids=("JB15",), hours_per_week=40, weeks=20))
    ids = [item["lesson_id"] for item in plan["ordered_lessons"]]
    assert {"JB01", "JB10", "JB11", "JB12", "JB14", "JB15"} <= set(ids)
    assert "JB24" not in ids
    for lid in ids:
        assert all(
            ids.index(dep) < ids.index(lid) for dep in service.lessons[lid].prerequisite_ids
        )
    assert plan["feasible"]


def test_insufficient_budget_keeps_deferred_work_and_never_exceeds_week(service):
    plan = service.plan(request(technology="java", hours_per_week=1, weeks=2))
    assert not plan["feasible"] and plan["shortfall_minutes"] > 0
    assert sum(slot["minutes"] for slot in plan["schedule"]) == 120
    assert {slot["week"] for slot in plan["schedule"]} <= {1, 2}
    assert sum(item["remaining_minutes"] for item in plan["ordered_lessons"]) == plan["shortfall_minutes"]
    assert any(item["status"] == "deferred" for item in plan["ordered_lessons"])
    assert plan["ordered_lessons"][0]["status"] == "partially_scheduled"


def test_split_across_weeks_keeps_prerequisite_completion_before_next_lesson(service):
    plan = service.plan(request(target_lesson_ids=("JB03",), hours_per_week=1, weeks=20))
    schedule = plan["schedule"]
    for lid in ("JB02", "JB03"):
        for dependency in service.lessons[lid].prerequisite_ids:
            assert max(i for i, s in enumerate(schedule) if s["lesson_id"] == dependency) < min(
                i for i, s in enumerate(schedule) if s["lesson_id"] == lid
            )
    for week in {s["week"] for s in schedule}:
        assert sum(s["minutes"] for s in schedule if s["week"] == week) <= 60


def test_unknown_lesson_and_cycles_are_rejected(service):
    with pytest.raises(ValueError, match="không tồn tại"):
        service.plan(request(completed_lesson_ids=("not-a-lesson",)))
    first = service.catalog.lessons[0].model_copy(update={"prerequisite_ids": ("JB03",)})
    broken = service.catalog.model_copy(update={"lessons": (first, *service.catalog.lessons[1:])})
    with pytest.raises(ValueError, match="cycle"):
        LearningPathService(catalog=broken)
    first = service.catalog.lessons[0].model_copy(update={"prerequisite_ids": ("missing",)})
    broken = service.catalog.model_copy(update={"lessons": (first, *service.catalog.lessons[1:])})
    with pytest.raises(ValueError, match="Unknown prerequisite"):
        LearningPathService(catalog=broken)


def test_self_report_does_not_claim_mastery_and_can_empty_plan(service):
    ids = tuple(service.catalog.tracks["backend"])
    plan = service.plan(request(completed_lesson_ids=ids))
    assert plan["ordered_lessons"] == [] and plan["schedule"] == []
    assert plan["daily_tasks"] == []
    assert plan["completion_basis"] == "self_reported"
    assert plan["feasible"] and plan["total_estimated_minutes"] == 0


def test_profile_only_bridges_confirmed_transferable_gaps_and_never_dumps_full_track_on_strength_or_unresolved(
    service,
):
    def observation(skill, state, ctype="invariant_preservation"):
        return SimpleNamespace(
            skill_id=skill,
            state=state,
            selection_priority=0.75,
            criterion_type=ctype,
        )

    plan = service.plan(
        request(technology="java", mode="confirmed_gaps"),
        [observation("skill.backend.data_consistency", CompetencyState.NEEDS_PRACTICE)],
    )
    assert plan["target_lesson_ids"] == ["JB15"]
    assert "chuyển giao" in " ".join(plan["ordered_lessons"][-1]["reasons"])

    # Strength alone does not assign another lesson.
    strong_plan = service.plan(
        request(technology="java", mode="confirmed_gaps"),
        [
            observation("skill.backend.data_consistency", CompetencyState.OBSERVED_STRENGTH),
            observation(
                "skill.algorithms.correctness_and_complexity",
                CompetencyState.OBSERVED_STRENGTH,
                "complexity_analysis",
            ),
        ],
    )
    assert strong_plan["confirmed_gap_lesson_ids"] == []
    assert strong_plan["ordered_lessons"] == []
    assert all(row["state"] == "observed_strength" for row in strong_plan["basis"]["criteria"])

    # Insufficient evidence (score=None) -> unresolved != 0, NEVER dumps 23-lesson full track!
    unresolved_plan = service.plan(
        request(technology="java", mode="confirmed_gaps"),
        [observation("skill.backend.data_consistency", CompetencyState.INSUFFICIENT_EVIDENCE)],
    )
    assert unresolved_plan["confirmed_gap_lesson_ids"] == []
    assert unresolved_plan["ordered_lessons"] == []
    assert unresolved_plan["basis"]["criteria"][0]["state"] == "insufficient_evidence"

    result = service.plan(
        request(technology="java", mode="confirmed_gaps"),
        [observation("skill.programming.code_semantics", CompetencyState.NEEDS_PRACTICE)],
    )
    assert result["confirmed_gap_lesson_ids"] == []

    result = service.plan(
        request(technology="java", mode="confirmed_gaps", track="foundation"),
        [observation("skill.backend.data_consistency", CompetencyState.NEEDS_PRACTICE)],
    )
    assert "JB15" not in result["target_lesson_ids"]


def test_three_source_priority_combines_profile_jd_seed_and_replay_blind_spots_without_arrows():
    jd_calls: list[tuple[str, str]] = []

    def fake_jd_resolver(analysis_id: str, owner_hash: str) -> dict:
        jd_calls.append((analysis_id, owner_hash))
        return {
            "recommended_language": "python",
            "topics": [
                {
                    "topic_id": "topic.caching.redis_rate_limiting",
                    "requirement_tier": "must_have",
                    "evidence_quote": "Kinh nghiệm thiết kế Redis caching và rate limiting cho API",
                },
                {
                    "topic_id": "topic.devops.docker_ci_deployment",
                    "requirement_tier": "nice_to_have",
                    "evidence_quote": "Biết đóng gói Docker Compose là điểm cộng",
                },
            ],
        }

    svc = LearningPathService(jd_seed_resolver=fake_jd_resolver)
    entries = [
        SimpleNamespace(
            skill_id="skill.backend.data_consistency",
            state=CompetencyState.NEEDS_PRACTICE,
            selection_priority=0.9,
            criterion_type="invariant_preservation",
        )
    ]
    blind_spots = (
        ReplayBlindSpotTag(
            code=BlindSpotKind.SPLIT_TRANSACTION_BOUNDARY,
            label_vi="Tách rời ranh giới giao dịch khiến lỗi không rollback",
            evidence_summary="Tách 2 transaction làm mất hàng.",
            question_id=QuestionId("case.c03.inventory_race.v1"),
            target_skill_ids=(SkillId("skill.backend.data_consistency"),),
            suggested_topic_ids=("topic.db.transactions_concurrency_locks",),
        ),
    )

    plan = svc.plan(
        request(
            mode="personalized",
            track="advanced",
            jd_analysis_id="jd.123",
            hours_per_week=10,
            weeks=8,
        ),
        entries,
        owner_token_hash="owner.abc",
        replay_blind_spots=blind_spots,
    )
    assert jd_calls == [("jd.123", "owner.abc")]
    assert plan["language"] == "python"
    assert len(plan["stages"]) == 5

    by_id = {item["lesson_id"]: item for item in plan["ordered_lessons"]}
    assert {"PY06", "PY09", "PY11"} <= set(by_id.keys())
    # PY09 combines Rubric gap (data_consistency/invariant_preservation) + Must-Have JD Redis!
    assert by_id["PY09"]["priority"] > by_id["PY11"]["priority"]
    # PY06 combines Rubric gap + Replay blind spot!
    assert any("Mô phỏng tình huống" in r for r in by_id["PY06"]["reasons"])

    for lesson in plan["ordered_lessons"]:
        assert lesson["why_this_lesson"]
        assert "\u2192" not in lesson["why_this_lesson"]
        assert "->" not in lesson["why_this_lesson"]
        assert "\u2192" not in lesson["source_summary"]


def test_daily_tasks_include_reading_reviewed_exercise_respecting_prerequisites_and_bank_question(
    service,
):
    # Target PY06 (data_consistency) -> exercise chain is atomic_transaction_locking -> rollback_invariant_test
    plan_initial = service.plan(
        request(technology="python", target_lesson_ids=("PY06",), completed_lesson_ids=("PY01", "PY02", "PY03", "PY04", "PY05")),
    )
    tasks = plan_initial["daily_tasks"]
    assert len(tasks) == 3
    assert [t["kind"] for t in tasks] == ["reading", "exercise", "practice_question"]

    total_daily_min = plan_initial["daily_tasks_summary"]["total_estimated_minutes"]
    assert 45 <= total_daily_min <= 60

    reading, exercise, practice_q = tasks
    assert reading["action_url"].startswith("https://")
    assert reading["source_provider"] and reading["rights_note"]
    # Must surface prerequisite atomic_transaction_locking BEFORE rollback_invariant_test!
    assert exercise["exercise_id"] == "exercise.backend.atomic_transaction_locking"
    assert practice_q["question_id"]
    assert practice_q["action_url"].startswith("/questions/")

    # Once atomic_transaction_locking is completed, rollback_invariant_test unlocks next!
    plan_unlocked = service.plan(
        request(technology="python", target_lesson_ids=("PY06",), completed_lesson_ids=("PY01", "PY02", "PY03", "PY04", "PY05")),
        completed_item_keys=("exercise:exercise.backend.atomic_transaction_locking",),
    )
    ex_next = next(t for t in plan_unlocked["daily_tasks"] if t["kind"] == "exercise")
    assert ex_next["exercise_id"] == "exercise.backend.rollback_invariant_test"


def test_s9_deadline_feasibility_report_computes_shortfall_and_vietnamese_message(service):
    plan = service.plan(
        request(
            technology="python",
            track="advanced",
            hours_per_week=5,
            target_deadline_date=date(2026, 12, 20),
            reference_date=date(2026, 12, 6),  # Exactly 14 days = 2 weeks -> 10 hours = 600 min
        )
    )
    feas = plan["feasibility"]
    assert feas["available_minutes"] == 600
    assert feas["remaining_estimated_minutes"] == plan["total_estimated_minutes"]
    assert feas["shortfall_minutes"] == plan["total_estimated_minutes"] - 600
    assert feas["status"] in ("tight_defer_optional", "infeasible")
    assert "20/12" in feas["s9_message"]
    assert "(ước tính)" in feas["s9_message"]
    assert "\u2192" not in feas["s9_message"]
    assert "Phỏng vấn 20/12 · 5 giờ/tuần (ước tính)" == feas["goal_chip_label"]


def test_sqlite_and_in_memory_learning_path_repositories_persist_plans_and_progress(
    tmp_path: Path,
):
    for repo in (
        SQLiteLearningPathRepository(tmp_path / "standalone_lp.sqlite3"),
        SQLiteLearningPathRepository(":memory:"),
        InMemoryLearningPathRepository(),
    ):
        now = datetime.now(UTC)
        rec1 = SavedLearningPlanRecord(
            id="lplan.1",
            owner_token_hash="owner.1",
            language="python",
            catalog_version="py-1.0",
            jd_analysis_id="jd.1",
            request_payload={"confirm_goal": True},
            plan_payload={"catalog_version": "py-1.0", "ordered_lessons": []},
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        repo.save_active_plan(rec1)
        assert repo.get_active_plan("owner.1", language="python") is not None
        assert repo.get_active_plan("owner.other", language="python") is None

        # Saving a newer active plan for the same (owner, language) deactivates the previous one.
        rec2 = SavedLearningPlanRecord(
            id="lplan.2",
            owner_token_hash="owner.1",
            language="python",
            catalog_version="py-1.0",
            jd_analysis_id=None,
            request_payload={"confirm_goal": True},
            plan_payload={"catalog_version": "py-1.0", "ordered_lessons": [{"lesson_id": "PY01"}]},
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        repo.save_active_plan(rec2)
        active = repo.get_active_plan("owner.1", language="python")
        assert active is not None and active.id == "lplan.2"

        keys = repo.set_item_completed(
            owner_token_hash="owner.1",
            language="python",
            catalog_version="py-1.0",
            item_key="unit:PY01-u1",
            completed=True,
        )
        assert keys == ("unit:PY01-u1",)
        keys_after_uncheck = repo.set_item_completed(
            owner_token_hash="owner.1",
            language="python",
            catalog_version="py-1.0",
            item_key="unit:PY01-u1",
            completed=False,
        )
        assert keys_after_uncheck == ()


def test_clarification_validation_and_determinism(service):
    with pytest.raises(ValidationError):
        LearningPlanRequest()
    for kwargs in (
        {"hours_per_week": True},
        {"hours_per_week": 0},
        {"weeks": 53},
        {"completed_lesson_ids": ("JB01", "JB01")},
    ):
        with pytest.raises(ValidationError):
            request(**kwargs)
    with pytest.raises(ValueError, match="chọn công nghệ"):
        service.plan(request())
    assert service.plan(request(technology="java")) == service.plan(request(technology="java"))


def test_refresh_saved_progress_removes_unchecked_completed_lesson(service):
    plan_payload = {
        "language": "java",
        "completed_lesson_ids": ["JB01"],
        "completed_item_keys": ["lesson:JB01"],
        "ordered_lessons": [{"lesson_id": "JB02"}],
        "daily_tasks": [
            {
                "lesson_id": "JB02",
                "item_key": "lesson:JB02",
                "kind": "reading",
                "stage_number": 1,
                "estimated_minutes": 20,
                "action_url": "/learning-path/lessons/JB02",
                "completed": False,
            }
        ],
        "stages": [
            {
                "lessons": [{"lesson_id": "JB01"}],
                "catalog_lesson_ids": ["JB01"],
                "status": "completed",
                "completed_count": 1,
                "total_count": 1,
            }
        ],
    }

    refreshed = service.refresh_saved_plan_progress(
        plan_payload=plan_payload,
        completed_item_keys=(),
    )

    assert refreshed["completed_lesson_ids"] == []
    assert refreshed["completed_item_keys"] == []
    assert refreshed["stages"][0]["status"] == "in_progress"
    assert refreshed["stages"][0]["completed_count"] == 0


def test_refresh_saved_progress_recomputes_allocation_feasibility_and_warnings(service):
    initial = service.plan(
        request(technology="python", mode="full_track", track="backend", hours_per_week=6, weeks=4)
    )
    assert initial["feasible"] is False
    py01_before = next(it for it in initial["ordered_lessons"] if it["lesson_id"] == "PY01")
    assert py01_before["estimated_minutes"] == 180
    assert py01_before["allocated_minutes"] == 180

    refreshed = service.refresh_saved_plan_progress(
        plan_payload=initial,
        completed_item_keys=("unit:PY01-u1", "practice:PY01-p1"),
        language="python",
    )
    py01_after = next(it for it in refreshed["ordered_lessons"] if it["lesson_id"] == "PY01")
    assert py01_after["estimated_minutes"] == 113
    assert py01_after["allocated_minutes"] == 113
    assert py01_after["remaining_minutes"] == 0
    assert py01_after["status"] == "scheduled"
    assert refreshed["total_estimated_minutes"] == initial["total_estimated_minutes"] - 67
    assert refreshed["shortfall_minutes"] == initial["shortfall_minutes"] - 67
    assert "473 phút" in refreshed["feasibility"]["s9_message"]
    assert any("473 phút" in w for w in refreshed["warnings"])
    assert not any("540 phút" in w for w in refreshed["warnings"])

    # Marking enough lessons completed makes the saved plan feasible and clears the shortfall warning.
    all_py_keys = tuple(f"lesson:{lesson.id}" for lesson in service.python_catalog.lessons)
    completed_all = service.refresh_saved_plan_progress(
        plan_payload=initial,
        completed_item_keys=all_py_keys,
        language="python",
    )
    assert completed_all["feasible"] is True
    assert completed_all["total_estimated_minutes"] == 0
    assert completed_all["shortfall_minutes"] == 0
    assert completed_all["estimated_weeks"] == 0
    assert completed_all["feasibility"]["status"] == "feasible"
    assert not any(w.startswith("Phần còn lại cần khoảng ") for w in completed_all["warnings"])


def test_markdown_and_machine_catalog_stay_aligned(service):
    md = catalog_markdown(service.catalog)
    for lesson in service.catalog.lessons:
        assert f"## {lesson.id} —" in md
        for unit in lesson.units:
            assert unit.id in md
    for resource in service.catalog.resources:
        assert resource.url in md
    assert "TypeScript" in md and "Trả phí / preview" in md
    assert "\u2192" not in md


def test_only_verified_criteria_can_select_lessons(service):
    entries = [
        SimpleNamespace(skill_id=skill, criterion_type=criterion, state=state, selection_priority=0.8)
        for skill, criterion, state in (
            ("skill.backend.data_consistency", "failure_analysis", CompetencyState.NEEDS_PRACTICE),
            ("skill.backend.data_consistency", "test_design", CompetencyState.OBSERVED_STRENGTH),
            ("skill.backend.data_consistency", "unmapped", CompetencyState.NEEDS_PRACTICE),
            ("skill.engineering.code_review_and_verification", "test_design", CompetencyState.INSUFFICIENT_EVIDENCE),
        )
    ]
    plan = service.plan(request(technology="python"), entries)
    assert plan["target_lesson_ids"] == ["PY05"]
    assert plan["basis"]["focus_lesson_ids"] == ["PY05"]
    assert plan["basis"]["criteria"][2]["lesson_ids"] == []
    assert all(i["duration_breakdown"]["calibration_mode"] != "strength_refresher"
               for i in plan["ordered_lessons"])
    assert all(i["reasons"] for i in plan["ordered_lessons"])


def test_jd_technology_requires_explicit_unambiguous_requirement():
    from source.service.jd_preprocessor import preprocess_linkedin_jd
    from source.service.learning_requirements import required_technology
    for text, expected in (
        ("We work with Python.", None), ("Requirements:\n- Python or Java", None),
        ("Nice to have:\n- Java", None), ("Requirements:\n- JavaScript", None),
        ("Yêu cầu:\n- Java, SQL", "java"), ("Python is not required", None),
        ("Requirements:\n- Python\nNice to have:\n- Java", "python"),
        ("Yêu cầu:\n- Python bắt buộc, Java là điểm cộng", "python"),
        ("Yêu cầu:\n- Ưu tiên Python; bắt buộc Java", "java"),
        ("Yêu cầu:\n- Java hoặc Go", None),
        ("Yêu cầu:\n- Java bắt buộc và Python là lợi thế", "java"),
        ("Requirements:\n- Java optional and Python required", "python"),
        ("Requirements:\n- Java and Python preferred", None),
        ("Requirements:\n- Python and CI/CD", "python"),
        ("Requirements:\n- Python is not mandatory, Java required", "java"),
        ("Requirements:\n- Python is not necessary.", None),
        ("Requirements:\n- No prior Python experience required, Java is necessary.", "java"),
        ("Requirements:\n- No prior Python experience required; Java required.", "java"),
        ("Requirements:\n- Java is not a requirement and Python is necessary.", "python"),
        ("Requirements:\n- Python is not necessary and Java is needed.", "java"),
        ("Requirements:\n- Python is necessary.", "python"),
        ("Requirements:\n- Python not needed, Java necessary.", "java"),
        ("Requirements:\n- Python not necessary, Java needed.", "java"),
        ("Requirements:\n- Java is not needed.", None),
        ("Requirements:\n- No prior Python experience required.", None),
        ("Requirements:\n- Java is not a requirement.", None),
        ("Requirements:\n- Python is required.", "python"),
        ("Requirements:\n- Java required and Python optional.", "java"),
        ("Requirements:\n- Java or Python required.", None),
        ("Yêu cầu:\n- Python không cần thiết, Java bắt buộc.", "java"),
        ("Responsibilities:\n- Maintain Java services, SQL preferred", None),
    ):
        assert required_technology(preprocess_linkedin_jd(text)) == expected


def test_provider_cannot_choose_a_requirement_level_or_lesson():
    from source.service.providers.jd_provider import JDSemanticTopicMatchDTO

    for key, value in (("requirement_tier", "must_have"), ("lesson_id", "PY02")):
        with pytest.raises(ValidationError, match="extra_forbidden"):
            JDSemanticTopicMatchDTO.model_validate({
                "topic_id": "topic.caching.redis_rate_limiting", "evidence_quote": "Redis", key: value,
            })
