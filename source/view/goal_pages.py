"""Server-rendered goal wizard and shared account/dashboard form actions."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from source.Control.dashboard_controller import DashboardController
from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.Control.practice_goal_controller import (
    GoalSaveError,
    InvalidPracticeGoal,
    PracticeGoalController,
)
from source.Control.question_controller import QuestionController
from source.Model.practice_goal import PracticeGoal
from source.view.auth_pages import AuthError, _form, _same_origin
from source.view.i18n import get_current_lang
from source.view.pages import create_template_environment


def build_goal_pages_router(
    goals: PracticeGoalController, dashboard: DashboardController, questions: QuestionController
) -> APIRouter:
    router = APIRouter(prefix="/goals", tags=["account"])
    env = create_template_environment()

    def render(
        selection: PracticeGoal, step: int, *, error: str | None = None, status: int = 200,
        origin: str = "welcome", current: PracticeGoal | None = None,
    ) -> HTMLResponse:
        values = {
            "track": selection.track, "level": selection.level, "days": selection.weekly_days,
        }
        preview = goals.preview(selection, get_current_lang()) if step == 3 and not current else None
        html = env.get_template("goals.html").render(
            selection=selection, step=step, preview=preview, error=error, origin=origin,
            current=current,
            previous_url="/goals?" + urlencode({"step": step - 1, **values, "origin": origin}),
        )
        return HTMLResponse(html, status_code=status, headers={"Cache-Control": "private, no-store"})

    @router.get("", response_class=HTMLResponse)
    def wizard(request: Request) -> Response:
        current = goals.read(request.state.account_id)
        params = request.query_params
        step = {"2": 2, "3": 3}.get(params.get("step"), 1)
        origin = params.get("origin", "welcome")
        if origin not in ("account", "dashboard", "learning"):
            origin = "account" if current else "welcome"
        default = current or goals.initial_selection(request.state.account_id)
        try:
            selection = goals.selection(
                params.get("track", default.track), params.get("level", default.level),
                params.get("days", str(default.pending_days or default.weekly_days)),
            )
        except InvalidPracticeGoal:
            return render(default, 1, error="goal.invalid", status=400, origin=origin)
        return render(selection, step, origin=origin, current=current)

    @router.post("")
    async def save(request: Request) -> Response:
        account_id = request.state.account_id
        if not _same_origin(request):
            return render(goals.profile_defaults(None), 1, error="goal.retry", status=403)
        current = await run_in_threadpool(goals.read, account_id)
        try:
            form = await _form(request)
            selection = goals.selection(
                form.get("track", ""), form.get("level", ""), form.get("days", "")
            )
        except (AuthError, InvalidPracticeGoal):
            default = current or await run_in_threadpool(goals.initial_selection, account_id)
            return render(default, 1, error="goal.invalid", status=400)
        origin = form.get("origin", "welcome")
        try:
            await run_in_threadpool(goals.save, account_id, selection)
        except GoalSaveError:
            return await run_in_threadpool(
                render, selection, 3, error="goal.retry", status=503, origin=origin, current=current,
            )
        if origin == "learning":
            target = "/learning-path?configure=1" if current else "/goals/saved?origin=learning"
            return RedirectResponse(target, status_code=303)
        if origin == "account" and current:
            return RedirectResponse("/auth/account?goal_saved=1", status_code=303)
        if current:
            return RedirectResponse("/dashboard?goal_saved=1", status_code=303)
        return RedirectResponse("/goals/saved", status_code=303)

    @router.get("/saved", response_class=HTMLResponse)
    def invitation(request: Request) -> Response:
        goal = goals.read(request.state.account_id)
        if goal is None:
            return RedirectResponse("/goals", status_code=303)
        return render(goal, 4, origin="learning" if request.query_params.get("origin") == "learning" else "welcome")

    @router.post("/practice")
    async def practice(request: Request) -> Response:
        failure = RedirectResponse("/dashboard?practice_error=1", status_code=303)
        if not _same_origin(request):
            return failure
        token = request.cookies.get(OWNER_COOKIE_NAME)
        state = await run_in_threadpool(
            dashboard.read, token, account_id=request.state.account_id, locale=get_current_lang()
        )
        if state.resume_session_id:
            return RedirectResponse(f"/sessions/{state.resume_session_id}", status_code=303)
        if not token:
            return failure
        try:
            form = await _form(request)
            if "plan_id" in form:
                study = state.study or {}
                task = study.get("question") or {}
                if (study.get("state") != "active" or not task
                        or form.get("plan_id") != study["plan_id"]
                        or form.get("lesson_id") != task["lesson_id"]
                        or form.get("question_id") != task["question_id"]
                        or form.get("version") != str(task["question_version"])):
                    return failure
                question_id = task["question_id"]
                track = study["language"] + "_backend"
                level = state.goal.level if state.goal else "intern_fresher"
            elif state.suggestion and state.goal and form.get("question_id") == state.suggestion.question_id:
                question_id = state.suggestion.question_id
                track, level = state.goal.track, state.goal.level
            else:
                return failure
            session = await run_in_threadpool(
                questions.create_practice_session, question_id,
                owner_token=token, track=track, level=level,
            )
        except (AuthError, HTTPException):
            return failure
        return RedirectResponse(f"/sessions/{session.id}", status_code=303)

    return router
