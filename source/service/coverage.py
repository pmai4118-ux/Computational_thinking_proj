"""Check multi-slot and category session coverage via Kuhn bipartite matching."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, TypeVar

from source.Model.ids import QuestionId, SkillId
from source.Model.question import Question

SlotT = TypeVar("SlotT")


def _slot_allowed_categories(slot: Any) -> tuple[str, ...]:
    if isinstance(slot, Mapping):
        allowed = slot.get("allowed_categories")
        if allowed:
            return tuple(str(c) for c in allowed)
        return (str(slot["category"]),)
    allowed = getattr(slot, "allowed_categories", None)
    if allowed:
        return tuple(str(c) for c in allowed)
    return (str(getattr(slot, "category")),)


def _slot_required_skills(slot: Any) -> tuple[SkillId, ...]:
    if isinstance(slot, Mapping):
        allowed = slot.get("allowed_skill_ids")
        if allowed:
            return tuple(SkillId(str(s)) for s in allowed)
        return (SkillId(str(slot["skill_id"])),)
    allowed = getattr(slot, "allowed_skill_ids", None)
    if allowed:
        return tuple(SkillId(str(s)) for s in allowed)
    return (SkillId(str(getattr(slot, "skill_id"))),)


def slot_accepts_question(slot: Any, question: Question) -> bool:
    """Return True when `question` satisfies `slot`'s category and skill constraints."""
    categories = _slot_allowed_categories(slot)
    if question.category not in categories:
        return False
    required_skills = _slot_required_skills(slot)
    return any(skill_id in question.skill_ids for skill_id in required_skills)


def missing_slot_coverage(
    slots: Sequence[SlotT],
    eligible_questions: Iterable[Question],
) -> tuple[SlotT, ...]:
    """Return slots that cannot be simultaneously filled by distinct `QuestionId`s.

    Uses Kuhn's augmenting-path bipartite matching on `(slots, unique_questions)` so
    6-7 slots spanning 4 categories never overwrite each other in a `dict[category]`,
    and flexible multi-category slots route around narrower single-category slots.
    """
    if not slots:
        return ()

    unique_questions: list[Question] = []
    seen_ids: set[QuestionId] = set()
    for question in eligible_questions:
        if question.id in seen_ids:
            continue
        seen_ids.add(question.id)
        unique_questions.append(question)

    slot_count = len(slots)
    question_count = len(unique_questions)
    adjacency: list[list[int]] = [
        [
            q_idx
            for q_idx, question in enumerate(unique_questions)
            if slot_accepts_question(slot, question)
        ]
        for slot in slots
    ]

    matched_slot_for_question: list[int] = [-1] * question_count
    unmatched_slots: list[SlotT] = []

    for slot_idx in range(slot_count):
        visited_questions = [False] * question_count

        def _try_augment(u_slot: int) -> bool:
            for q_idx in adjacency[u_slot]:
                if visited_questions[q_idx]:
                    continue
                visited_questions[q_idx] = True
                prev_slot = matched_slot_for_question[q_idx]
                if prev_slot == -1 or _try_augment(prev_slot):
                    matched_slot_for_question[q_idx] = u_slot
                    return True
            return False

        if not _try_augment(slot_idx):
            unmatched_slots.append(slots[slot_idx])

    return tuple(unmatched_slots)


def missing_coverage(
    required_skills: Mapping[str, SkillId],
    eligible_questions: Iterable[Question],
) -> dict[str, SkillId]:
    """Return uncovered categories and skills for a one-question-per-category blueprint.

    Preserved for backward compatibility with 4-slot category-keyed callers; internally
    delegates to `missing_slot_coverage` so distinct `QuestionId` matching is enforced.
    """
    slot_dicts = [
        {"category": category, "skill_id": skill_id}
        for category, skill_id in required_skills.items()
    ]
    uncovered = missing_slot_coverage(slot_dicts, eligible_questions)
    return {item["category"]: item["skill_id"] for item in uncovered}


__all__ = [
    "missing_coverage",
    "missing_slot_coverage",
    "slot_accepts_question",
]
