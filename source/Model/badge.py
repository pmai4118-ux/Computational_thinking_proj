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


@dataclass(frozen=True, slots=True)
class BadgeAward:
    """One permanent, owner-scoped badge award."""

    badge_id: str
    earned_at: datetime
    comparison: dict | None = None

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
    comparison_url: str | None = None

    @property
    def is_earned(self) -> bool:
        return self.earned_at is not None


@dataclass(frozen=True, slots=True)
class BadgeCollection:
    badges: tuple[BadgeProgress, ...]
    earned_count: int
    legacy: tuple[BadgeProgress, ...] = ()


BADGE_CATALOG: Final[tuple[BadgeDefinition, ...]] = (
    BadgeDefinition("first-answer", "badges.first_answer.name", "badges.first_answer.criteria", 1, "badges.unit.answers"),
    BadgeDefinition("first-evaluation", "badges.first_evaluation.name", "badges.first_evaluation.criteria", 1, "badges.unit.evaluations"),
    BadgeDefinition("first-session", "badges.first_session.name", "badges.first_session.criteria", 1, "badges.unit.sessions"),
    BadgeDefinition("weekly-rhythm", "badges.weekly_rhythm.name", "badges.weekly_rhythm.criteria", 3, "badges.unit.days"),
    BadgeDefinition("persistent-practice", "badges.persistent_practice.name", "badges.persistent_practice.criteria", 7, "badges.unit.days"),
    BadgeDefinition("evidence-answer", "badges.evidence_answer.name", "badges.evidence_answer.criteria", 1, "badges.unit.answers"),
    BadgeDefinition("improved-revision", "badges.improved_revision.name", "badges.improved_revision.criteria", 1, "badges.unit.revisions"),
    BadgeDefinition("topic-explorer", "badges.topic_explorer.name", "badges.topic_explorer.criteria", 3, "badges.unit.categories"),
    BadgeDefinition(
        "rising-skill", "badges.rising_skill.name", "badges.rising_skill.criteria",
        2, "badges.unit.milestones",
        ("badges.rising_skill.milestone_evaluations", "badges.rising_skill.milestone_improvement"),
    ),
    BadgeDefinition("learning-milestone", "badges.learning_milestone.name", "badges.learning_milestone.criteria", 1, "badges.unit.stages"),
)


__all__ = [
    "BADGE_CATALOG",
    "BadgeAward",
    "BadgeCollection",
    "BadgeDefinition",
    "BadgeMilestoneProgress",
    "BadgeProgress",
]
