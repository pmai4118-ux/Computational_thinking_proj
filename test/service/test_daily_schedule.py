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


def test_configured_horizon_distributes_logical_tasks_and_preserves_metadata():
    journey, plan = journey_and_plan(60)
    plan["configured_weeks"] = 4
    journey.schedule_work(plan, 3)
    rows = plan["weekly_tasks"]
    assert {row["week"] for row in rows} == {1, 2}
    assert sum(row["estimated_minutes"] for row in rows) == 105
    totals = defaultdict(int)
    for row in rows:
        totals[row["week"], row["day"]] += row["estimated_minutes"]
    assert max(day for week, day in totals) <= 3
    plan["configured_weeks"] = 8
    journey.schedule_work(plan, 3)
    assert {row["week"] for row in plan["weekly_tasks"]} == {1, 2}
    assert len(plan["weekly_tasks"]) == 4
    assert sum(row["estimated_minutes"] for row in plan["weekly_tasks"]) == 105


def test_task_distribution_does_not_treat_estimated_time_as_a_hard_limit():
    journey, plan = journey_and_plan(10)
    plan["configured_weeks"] = 2
    journey.schedule_work(plan, 1)
    assert sum(row["estimated_minutes"] for row in plan["weekly_tasks"]) == 105
    assert max(row["week"] for row in plan["weekly_tasks"]) == 2
    assert len(plan["weekly_tasks"]) == 4
    assert plan["schedule_basis"] == "tasks"
    other = deepcopy(plan)
    other["pace"]["minutes_per_day"] = 60
    journey.schedule_work(other, 1)
    assert [(r["item_key"], r["week"], r["day"]) for r in plan["weekly_tasks"]] == [(r["item_key"], r["week"], r["day"]) for r in other["weekly_tasks"]]


def test_compaction_keeps_task_identity_order_and_completed_flags():
    rows = [dict(item_key="a", week=1, day=1, completed=True),
            dict(item_key="b", week=4, day=2, completed=False),
            dict(item_key="c", week=5, day=1, completed=True),
            dict(item_key="d", week=7, day=1, completed=False)]
    result = LearningJourney.compact_weeks(rows, remember_original=True)
    assert [r["week"] for r in result] == [1, 2, 3, 4]
    assert [(r["item_key"], r["day"], r["completed"]) for r in result] == [(r["item_key"], r["day"], r["completed"]) for r in rows]
    assert result[1]["original_week"] == 4
    assert rows[1]["week"] == 4
    assert LearningJourney.compact_weeks(result, remember_original=True) == result


def test_grouped_interview_does_not_leave_empty_weeks_in_between():
    rows = [dict(item_key=str(i), kind=kind, completed=False, estimated_minutes=15)
            for i, kind in enumerate(["reading", "exercise", "practice_question", "reading", "exercise"])]
    result = LearningJourney._spread_weeks(rows, 60, 1, 8)
    occupied = sorted({row["week"] for row in result})
    assert occupied == list(range(1, len(occupied) + 1))
    assert len(result) == len(rows)
    assert [row["item_key"] for row in result if row["week"] == 1 and row["day"] == 1][:3] == ["0", "1", "2"]


def test_completed_assigned_question_survives_schedule_rebuild():
    journey, plan = journey_and_plan(60)
    plan["configured_weeks"] = 4
    plan["completed_item_keys"] = ["question:q1"]
    question = dict(kind="practice_question", item_key="question:q1", title="Assigned question",
                    estimated_minutes=15, lesson_id="PY01", stage_number=1, completed=True, question_version=1)
    plan["daily_tasks"] = [dict(question, question_version=2, completed=False)]
    journey.schedule_work(plan, 3, previous_schedule=[question])
    assigned = [r for r in plan["weekly_tasks"] if r["item_key"] == "question:q1"]
    assert len(assigned) == 1
    assert assigned[0]["completed"] is True
    assert assigned[0]["question_version"] == 1
