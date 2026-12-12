"""A student's practice target, separate from their current experience."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class PracticeGoal:
    track: str
    level: str
    weekly_days: int
    pending_days: int | None = None
    pending_from: date | None = None
