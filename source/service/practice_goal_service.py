"""Weekly targets and practice days use the student's Vietnam calendar."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import re

from source.Model.badge import BADGE_TARGETS
from source.Model.candidate_profile import CandidateProfile
from source.Model.ids import CriterionId
from source.Model.interview import RepracticeSource
from source.Model.practice_goal import PracticeGoal
from source.Model.question import LicenseStatus, Question, ReviewStatus
from source.Model.repositories.account_repository import AccountRepository
from source.Model.repositories.interfaces import ContentRepository
from source.service.diagnostic_selection_service import is_java_transferable_question
from source.service.question_metadata_service import canonical_catalog_slug, get_card_copy

VIETNAM_TZ = timezone(timedelta(hours=7))


class InvalidPracticeGoal(ValueError):
    """An unsupported track, level or weekly frequency was submitted."""


def next_monday(today: date) -> date:
    return today + timedelta(days=7 - today.weekday())


@dataclass(frozen=True, slots=True)
class PracticeProgress:
    active_days: int
    available_days: int
    remaining_days: int | None
    percent: int | None
    practiced_today: bool
    current_streak: int
    longest_streak: int
    next_monday: date
    current_week_streak: int
    longest_week_streak: int
    streak_start: date | None

    @property
    def daily_level(self) -> int:
        return sum(self.longest_streak >= target for target in BADGE_TARGETS["daily-streak"])

    @property
    def days_to_next_level(self) -> int | None:
        targets = BADGE_TARGETS["daily-streak"]
        if self.daily_level == len(targets):
            return None
        return targets[self.daily_level] - self.current_streak

    @property
    def week_share_percent(self) -> int:
        """Calendar coverage is independent of whether a weekly goal exists."""
        return round(100 * self.active_days / 7)


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def streak_lengths(periods: set[date], today: date, step: timedelta) -> tuple[int, int]:
    """An unfinished period keeps the preceding streak alive until it ends."""
    last = None
    run = best = 0
    for period in sorted(periods):
        run = run + 1 if last and period - last == step else 1
        best = max(best, run)
        last = period
    return (run if last and today - last <= step else 0), best


def practice_progress(
    days: set[date], today: date, goal: PracticeGoal | None
) -> PracticeProgress:
    """A day counts once. A streak ending yesterday is still live until tonight."""
    monday = week_start(today)
    valid = {day for day in days if day <= today}
    active = sum(day >= monday for day in valid)
    current, longest = streak_lengths(valid, today, timedelta(days=1))
    weeks, best_weeks = streak_lengths({week_start(day) for day in valid}, monday, timedelta(weeks=1))
    return PracticeProgress(
        active_days=active,
        available_days=7 - today.weekday() - int(today in days),
        remaining_days=max(0, goal.weekly_days - active) if goal else None,
        percent=min(100, round(100 * active / goal.weekly_days)) if goal else None,
        practiced_today=today in days,
        current_streak=current,
        longest_streak=longest,
        next_monday=next_monday(today),
        current_week_streak=weeks,
        longest_week_streak=best_weeks,
        streak_start=max(valid) - timedelta(days=current - 1) if current else None,
    )


@dataclass(frozen=True, slots=True)
class PracticeSuggestion:
    question_id: str
    title: str | None
    reason: str
    retry_criterion: str | None
    repractice: RepracticeSource | None = None


class PracticeGoalService:
    def __init__(
        self, repository: AccountRepository, content: ContentRepository,
        owner_hash: Callable[[str], str] | None = None,
        badge_refresh: Callable[[str], None] | None = None,
    ) -> None:
        self._badge_refresh = badge_refresh
        self._owner_hash = owner_hash
        self._repository = repository
        self._content = content

    @staticmethod
    def profile_defaults(profile: CandidateProfile | None) -> PracticeGoal:
        """Seed form controls only. An existing profile is not a saved commitment."""
        target = profile.target_position.casefold() if profile else ""
        prefer_java = re.search(r"\bjava\b", target) and "python" not in target
        return PracticeGoal(
            track="java_backend" if prefer_java else "python_backend",
            level="intern" if profile and profile.career_stage == "intern" else "fresher",
            weekly_days=3,
        )

    def initial_selection(self, account_id: str) -> PracticeGoal:
        return self.profile_defaults(self._repository.get_candidate_profile(account_id))

    def suggest(
        self,
        goal: PracticeGoal,
        language: str,
        *,
        answered: set[str] | None = None,
        gaps: dict[str, CriterionId] | None = None,
        questions: tuple[Question, ...] | None = None,
    ) -> PracticeSuggestion | None:
        """Retry a confirmed gap first, then prefer an unseen, track-compatible question."""
        if questions is None:
            questions = self._content.list_approved_questions(
                role="backend_developer", level="intern_fresher", language=language
            )
        first = (
            "algo.c04.bisect_left_bounds" if goal.track == "java_backend"
            else "prog.c02.mutable_default_arg"
        )
        answered = answered or set()
        gaps = gaps or {}

        def priority(question: Question) -> tuple:
            slug = canonical_catalog_slug(question.id)
            return (
                slug not in gaps, slug in answered, slug != first,
                question.difficulty != "foundational", slug, -question.version,
            )

        for question in sorted(questions, key=priority):
            if question.language != language:
                continue
            if goal.track == "java_backend" and not is_java_transferable_question(question):
                continue
            source = self._content.get_source(question.source_id)
            rubric = self._content.get_rubric(question.rubric_ref)
            if source is None or source.license_status is not LicenseStatus.VERIFIED:
                continue
            if rubric is None or rubric.review.status is not ReviewStatus.APPROVED:
                continue
            slug = canonical_catalog_slug(question.id)
            card = get_card_copy(str(question.id), language)
            # Never substitute a different criterion when the language or rubric changed.
            focus = next((c.label for c in rubric.criteria if c.id == gaps.get(slug)), None)
            return PracticeSuggestion(
                question_id=str(question.id),
                title=card[0] if card else None,
                reason="retry" if slug in gaps else "practice" if answered else "first",
                retry_criterion=focus,
            )
        return None

    @staticmethod
    def validate(track: str, level: str, days: int) -> PracticeGoal:
        if (
            track not in ("python_backend", "java_backend")
            or level not in ("intern", "fresher")
            or type(days) is not int
            or not 1 <= days <= 7
        ):
            raise InvalidPracticeGoal("Invalid practice target")
        return PracticeGoal(track, level, days)

    def read(self, account_id: str, *, today: date | None = None) -> PracticeGoal | None:
        goal = self._repository.get_practice_goal(account_id)
        if goal and goal.pending_from and goal.pending_days is not None:
            if goal.pending_from <= (today or datetime.now(VIETNAM_TZ).date()):
                # Resolve on read: no timer, write or login on Monday is needed.
                return PracticeGoal(goal.track, goal.level, goal.pending_days)
        return goal

    def start_tracking_existing_goals(self) -> None:
        """Older records have no start date. Never infer targets for earlier weeks."""
        today = datetime.now(VIETNAM_TZ).date()
        for account_id in self._repository.untracked_goals():
            owner = self._owner_hash(account_id) if self._owner_hash else account_id
            self._repository.initialize_goal_history(account_id, owner, week_start(today))

    def save(
        self, account_id: str, track: str, level: str, days: int, *, today: date | None = None
    ) -> PracticeGoal:
        today = today or datetime.now(VIETNAM_TZ).date()
        goal = self.validate(track, level, days)
        current = self.read(account_id, today=today)
        # Selecting this week's count again cancels a pending frequency change.
        if current and current.weekly_days != days:
            goal = PracticeGoal(track, level, current.weekly_days, days, next_monday(today))
        owner = self._owner_hash(account_id) if self._owner_hash else account_id
        self._repository.save_practice_goal(account_id, goal, owner, week_start(today))
        if current is None and self._badge_refresh:
            self._badge_refresh(owner)
        return goal
