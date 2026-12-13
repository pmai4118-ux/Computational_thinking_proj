from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app
from test.fixtures.session_flow import ensure_authenticated_client


def test_future_completion_stays_in_place_and_day_advance_is_explicit(tmp_path):
    app = create_app(settings=load_settings({"EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "study-days.sqlite3")}))
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        assert client.post("/goals", headers={"Origin": "http://testserver"}, data={"track": "python_backend", "level": "intern", "days": "3"}).status_code in (200, 303)
        made = client.post("/api/learning-paths/plan?language=python", json={"confirm_goal": True, "hours_per_week": 8, "weeks": 4, "use_profile": False}).json()
        def active():
            return client.get("/api/learning-paths/active?language=python").json()["active_plan"]
        plan = active()
        original = [(t["item_key"], t["week"], t["day"]) for t in plan["weekly_tasks"]]
        today_keys = [t["item_key"] for t in plan["daily_tasks"]]
        url = f"/api/learning-paths/next-study-day?language=python&plan_id={made['plan_id']}&day_index=0"
        assert client.post(url).status_code == 409
        todays_lessons = {t["lesson_id"] for t in plan["daily_tasks"]}
        future = next(t["lesson_id"] for t in reversed(plan["weekly_tasks"]) if t["lesson_id"] not in todays_lessons)
        response = client.put("/api/learning-paths/progress", json={"language": "python", "item_key": f"lesson:{future}", "completed": True})
        assert response.status_code == 200
        updated = active()
        assert [t["item_key"] for t in updated["daily_tasks"]] == today_keys
        assert [(t["item_key"], t["week"], t["day"]) for t in updated["weekly_tasks"]] == original
        assert all(t["completed"] for t in updated["weekly_tasks"] if t["lesson_id"] == future)
        for task in updated["daily_tasks"]:
            assert task["kind"] != "practice_question"
            result = client.put("/api/learning-paths/progress", json={"language": "python", "item_key": task["item_key"], "completed": True})
            assert result.status_code == 200
        done = active()
        assert done["daily_completed"] is True
        assert done["study_day_index"] == 0
        assert done["next_study_day"] is not None
        moved = client.post(url)
        assert moved.status_code == 200
        target = moved.json()["active_plan"]
        assert target["study_day_index"] > 0
        assert active()["study_day_index"] == target["study_day_index"]
        assert client.post(url).status_code == 409
        with TestClient(app) as other:
            ensure_authenticated_client(other)
            assert other.post(url).status_code == 409


def test_old_gapped_schedule_is_repaired_and_completed_plan_remains_visible(tmp_path):
    from copy import deepcopy
    from dataclasses import replace
    from source.Control.interview_controller import hash_owner_token
    app = create_app(settings=load_settings({"EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "old-gaps.sqlite3")}))
    with TestClient(app) as client:
        token = ensure_authenticated_client(client)
        client.post("/goals", headers={"Origin": "http://testserver"}, data={"track": "python_backend", "level": "intern", "days": "3"})
        client.post("/api/learning-paths/plan?language=python", json={"confirm_goal": True, "hours_per_week": 8, "weeks": 4, "use_profile": False})
        def active():
            return client.get("/api/learning-paths/active?language=python").json()["active_plan"]
        original = active()
        first_lesson = original["weekly_tasks"][0]["lesson_id"]
        assert client.put("/api/learning-paths/progress", json={"language": "python", "item_key": f"lesson:{first_lesson}", "completed": True}).status_code == 200
        repo = app.state.container.learning_path_service.learning_path_repo
        saved = repo.get_active_plan(hash_owner_token(token), language="python")
        payload = deepcopy(saved.plan_payload)
        mapping = {w: w*2+1 for w in {r["week"] for r in payload["weekly_tasks"]}}
        for row in payload["weekly_tasks"]:
            row["week"] = mapping[row["week"]]
        payload.update(configured_weeks=8, schedule_signature=["tasks-v2", "python", 8, 3], study_day_index=1)
        repo.save_active_plan(replace(saved, request_payload={**saved.request_payload, "weeks": 8}, plan_payload=payload), expected=saved, check_current=True)
        repaired = active()
        occupied=sorted({r["week"] for r in repaired["weekly_tasks"]})
        assert occupied == list(range(1,len(occupied)+1))
        assert any(r["item_key"] in {t["item_key"] for t in payload["weekly_tasks"] if (t["week"],t["day"]) == sorted({(t["week"],t["day"]) for t in payload["weekly_tasks"]})[1]} for r in repaired["daily_tasks"])
        assert [r["item_key"] for r in repaired["weekly_tasks"]] == [r["item_key"] for r in payload["weekly_tasks"]]
        assert all(r["completed"] for r in repaired["weekly_tasks"] if r["lesson_id"] == first_lesson)
        assert repaired["schedule_signature"][0] == "tasks-v3-packed-balanced"
        lesson_ids = {r["lesson_id"] for r in repaired["weekly_tasks"]}
        for lesson in lesson_ids:
            result = client.put("/api/learning-paths/progress", json={"language": "python", "item_key": f"lesson:{lesson}", "completed": True})
            assert result.status_code == 200
        completed = active()
        assert completed["plan_completed"] is True
        assert completed["next_study_day"] is None
        assert len(completed["weekly_tasks"]) == len(original["weekly_tasks"])
        assert all(w["status"] == "completed" for w in completed["week_summaries"] if w["total_count"])
        assert all(w["status"] == "unassigned" for w in completed["week_summaries"] if not w["total_count"])
        # A goal edit must not drop the completed tasks from the rebuilt schedule.
        client.post("/goals", headers={"Origin": "http://testserver"}, data={"track": "python_backend", "level": "intern", "days": "6"})
        rebuilt = active()
        assert rebuilt["plan_completed"] is True
        assert len(rebuilt["weekly_tasks"]) == len(completed["weekly_tasks"])
        assert all(r["completed"] for r in rebuilt["weekly_tasks"])


def test_daily_hours_and_study_days_are_independent_of_interview_goal(tmp_path):
    app=create_app(settings=load_settings({"EVALUATION_PROVIDER":"fixture","DATABASE_PATH":str(tmp_path/"daily-settings.sqlite3")}))
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        client.post("/goals",headers={"Origin":"http://testserver"},data={"track":"python_backend","level":"intern","days":"3"})
        response=client.post("/api/learning-paths/plan?language=python",json={"confirm_goal":True,"daily_study_minutes":120,"study_days_per_week":5,"weeks":12,"mode":"full_track","use_profile":False})
        assert response.status_code==200
        active=client.get("/api/learning-paths/active?language=python").json()
        assert active["active_plan"]["pace"]["minutes_per_day"]==120
        assert active["settings"]["study_days_per_week"]==5
        assert active["goal"]["weekly_days"]==3
        assert len(active["active_plan"]["ordered_lessons"])==12
        assert max(t["day"] for t in active["active_plan"]["weekly_tasks"])<=5
        client.post("/goals",headers={"Origin":"http://testserver"},data={"track":"python_backend","level":"intern","days":"7"})
        active=client.get("/api/learning-paths/active?language=python").json()
        assert active["active_plan"]["pace"]["minutes_per_day"]==120
        assert active["active_plan"]["schedule_signature"][3]==5
