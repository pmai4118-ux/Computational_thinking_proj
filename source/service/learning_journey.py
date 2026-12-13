"""Connect a saved study plan to practice, without turning self-reports into answers."""

from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
import json

from source.Model.learning_path import LearningPlanRequest, SavedLearningPlanRecord
from source.Model.practice_goal import PracticeGoal
from source.Model.question import LicenseStatus, ReviewStatus
from source.Model.repositories.interfaces import SessionRepository
from source.service.diagnostic_selection_service import is_java_transferable_question
from source.service.jd_taxonomy import JD_TOPIC_SPECS, get_topic_question_ids
from source.service.learning_path_service import (
    LearningPathService, _canonical_skills_for_lesson, decompose_lesson_base_minutes,
)
from source.service.practice_activity import PracticeActivity
from source.service.practice_goal_service import PracticeGoalService, VIETNAM_TZ, practice_progress
from source.service.question_metadata_service import get_card_copy


class LearningJourney:
    def __init__(self, plans: LearningPathService, goals: PracticeGoalService, sessions: SessionRepository):
        self.plans = plans
        self.goals = goals
        self.sessions = sessions

    def goal(self, account_id: str | None) -> PracticeGoal | None:
        return self.goals.read(account_id) if account_id else None

    def preferred(self, owner: str, goal: PracticeGoal | None) -> str | None:
        if goal:
            return goal.track.removesuffix("_backend")
        repo = self.plans.learning_path_repo
        saved = repo.get_active_plan(owner) if repo and owner else None
        return saved.language if saved else None

    @staticmethod
    def matches(goal: PracticeGoal | None, language: str) -> bool:
        return bool(goal and goal.track == f"{language}_backend")

    @staticmethod
    def preview_key(owner: str, request: LearningPlanRequest, goal: PracticeGoal | None,
                    previous: SavedLearningPlanRecord | None, plan: dict) -> str:
        material = [owner, request.model_dump(mode="json"), asdict(goal) if goal else None,
                    previous.id if previous else None, previous.updated_at if previous else None,
                    plan["language"], plan["catalog_version"], plan["ordered_lessons"],
                    plan["completed_item_keys"], [{k: v for k, v in task.items() if k != "assigned_at"}
                    for task in plan["daily_tasks"]], plan["available_minutes"]]
        return sha256(json.dumps(material, default=str, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def pace(hours: int, goal: PracticeGoal | None) -> dict:
        if not goal:
            return {}
        return {"minutes_per_day": max(1, hours * 60 // goal.weekly_days),
                "short_minutes": max(0, goal.weekly_days * 15 - hours * 60)}

    def _question(self, language, lesson, locale, activity, previous, criteria):
        content = self.plans.content_repo
        # Environment setup has no direct assessment in the reviewed bank.
        if not content or lesson.id in ("JB01", "PY01"):
            return None
        topic_ids = [
            qid for topic in JD_TOPIC_SPECS
            if lesson.id in (topic.python_lesson_ids if language == "python" else topic.java_lesson_ids)
            for qid in get_topic_question_ids(topic, locale)
        ]
        if not topic_ids:
            return None
        skills = _canonical_skills_for_lesson(lesson, is_python=language == "python")
        answered = {a.question_ref for group in activity.answers.values() for a in group}
        candidates = content.list_approved_questions(role="backend_developer", level="intern_fresher",
                                                     language=locale)
        latest = {}
        for q in candidates:
            if q.id not in latest or q.version > latest[q.id].version:
                latest[q.id] = q
        eligible = []
        for q in latest.values():
            if previous and (str(q.id), q.version) != (previous["question_id"], previous["question_version"]):
                continue
            if q.id not in topic_ids or not set(q.skill_ids).intersection(skills):
                continue
            if language == "java" and not is_java_transferable_question(q):
                continue
            source = content.get_source(q.source_id)
            rubric = content.get_rubric(q.rubric_ref)
            if not source or source.license_status != LicenseStatus.VERIFIED:
                continue
            if not rubric or rubric.review.status != ReviewStatus.APPROVED:
                continue
            targets_gap = any(c.criterion_type in criteria for c in rubric.criteria)
            eligible.append((not targets_gap, q.ref in answered, topic_ids.index(q.id), q))
        if eligible:
            q = min(eligible, key=lambda candidate: candidate[:3])[-1]
            copy = get_card_copy(str(q.id), locale)
            prompt = " ".join(q.prompt.replace("`", "").split())
            title = prompt if len(prompt) <= 80 else prompt[:80].rsplit(" ", 1)[0] + "…"
            return dict(kind="practice_question", question_id=str(q.id), question_version=q.version,
                        item_key=f"question:{q.id}", title=copy[0] if copy else title,
                        source_id=str(q.source_id), estimated_minutes=15, language=locale,
                        action_url=f"/learning-path?language={language}#lesson-{lesson.id}")
        return None

    def prepare(self, plan: dict, activity: PracticeActivity, locale: str, now: datetime,
                previous: dict | None = None) -> None:
        """Freeze the current lesson's work. A refreshed page never reassigns a question."""
        lang = plan["language"]
        catalog = self.plans.get_catalog(lang)
        items = plan["ordered_lessons"]
        completed = set(plan["completed_lesson_ids"])
        item = next((i for i in items if i["lesson_id"] not in completed), None)
        tasks = []
        keys = set(plan["completed_item_keys"])
        if item and item["status"] != "deferred":
            lesson = next(l for l in catalog.lessons if l.id == item["lesson_id"])
            parts = decompose_lesson_base_minutes(lesson)
            old = [t for t in (previous or {}).get("daily_tasks", []) if t["lesson_id"] == lesson.id]
            advance = bool(old) and all(t["item_key"] in keys for t in old)
            for kind, prefix, choices, minutes in (
                ("reading", "unit", lesson.units, "unit_minutes"),
                ("exercise", "practice", lesson.practices, "practice_minutes"),
            ):
                prior = next((t for t in old if t["kind"] == kind), None)
                chosen = next((c for c in choices if not advance and prior
                               and prior["item_key"] == f"{prefix}:{c.id}"), None)
                if chosen is None:
                    chosen = next((c for c in choices if f"{prefix}:{c.id}" not in keys), None)
                if chosen:
                    key = f"{prefix}:{chosen.id}"
                    tasks.append(dict(kind=kind, item_key=key, title=chosen.title, completed=key in keys,
                                      estimated_minutes=parts[minutes][chosen.id],
                                      action_url=f"/learning-path?language={lang}#lesson-{lesson.id}"))
            prior_q = next((t for t in old if t["kind"] == "practice_question"), None)
            criteria = plan.get("review_criteria", {}).get(lesson.id, [])
            question = self._question(lang, lesson, locale, activity, prior_q, criteria)
            if question:
                since = prior_q.get("assigned_at", now.isoformat()) if prior_q else now.isoformat()
                question.update(assigned_at=since, completed=False)
                tasks.append(question)
            for task in tasks:
                task.update(lesson_id=lesson.id, stage_number=item["stage_number"])
        plan["daily_tasks"] = tasks
        plan["daily_date"] = now.astimezone(VIETNAM_TZ).date().isoformat()
        self._summarize(plan)

    def schedule_work(self, plan: dict, days: int, previous_schedule: list[dict] | None = None) -> None:
        """Split remaining work into estimated study sessions without completing items."""
        from math import ceil
        days = max(1, min(7, days))
        budget = max(1, int(plan.get("pace", {}).get("minutes_per_day") or 60))
        catalog = self.plans.get_catalog(plan["language"])
        lessons = {lesson.id: lesson for lesson in catalog.lessons}
        keys = set(plan["completed_item_keys"])
        done = [] if plan.get("configured_weeks") else [dict(t, completed=True, week=1, day=1) for t in plan.get("completed_daily_tasks", [])]
        rows = done.copy()
        question_map = {t["item_key"]: dict(t, completed=t["item_key"] in keys)
                        for t in (previous_schedule or []) if t["kind"] == "practice_question"}
        for task in plan["daily_tasks"]:
            if task["kind"] == "practice_question":
                # A settings edit must not replace a previously assigned revision of the same question.
                question_map.setdefault(task["item_key"], task.copy())
        questions = [dict(task, completed=task["item_key"] in keys) for task in question_map.values()]
        reserve = 15 if questions and (plan.get("configured_weeks") or budget - sum(t["estimated_minutes"] for t in done) >= 15) else 0
        used = sum(t["estimated_minutes"] for t in done) + reserve
        for item in plan["ordered_lessons"]:
            lesson = lessons[item["lesson_id"]]
            parts = decompose_lesson_base_minutes(lesson)
            jobs = sorted(
                [(index * 2, "reading", "unit", choice, "unit_minutes") for index, choice in enumerate(lesson.units)] +
                [(index * 2 + 1, "exercise", "practice", choice, "practice_minutes") for index, choice in enumerate(lesson.practices)],
                key=lambda job: job[0],
            )
            for _, kind, prefix, choice, minutes in jobs:
                key = f"{prefix}:{choice.id}"
                is_done = key in keys or lesson.id in plan["completed_lesson_ids"]
                if is_done and not plan.get("configured_weeks"):
                    continue
                remaining = parts[minutes][choice.id]
                if plan.get("configured_weeks"):
                    rows.append(dict(kind=kind, item_key=key, title=choice.title,
                        lesson_id=lesson.id, stage_number=item["stage_number"],
                        estimated_minutes=remaining, total_minutes=remaining, segment=1,
                        week=1, day=1, completed=is_done,
                        action_url=f"/learning-path?language={plan['language']}#lesson-{lesson.id}"))
                    used += remaining
                    continue
                segment = 1
                while remaining > 0:
                    session = used // budget
                    chunk = min(remaining, budget - used % budget)
                    rows.append(dict(kind=kind, item_key=key, title=choice.title,
                        lesson_id=lesson.id, stage_number=item["stage_number"],
                        estimated_minutes=chunk, total_minutes=parts[minutes][choice.id],
                        segment=segment, week=session // days + 1, day=session % days + 1,
                        completed=False, action_url=f"/learning-path?language={plan['language']}#lesson-{lesson.id}"))
                    used += chunk
                    remaining -= chunk
                    segment += 1
        plan["weekly_tasks"] = rows
        plan["study_sessions_needed"] = ceil(used / budget)
        plan["study_weeks_needed"] = ceil(used / (budget * days))
        plan["daily_budget_minutes"] = budget
        # Completed work remains authoritative; previews never mark a segment as done.
        if reserve:
            for offset, task in enumerate(questions):
                rows.insert(len(done) + offset, dict(task, week=1, day=1, segment=1, total_minutes=15))
        if plan.get("configured_weeks"):
            rows = self._spread_weeks(rows, budget, days, int(plan["configured_weeks"]))
            plan["weekly_tasks"] = rows
            plan["schedule_overflow_weeks"] = max(0, max((row["week"] for row in rows), default=0) - int(plan["configured_weeks"]))
            plan["study_sessions_needed"] = len({(row["week"], row["day"]) for row in rows})
        plan["schedule_signature"] = self.schedule_signature(plan, days)
        plan["study_day_index"] = 0
        self.select_study_day(plan)

    @staticmethod
    def schedule_signature(plan: dict, days: int) -> list:
        return ["tasks-v3-packed-balanced", plan["language"], plan.get("configured_weeks", 12), days, plan.get("pace", {}).get("minutes_per_day", 60)]

    @staticmethod
    def _spread_weeks(rows: list[dict], budget: int, days: int, weeks: int) -> list[dict]:
        """Assign logical tasks by count and prerequisite order; time is advisory."""
        jobs = {}
        for row in rows:
            key = row["item_key"]
            if key in jobs:
                jobs[key]["estimated_minutes"] += row["estimated_minutes"]
            else:
                jobs[key] = dict(row, segment=1)
        tasks = list(jobs.values())
        # Keep prerequisite order, read then practise. Questions follow initial learning.
        questions = [task for task in tasks if task["kind"] == "practice_question"]
        work = [task for task in tasks if task["kind"] != "practice_question"]
        tasks = work[:2] + questions + work[2:]
        result = []
        session, used, count, practices = 0, 0, 0, 0
        lesson_ids = set()
        for task in tasks:
            cost = max(1, int(task.get("estimated_minutes") or 20))
            lesson_id = task.get("lesson_id", "")
            is_practice = task["kind"] in ("exercise", "practice_question")
            if count and (used + cost > budget or count >= 3 or (is_practice and practices >= 1)
                          or (lesson_id not in lesson_ids and len(lesson_ids) >= 2)):
                session += 1
                used, count, practices = 0, 0, 0
                lesson_ids = set()
            result.append(dict(task, week=session // days + 1, day=session % days + 1,
                               focused_activity=cost > budget))
            used += cost
            count += 1
            practices += int(is_practice)
            lesson_ids.add(lesson_id)
        return result

    @staticmethod
    def compact_weeks(rows: list[dict], remember_original: bool = False) -> list[dict]:
        mapping = {week: index + 1 for index, week in enumerate(sorted({row["week"] for row in rows}))}
        result = []
        for row in rows:
            item = dict(row, week=mapping[row["week"]])
            if remember_original and item["week"] != row["week"]:
                item.setdefault("original_week", row["week"])
            result.append(item)
        return result

    def select_study_day(self, plan: dict, index: int | None = None) -> None:
        rows = plan.get("weekly_tasks", [])
        plan["schedule_basis"] = "tasks"
        for lesson in plan.get("ordered_lessons", []):
            lesson["status"] = "scheduled"
        sessions = sorted({(row["week"], row["day"]) for row in rows})
        cursor = max(0, min(int(plan.get("study_day_index", 0) if index is None else index), max(0, len(sessions) - 1)))
        current = sessions[cursor] if sessions else None
        plan["study_day_index"] = cursor
        plan["daily_tasks"] = [dict(row) for row in rows if (row["week"], row["day"]) == current]
        plan["daily_completed"] = bool(plan["daily_tasks"]) and all(row.get("completed") for row in plan["daily_tasks"])
        completed_count = sum(bool(row.get("completed")) for row in rows)
        plan["completion_summary"] = {"total_count": len(rows), "completed_count": completed_count}
        plan["plan_completed"] = (bool(rows) and completed_count == len(rows)) or (not rows and bool(plan.get("completed_lesson_ids")) and not plan.get("ordered_lessons"))
        plan["week_summaries"] = []
        for week in range(1, int(plan.get("configured_weeks") or max((r["week"] for r in rows), default=0)) + 1):
            work = [row for row in rows if row["week"] == week]
            done = sum(bool(row.get("completed")) for row in work)
            status = "unassigned" if not work else "completed" if done == len(work) else "in_progress" if done else "not_started"
            plan["week_summaries"].append(dict(week=week, status=status, total_count=len(work), completed_count=done))
        plan["next_study_day"] = next((dict(index=i, week=w, day=d) for i, (w, d) in enumerate(sessions)
            if i > cursor and any(not row.get("completed") for row in rows if (row["week"], row["day"]) == (w, d))), None)
        self._summarize(plan)

    @staticmethod
    def _summarize(plan: dict) -> None:
        tasks = plan["daily_tasks"]
        remaining = [t for t in tasks if not t["completed"]]
        first = remaining[0] if remaining else {}
        plan["daily_tasks_summary"] = {
            "completed_count": len(tasks) - len(remaining), "total_count": len(tasks),
            "total_estimated_minutes": sum(t["estimated_minutes"] for t in remaining),
            "next_action_item_key": first.get("item_key"), "next_action_url": first.get("action_url"),
            "header_label": f"{len(tasks) - len(remaining)}/{len(tasks)}",
        }

    def project(self, saved: SavedLearningPlanRecord, keys, activity: PracticeActivity,
                goal: PracticeGoal | None) -> dict:
        base = saved.plan_payload
        keys = {k for k in keys if not k.startswith("question:")}
        sessions = []
        for task in base.get("weekly_tasks", base.get("daily_tasks", [])):
            if task.get("assigned_at") and task.get("question_id"):
                sessions = activity.matching_sessions(
                    saved.language + "_backend", task["question_id"], task["question_version"],
                    datetime.fromisoformat(task["assigned_at"]),
                )
                if sessions:
                    keys.add(task["item_key"])
        plan = self.plans.refresh_saved_plan_progress(
            plan_payload=base, completed_item_keys=keys, language=saved.language)
        plan["plan_id"] = saved.id
        plan["configured_weeks"] = saved.request_payload["weeks"]
        plan["schedule_start_date"] = base.get("schedule_start_date") or saved.created_at.astimezone(VIETNAM_TZ).date().isoformat()
        plan["question_locale"] = base.get("question_locale", "vi")
        plan["matched_sessions"] = sessions
        if self.matches(goal, saved.language):
            plan["pace"] = self.pace(saved.request_payload["hours_per_week"], goal)
        else:
            plan.pop("pace", None)
        if saved.request_payload.get("daily_study_minutes"):
            plan["pace"] = {"minutes_per_day": saved.request_payload["daily_study_minutes"], "short_minutes": 0}
        days = saved.request_payload.get("study_days_per_week") or (goal.weekly_days if goal and self.matches(goal, saved.language) else 3)
        signature = self.schedule_signature(plan, days)
        saved_signature = base.get("schedule_signature") or []
        compatible = saved_signature == signature
        if base.get("weekly_tasks") and compatible:
            # Progress changes status, not the assigned week/day or today's task list.
            plan["weekly_tasks"] = [dict(row, completed=(row["item_key"] in keys or
                (row["kind"] != "practice_question" and row["lesson_id"] in plan["completed_lesson_ids"])))
                for row in self.compact_weeks(base["weekly_tasks"], remember_original=True)]
            plan["schedule_signature"] = signature
            plan["study_day_index"] = base.get("study_day_index", 0)
            self.select_study_day(plan)
        else:
            plan["completed_daily_tasks"] = []
            self.prepare(plan, activity, plan["question_locale"], datetime.now(UTC), base)
            if saved.request_payload.get("study_days_per_week") or (goal and self.matches(goal, saved.language)):
                if base.get("weekly_tasks") and saved_signature[1:4] == signature[1:4]:
                    rows = [dict(r, completed=r["item_key"] in keys or (r["kind"] != "practice_question" and r["lesson_id"] in plan["completed_lesson_ids"])) for r in base["weekly_tasks"]]
                    plan["weekly_tasks"] = self._spread_weeks(rows, plan["pace"]["minutes_per_day"], days, plan["configured_weeks"])
                    plan["schedule_signature"] = signature
                    self.select_study_day(plan)
                else:
                    self.schedule_work(plan, days, previous_schedule=base.get("weekly_tasks"))
                old_rows = base.get("weekly_tasks", [])
                old_slots = sorted({(r["week"], r["day"]) for r in old_rows})
                old_index = min(base.get("study_day_index", 0), max(0, len(old_slots)-1))
                current_keys = {r["item_key"] for r in old_rows if old_slots and (r["week"], r["day"]) == old_slots[old_index]}
                new_slots = sorted({(r["week"], r["day"]) for r in plan["weekly_tasks"]})
                target = next((i for i, slot in enumerate(new_slots) if any(r["item_key"] in current_keys and (r["week"], r["day"]) == slot for r in plan["weekly_tasks"])), 0)
                self.select_study_day(plan, target)
        return plan

    def summary(self, saved, plan, goal):
        if not saved:
            return {"state": "empty"}
        if not plan:
            return {"state": "outdated", "language": saved.language}
        linked = not goal or (self.matches(goal, saved.language) and plan.get("linked_track") == goal.track)
        pending = next((i for i in plan["ordered_lessons"]
                        if i["lesson_id"] not in plan["completed_lesson_ids"]), None)
        remaining = [t for t in plan["daily_tasks"] if not t["completed"]]
        question = next((t for t in plan.get("weekly_tasks", remaining) if t["kind"] == "practice_question" and not t.get("completed")), None)
        task = remaining[0] if remaining else None
        return {
            "state": "independent" if not linked else "complete" if plan.get("plan_completed") or not pending else
                     "deferred" if pending["status"] == "deferred" else "active",
            "language": saved.language, "plan_id": saved.id,
            "lesson_id": pending["lesson_id"] if pending else None,
            "title": pending["title"] if pending else None,
            "task": task, "question": question,
            "matched_sessions": plan.get("matched_sessions", []),
            "level_changed": bool(linked and goal and plan.get("linked_level") != goal.level),
        }

    def dashboard(self, owner: str, goal: PracticeGoal | None, activity: PracticeActivity) -> dict:
        repo = self.plans.learning_path_repo
        if not repo or not owner:
            return {"state": "empty"}
        saved = repo.get_active_plan(owner, language=goal.track.split("_")[0] if goal else None)
        if not saved or saved.catalog_version != self.plans.get_catalog(saved.language).version:
            return self.summary(saved, None, goal)
        items = repo.list_completed_items(owner, language=saved.language, catalog_version=saved.catalog_version)
        return self.summary(saved, self.project(saved, [i.item_key for i in items], activity, goal), goal)

    def context(self, owner, goal, activity, saved, plan):
        progress = practice_progress(activity.days, datetime.now(VIETNAM_TZ).date(), goal)
        return {
            "scope": sha256(("study-draft:" + owner).encode()).hexdigest()[:24],
            "goal": asdict(goal) if goal else None, "progress": asdict(progress),
            "resume_session_id": activity.resume, "study": self.summary(saved, plan, goal),
        }
