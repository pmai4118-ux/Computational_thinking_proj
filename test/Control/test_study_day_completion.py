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
