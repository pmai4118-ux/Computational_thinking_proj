"""Acceptance tests for the goal, optional assessment and practice-day flow."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from source.config import ProviderMode, Settings
from source.main import create_app
from source.Model.account import Account
from source.Model.badge import BadgeAward
from source.Model.evaluation import (
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
    Evidence,
)
from source.Model.ids import AnswerId, EvaluationId, SessionId
from source.Model.interview import Answer, Session, SessionState
from source.Model.practice_goal import PracticeGoal
from source.Model.repositories.account_repository import MemoryAccountRepository, SQLiteAccountRepository
from source.Model.repositories.interfaces import RepositoryError
from source.service.dashboard_service import DashboardService
from source.service.learning_journey import LearningJourney
from source.service.practice_activity import PracticeActivity
from source.service.practice_goal_service import PracticeGoalService, practice_progress
from test.fixtures.repositories import InMemoryRepositoryStore

ORIGIN = {"Origin": "http://testserver"}
CHOICES = {"track": "java_backend", "level": "fresher", "days": "3"}


def _register(client: TestClient, *, name: str = "student", next_url: str = "/dashboard"):
    password = "Goal-Fixture-Only!2026"
    return client.post(
        "/auth/register", headers=ORIGIN, follow_redirects=False,
        data={
            "display_name": "Minh Anh", "email": f"{name}@example.test",
            "password": password, "password_confirm": password, "next": next_url,
        },
    )


def _save_and_exit(client: TestClient, session: dict) -> None:
    question = session["current_question"]
    response = client.put(
        f"/api/sessions/{session['session_id']}/draft", json={
            "question_id": question["id"], "question_version": question["version"],
            "text": "Synthetic unfinished answer.", "keep_in_history": True,
        },
    )
    assert response.status_code == 200


@pytest.fixture
def goal_app(tmp_path: Path):
    store = InMemoryRepositoryStore()
    return create_app(
        settings=Settings(provider=ProviderMode.FIXTURE, database_path=tmp_path / "fixture.sqlite3"),
        content_repo=store, session_repo=store, evaluation_repo=store, auto_seed=True,
    )


def test_goal_wizard_saves_only_on_confirmation_and_keeps_account_scope(goal_app) -> None:
    with TestClient(goal_app) as client, TestClient(goal_app) as other:
        assert _register(client).headers["location"] == "/goals"
        assert "Bạn muốn ứng tuyển vị trí nào?" in client.get("/goals").text
        for step in (2, 3):
            response = client.get("/goals", params={"step": step, **CHOICES})
            assert response.status_code == 200
            assert "no-store" in response.headers["cache-control"]
            assert 'name="track" value="java_backend"' in response.text
        assert "Tìm vị trí chèn bằng tìm kiếm nhị phân" in response.text
        assert client.get("/api/dashboard").json()["goal"] is None
        assert client.get("/goals/saved", follow_redirects=False).headers["location"] == "/goals"
        home = client.get("/dashboard").text
        assert 'href="/goals"' in home
        assert 'class="dash-week-bar" value="0" max="100"' in home
        assert "0/7 ngày tuần này" in home
        assert "dash-days" not in home

        assert client.post("/goals", data=CHOICES, headers={"Origin": "https://other.test"}).status_code == 403
        for key, value in [("track", "unknown"), ("level", "junior"), ("days", "0"),
                           ("days", "8"), ("days", "3.2"), ("days", "")]:
            bad = client.post("/goals", data={**CHOICES, key: value}, headers=ORIGIN)
            assert bad.status_code == 400
            assert 'role="alert"' in bad.text
        assert client.get("/api/dashboard").json()["goal"] is None

        saved = client.post("/goals", data=CHOICES, headers=ORIGIN)
        assert saved.url.path == "/goals/saved"
        assert "Bạn có muốn làm bài kiểm tra đầu vào không?" in saved.text
        assert 'name="session_kind" value="diagnostic"' in saved.text
        assert 'href="/dashboard"' in saved.text
        assert client.get("/goals/saved").status_code == 200
        state = client.get("/api/dashboard").json()
        assert state["history_total"] == 0
        assert not state["has_diagnostic"]
        assert state["goal"]["weekly_days"] == 3
        assert state["progress"]["percent"] == 0
        assert state["suggestion"]["question_id"].startswith("algo.c04.bisect_left_bounds")
        page = client.get("/dashboard").text
        assert "Java Backend · Fresher" in page
        assert 'id="goal-editor"' in page and 'data-dash-hm4w-grid' in page
        assert page.count('data-dash-hm4w-grid') == 1
        assert 'data-dash-personal="assessment" hidden' not in page
        assert "Tìm vị trí chèn bằng tìm kiếm nhị phân" in page
        account = client.get("/auth/account").text
        assert "Mục tiêu phỏng vấn" in account
        assert "3 ngày mỗi tuần" in account
        assert 'id="goal-editor"' in account

        assert _register(other, name="second", next_url="/question-bank").headers["location"] == "/question-bank"
        assert other.get("/api/dashboard").json()["goal"] is None
        assert other.get("/api/dashboard").json()["suggestion"] is None
        assert other.post("/goals/practice", headers=ORIGIN).url.path == "/dashboard"
        assert other.get("/api/dashboard").json()["history_total"] == 0


def test_skip_does_not_force_first_standard_interview_and_goal_seeds_setup(goal_app) -> None:
    with TestClient(goal_app) as client:
        _register(client)
        client.post("/goals", data=CHOICES, headers=ORIGIN)
        setup = client.get("/setup").text
        assert 'value="java_backend" selected' in setup
        assert 'value="fresher" selected' in setup
        assert 'value="python_backend" selected' in client.get("/setup?track=python_backend").text
        assert 'id="summary-count-text">7<' in setup
        result = client.post("/setup", data={**CHOICES, "session_kind": "standard"}, headers=ORIGIN)
        session = client.get("/api" + result.url.path).json()
        assert session["session_kind"] == "standard"
        assert session["track"] == "java_backend"
        assert session["progress"]["total_questions"] == 7
        assert client.get("/api/dashboard").json()["history_total"] == 0
        _save_and_exit(client, session)
        state = client.get("/api/dashboard").json()
        assert state["progress"]["active_days"] == 0
        assert state["kpis"]["current_streak_days"] == 0
        assert state["heatmap"]["total_active_days_52w"] == 0
        assert next(day for day in state["heatmap"]["days"] if day["is_today"])["level"] == 0
        assert state["resume_session_id"] == session["session_id"]
        assert state["suggestion"] is None
        update = client.post("/goals", headers=ORIGIN, data={
            "origin": "account", "track": "python_backend", "level": "intern", "days": "5",
        })
        assert update.url.path == "/auth/account"
        goal = client.get("/api/dashboard").json()["goal"]
        assert goal["weekly_days"] == 3 and goal["pending_days"] == 5
        assert goal["level"] == "intern" and goal["track"] == "python_backend"
        assert client.get("/api" + result.url.path).json()["track"] == "java_backend"
        assert 'value="python_backend" selected' in client.get("/setup").text


@pytest.mark.parametrize("track,lang", [("python_backend", "en"), ("java_backend", "vi")])
def test_diagnostic_is_opt_in_and_six_submissions_give_one_day(goal_app, track, lang) -> None:
    with TestClient(goal_app) as client:
        _register(client)
        client.get(f"/goals?lang={lang}")
        client.post("/goals", headers=ORIGIN, data={**CHOICES, "track": track})
        assert 'id="summary-count-text">6<' in client.get("/setup?mode=diagnostic").text
        created = client.post("/setup", headers=ORIGIN, data={
            "session_kind": "diagnostic", "language": lang, "level": "fresher",
            "track": track, "evaluation_timing": "after_session",
        }, follow_redirects=False)
        assert created.status_code == 303
        path = created.headers["location"]
        session = client.get("/api" + path).json()
        assert session["session_kind"] == "diagnostic"
        assert session["progress"]["total_questions"] == 6
        assert session["track"] == track
        assert session["language"] == lang
        for index in range(6):
            q = session["current_question"]
            result = client.post("/api" + path + "/answers", json={
                "question_id": q["id"], "question_version": q["version"],
                "client_submission_id": f"diagnostic-{index}", "text": "Synthetic test answer.",
            })
            assert result.status_code == 201
            session = client.post("/api" + path + "/next", json={"from_question_index": index}).json()
        state = client.get("/api/dashboard").json()
        assert state["has_diagnostic"]
        assert state["progress"]["active_days"] == 1
        assert state["progress"]["percent"] == 33
        assert state["progress"]["week_share_percent"] == 14
        assert state["progress"]["current_week_streak"] == 1
        assert state["progress"]["longest_week_streak"] == 1
        marked = [d for d in state["heatmap"]["days"] if d["in_current_streak"]]
        assert len(marked) == 1 and marked[0]["is_today"]
        assert 'class="dash-week-bar" value="33" max="100"' in client.get("/dashboard").text
        assert state["kpis"]["current_streak_days"] == 1
        assert state["kpis"]["answered_questions_total"] == 6
        assert next(day for day in state["heatmap"]["days"] if day["is_today"])["level"] == 4
        en_state = client.get("/api/dashboard", headers={"X-Display-Locale": "en"}).json()
        assert en_state["recent_sessions"][0]["kind_label"] == "Baseline assessment"
        assert en_state["recent_sessions"][0]["title"].startswith("Baseline assessment #")
        assert en_state["activity_events"][0]["kind_label"] == "Baseline assessment"
        home = client.get("/dashboard").text
        assert 'data-dash-personal="assessment" hidden' in home
        assert 'href="/setup?mode=diagnostic"' not in home
        summary = client.get(path + "/summary").text
        assert 'data-i18n="goal.results"' in summary and 'data-i18n="goal.home"' in summary


def test_one_question_uses_saved_role_and_protects_against_stale_recommendation(goal_app) -> None:
    with TestClient(goal_app) as client:
        _register(client)
        client.post("/goals", data=CHOICES, headers=ORIGIN)
        suggested = client.get("/api/dashboard").json()["suggestion"]["question_id"]
        assert client.post("/goals/practice", headers=ORIGIN, data={"question_id": "other"}).url.path == "/dashboard"
        assert client.get("/api/dashboard").json()["history_total"] == 0
        opened = client.post("/goals/practice", headers=ORIGIN, data={"question_id": suggested})
        session = client.get("/api" + opened.url.path).json()
        assert session["track"] == "java_backend"
        assert session["level"] == "fresher"
        assert session["session_kind"] == "practice_single"
        assert session["current_question"]["id"] == suggested
        _save_and_exit(client, session)
        again = client.post("/goals/practice", headers=ORIGIN, data={"question_id": suggested})
        assert opened.url.path == again.url.path
        assert client.get("/api/dashboard").json()["history_total"] == 1


def test_goal_survives_sqlite_restart_without_overwriting_experience(tmp_path: Path) -> None:
    settings = Settings(provider=ProviderMode.FIXTURE, database_path=tmp_path / "goals.sqlite3")
    with TestClient(create_app(settings=settings, auto_seed=True)) as client:
        assert _register(client).status_code == 303
        profile = client.post("/auth/account/profile", headers=ORIGIN, data={
            "display_name": "Minh Anh", "career_stage": "intern",
            "target_position": "Java Backend Intern",
        }, follow_redirects=False)
        assert profile.status_code == 303
        wizard = client.get("/goals").text
        assert 'value="java_backend" checked' in wizard
        assert 'value="intern" checked' in wizard
        assert client.get("/api/dashboard").json()["goal"] is None
        assert client.post("/goals", headers=ORIGIN, data=CHOICES).url.path == "/goals/saved"
        updated = client.post("/goals", headers=ORIGIN, data={
            **CHOICES, "track": "python_backend", "days": "4", "origin": "dashboard",
        })
        assert updated.url.path == "/dashboard"
        previous = client.get("/api/dashboard").json()["goal"]
        assert previous["weekly_days"] == 3 and previous["pending_days"] == 4

    with TestClient(create_app(settings=settings, auto_seed=True)) as client:
        assert client.get("/goals", follow_redirects=False).status_code == 303
        login = client.post("/auth/login", headers=ORIGIN, data={
            "email": "student@example.test", "password": "Goal-Fixture-Only!2026",
        }, follow_redirects=False)
        assert login.status_code == 303
        assert client.get("/api/dashboard").json()["goal"] == previous
        assert "Java Backend Intern" in client.get("/auth/account").text
        setup = client.get("/setup").text
        assert 'value="python_backend" selected' in setup
        assert 'value="fresher" selected' in setup


def test_failed_goal_write_preserves_choices_and_allows_retry(goal_app, monkeypatch) -> None:
    def refuse_write(*_args):
        raise RepositoryError("Simulated database failure")

    choices = {**CHOICES, "level": "intern", "days": "6"}
    with TestClient(goal_app) as client:
        _register(client)
        with monkeypatch.context() as patch:
            patch.setattr(MemoryAccountRepository, "save_practice_goal", refuse_write)
            result = client.post("/goals", headers=ORIGIN, data=choices)
        assert result.status_code == 503
        assert 'role="alert"' in result.text
        assert "Simulated database failure" not in result.text
        for key, value in choices.items():
            assert f'name="{key}" value="{value}"' in result.text
        assert client.get("/api/dashboard").json()["goal"] is None
        assert client.post("/goals", headers=ORIGIN, data=choices).url.path == "/goals/saved"


@pytest.mark.parametrize("with_evidence", [False, True])
def test_dashboard_retry_names_only_a_supported_gap(goal_app, with_evidence: bool) -> None:
    repo = goal_app.state.container.session_repo
    with TestClient(goal_app) as client:
        _register(client)
        client.post("/goals", headers=ORIGIN, data=CHOICES)
        qid = client.get("/api/dashboard").json()["suggestion"]["question_id"]
        opened = client.post("/goals/practice", headers=ORIGIN, data={"question_id": qid})
        session_id = SessionId(opened.url.path.split("/")[-1])
        question = next(q for q in repo.list_approved_questions(
            role="backend_developer", level="intern_fresher", language="vi",
        ) if q.id == qid)
        criterion = repo.get_rubric(question.rubric_ref).criteria[0]
        answer = Answer(
            id=AnswerId("answer.retry"), revision=1, session_id=session_id,
            question_ref=question.ref, rubric_ref=question.rubric_ref,
            text="Synthetic answer.", submitted_at=datetime.now(UTC), client_submission_id="retry-1",
        )
        repo.save_answer(answer)
        evidence = Evidence(answer_ref=answer.ref, observation="No invariant was provided.")
        repo.save_evaluation(EvaluationResult(
            id=EvaluationId("eval.retry"), version=1, status=EvaluationStatus.COMPLETED,
            answer_ref=answer.ref, question_ref=question.ref, rubric_ref=question.rubric_ref,
            criterion_checks=(CriterionCheck(
                criterion_id=criterion.id, status=CriterionStatus.UNMET, score=0,
                evidence=(evidence,) if with_evidence else (), explanation="Needs an invariant.",
            ),),
            total_score=0, maximum_score=2, evaluated_at=datetime.now(UTC),
        ))
        assert client.get("/api/dashboard").json()["suggestion"] is None
        repo.advance_session(session_id, 0)
        suggestion = client.get("/api/dashboard").json()["suggestion"]
        if with_evidence:
            assert suggestion["reason"] == "retry" and suggestion["question_id"] == qid
            assert suggestion["retry_criterion"] == criterion.label
            assert criterion.label in client.get("/dashboard").text
        else:
            assert suggestion["reason"] == "practice" and suggestion["question_id"] != qid
            assert suggestion["retry_criterion"] is None


def test_reaching_weekly_target_links_to_the_submission_that_counted(goal_app) -> None:
    with TestClient(goal_app) as client:
        _register(client)
        client.post("/goals", headers=ORIGIN, data={**CHOICES, "days": "1"})
        suggested = client.get("/api/dashboard").json()["suggestion"]["question_id"]
        opened = client.post("/goals/practice", headers=ORIGIN, data={"question_id": suggested})
        api_path = "/api" + opened.url.path
        question = client.get(api_path).json()["current_question"]
        response = client.post(api_path + "/answers", json={
            "question_id": suggested, "question_version": question["version"],
            "client_submission_id": "goal-practice-1", "text": "Synthetic Java answer.",
        })
        assert response.status_code == 201
        client.post(api_path + "/next", json={"from_question_index": 0})
        home = client.get("/dashboard").text
        assert "Bạn đã luyện 1 ngày trong tuần này" in home
        assert f'href="{opened.url.path}/summary">Xem lại bài làm' in home
        state = client.get("/api/dashboard").json()
        assert state["progress"]["percent"] == 100
        assert 'class="dash-week-bar" value="100" max="100"' in home
        assert state["progress"]["remaining_days"] == 0
        historic = client.get("/api/dashboard?year=2022").json()
        assert historic["progress"] == state["progress"]
        assert historic["kpis"]["current_streak_days"] == 1
        assert historic["heatmap"]["total_active_days_52w"] == 0
        assert not any(d["in_current_streak"] for d in historic["heatmap"]["days"])
        badges = client.get("/badges").text
        assert 'id="tiers-daily-streak"' in badges
        assert 'id="tiers-weekly-streak"' in badges
        assert 'id="tiers-goal-weeks"' in badges
        assert badges.count("data-show-tiers") == 14


@pytest.mark.parametrize("language,first", [("python", "PY01"), ("java", "JB01")])
def test_plan_preview_and_assignment_follow_the_goal(goal_app, language, first) -> None:
    with TestClient(goal_app) as client:
        _register(client)
        track = language + "_backend"
        saved = client.post("/goals", headers=ORIGIN, data={**CHOICES, "track": track, "origin": "learning"})
        assert saved.url.path == "/goals/saved"
        assert "/learning-path" not in saved.text
        assert 'href="/dashboard"' in saved.text
        base = "/api/learning-paths/"
        url = base + "plan?language=" + language
        payload = {"hours_per_week": 3, "completed_lesson_ids": [first]}
        preview = client.post(url + "&preview=true", json=payload).json()
        assert preview["pace"]["minutes_per_day"] == 60
        initial = client.get(base + "active").json()
        assert initial["completed_item_keys"] == [] and not initial["active_plan"]
        apply_url = url + "&preview_key=" + preview["preview_key"]
        assert client.post(apply_url, json=payload).status_code == 422
        payload["confirm_goal"] = True
        assert client.post(apply_url, json=payload).status_code == 200
        assert client.post(apply_url, json=payload).status_code == 409
        active = client.get(base + "active").json()
        study = client.get("/api/dashboard").json()["study"]
        assert active["study"] == study and study["state"] == "active"
        assert study["task"]["item_key"].startswith("unit:")
        task = study["question"]
        home = client.get("/learning-path?focus=next")
        assert home.url.path == "/dashboard"
        assert "/learning-path" not in home.text
        assert 'name="plan_id"' not in home.text and active["plan_id"] not in home.text
        assert 'class="dash-week-bar"' in home.text
        ui = client.get("/api/dashboard?include_study=false").json()
        assert ui["study"] is None and ui["suggestion"]
        assert client.get(base + "active").json() == active
        progress = {"language": language, "plan_id": active["plan_id"]}
        assert client.put(base + "progress", json={**progress, "item_key": task["item_key"]}).status_code == 422
        assert client.put(base + "progress", json={**progress, "item_key": study["task"]["item_key"]}).status_code == 200
        after = client.get(base + "active").json()
        assert after["progress"]["active_days"] == 0
        assert after["study"]["task"]["item_key"].startswith("practice:")
        params = {**progress, "lesson_id": study["lesson_id"], "question_id": task["question_id"],
                  "version": task["question_version"]}
        assert client.post(base + "practice", params={**params, "version": 99}).status_code == 409
        legacy = client.post("/goals/practice", headers=ORIGIN, data=params, follow_redirects=False)
        assert legacy.headers["location"] == "/dashboard?practice_error=1"
        path = client.post(base + "practice", params=params).json()["redirect_url"]
        session = client.get("/api" + path).json()
        _save_and_exit(client, session)
        assert client.post(base + "practice", params=params).json()["redirect_url"] == path
        assert session["track"] == track and session["level"] == "fresher"
        submission = {"question_id": task["question_id"], "question_version": task["question_version"],
                      "client_submission_id": "study-one", "text": "Synthetic practice answer."}
        assert client.post("/api" + path + "/answers", json=submission).status_code == 201
        client.post("/api" + path + "/next", json={"from_question_index": 0})
        result = client.get(base + "active").json()
        assert result["progress"]["active_days"] == result["progress"]["current_streak"] == 1
        assert result["study"]["question"] is None
        assert result["study"]["matched_sessions"] == [session["session_id"]]
        assert result["study"]["task"] == after["study"]["task"]
        summary = client.get(path + "/summary").text
        assert "Quay lại bài học" not in summary and "/learning-path" not in summary
        assert 'href="/dashboard"' in summary and 'href="/profile"' in summary
        assert client.get("/api/dashboard").json()["progress"]["active_days"] == 1


def test_independent_plan_link_and_track_switch_preserve_pace_and_progress(goal_app) -> None:
    with TestClient(goal_app) as client:
        _register(client)
        base = "/api/learning-paths/"
        url = base + "plan?language=java"
        request = {"confirm_goal": True, "hours_per_week": 1}
        old = client.post(url, json=request).json()
        client.post("/goals", headers=ORIGIN, data={**CHOICES, "days": "7"})
        assert client.get("/api/dashboard").json()["study"]["state"] == "independent"
        link = {"language": "java", "plan_id": old["plan_id"]}
        linked = client.post(base + "link", params=link).json()
        assert linked["study"]["state"] == "active"
        assert linked["study"]["question"] is None
        assert linked["active_plan"]["pace"]["short_minutes"] == 45
        preview = client.post(url + "&preview=true", json=request).json()
        key = linked["study"]["task"]["item_key"]
        assert client.put(base + "progress", json={**link, "item_key": key}).status_code == 200
        assert client.post(url + "&preview_key=" + preview["preview_key"], json=request).status_code == 409
        client.post("/goals", headers=ORIGIN, data={**CHOICES, "track": "python_backend"})
        assert client.get(base + "active").json()["language"] == "python"
        assert client.get("/api/dashboard").json()["study"]["state"] == "empty"
        client.post("/goals", headers=ORIGIN, data=CHOICES)
        restored = client.get(base + "active").json()
        assert restored["plan_id"] == old["plan_id"] and key in restored["completed_item_keys"]
        assert restored["goal"]["weekly_days"] == 7 and restored["goal"]["pending_days"] == 3
        assert restored["progress"]["active_days"] == 0


def test_sqlite_weekly_goal_rollover_and_cancel(tmp_path: Path) -> None:
    path = tmp_path / "accounts.sqlite3"
    repo = SQLiteAccountRepository(path)
    repo.create(Account("u", "u@example.test", None, datetime.now(UTC)))
    goals = PracticeGoalService(repo, InMemoryRepositoryStore())
    sunday = date(2026, 12, 13)
    monday = sunday + timedelta(days=1)
    assert goals.save("u", "java_backend", "intern", 3, today=sunday).weekly_days == 3
    scheduled = goals.save("u", "python_backend", "fresher", 7, today=sunday)
    assert scheduled == PracticeGoal("python_backend", "fresher", 3, 7, monday)
    other = PracticeGoalService(SQLiteAccountRepository(path), InMemoryRepositoryStore())
    assert other.read("u", today=sunday) == scheduled
    assert other.read("u", today=monday) == PracticeGoal("python_backend", "fresher", 7)
    assert other.save("u", "java_backend", "intern", 1, today=monday).pending_from == date(2026, 12, 21)
    assert other.save("u", "java_backend", "intern", 7, today=monday).pending_days is None
    assert goals.read("u", today=date(2026, 12, 21)) == PracticeGoal("java_backend", "intern", 7)


def test_progress_streak_week_boundary_and_saturation() -> None:
    goal = PracticeGoal("python_backend", "intern", 1)
    monday = date(2026, 12, 14)
    days = {monday + timedelta(days=d) for d in (-8, -7, -6, -5, -2, -1, 0, 1, 8)}
    progress = practice_progress(days, monday, goal)
    assert progress.active_days == 1
    assert progress.current_streak == 3 and progress.longest_streak == 4
    assert progress.percent == 100 and progress.remaining_days == 0
    wednesday = practice_progress(days, monday + timedelta(days=2), goal)
    assert wednesday.active_days == 2 and wednesday.percent == 100
    assert wednesday.current_streak == 4 and not wednesday.practiced_today
    thursday = practice_progress(days, monday + timedelta(days=3), None)
    assert thursday.current_streak == 0 and thursday.longest_streak == 4
    assert thursday.percent is None and thursday.remaining_days is None
    assert thursday.week_share_percent == 29
    full_week = {monday + timedelta(days=d) for d in range(7)}
    assert practice_progress(full_week, max(full_week), None).week_share_percent == 100


def _habit_progress(container, owner: str) -> dict[str, int]:
    return {
        badge.definition.id: badge.progress
        for badge in container.badge_service.read(owner).badges
        if badge.definition.id in {"weekly-rhythm", "persistent-practice"}
    }


def _set_practice_clock(monkeypatch: pytest.MonkeyPatch, instant: datetime) -> None:
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None) -> datetime:
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr("source.service.dashboard_service.datetime", Clock)
    monkeypatch.setattr("source.service.learning_journey.datetime", Clock)


def test_empty_sessions_do_not_earn_days_or_revoke_legacy_awards(goal_app) -> None:
    container = goal_app.state.container
    repo = container.session_repo
    question = repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    )[0]
    monday = datetime(2026, 12, 7, 2, tzinfo=UTC)
    for owner in ("empty", "legacy"):
        for day in (0, 2, 4):
            session = Session(
                id=SessionId(f"session.{owner}.{day}"), owner_token_hash=owner,
                role=question.role, level=question.level, language="vi",
                state=SessionState.ENDED_EARLY, question_refs=(question.ref,),
                created_at=monday + timedelta(days=day),
            )
            repo.create_session(session)
    old_award = BadgeAward("weekly-rhythm", monday + timedelta(days=4))
    container.badge_repo.award_once("legacy", old_award)
    for owner in ("empty", "legacy"):
        summary = container.dashboard_service.build(owner_token_hash=owner, now=monday + timedelta(days=6))
        assert summary.progress.active_days == summary.heatmap.total_active_days_52w == 0
        assert summary.heatmap.total_activities_52w == 3  # Session starts are still events.
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda key: _habit_progress(container, key), [owner] * 3))
        expected = 3 if owner == "legacy" else 0
        assert results == [{"weekly-rhythm": expected, "persistent-practice": 0}] * 3
        assert container.notification_service.counts_for_owner(owner)["badge"] == 0
    assert container.badge_repo.list_awards("legacy") == (old_award,)
    assert not container.badge_repo.list_awards("empty")


@pytest.mark.parametrize("minutes, question_count, expected", [(1, 2, 1), (3, 2, 2), (3, 1, 2)])
def test_legacy_revisions_share_practice_days_across_views(
    goal_app, monkeypatch, minutes: int, question_count: int, expected: int,
) -> None:
    container = goal_app.state.container
    repo = container.session_repo
    owner = f"revision-{minutes}"
    start = datetime(2026, 12, 7, 16, 58, tzinfo=UTC)
    now = datetime(2026, 12, 8, 3, tzinfo=UTC)
    _set_practice_clock(monkeypatch, now)
    questions = repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    )[:3]
    session = Session(
        id=SessionId("session.revisions"), owner_token_hash=owner, role=questions[0].role,
        level=questions[0].level, language="vi", state=SessionState.IN_PROGRESS,
        question_refs=tuple(q.ref for q in questions), created_at=start - timedelta(days=1),
    )
    repo.create_session(session)
    for index, question in enumerate(questions[:question_count]):
        repo.save_answer(Answer(
            id=AnswerId(f"answer.day.{index}"), revision=1, session_id=session.id,
            question_ref=question.ref, rubric_ref=question.rubric_ref, text="Synthetic answer",
            submitted_at=start,
        ))
        repo.advance_session(session.id, index)
    repo.save_draft(session.id, questions[question_count].ref, "Unsubmitted draft", keep_in_history=True)
    # The current write path locks submitted answers. Reproduce a legacy read only.
    original_rows = repo.list_answers_for_session
    first = original_rows(session.id)[0]
    revised = replace(first, revision=2, text="Revised", submitted_at=start + timedelta(minutes=minutes))

    def legacy_rows(sid: SessionId) -> tuple[Answer, ...]:
        return original_rows(sid) + ((revised,) if sid == session.id else ())

    monkeypatch.setattr(repo, "list_answers_for_session", legacy_rows)
    # A grading retry on Tuesday must not add a day to Monday's submissions.
    for version, evaluated_at in enumerate((revised.submitted_at, now), start=1):
        repo.save_evaluation(EvaluationResult(
            id=EvaluationId("eval.retry-day"), version=version, status=EvaluationStatus.FAILED,
            answer_ref=revised.ref, question_ref=revised.question_ref, rubric_ref=revised.rubric_ref,
            failure_code="PROVIDER_TIMEOUT", failure_message="Timeout", evaluated_at=evaluated_at,
        ))
    activity = PracticeActivity.read(repo, owner)
    journey = LearningJourney(
        container.learning_path_service, PracticeGoalService(MemoryAccountRepository(), repo), repo,
    )
    study = journey.context(owner, PracticeGoal("python_backend", "intern", 3), activity, None, None)
    summary = container.dashboard_service.build(owner_token_hash=owner, now=now)
    assert summary.kpis.answered_questions_total == question_count
    assert summary.progress.active_days == summary.heatmap.total_active_days_52w == expected
    assert study["progress"]["active_days"] == expected
    assert _habit_progress(container, owner) == {"weekly-rhythm": expected, "persistent-practice": expected}

    # Once results unlock, earlier revisions count for dates only.
    repo.update_session(replace(repo.get_session(session.id), state=SessionState.ENDED_EARLY))
    lookup = Mock(wraps=repo.get_latest_evaluation_for_answer)
    monkeypatch.setattr(repo, "get_latest_evaluation_for_answer", lookup)
    container.dashboard_service.build(owner_token_hash=owner, now=now)
    assert [args[0] for args, _ in lookup.call_args_list if args[0].id == first.id] == [revised.ref]


def test_sunday_after_weekly_target_keeps_record_without_restart_prompt(goal_app, monkeypatch) -> None:
    sunday = datetime(2026, 12, 13, 3, tzinfo=UTC)
    _set_practice_clock(monkeypatch, sunday)
    container = goal_app.state.container
    repo = container.session_repo
    with TestClient(goal_app) as client:
        _register(client)
        client.post("/goals", headers=ORIGIN, data=CHOICES)
        qid = client.get("/api/dashboard").json()["suggestion"]["question_id"]
        opened = client.post("/goals/practice", headers=ORIGIN, data={"question_id": qid})
        original = repo.get_session(SessionId(opened.url.path.split("/")[-1]))
        original = repo.update_session(replace(original, created_at=sunday - timedelta(days=6)))
        question = repo.get_question(original.current_question_ref)
        for day in (6, 4, 2, 0):
            submitted = sunday - timedelta(days=day)
            session = original if day == 6 else repo.create_session(replace(
                original, id=SessionId(f"session.week.{day}"), created_at=submitted,
            ))
            repo.save_answer(Answer(
                id=AnswerId(f"answer.week.{day}"), revision=1, session_id=session.id,
                question_ref=question.ref, rubric_ref=question.rubric_ref,
                text="Synthetic answer", submitted_at=submitted,
            ))
            repo.advance_session(session.id, 0)
            if day == 4:
                assert "Nộp 1 câu để bắt đầu chuỗi mới" in client.get("/dashboard").text
            if day == 2:
                home = client.get("/dashboard").text
                assert "Bạn đã đạt mục tiêu tuần này" in home
                assert "Nộp 1 câu để bắt đầu chuỗi mới" not in home
                assert "3/3 ngày" in home
                progress = client.get("/api/learning-paths/active").json()["progress"]
                assert progress["remaining_days"] == 0 and not progress["practiced_today"]
        assert "Đã luyện 4 ngày" in client.get("/dashboard").text
        assert client.get("/api/dashboard").json()["progress"]["percent"] == 100
        assert _habit_progress(container, original.owner_token_hash) == {
            "weekly-rhythm": 3, "persistent-practice": 4,
        }


def test_multiple_answers_across_vietnam_midnight_keep_both_days(goal_app) -> None:
    repo = goal_app.state.container.session_repo
    questions = repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi"
    )[:3]
    sunday = datetime(2026, 12, 13, 16, 59, tzinfo=UTC)
    monday = sunday + timedelta(minutes=1)
    session = Session(
        id=SessionId("session.midnight"), owner_token_hash="local-owner", role="backend_developer",
        level="intern_fresher", language="vi", state=SessionState.IN_PROGRESS, current_index=0,
        question_refs=tuple(q.ref for q in questions), created_at=sunday, updated_at=sunday,
    )
    repo.create_session(session)
    for index, submitted in enumerate([sunday, monday, monday + timedelta(minutes=1)]):
        q = questions[index]
        repo.save_answer(Answer(
            id=AnswerId(f"answer.midnight.{index}"), revision=1, session_id=session.id,
            question_ref=q.ref, rubric_ref=q.rubric_ref, text=f"Test answer {index}",
            submitted_at=submitted, client_submission_id=f"synthetic-{index}",
        ))
        repo.advance_session(session.id, index)
    summary = DashboardService(content_repo=repo, session_repo=repo, evaluation_repo=repo).build(
        owner_token_hash="local-owner", now=monday + timedelta(hours=2),
    )
    assert summary.kpis.current_streak_days == 2
    assert summary.heatmap.total_active_days_52w == 2
    assert summary.progress.active_days == 1
    assert summary.kpis.answered_questions_total == 3
    assert [d.answers_count for d in summary.heatmap.days if d.answers_count] == [1, 2]
    assert _habit_progress(goal_app.state.container, "local-owner") == {
        "weekly-rhythm": 1, "persistent-practice": 2,
    }
