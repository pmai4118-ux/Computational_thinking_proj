"""Versioned link catalog, explicit learning-plan inputs, and persistence records; no grading models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CatalogRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LearningResource(CatalogRecord):
    id: str
    title: str
    url: str
    provider: str
    kind: str
    access: Literal["free_reading"]
    language: str
    edition: str
    publication_date: str | None
    updated_date: str | None = None
    alternative_url: str | None = None
    verified_at: str
    verification_note: str
    rights_note: str

    @field_validator("url")
    @classmethod
    def public_https_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Resource URL must be a public HTTPS link without credentials.")
        return value

    @field_validator("alternative_url")
    @classmethod
    def alternative_https_url(cls, value: str | None) -> str | None:
        return cls.public_https_url(value) if value is not None else None


class CourseReference(CatalogRecord):
    id: str
    title: str
    provider: str
    url: str
    access: str
    edition: str
    notes: str
    java_specific: bool = False
    verified_at: str
    rights_note: str

    @field_validator("url")
    @classmethod
    def public_https_url(cls, value: str) -> str:
        return LearningResource.public_https_url(value)


class ReadingUnit(CatalogRecord):
    id: str
    title: str
    reading_ids: tuple[str, ...] = Field(min_length=1)


class LearningPractice(CatalogRecord):
    id: str
    title: str
    kind: Literal[
        "guided_source",
        "public_reading_exercises",
        "official_assignment",
        "project_original",
    ]
    resource_ids: tuple[str, ...] = Field(min_length=1)
    instructions: str
    environment: Literal["local"]
    cost_note: str


class LearningLesson(CatalogRecord):
    id: str
    title: str
    phase: str
    prerequisite_ids: tuple[str, ...]
    skill_ids: tuple[str, ...] = Field(min_length=1)
    optional: bool
    estimated_minutes: int = Field(gt=0, strict=True)
    duration_basis: str
    review_status: Literal["curated_single_researcher"]
    course_ids: tuple[str, ...] = Field(min_length=1)
    units: tuple[ReadingUnit, ...] = Field(min_length=3)
    practices: tuple[LearningPractice, ...] = Field(min_length=2)
    completion_note: str


class ProfileBridge(CatalogRecord):
    source_skill_id: str
    target_lesson_ids: tuple[str, ...]
    note: str
    criterion_type_map: dict[str, tuple[str, ...]] = Field(default_factory=dict)


class LearningCatalog(CatalogRecord):
    schema_version: Literal["java-roadmap/1.0", "python-roadmap/1.0"]
    version: str
    title: str
    researched_at: str
    date_policy: str
    scope_note: str
    review_note: str
    compatibility_note: str
    resources: tuple[LearningResource, ...]
    courses: tuple[CourseReference, ...]
    lessons: tuple[LearningLesson, ...]
    tracks: dict[str, tuple[str, ...]]
    profile_bridges: tuple[ProfileBridge, ...]
    topic_bridges: dict[str, tuple[str, ...]] = Field(default_factory=dict)


class LearningPlanInputs(CatalogRecord):
    technology: Literal["java", "python"] | None = None
    track: Literal["foundation", "backend", "advanced"] = "backend"
    mode: Literal["full_track", "confirmed_gaps", "personalized", "jd_targeted"] = "full_track"
    hours_per_week: int = Field(default=8, ge=1, le=168, strict=True)
    daily_study_minutes: int | None = Field(default=None, ge=30, le=480, strict=True)
    study_days_per_week: int | None = Field(default=None, ge=1, le=7, strict=True)
    weeks: int = Field(default=12, ge=1, le=52, strict=True)
    completed_lesson_ids: tuple[str, ...] = Field(default=(), max_length=100)
    target_lesson_ids: tuple[str, ...] = Field(default=(), max_length=100)
    jd_analysis_id: str | None = Field(default=None, max_length=128)
    target_deadline_date: date | None = None
    reference_date: date | None = None
    use_profile: bool = True
    confirm_goal: bool = False

    @model_validator(mode="after")
    def unique_lessons(self) -> LearningPlanInputs:
        if (self.daily_study_minutes is None) != (self.study_days_per_week is None):
            raise ValueError("Cần chọn cả giờ học/ngày và số ngày học/tuần.")
        if self.daily_study_minutes is not None:
            from math import ceil
            object.__setattr__(self, "hours_per_week", ceil(self.daily_study_minutes * self.study_days_per_week / 60))
        for values in (self.completed_lesson_ids, self.target_lesson_ids):
            if len(set(values)) != len(values):
                raise ValueError("Lesson IDs must not be repeated.")
        return self


class LearningPlanRequest(LearningPlanInputs):
    @model_validator(mode="after")
    def confirmed(self) -> LearningPlanRequest:
        if not self.confirm_goal:
            raise ValueError(
                "Hãy xác nhận mục tiêu, quỹ thời gian và các bài tự đánh dấu trước khi tạo lộ trình."
            )
        return self


@dataclass(frozen=True, slots=True)
class FeasibilityReport:
    """Deterministic study-duration and deadline feasibility report powering Figma D10 / S9."""

    available_minutes: int
    remaining_estimated_minutes: int
    shortfall_minutes: int
    status: Literal["feasible", "tight_defer_optional", "infeasible"]
    s9_title: str
    s9_message: str
    goal_chip_label: str
    target_deadline_date: str | None = None
    required_hours_per_week: int | None = None
    minimum_weeks_at_current_pace: int | None = None
    deferred_stage_numbers: tuple[int, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "available_minutes": self.available_minutes,
            "remaining_estimated_minutes": self.remaining_estimated_minutes,
            "shortfall_minutes": self.shortfall_minutes,
            "status": self.status,
            "s9_title": self.s9_title,
            "s9_message": self.s9_message,
            "goal_chip_label": self.goal_chip_label,
            "target_deadline_date": self.target_deadline_date,
            "required_hours_per_week": self.required_hours_per_week,
            "minimum_weeks_at_current_pace": self.minimum_weeks_at_current_pace,
            "deferred_stage_numbers": list(self.deferred_stage_numbers),
        }


@dataclass(frozen=True, slots=True)
class DailyTaskItem:
    """One actionable item in D10's 3-item daily checklist (ReadingUnit, Exercise, Bank Question)."""

    item_key: str
    kind: Literal["reading", "exercise", "practice_question"]
    title: str
    lesson_id: str
    stage_number: int
    badge_label: str
    estimated_minutes: int
    completed: bool
    action_url: str
    source_provider: str | None = None
    rights_note: str | None = None
    source_id: str | None = None
    exercise_id: str | None = None
    question_id: str | None = None
    question_version: int | None = None
    prerequisite_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_key": self.item_key,
            "kind": self.kind,
            "title": self.title,
            "lesson_id": self.lesson_id,
            "stage_number": self.stage_number,
            "badge_label": self.badge_label,
            "estimated_minutes": self.estimated_minutes,
            "completed": self.completed,
            "action_url": self.action_url,
            "source_provider": self.source_provider,
            "rights_note": self.rights_note,
            "source_id": self.source_id,
            "exercise_id": self.exercise_id,
            "question_id": self.question_id,
            "question_version": self.question_version,
            "prerequisite_ids": list(self.prerequisite_ids),
        }


@dataclass(frozen=True, slots=True)
class SavedLearningPlanRecord:
    """Owner-scoped active or historical learning plan stored in learning_plans."""

    id: str
    owner_token_hash: str
    language: Literal["python", "java"]
    catalog_version: str
    jd_analysis_id: str | None
    request_payload: dict[str, Any]
    plan_payload: dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class LearningProgressItem:
    """One self-reported completed item key stored in learning_progress."""

    owner_token_hash: str
    language: Literal["python", "java"]
    catalog_version: str
    item_key: str
    completed_at: datetime


__all__ = [
    "CatalogRecord",
    "CourseReference",
    "DailyTaskItem",
    "FeasibilityReport",
    "LearningCatalog",
    "LearningLesson",
    "LearningPlanInputs",
    "LearningPlanRequest",
    "LearningPractice",
    "LearningProgressItem",
    "LearningResource",
    "ProfileBridge",
    "ReadingUnit",
    "SavedLearningPlanRecord",
]
