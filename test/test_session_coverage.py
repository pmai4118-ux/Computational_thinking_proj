import json
from dataclasses import replace
from pathlib import Path

import pytest

from source.Model.ids import QuestionId, RubricId, SkillId, SourceId, VersionedRef
from source.Model.question import Question
from source.service.coverage import missing_coverage, missing_slot_coverage
from source.service.diagnostic_selection_service import SelectionSlotSpec

SEED_DIR = Path(__file__).resolve().parents[1] / "data" / "seed"


@pytest.fixture
def required_skills() -> dict[str, SkillId]:
    skills = json.loads((SEED_DIR / "skills.json").read_text(encoding="utf-8"))
    blueprints = json.loads((SEED_DIR / "session_blueprints.json").read_text(encoding="utf-8"))
    blueprint = next(
        b
        for b in blueprints
        if b["id"] == "blueprint.backend_intern_fresher.fixed_four" and b["language"] == "vi"
    )
    slots = blueprint["slots"]
    catalog_ids = {skill["id"] for skill in skills}
    assert len(catalog_ids) == len(skills)
    assert all(skill["label"].strip() and skill["description"].strip() for skill in skills)
    assert [slot["category"] for slot in slots] == [
        "programming_knowledge",
        "technical_case",
        "algorithm_explanation",
        "ai_code_review",
    ]
    assert all(slot["skill_id"] in catalog_ids and slot["eligible_criterion_types"] for slot in slots)
    assert (blueprint["role"], blueprint["level"], blueprint["language"]) == (
        "backend_developer",
        "intern_fresher",
        "vi",
    )
    assert blueprint["allowed_difficulties"] == ["foundational", "applied"]
    assert blueprint["on_missing_coverage"] == "error"
    return {slot["category"]: SkillId(slot["skill_id"]) for slot in slots}


def _inventory(required_skills: dict[str, SkillId], *, per_category: int = 1) -> list[Question]:
    items: list[Question] = []
    for copy_idx in range(per_category):
        for category, skill in required_skills.items():
            suffix = "" if copy_idx == 0 else f".{copy_idx + 1}"
            items.append(
                Question(
                    id=QuestionId(f"question.synthetic.{category}{suffix}"),
                    version=1,
                    category=category,
                    language="vi",
                    prompt="Câu tổng hợp",
                    skill_ids=(skill,),
                    rubric_ref=VersionedRef(RubricId("rubric.synthetic"), 1),
                    source_id=SourceId("source.synthetic"),
                )
            )
    return items


def test_complete_inventory_covers_all_slots(required_skills: dict[str, SkillId]) -> None:
    assert missing_coverage(required_skills, _inventory(required_skills)) == {}


def test_empty_inventory_reports_every_slot(required_skills: dict[str, SkillId]) -> None:
    assert missing_coverage(required_skills, []) == required_skills


def test_question_with_wrong_skill_leaves_slot_uncovered(required_skills: dict[str, SkillId]) -> None:
    questions = _inventory(required_skills)
    first = questions[0]
    questions[0] = replace(first, skill_ids=questions[1].skill_ids)
    assert missing_coverage(required_skills, questions) == {first.category: required_skills[first.category]}


def test_two_revisions_of_one_id_cannot_fill_two_slots(required_skills: dict[str, SkillId]) -> None:
    questions = _inventory(required_skills)
    last = questions[-1]
    questions[-1] = replace(last, id=questions[0].id, version=2)
    assert missing_coverage(required_skills, questions) == {last.category: required_skills[last.category]}


def test_multi_slot_blueprints_and_kuhn_bipartite_matching(
    required_skills: dict[str, SkillId],
) -> None:
    blueprints = {
        b["id"]: b
        for b in json.loads((SEED_DIR / "session_blueprints.json").read_text(encoding="utf-8"))
    }
    assert len(blueprints["blueprint.backend_intern_fresher.standard_six"]["slots"]) == 6
    assert len(blueprints["blueprint.backend_intern_fresher.standard_six.en"]["slots"]) == 6
    assert len(blueprints["blueprint.backend_intern_fresher.deep_seven"]["slots"]) == 7
    assert len(blueprints["blueprint.backend_intern_fresher.deep_seven.en"]["slots"]) == 7
    assert len(blueprints["blueprint.backend_intern_fresher.diagnostic_v1"]["slots"]) == 6
    assert len(blueprints["blueprint.backend_intern_fresher.diagnostic_v1.en"]["slots"]) == 6

    six_slots = blueprints["blueprint.backend_intern_fresher.standard_six"]["slots"]
    # Only 1 question per category (4 total) cannot cover a 6-slot blueprint!
    uncovered_with_four = missing_slot_coverage(six_slots, _inventory(required_skills, per_category=1))
    assert len(uncovered_with_four) == 2

    # 2 questions per category (8 total) covers both 6-slot and 7-slot blueprints.
    eight_questions = _inventory(required_skills, per_category=2)
    assert missing_slot_coverage(six_slots, eight_questions) == ()
    assert (
        missing_slot_coverage(
            blueprints["blueprint.backend_intern_fresher.deep_seven"]["slots"],
            eight_questions,
        )
        == ()
    )

    # Kuhn augmenting-path re-assignment: slot 0 accepts {prog, algo}, slot 1 requires {prog}.
    # Question 0 is prog, Question 1 is algo. Naive greedy would consume prog on slot 0 and
    # strand slot 1; Kuhn re-routes slot 0 to algo so both slots match!
    prog_skill = required_skills["programming_knowledge"]
    algo_skill = required_skills["algorithm_explanation"]
    flexible_first = SelectionSlotSpec(
        slot_id="flex",
        category="programming_knowledge",
        skill_id=prog_skill,
        allowed_categories=("programming_knowledge", "algorithm_explanation"),
        allowed_skill_ids=(prog_skill, algo_skill),
    )
    strict_second = SelectionSlotSpec(
        slot_id="strict",
        category="programming_knowledge",
        skill_id=prog_skill,
    )
    two_pool = [
        q
        for q in _inventory(required_skills, per_category=1)
        if q.category in {"programming_knowledge", "algorithm_explanation"}
    ]
    assert missing_slot_coverage((flexible_first, strict_second), two_pool) == ()
