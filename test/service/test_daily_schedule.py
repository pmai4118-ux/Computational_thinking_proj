from collections import defaultdict
from copy import deepcopy
from types import SimpleNamespace

from source.service.learning_journey import LearningJourney


def journey_and_plan(minutes):
    lesson = SimpleNamespace(
        id="PY01", estimated_minutes=120,
        units=[SimpleNamespace(id="u1", title="Read one", reading_ids=["r1"]),
               SimpleNamespace(id="u2", title="Read two", reading_ids=["r2"])],
        practices=[SimpleNamespace(id="p1", title="Practice one", kind="project_original"),
                   SimpleNamespace(id="p2", title="Practice two", kind="project_original")],
    )
    service = SimpleNamespace(get_catalog=lambda _: SimpleNamespace(lessons=[lesson]))
    journey = LearningJourney(service, None, None)
    plan = dict(language="python", pace={"minutes_per_day": minutes},
                ordered_lessons=[{"lesson_id": "PY01", "stage_number": 1}],
                completed_item_keys=[], completed_lesson_ids=[], daily_tasks=[])
    return journey, plan


def test_small_budget_preserves_work_and_increases_required_sessions():
    journey, small = journey_and_plan(10)
    large = deepcopy(small)
    large["pace"]["minutes_per_day"] = 60
    journey.schedule_work(small, 3)
    journey.schedule_work(large, 3)
    assert sum(row["estimated_minutes"] for row in small["weekly_tasks"]) == 105
    assert sum(row["estimated_minutes"] for row in large["weekly_tasks"]) == 105
    assert small["study_sessions_needed"] > large["study_sessions_needed"]
    assert small["study_weeks_needed"] > large["study_weeks_needed"]
    totals = defaultdict(int)
    for row in small["weekly_tasks"]:
        totals[row["week"], row["day"]] += row["estimated_minutes"]
    assert all(total <= 10 for total in totals.values())
    assert not small["completed_item_keys"]


def test_completed_items_are_not_reassigned_and_reading_alternates_with_practice():
    journey, plan = journey_and_plan(60)
    plan["completed_item_keys"] = ["unit:u1"]
    journey.schedule_work(plan, 3)
    assert all(row["item_key"] != "unit:u1" for row in plan["weekly_tasks"])
    assert plan["daily_tasks"][0]["item_key"] == "practice:p1"


def test_configured_horizon_spreads_work_preserving_minutes_and_daily_limits():
    journey, plan = journey_and_plan(60)
    plan["configured_weeks"] = 4
    journey.schedule_work(plan, 3)
    rows = plan["weekly_tasks"]
    assert {row["week"] for row in rows} == {1, 2, 3, 4}
    assert sum(row["estimated_minutes"] for row in rows) == 105
    totals = defaultdict(int)
    for row in rows:
        totals[row["week"], row["day"]] += row["estimated_minutes"]
    assert max(totals.values()) <= 60
    assert max(day for week, day in totals) <= 3
    plan["configured_weeks"] = 8
    journey.schedule_work(plan, 3)
    assert {row["week"] for row in plan["weekly_tasks"]} == set(range(1, 9))
    assert sum(row["estimated_minutes"] for row in plan["weekly_tasks"]) == 105


def test_horizon_keeps_overflow_when_time_budget_is_insufficient():
    journey, plan = journey_and_plan(10)
    plan["configured_weeks"] = 2
    journey.schedule_work(plan, 1)
    assert sum(row["estimated_minutes"] for row in plan["weekly_tasks"]) == 105
    assert max(row["week"] for row in plan["weekly_tasks"]) > 2
    assert all(row["estimated_minutes"] <= 10 for row in plan["weekly_tasks"])
