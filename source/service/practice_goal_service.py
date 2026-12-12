"""Weekly targets and practice days use the student's Vietnam calendar."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import re

from source.Model.candidate_profile import CandidateProfile
from source.Model.ids import CriterionId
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


def practice_progress(
    days: set[date], today: date, goal: PracticeGoal | None
) -> PracticeProgress:
    """A day counts once. A streak ending yesterday is still live until tonight."""
    monday = today - timedelta(days=today.weekday())
    active = run = longest = 0
    last = None
    for day in sorted(d for d in days if d <= today):
        run = run + 1 if last and (day - last).days == 1 else 1
        longest = max(longest, run)
        if day >= monday:
            active += 1
        last = day
    current = run if last and (today - last).days <= 1 else 0
    return PracticeProgress(
        active_days=active,
        available_days=7 - today.weekday() - int(today in days),
        remaining_days=max(0, goal.weekly_days - active) if goal else None,
        percent=min(100, round(100 * active / goal.weekly_days)) if goal else None,
        practiced_today=today in days,
        current_streak=current,
        longest_streak=longest,
        next_monday=next_monday(today),
    )


@dataclass(frozen=True, slots=True)
class PracticeSuggestion:
    question_id: str
    title: str | None
    reason: str
    retry_criterion: str | None


class PracticeGoalService:
    def __init__(self, repository: AccountRepository, content: ContentRepository) -> None:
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

    def save(
        self, account_id: str, track: str, level: str, days: int, *, today: date | None = None
    ) -> PracticeGoal:
        today = today or datetime.now(VIETNAM_TZ).date()
        goal = self.validate(track, level, days)
        current = self.read(account_id, today=today)
        # Selecting this week's count again cancels a pending frequency change.
        if current and current.weekly_days != days:
            goal = PracticeGoal(track, level, current.weekly_days, days, next_monday(today))
        self._repository.save_practice_goal(account_id, goal)
        return goal
