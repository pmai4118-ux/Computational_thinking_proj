"""Badge definitions shown in the learner achievement catalog."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from source.Model.ids import require_non_empty_id


@dataclass(frozen=True, slots=True)
class BadgeDefinition:
    """A reviewed badge title and earning condition."""

    id: str
    name_key: str
    criteria_key: str
    progress_target: int
    progress_unit_key: str
    milestone_keys: tuple[str, ...] = ()

    @property
    def targets(self) -> tuple[int, ...]:
        return BADGE_TARGETS[self.id]

    def award_key(self, level: int) -> str:
        """Keep existing identifiers and dates for the first award."""
        return self.id if level == 1 else f"{self.id}.tier-{level}"


@dataclass(frozen=True, slots=True)
class BadgeAward:
    """One permanent, owner-scoped badge award."""

    badge_id: str
    earned_at: datetime
    notification_pending: bool = False
    celebration_pending: bool = False

    def __post_init__(self) -> None:
        require_non_empty_id(self.badge_id, "BadgeAward.badge_id")
        if not isinstance(self.earned_at, datetime):
            raise TypeError("BadgeAward.earned_at must be a datetime.")


@dataclass(frozen=True, slots=True)
class BadgeMilestoneProgress:
    label_key: str
    completed: bool


@dataclass(frozen=True, slots=True)
class BadgeProgress:
    definition: BadgeDefinition
    progress: int
    target: int
    progress_unit_key: str
    earned_at: datetime | None
    milestones: tuple[BadgeMilestoneProgress, ...] = ()
    level: int = 0
    level_progress: int = 0
    level_target: int = 1
    level_dates: tuple[datetime | None, ...] = ()
    active_run: int | None = None

    @property
    def is_earned(self) -> bool:
        return self.earned_at is not None

    @property
    def current_progress(self) -> int:
        """A broken streak keeps its record but starts the next attempt at zero."""
        return self.active_run if self.active_run is not None else self.level_progress


@dataclass(frozen=True, slots=True)
class FeaturedBadge:
    """Highest earned tier of one title, with its immutable award key."""

    badge_id: str
    award_key: str
    level: int
    name_key: str
    tier_key: str


@dataclass(frozen=True, slots=True)
class BadgeCollection:
    badges: tuple[BadgeProgress, ...]
    earned_count: int
    pinned_badge: FeaturedBadge | None = None
    next_up: BadgeProgress | None = None

    @property
    def pinned_badge_id(self) -> str | None:
        return self.pinned_badge.badge_id if self.pinned_badge else None


BADGE_TARGETS: Final = {
    "daily-streak": (3, 7, 14, 30),
    "weekly-streak": (2, 4, 8, 16),
    "goal-weeks": (1, 4, 8, 16),
    "persistent-practice": (5, 15, 30, 100),
    "weekly-rhythm": (3, 4, 5, 7),
    "first-answer": (1, 10, 30, 100),
    "first-session": (1, 5, 15, 30),
    "first-evaluation": (1, 5, 15, 30),
    "question-explorer": (5, 15, 30, 50),
    "replay-explorer": (1, 5, 10, 20),
    "topic-explorer": (1, 2, 3, 4),
    "evidence-answer": (1, 5, 15, 30),
    "improved-revision": (1, 5, 15, 30),
    "rising-skill": (1, 2, 3, 4),
    "learning-milestone": (1,),
}


BADGE_CATALOG: Final[tuple[BadgeDefinition, ...]] = (
    BadgeDefinition("daily-streak", "badges.daily.name", "badges.daily.criteria", 3, "badges.unit.days"),
    BadgeDefinition("weekly-streak", "badges.week.name", "badges.week.criteria", 2, "badges.unit.weeks"),
    BadgeDefinition("goal-weeks", "badges.goal.name", "badges.goal.criteria", 1, "badges.unit.weeks"),
    BadgeDefinition("question-explorer", "badges.question.name", "badges.question.criteria", 5, "badges.unit.questions"),
    BadgeDefinition("replay-explorer", "badges.replay.name", "badges.replay.criteria", 1, "badges.unit.runs"),
    BadgeDefinition("first-answer", "badges.first_answer.name", "badges.first_answer.criteria", 1, "badges.unit.answers"),
    BadgeDefinition("first-evaluation", "badges.first_evaluation.name", "badges.first_evaluation.criteria", 1, "badges.unit.evaluations"),
    BadgeDefinition("first-session", "badges.first_session.name", "badges.first_session.criteria", 1, "badges.unit.sessions"),
    BadgeDefinition("weekly-rhythm", "badges.weekly_rhythm.name", "badges.weekly_rhythm.criteria", 3, "badges.unit.days"),
    BadgeDefinition("persistent-practice", "badges.persistent_practice.name", "badges.persistent_practice.criteria", 5, "badges.unit.days"),
    BadgeDefinition("evidence-answer", "badges.evidence_answer.name", "badges.evidence_answer.criteria", 1, "badges.unit.answers"),
    BadgeDefinition("improved-revision", "badges.improved_revision.name", "badges.improved_revision.criteria", 1, "badges.unit.originals"),
    BadgeDefinition("topic-explorer", "badges.topic_explorer.name", "badges.topic_explorer.criteria", 1, "badges.unit.categories"),
    BadgeDefinition("rising-skill", "badges.rising_skill.name", "badges.rising_skill.criteria", 1, "badges.unit.skills"),
    BadgeDefinition("learning-milestone", "badges.learning_milestone.name", "badges.learning_milestone.criteria", 1, "badges.unit.stages"),
)


__all__ = [
    "BADGE_CATALOG",
    "BadgeAward",
    "BadgeCollection",
    "BadgeDefinition",
    "BadgeMilestoneProgress",
    "BadgeProgress",
    "FeaturedBadge",
]
