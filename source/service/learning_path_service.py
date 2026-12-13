"""5-stage catalog validation, 3-source priority P(l), daily tasks, and S9 deadline feasibility."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import re
from typing import Any, Callable, Iterable, Literal, Mapping, Sequence

from source.Model.competency_profile import CompetencyProfileEntry, CompetencyState
from source.Model.decision_replay import BlindSpotKind, ReplayBlindSpotTag
from source.Model.learning_path import (
    DailyTaskItem,
    FeasibilityReport,
    LearningCatalog,
    LearningLesson,
    LearningPlanRequest,
)
from source.Model.repositories.interfaces import (
    ContentRepository,
    DecisionReplayRepository,
    EvaluationRepository,
)
from source.Model.repositories.learning_path_repository import LearningPathRepository
from source.service.decision_replay_service import derive_replay_blind_spots

ROOT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
CATALOG_PATH = ROOT_DATA_DIR / "learning/java_backend_v1.json"
PYTHON_CATALOG_PATH = ROOT_DATA_DIR / "learning/python_backend_v1.json"
SEED_EXERCISES_PATH = ROOT_DATA_DIR / "seed/exercises.json"
SEED_QUESTIONS_DIR = ROOT_DATA_DIR / "seed/questions"

_VN_TZ = timezone(timedelta(hours=7))

_SKILL_LABELS_VI: dict[str, str] = {
    "skill.programming.code_semantics": "Ngữ nghĩa mã nguồn và hợp đồng hàm",
    "skill.backend.data_consistency": "Toàn vẹn dữ liệu và giao dịch Backend",
    "skill.algorithms.correctness_and_complexity": "Tính đúng đắn và độ phức tạp thuật toán",
    "skill.engineering.code_review_and_verification": "Phản biện mã nguồn, bảo mật và kiểm thử",
}

_CRITERION_TYPE_LABELS_VI: dict[str, str] = {
    "behavior_explanation": "Giải thích hành vi thực thi",
    "contract_preservation": "Bảo toàn hợp đồng đầu vào và đầu ra",
    "failure_analysis": "Phân tích nguyên nhân lỗi và tranh chấp",
    "invariant_preservation": "Bảo toàn bất biến dữ liệu",
    "correctness_argument": "Lập luận tính đúng đắn",
    "complexity_analysis": "Phân tích độ phức tạp",
    "test_design": "Thiết kế kịch bản kiểm thử",
}

_PYTHON_ONLY_QUESTION_CUES = (
    "gil",
    "asyncio",
    "mutable_default",
    "decorator",
    "cpython",
    "generator",
    "comprehension",
    "legb",
    "dunder",
    "__init__",
    "pydantic",
)


_CATALOG_TITLE_VI_OVERRIDES: dict[str, str] = {
    "OOP, Dunder Methods, Type Hints & Pydantic Validation": "OOP, phương thức Dunder, Type Hints và xác thực Pydantic",
    "OOP, dunder methods, type hints and Pydantic validation": "OOP, phương thức Dunder, Type Hints và xác thực Pydantic",
    "Blog 2026: Optimizations in Spring MVC": "Bài viết 2026: Các tối ưu trong Spring MVC",
    "2026 blog: Optimizations in Spring MVC": "Bài viết 2026: Các tối ưu trong Spring MVC",
    "Java OpenTelemetry example": "Ví dụ Java OpenTelemetry",
}


def _normalize_catalog_title_vi(text: str) -> str:
    return _CATALOG_TITLE_VI_OVERRIDES.get(text, text)


def _sanitize_vi(text: str) -> str:
    if not text:
        return text
    cleaned = text.replace("\u2194", " và ").replace("\u2192", " sang ")
    cleaned = cleaned.replace("->", " sang ")
    return " ".join(cleaned.split())


def _format_hours(minutes: int) -> str:
    if minutes <= 0:
        return "0"
    hours = minutes / 60.0
    rounded = round(hours, 1)
    if rounded.is_integer():
        return str(int(rounded))
    return f"{rounded:.1f}"


@dataclass(frozen=True, slots=True)
class _SeedExerciseLite:
    id: str
    title: str
    related_skill_ids: tuple[str, ...]
    prerequisite_ids: tuple[str, ...]
    estimated_duration_minutes: int
    source_id: str


@dataclass(frozen=True, slots=True)
class _SeedQuestionLite:
    id: str
    version: int
    category: str
    language: str
    prompt: str
    skill_ids: tuple[str, ...]
    source_id: str


_SEED_CACHE: tuple[tuple[_SeedExerciseLite, ...], tuple[_SeedQuestionLite, ...]] | None = None


def _load_seed_bank_fallback() -> tuple[tuple[_SeedExerciseLite, ...], tuple[_SeedQuestionLite, ...]]:
    global _SEED_CACHE
    if _SEED_CACHE is not None:
        return _SEED_CACHE

    exercises: list[_SeedExerciseLite] = []
    if SEED_EXERCISES_PATH.exists():
        raw_ex = json.loads(SEED_EXERCISES_PATH.read_text(encoding="utf-8"))
        for item in raw_ex:
            if item.get("example_only") or item.get("review", {}).get("status") != "approved":
                continue
            exercises.append(
                _SeedExerciseLite(
                    id=str(item["id"]),
                    title=_sanitize_vi(str(item["title"])),
                    related_skill_ids=tuple(str(s) for s in item.get("related_skill_ids", ())),
                    prerequisite_ids=tuple(str(p) for p in item.get("prerequisite_ids", ())),
                    estimated_duration_minutes=int(item.get("estimated_duration_minutes") or 25),
                    source_id=str(item.get("source_id", "")),
                )
            )
    exercises.sort(key=lambda e: e.id)

    questions: list[_SeedQuestionLite] = []
    if SEED_QUESTIONS_DIR.exists():
        for qfile in sorted(SEED_QUESTIONS_DIR.glob("*.json")):
            raw_qs = json.loads(qfile.read_text(encoding="utf-8"))
            for q in raw_qs:
                if q.get("example_only") or q.get("review", {}).get("status") != "approved":
                    continue
                questions.append(
                    _SeedQuestionLite(
                        id=str(q["id"]),
                        version=int(q.get("version", 1)),
                        category=str(q.get("category", "")),
                        language=str(q.get("language", "vi")),
                        prompt=_sanitize_vi(str(q.get("prompt", ""))),
                        skill_ids=tuple(str(s) for s in q.get("skill_ids", ())),
                        source_id=str(q.get("source_id", "")),
                    )
                )
    questions.sort(key=lambda q: q.id)
    _SEED_CACHE = (tuple(exercises), tuple(questions))
    return _SEED_CACHE


def _apportion_minutes(total_minutes: int, weights: Sequence[float]) -> tuple[int, ...]:
    """Deterministically partition `total_minutes` across `weights` with zero rounding drift."""
    if not weights or total_minutes <= 0:
        return tuple(0 for _ in weights)
    safe_weights = [max(0.01, float(w)) for w in weights]
    weight_sum = sum(safe_weights)
    exact = [(total_minutes * w) / weight_sum for w in safe_weights]
    floors = [int(math.floor(val)) for val in exact]
    remainder = total_minutes - sum(floors)
    ranked_indices = sorted(
        range(len(weights)),
        key=lambda idx: (-(exact[idx] - floors[idx]), idx),
    )
    for idx in ranked_indices[:remainder]:
        floors[idx] += 1
    return tuple(floors)


_PRACTICE_KIND_WEIGHTS: dict[str, float] = {
    "official_assignment": 1.30,
    "guided_source": 1.20,
    "project_original": 1.00,
    "public_reading_exercises": 0.85,
}


def decompose_lesson_base_minutes(lesson: LearningLesson) -> dict[str, Any]:
    """Decompose `lesson.estimated_minutes` into exact ReadingUnit + Practice + Verification buckets."""
    base_total = int(lesson.estimated_minutes)
    verify_base = 15 if base_total >= 60 else max(5, base_total // 6)
    content_pool = max(0, base_total - verify_base)
    reading_pool = int(round(content_pool * 0.35))
    practice_pool = content_pool - reading_pool

    unit_weights = [float(max(1, len(u.reading_ids))) for u in lesson.units]
    unit_alloc = _apportion_minutes(reading_pool, unit_weights)
    unit_minutes = {u.id: mins for u, mins in zip(lesson.units, unit_alloc)}

    practice_weights = [
        _PRACTICE_KIND_WEIGHTS.get(p.kind, 1.0) for p in lesson.practices
    ]
    practice_alloc = _apportion_minutes(practice_pool, practice_weights)
    practice_minutes = {p.id: mins for p, mins in zip(lesson.practices, practice_alloc)}

    return {
        "catalog_base_minutes": base_total,
        "reading_base_minutes": reading_pool,
        "practice_base_minutes": practice_pool,
        "verification_base_minutes": verify_base,
        "unit_minutes": unit_minutes,
        "practice_minutes": practice_minutes,
    }


def _round_to_5_minutes(value: float, *, minimum: int = 15) -> int:
    if value <= 0:
        return 0
    rounded = int(5 * round(value / 5.0))
    return max(minimum, rounded)


def _canonical_skills_for_lesson(lesson: LearningLesson, *, is_python: bool) -> tuple[str, ...]:
    if is_python:
        return lesson.skill_ids
    lid = lesson.id
    if lid in ("JB05", "JB06"):
        return ("skill.algorithms.correctness_and_complexity",)
    if lid in ("JB10", "JB11", "JB14", "JB15", "JB18", "JB19", "JB20"):
        return ("skill.backend.data_consistency",)
    if lid in ("JB07", "JB13", "JB16", "JB17", "JB21", "JB22", "JB23"):
        return ("skill.engineering.code_review_and_verification",)
    return (
        "skill.algorithms.correctness_and_complexity",
        "skill.engineering.code_review_and_verification",
    )


class LearningPathService:
    """Deterministic 5-stage Learning Path planner combining Rubric, JD, and Decision Replay signals."""

    def __init__(
        self,
        catalog_path: Path = CATALOG_PATH,
        *,
        catalog: LearningCatalog | None = None,
        python_catalog_path: Path = PYTHON_CATALOG_PATH,
        content_repo: ContentRepository | None = None,
        replay_repo: DecisionReplayRepository | None = None,
        evaluation_repo: EvaluationRepository | None = None,
        learning_path_repo: LearningPathRepository | None = None,
        jd_seed_resolver: Callable[[str, str], dict[str, Any] | None] | None = None,
    ) -> None:
        self.catalog = catalog or LearningCatalog.model_validate_json(
            catalog_path.read_text(encoding="utf-8")
        )
        self.lessons = {lesson.id: lesson for lesson in self.catalog.lessons}
        self.content_repo = content_repo
        self.replay_repo = replay_repo
        self.evaluation_repo = evaluation_repo
        self.learning_path_repo = learning_path_repo
        self.jd_seed_resolver = jd_seed_resolver
        self.validate()

        self.python_catalog = (
            LearningCatalog.model_validate_json(python_catalog_path.read_text(encoding="utf-8"))
            if python_catalog_path.exists()
            else self.catalog
        )
        self.python_lessons = {lesson.id: lesson for lesson in self.python_catalog.lessons}
        if python_catalog_path.exists() and python_catalog_path != catalog_path:
            self._validate_catalog(self.python_catalog)

    def attach_dependencies(
        self,
        *,
        content_repo: ContentRepository | None = None,
        replay_repo: DecisionReplayRepository | None = None,
        evaluation_repo: EvaluationRepository | None = None,
        learning_path_repo: LearningPathRepository | None = None,
        jd_seed_resolver: Callable[[str, str], dict[str, Any] | None] | None = None,
    ) -> None:
        if content_repo is not None:
            self.content_repo = content_repo
        if replay_repo is not None:
            self.replay_repo = replay_repo
        if evaluation_repo is not None:
            self.evaluation_repo = evaluation_repo
        if learning_path_repo is not None:
            self.learning_path_repo = learning_path_repo
        if jd_seed_resolver is not None:
            self.jd_seed_resolver = jd_seed_resolver

    def _validate_catalog(self, cat: LearningCatalog) -> None:
        def unique(values: Iterable[str], label: str) -> set[str]:
            materialized = list(values)
            if len(materialized) != len(set(materialized)):
                raise ValueError(f"Duplicate {label} ID")
            return set(materialized)

        lessons = unique((x.id for x in cat.lessons), "lesson")
        resources = unique((x.id for x in cat.resources), "resource")
        courses = unique((x.id for x in cat.courses), "course")
        unique((u.id for l in cat.lessons for u in l.units), "unit")
        unique((p.id for l in cat.lessons for p in l.practices), "practice")
        for lesson in cat.lessons:
            if not set(lesson.prerequisite_ids) <= lessons:
                raise ValueError(f"Unknown prerequisite for {lesson.id}")
            if not set(lesson.course_ids) <= courses:
                raise ValueError(f"Unknown course for {lesson.id}")
            linked = {r for u in lesson.units for r in u.reading_ids} | {
                r for p in lesson.practices for r in p.resource_ids
            }
            if not linked <= resources:
                raise ValueError(f"Unknown resource for {lesson.id}")
        for ids in cat.tracks.values():
            if not set(ids) <= lessons:
                raise ValueError("Track references unknown lesson")
        for bridge in cat.profile_bridges:
            if not set(bridge.target_lesson_ids) <= lessons:
                raise ValueError("Profile bridge references unknown lesson")
            for mapped_ids in bridge.criterion_type_map.values():
                if not set(mapped_ids) <= lessons:
                    raise ValueError("Profile bridge criterion_type_map references unknown lesson")
        for topic_ids in cat.topic_bridges.values():
            if not set(topic_ids) <= lessons:
                raise ValueError("Topic bridge references unknown lesson")
        temp_lessons = {l.id: l for l in cat.lessons}
        self._ordered(set(temp_lessons), {}, temp_lessons)

    def get_catalog(self, language: str | None = None) -> LearningCatalog:
        if language and language.lower() in ("python", "python_backend", "py"):
            return self.python_catalog
        return self.catalog

    def validate(self) -> None:
        self._validate_catalog(self.catalog)

    def _ordered(
        self,
        wanted: set[str],
        priorities: Mapping[str, float],
        lessons_map: Mapping[str, LearningLesson] | None = None,
    ) -> list[str]:
        """Kahn topological sort preserving prerequisites for both Python and Java catalogs."""
        if not wanted:
            return []
        if lessons_map is None:
            if all(lid in self.python_lessons for lid in wanted) and not all(
                lid in self.lessons for lid in wanted
            ):
                lessons_map = self.python_lessons
            else:
                lessons_map = self.lessons

        in_degree: dict[str, int] = {}
        dependents: dict[str, list[str]] = defaultdict(list)
        for lid in wanted:
            if lid not in lessons_map:
                raise ValueError(f"Lesson ID không tồn tại: {lid}")
            deps = set(lessons_map[lid].prerequisite_ids) & wanted
            in_degree[lid] = len(deps)
            for dep in deps:
                dependents[dep].append(lid)

        ready: set[str] = {lid for lid, deg in in_degree.items() if deg == 0}
        ordered: list[str] = []
        while ready:
            current = min(ready, key=lambda lid: (-priorities.get(lid, 0.0), lid))
            ready.remove(current)
            ordered.append(current)
            for child in dependents.get(current, ()):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    ready.add(child)

        if len(ordered) != len(wanted):
            raise ValueError("Prerequisite graph contains a cycle")
        return ordered

    @staticmethod
    def catalog_phases(cat: LearningCatalog) -> list[str]:
        phases: list[str] = []
        for lesson in cat.lessons:
            if lesson.phase not in phases:
                phases.append(lesson.phase)
        return phases

    def _collect_owner_replay_blind_spots(
        self, owner_token_hash: str
    ) -> tuple[ReplayBlindSpotTag, ...]:
        if not owner_token_hash or self.replay_repo is None:
            return ()
        tags: list[ReplayBlindSpotTag] = []
        seen: set[tuple[str, str]] = set()
        for run in self.replay_repo.list_replay_runs_by_owner(owner_token_hash):
            if run.linked_answer_ref is None or run.generation_status != "ready":
                continue
            run_tags = run.blind_spots
            if not run_tags:
                evaluation = (
                    self.evaluation_repo.get_latest_evaluation_for_answer(run.linked_answer_ref)
                    if self.evaluation_repo is not None
                    else None
                )
                question = None
                if self.content_repo is not None:
                    from source.Model.ids import VersionedRef

                    question = self.content_repo.get_question(
                        VersionedRef(run.question_id, run.question_version)
                    )
                run_tags = derive_replay_blind_spots(
                    question_id=run.question_id,
                    nodes=run.nodes,
                    question=question,
                    answer_text=None,
                    evaluation=evaluation,
                    linked_answer_present=True,
                )
            for tag in run_tags:
                key = (str(tag.question_id), str(tag.code.value))
                if key not in seen:
                    seen.add(key)
                    tags.append(tag)
        return tuple(tags)

    def _load_exercises_and_questions(
        self,
    ) -> tuple[tuple[_SeedExerciseLite, ...], tuple[_SeedQuestionLite, ...]]:
        if self.content_repo is not None:
            try:
                raw_ex = self.content_repo.list_approved_exercises()
                ex_list = tuple(
                    sorted(
                        (
                            _SeedExerciseLite(
                                id=str(ex.id),
                                title=_sanitize_vi(ex.title),
                                related_skill_ids=tuple(str(s) for s in ex.related_skill_ids),
                                prerequisite_ids=tuple(str(p) for p in ex.prerequisite_ids),
                                estimated_duration_minutes=int(
                                    ex.estimated_duration_minutes or 25
                                ),
                                source_id=str(ex.source_id),
                            )
                            for ex in raw_ex
                        ),
                        key=lambda item: item.id,
                    )
                )
                raw_qs = self.content_repo.list_approved_questions(
                    role="backend_developer",
                    level="intern_fresher",
                    language="vi",
                )
                q_list = tuple(
                    sorted(
                        (
                            _SeedQuestionLite(
                                id=str(q.id),
                                version=q.version,
                                category=q.category,
                                language=q.language,
                                prompt=_sanitize_vi(q.prompt),
                                skill_ids=tuple(str(s) for s in q.skill_ids),
                                source_id=str(q.source_id),
                            )
                            for q in raw_qs
                        ),
                        key=lambda item: item.id,
                    )
                )
                if ex_list and q_list:
                    return ex_list, q_list
            except Exception:
                pass
        return _load_seed_bank_fallback()

    def _build_daily_tasks(
        self,
        *,
        catalog: LearningCatalog,
        ordered_lesson_ids: list[str],
        stage_by_phase: Mapping[str, int],
        is_python: bool,
        completed_item_keys: set[str],
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        if not ordered_lesson_ids:
            return [], {
                "completed_count": 0,
                "total_count": 0,
                "total_estimated_minutes": 0,
                "header_label": "Việc cần làm hôm nay (0 / 0 hoàn thành · ~0 phút ước tính)",
                "next_action_item_key": None,
                "next_action_url": None,
            }

        lessons_map = {l.id: l for l in catalog.lessons}
        resources_map = {r.id: r for r in catalog.resources}

        # Pick the first active lesson in ordered_lesson_ids not yet marked completed via item_keys.
        active_lesson = lessons_map[ordered_lesson_ids[0]]
        for lid in ordered_lesson_ids:
            if lid not in completed_item_keys and f"lesson:{lid}" not in completed_item_keys:
                active_lesson = lessons_map[lid]
                break
        stage_num = stage_by_phase.get(active_lesson.phase, 1)

        # [1] ReadingUnit (with source & license)
        lesson_decomp = decompose_lesson_base_minutes(active_lesson)
        selected_unit = active_lesson.units[0]
        for unit in active_lesson.units:
            if f"unit:{unit.id}" not in completed_item_keys and unit.id not in completed_item_keys:
                selected_unit = unit
                break
        primary_res = resources_map[selected_unit.reading_ids[0]]
        unit_key = f"unit:{selected_unit.id}"
        unit_done = unit_key in completed_item_keys or selected_unit.id in completed_item_keys
        unit_title_vi = _normalize_catalog_title_vi(selected_unit.title)
        unit_full_min = int(lesson_decomp["unit_minutes"].get(selected_unit.id, 30))
        daily_reading_min = min(20, max(15, _round_to_5_minutes(unit_full_min * 0.5, minimum=15)))
        reading_task = DailyTaskItem(
            item_key=unit_key,
            kind="reading",
            title=_sanitize_vi(f"Đọc tài liệu gốc: {unit_title_vi}"),
            lesson_id=active_lesson.id,
            stage_number=stage_num,
            badge_label=f"Chặng {stage_num} · Đã xong" if unit_done else f"Chặng {stage_num} · Bài đọc gốc",
            estimated_minutes=daily_reading_min,
            completed=unit_done,
            action_url=primary_res.url,
            source_provider=primary_res.provider,
            rights_note=primary_res.rights_note,
            source_id=primary_res.id,
        )

        # [2] Reviewed Exercise from ContentRepository respecting prerequisite_ids!
        exercises, questions = self._load_exercises_and_questions()
        ex_by_id = {ex.id: ex for ex in exercises}
        ordered_lesson_skills = list(_canonical_skills_for_lesson(active_lesson, is_python=is_python))
        target_skills = set(ordered_lesson_skills)
        skill_rank = {sk: idx for idx, sk in enumerate(ordered_lesson_skills)}

        matching_ex = sorted(
            [ex for ex in exercises if set(ex.related_skill_ids) & target_skills],
            key=lambda ex: (
                min((skill_rank[s] for s in ex.related_skill_ids if s in skill_rank), default=99),
                len(ex.prerequisite_ids),
                ex.id,
            ),
        ) or list(exercises)

        def _resolve_unlocked_exercise(candidates: list[_SeedExerciseLite]) -> _SeedExerciseLite | None:
            if not candidates:
                return None
            # Prefer an uncompleted exercise whose prerequisites are all satisfied; if a prereq is incomplete, surface the prereq first!
            for candidate in candidates:
                unmet_prereqs = [
                    ex_by_id[pid]
                    for pid in candidate.prerequisite_ids
                    if pid in ex_by_id
                    and f"exercise:{pid}" not in completed_item_keys
                    and pid not in completed_item_keys
                ]
                if unmet_prereqs:
                    return unmet_prereqs[0]
                if (
                    f"exercise:{candidate.id}" not in completed_item_keys
                    and candidate.id not in completed_item_keys
                ):
                    return candidate
            # All matching exercises completed: return the last in chain so the 3-item checklist shows 100% progress cleanly.
            return candidates[-1]

        chosen_ex = _resolve_unlocked_exercise(matching_ex)
        tasks: list[DailyTaskItem] = [reading_task]
        if chosen_ex is not None:
            ex_key = f"exercise:{chosen_ex.id}"
            ex_done = ex_key in completed_item_keys or chosen_ex.id in completed_item_keys
            ex_minutes = min(30, max(15, chosen_ex.estimated_duration_minutes))
            tasks.append(
                DailyTaskItem(
                    item_key=ex_key,
                    kind="exercise",
                    title=chosen_ex.title,
                    lesson_id=active_lesson.id,
                    stage_number=stage_num,
                    badge_label="Bài tập đã duyệt · Đã xong" if ex_done else "Bài tập đã duyệt · Ưu tiên",
                    estimated_minutes=ex_minutes,
                    completed=ex_done,
                    action_url=f"/exercises/{chosen_ex.id}",
                    source_id=chosen_ex.source_id,
                    exercise_id=chosen_ex.id,
                    prerequisite_ids=chosen_ex.prerequisite_ids,
                )
            )

        # [3] Approved Bank Question for 1-question practice
        eligible_qs = [q for q in questions if q.language == "vi"] or list(questions)
        if not is_python:
            transferable = [
                q
                for q in eligible_qs
                if q.category != "programming"
                and not any(
                    cue in f"{q.id.lower()} {q.prompt.lower()}"
                    for cue in _PYTHON_ONLY_QUESTION_CUES
                )
            ]
            if transferable:
                eligible_qs = transferable

        skill_matched_qs = sorted(
            [q for q in eligible_qs if set(q.skill_ids) & target_skills],
            key=lambda q: (
                min((skill_rank[s] for s in q.skill_ids if s in skill_rank), default=99),
                q.id,
            ),
        ) or eligible_qs
        chosen_q = skill_matched_qs[0] if skill_matched_qs else None
        for q in skill_matched_qs:
            if f"question:{q.id}" not in completed_item_keys and q.id not in completed_item_keys:
                chosen_q = q
                break
        if chosen_q is not None:
            q_key = f"question:{chosen_q.id}"
            q_done = q_key in completed_item_keys or chosen_q.id in completed_item_keys
            clean_prompt = " ".join(chosen_q.prompt.split())
            if len(clean_prompt) <= 68:
                short_q = clean_prompt
            else:
                cut_q = clean_prompt[:65]
                if not clean_prompt[65].isspace():
                    ws_q = cut_q.rfind(" ")
                    if ws_q >= 24:
                        cut_q = cut_q[:ws_q]
                short_q = f"{cut_q.rstrip(' ,;:-')}..."
            tasks.append(
                DailyTaskItem(
                    item_key=q_key,
                    kind="practice_question",
                    title=f"Luyện 1 câu kiểm chứng: {short_q}",
                    lesson_id=active_lesson.id,
                    stage_number=stage_num,
                    badge_label="Kho câu hỏi đã duyệt · Đã xong" if q_done else "Kho câu hỏi đã duyệt",
                    estimated_minutes=15,
                    completed=q_done,
                    action_url=f"/questions/{chosen_q.id}/practice",
                    source_id=chosen_q.source_id,
                    question_id=chosen_q.id,
                    question_version=chosen_q.version,
                )
            )

        task_dicts = [t.to_dict() for t in tasks]
        done_count = sum(1 for t in tasks if t.completed)
        total_min = sum(t.estimated_minutes for t in tasks)
        next_open = next((t for t in tasks if not t.completed), tasks[0] if tasks else None)
        summary = {
            "completed_count": done_count,
            "total_count": len(tasks),
            "total_estimated_minutes": total_min,
            "header_label": (
                f"Việc cần làm hôm nay ({done_count} / {len(tasks)} hoàn thành · ~{total_min} phút ước tính)"
            ),
            "next_action_item_key": next_open.item_key if next_open else None,
            "next_action_url": next_open.action_url if next_open else None,
        }
        return task_dicts, summary

    @staticmethod
    def _compute_feasibility(
        *,
        request: LearningPlanRequest,
        available_minutes: int,
        remaining_estimated_minutes: int,
        stage_minutes: Mapping[int, int],
        effective_days: int | None,
    ) -> FeasibilityReport:
        shortfall = max(0, remaining_estimated_minutes - available_minutes)
        core_minutes = sum(
            mins for stage_no, mins in stage_minutes.items() if stage_no <= 4
        )
        stage_5_minutes = stage_minutes.get(5, 0)

        need_h = _format_hours(remaining_estimated_minutes)
        avail_h = _format_hours(available_minutes)
        weekly_minutes = (request.daily_study_minutes * request.study_days_per_week if request.daily_study_minutes is not None else request.hours_per_week * 60)
        min_weeks = (
            max(1, math.ceil(remaining_estimated_minutes / weekly_minutes))
            if remaining_estimated_minutes > 0
            else 0
        )

        if request.target_deadline_date is not None:
            dd_mm = request.target_deadline_date.strftime("%d/%m")
            goal_chip = f"Phỏng vấn {dd_mm} · {request.hours_per_week} giờ/tuần (ước tính)"
            weeks_until = max(1.0 / 7.0, (effective_days or 0) / 7.0)
            req_hpw = (
                min(40, max(1, math.ceil((remaining_estimated_minutes / 60.0) / weeks_until)))
                if remaining_estimated_minutes > 0
                else request.hours_per_week
            )
        else:
            dd_mm = None
            goal_chip = f"Mục tiêu {request.weeks} tuần · {request.hours_per_week} giờ/tuần (ước tính)"
            req_hpw = (
                min(40, max(1, math.ceil((remaining_estimated_minutes / 60.0) / request.weeks)))
                if remaining_estimated_minutes > 0
                else request.hours_per_week
            )

        if shortfall == 0:
            status: Literal["feasible", "tight_defer_optional", "infeasible"] = "feasible"
            s9_title = "Quỹ thời gian đáp ứng lộ trình dự kiến"
            if dd_mm is not None:
                s9_msg = (
                    f"Phần còn lại cần khoảng {need_h} giờ (ước tính); với {request.hours_per_week} giờ/tuần, "
                    f"trước ngày {dd_mm} bạn có khoảng {avail_h} giờ đáp ứng trọn vẹn lộ trình."
                )
            else:
                s9_msg = (
                    f"Phần còn lại cần khoảng {need_h} giờ (ước tính), nằm gọn trong quỹ khoảng {avail_h} giờ "
                    f"của {request.weeks} tuần đã chọn."
                )
            deferred_stages: tuple[int, ...] = ()
        elif stage_5_minutes > 0 and core_minutes <= available_minutes:
            status = "tight_defer_optional"
            s9_title = "Lịch hiện tại chưa đủ cho toàn bộ lộ trình"
            deferred_stages = (5,)
            if dd_mm is not None:
                s9_msg = (
                    f"Phần còn lại cần khoảng {need_h} giờ (ước tính); với {request.hours_per_week} giờ/tuần, "
                    f"từ nay đến {dd_mm} bạn có khoảng {avail_h} giờ. Gợi ý: ưu tiên Chặng 1 đến Chặng 4, "
                    "để Chặng 5 sau buổi phỏng vấn."
                )
            else:
                s9_msg = (
                    f"Phần còn lại cần khoảng {need_h} giờ (ước tính), bạn có khoảng {avail_h} giờ. "
                    "Gợi ý: ưu tiên Chặng 1 đến Chặng 4, để Chặng 5 sau buổi phỏng vấn."
                )
        else:
            status = "infeasible"
            s9_title = "Lịch hiện tại chưa đủ cho toàn bộ lộ trình"
            deferred_stages = (5,) if stage_5_minutes > 0 else ()
            if dd_mm is not None:
                s9_msg = (
                    f"Phần còn lại cần khoảng {need_h} giờ (ước tính); với {request.hours_per_week} giờ/tuần, "
                    f"trước {dd_mm} bạn có khoảng {avail_h} giờ (thiếu khoảng {shortfall} phút ước tính). "
                    f"Gợi ý: tăng nhịp học lên khoảng {req_hpw} giờ/tuần hoặc dời Chặng 5 sau buổi phỏng vấn."
                )
            else:
                s9_msg = (
                    f"Phần còn lại cần khoảng {need_h} giờ (ước tính), bạn có khoảng {avail_h} giờ "
                    f"(thiếu khoảng {shortfall} phút ước tính). Gợi ý: tăng lên khoảng {req_hpw} giờ/tuần "
                    f"hoặc kéo dài lên tối thiểu {min_weeks} tuần."
                )

        return FeasibilityReport(
            available_minutes=available_minutes,
            remaining_estimated_minutes=remaining_estimated_minutes,
            shortfall_minutes=shortfall,
            status=status,
            s9_title=s9_title,
            s9_message=s9_msg,
            goal_chip_label=goal_chip,
            target_deadline_date=(
                request.target_deadline_date.isoformat()
                if request.target_deadline_date is not None
                else None
            ),
            required_hours_per_week=req_hpw if shortfall > 0 else None,
            minimum_weeks_at_current_pace=min_weeks if shortfall > 0 else None,
            deferred_stage_numbers=deferred_stages,
        )

    @staticmethod
    def _lesson_source_summary(lesson: LearningLesson, catalog: LearningCatalog) -> str:
        res_map = {r.id: r for r in catalog.resources}
        first_rid = lesson.units[0].reading_ids[0]
        res = res_map.get(first_rid)
        if res is None:
            return "Nguồn: Tài liệu công khai đã xác minh"
        rights = res.rights_note.split(";")[0].strip()
        if "link and original catalog metadata only" in rights.lower():
            rights = "Chỉ lưu liên kết và metadata gốc"
        elif "course title, link and original access notes only" in rights.lower():
            rights = "Chỉ lưu tên tài liệu và liên kết gốc"
        elif len(rights) > 42 or not re.search(r"[àáạảãăắằặẳẵâấầậẩẫèéẹẻẽêếềệểễìíịỉĩòóọỏõôốồộổỗơớờợởỡùúụủũưứừựửữỳýỵỷỹđ]", rights, re.I):
            rights = "Tài liệu đọc miễn phí"
        return _sanitize_vi(f"Nguồn: {res.provider} · {rights}")

    def plan(
        self,
        request: LearningPlanRequest,
        entries: Iterable[CompetencyProfileEntry] = (),
        technology: str | None = None,
        *,
        owner_token_hash: str = "",
        jd_seed: Mapping[str, Any] | None = None,
        replay_blind_spots: Iterable[ReplayBlindSpotTag] | None = None,
        completed_item_keys: Iterable[str] = (),
    ) -> dict[str, Any]:
        raw_seed: Any = jd_seed
        if (
            raw_seed is None
            and request.jd_analysis_id
            and self.jd_seed_resolver is not None
        ):
            try:
                raw_seed = self.jd_seed_resolver(
                    request.jd_analysis_id, owner_token_hash
                )
            except Exception:
                raw_seed = None
        if raw_seed is not None and not isinstance(raw_seed, Mapping) and hasattr(raw_seed, "to_dict"):
            resolved_jd_seed: Mapping[str, Any] | None = raw_seed.to_dict()
        else:
            resolved_jd_seed = raw_seed

        explicit_lang = technology or request.technology
        jd_lang = (
            str(resolved_jd_seed.get("recommended_language", "")).lower()
            if resolved_jd_seed
            else ""
        )
        if explicit_lang:
            is_python = explicit_lang.lower() in ("python", "python_backend", "py")
        elif any(
            lid.startswith("PY")
            for lid in (*request.target_lesson_ids, *request.completed_lesson_ids)
        ):
            is_python = True
        elif any(
            lid.startswith("JB")
            for lid in (*request.target_lesson_ids, *request.completed_lesson_ids)
        ):
            is_python = False
        elif jd_lang in ("python", "python_backend", "py"):
            is_python = True
        else:
            is_python = False

        lang_code: Literal["python", "java"] = "python" if is_python else "java"
        catalog = self.python_catalog if is_python else self.catalog
        lessons = self.python_lessons if is_python else self.lessons

        completed_keys_set = {k.strip() for k in completed_item_keys if k and k.strip()}
        progress_completed_lessons = {
            k.removeprefix("lesson:")
            for k in completed_keys_set
            if k.startswith("lesson:") and k.removeprefix("lesson:") in lessons
        } | {k for k in completed_keys_set if k in lessons}

        completed = set(request.completed_lesson_ids) | progress_completed_lessons
        explicit = set(request.target_lesson_ids)
        unknown = (set(request.completed_lesson_ids) | explicit) - lessons.keys()
        if unknown:
            raise ValueError("Lesson ID không tồn tại: " + ", ".join(sorted(unknown)))

        warnings: list[str] = [
            "Thời lượng là ước tính; hoàn thành bài tự học không phải xác nhận thành thạo.",
        ]
        if not is_python:
            warnings.append(
                "Ngân hàng phỏng vấn ưu tiên câu hỏi kiến trúc, SQL, thuật toán và bảo mật dùng chung cho Java; không suy diễn điểm cú pháp Python thành năng lực Java."
            )

        entries_list = list(entries)
        reasons: dict[str, list[str]] = defaultdict(list)
        g_rubric: dict[str, float] = defaultdict(float)
        j_jd: dict[str, float] = defaultdict(float)
        r_replay: dict[str, float] = defaultdict(float)
        u_uncertainty: dict[str, float] = defaultdict(float)

        bridge_map = {b.source_skill_id: b for b in catalog.profile_bridges}
        allowed_track = set(lessons) if request.mode == "full_track" else set(catalog.tracks[request.track])
        profile_targets: set[str] = set()
        review_criteria: dict[str, set[str]] = defaultdict(set)
        insufficient_targets: set[str] = set()
        observed_strength_skills: set[str] = set()
        has_observed_strength = False
        has_insufficient_evidence = False

        # (1) CompetencyProfileEntry gaps via criterion_type_map
        if request.use_profile:
            for entry in entries_list:
                state_val = getattr(entry, "state", None)
                skill_key = str(getattr(entry, "skill_id", ""))
                ctype = str(getattr(entry, "criterion_type", "") or "")
                skill_vi = _SKILL_LABELS_VI.get(skill_key, skill_key)
                ctype_vi = _CRITERION_TYPE_LABELS_VI.get(ctype, ctype or "tiêu chí đánh giá")

                if state_val is CompetencyState.OBSERVED_STRENGTH:
                    has_observed_strength = True
                    observed_strength_skills.add(skill_key)
                    continue

                bridge = bridge_map.get(skill_key)
                if bridge is None:
                    if state_val is CompetencyState.INSUFFICIENT_EVIDENCE:
                        has_insufficient_evidence = True
                    continue

                mapped_lids = (
                    bridge.criterion_type_map.get(ctype)
                    if (ctype and bridge.criterion_type_map)
                    else None
                )
                candidate_lids = mapped_lids if mapped_lids else bridge.target_lesson_ids

                if state_val is CompetencyState.INSUFFICIENT_EVIDENCE:
                    has_insufficient_evidence = True
                    for lid in candidate_lids:
                        if lid in allowed_track:
                            insufficient_targets.add(lid)
                            u_uncertainty[lid] = max(u_uncertainty[lid], 0.6)
                            msg = (
                                f"Làm rõ thêm căn cứ thực hành cho {skill_vi} ({ctype_vi}, chưa đủ bằng chứng, không tính 0 điểm)."
                            )
                            if msg not in reasons[lid]:
                                reasons[lid].append(msg)
                    continue

                if state_val is not CompetencyState.NEEDS_PRACTICE:
                    continue

                prio_val = max(
                    0.0,
                    min(1.0, float(getattr(entry, "selection_priority", 0.5) or 0.5)),
                )
                for lid in candidate_lids:
                    if lid not in allowed_track:
                        continue
                    profile_targets.add(lid)
                    if ctype:
                        review_criteria[lid].add(ctype)
                    g_rubric[lid] = max(g_rubric[lid], prio_val)
                    if is_python:
                        reason = f"Khớp trực tiếp điểm thiếu ở {skill_vi} ({ctype_vi})."
                    else:
                        reason = f"Ôn kiến thức chuyển giao từ điểm thiếu ở {skill_vi} ({ctype_vi})."
                    if reason not in reasons[lid]:
                        reasons[lid].append(reason)

        # (2) Optional JD seed via jd_seed_resolver / jd_seed
        jd_targets: set[str] = set()
        if resolved_jd_seed:
            raw_must = set(resolved_jd_seed.get("must_have_lesson_ids", ()) or ())
            raw_nice = set(resolved_jd_seed.get("nice_to_have_lesson_ids", ()) or ())
            raw_direct = set(resolved_jd_seed.get("target_lesson_ids", ()) or ())
            lesson_reasons_map = resolved_jd_seed.get("lesson_reasons") or {}

            # Map canonical TopicIds through catalog.topic_bridges
            raw_topics = resolved_jd_seed.get("topics") or resolved_jd_seed.get("topic_ids") or ()
            for t_item in raw_topics:
                if isinstance(t_item, Mapping):
                    tid = str(t_item.get("topic_id", ""))
                    tier = str(t_item.get("requirement_tier", "must_have"))
                    quote = _sanitize_vi(str(t_item.get("evidence_quote") or t_item.get("quote") or ""))
                else:
                    tid = str(t_item)
                    tier = "must_have"
                    quote = ""
                for lid in catalog.topic_bridges.get(tid, ()):
                    if tier == "nice_to_have":
                        raw_nice.add(lid)
                    else:
                        raw_must.add(lid)
                    if quote:
                        q_msg = f"Bám sát yêu cầu trong JD: \"{quote[:80]}\"."
                        if q_msg not in reasons[lid]:
                            reasons[lid].append(q_msg)

            for lid in raw_direct:
                if lid not in raw_nice:
                    raw_must.add(lid)

            for lid in sorted(raw_must | raw_nice):
                if lid not in lessons:
                    continue
                # Respect explicit foundation track unless mode is jd_targeted/personalized or backend/advanced
                if request.track == "foundation" and request.mode not in ("jd_targeted", "personalized") and lid not in allowed_track:
                    continue
                jd_targets.add(lid)
                is_must = lid in raw_must
                already_strong = set(lessons[lid].skill_ids) <= observed_strength_skills and bool(observed_strength_skills)
                j_jd[lid] = max(j_jd[lid], 1.0 if (is_must and not already_strong) else 0.5)
                if not g_rubric.get(lid) and is_must and not already_strong:
                    u_uncertainty[lid] = max(u_uncertainty[lid], 1.0)
                custom_r = lesson_reasons_map.get(lid)
                if isinstance(custom_r, str) and custom_r.strip():
                    clean_r = _sanitize_vi(custom_r)
                    if clean_r not in reasons[lid]:
                        reasons[lid].append(clean_r)
                elif isinstance(custom_r, Iterable):
                    for cr in custom_r:
                        clean_r = _sanitize_vi(str(cr))
                        if clean_r and clean_r not in reasons[lid]:
                            reasons[lid].append(clean_r)
                else:
                    tier_label = "yêu cầu bắt buộc" if is_must else "điểm cộng ưu tiên"
                    fallback_jd_msg = f"Chuẩn bị cho {tier_label} trích từ tin tuyển dụng mục tiêu."
                    if fallback_jd_msg not in reasons[lid]:
                        reasons[lid].append(fallback_jd_msg)

        # (3) DecisionReplay blind_spots
        resolved_blind_spots = (
            tuple(replay_blind_spots)
            if replay_blind_spots is not None
            else (
                self._collect_owner_replay_blind_spots(owner_token_hash)
                if request.use_profile and owner_token_hash
                else ()
            )
        )
        replay_targets: set[str] = set()
        for tag in resolved_blind_spots:
            mapped_from_topics: list[str] = []
            for tid in tag.suggested_topic_ids:
                mapped_from_topics.extend(catalog.topic_bridges.get(tid, ()))
            if not mapped_from_topics:
                for sk in tag.target_skill_ids:
                    b = bridge_map.get(str(sk))
                    if b is not None:
                        mapped_from_topics.extend(b.target_lesson_ids)
            for lid in mapped_from_topics:
                if lid not in lessons:
                    continue
                if request.track == "foundation" and lid not in allowed_track:
                    continue
                if tag.code is BlindSpotKind.INSUFFICIENT_DECISION_EVIDENCE:
                    insufficient_targets.add(lid)
                    u_uncertainty[lid] = max(u_uncertainty[lid], 0.6)
                    msg = "Bổ sung căn cứ còn bỏ ngỏ trong lượt Mô phỏng tình huống."
                    if msg not in reasons[lid]:
                        reasons[lid].append(msg)
                else:
                    replay_targets.add(lid)
                    r_replay[lid] = max(r_replay[lid], 1.0)
                    msg = _sanitize_vi(f"Khắc phục điểm mù từ Mô phỏng tình huống: {tag.label_vi}.")
                    if msg not in reasons[lid]:
                        reasons[lid].append(msg)

        # Deterministic 3-source priority P(l) in [0, 100]
        priorities: dict[str, float] = {}
        for lid in lessons:
            score = round(
                45.0 * g_rubric.get(lid, 0.0)
                + 30.0 * j_jd.get(lid, 0.0)
                + 15.0 * r_replay.get(lid, 0.0)
                + 10.0 * u_uncertainty.get(lid, 0.0),
                2,
            )
            if score > 0:
                priorities[lid] = score

        signal_targets = profile_targets | jd_targets | replay_targets
        expand_prereqs = True
        fast_track_cap_minutes: int | None = None

        if explicit:
            targets = explicit
            plan_variant = "explicit_targets"
        elif request.mode == "full_track":
            targets = set(lessons) | jd_targets
            plan_variant = "full_track"
        else:
            if signal_targets:
                targets = signal_targets
                plan_variant = "targeted_gaps"
            elif has_insufficient_evidence:
                # Unresolved != 0 score and NEVER dumps the 100-hour full track!
                plan_variant = "clarify_insufficient_evidence"
                expand_prereqs = False
                fast_track_cap_minutes = 60
                targets = set(sorted(insufficient_targets)[:2])
                warnings.append(
                    "Một số tiêu chí đang ở trạng thái chưa đủ bằng chứng (không tính điểm 0); chỉ gợi ý bước ôn kiểm chứng ngắn gọn thay vì xếp toàn bộ lộ trình dài."
                )
            elif has_observed_strength:
                # Strong student across observed skills -> concise Fast-Track review plan!
                plan_variant = "fast_track_review"
                expand_prereqs = False
                fast_track_cap_minutes = 60
                track_non_opt = [
                    lid
                    for lid in catalog.tracks[request.track]
                    if not lessons[lid].optional and lid not in completed
                ]
                targets = set(track_non_opt[-2:]) if track_non_opt else set()
                for lid in targets:
                    msg = "Ôn tập rút gọn (Fast-Track) để giữ nhịp trước buổi phỏng vấn; hồ sơ hiện tại đã đạt căn cứ tốt."
                    if msg not in reasons[lid]:
                        reasons[lid].append(msg)
                warnings.append(
                    "Hồ sơ hiện tại ghi nhận điểm mạnh ổn định; lộ trình chuyển sang chế độ ôn tập rút gọn (Fast-Track) thay vì học lại toàn bộ từ đầu."
                )
            else:
                # Brand-new learner (0 observations) or non-transferable skill on Java -> concise starter slice!
                plan_variant = "starter_foundation"
                starter_pool = [
                    lid for lid in catalog.tracks["foundation"] if lid in allowed_track
                ] or list(catalog.tracks[request.track])
                targets = set(starter_pool[:3])
                warnings.append(
                    "Chưa có điểm thiếu phù hợp có căn cứ; khởi tạo chặng nền tảng ngắn gọn, không tự gán kỹ năng yếu."
                )

        wanted: set[str] = set()

        def include(lid: str, parent: str | None = None) -> None:
            if lid in completed:
                return
            if parent:
                message = f"Nền tảng tiên quyết trước khi học bài {parent} ({_normalize_catalog_title_vi(lessons[parent].title)})."
                if message not in reasons[lid]:
                    reasons[lid].append(message)
                priorities[lid] = max(priorities.get(lid, 0.0), priorities.get(parent, 0.0))
            if lid in wanted:
                return
            wanted.add(lid)
            if expand_prereqs:
                for dependency in lessons[lid].prerequisite_ids:
                    include(dependency, lid)

        for lid in sorted(targets, key=lambda value: (-priorities.get(value, 0.0), value)):
            include(lid)

        ordered = self._ordered(wanted, priorities, lessons)

        all_exercises, all_questions = self._load_exercises_and_questions()
        completed_exercise_skills: set[str] = set()
        completed_exercise_minutes_by_skill: dict[str, int] = defaultdict(int)
        for ex in all_exercises:
            if ex.id in completed_keys_set or f"exercise:{ex.id}" in completed_keys_set:
                for sk in ex.related_skill_ids:
                    completed_exercise_skills.add(sk)
                    completed_exercise_minutes_by_skill[sk] = max(
                        completed_exercise_minutes_by_skill[sk],
                        min(30, max(15, ex.estimated_duration_minutes)),
                    )
        completed_question_skills: set[str] = set()
        for q_item in all_questions:
            if q_item.id in completed_keys_set or f"question:{q_item.id}" in completed_keys_set:
                for sk in q_item.skill_ids:
                    completed_question_skills.add(sk)

        has_any_personalization_signal = bool(
            g_rubric or j_jd or r_replay or u_uncertainty or observed_strength_skills
        )

        def _compute_lesson_duration(lid: str) -> tuple[int, dict[str, Any]]:
            lesson_obj = lessons[lid]
            decomp = decompose_lesson_base_minutes(lesson_obj)
            base_total = int(decomp["catalog_base_minutes"])
            unit_mins: dict[str, int] = decomp["unit_minutes"]
            prac_mins: dict[str, int] = decomp["practice_minutes"]
            verify_base = int(decomp["verification_base_minutes"])

            rem_reading = sum(
                mins
                for uid, mins in unit_mins.items()
                if uid not in completed_keys_set and f"unit:{uid}" not in completed_keys_set
            )
            any_practice_checked = any(
                pid in completed_keys_set or f"practice:{pid}" in completed_keys_set
                for pid in prac_mins
            )
            rem_practice = sum(
                mins
                for pid, mins in prac_mins.items()
                if pid not in completed_keys_set and f"practice:{pid}" not in completed_keys_set
            )
            lesson_skills = set(_canonical_skills_for_lesson(lesson_obj, is_python=is_python))
            if not any_practice_checked and (lesson_skills & completed_exercise_skills):
                ex_credit = max(
                    (completed_exercise_minutes_by_skill[sk] for sk in (lesson_skills & completed_exercise_skills)),
                    default=0,
                )
                rem_practice = max(0, rem_practice - min(rem_practice, ex_credit))

            rem_verify = (
                0
                if (lesson_skills & completed_question_skills)
                else (verify_base if (rem_reading > 0 or rem_practice > 0) else 0)
            )
            raw_remaining = rem_reading + rem_practice + rem_verify
            deducted = max(0, base_total - raw_remaining)

            if raw_remaining == 0:
                return 0, {
                    "catalog_base_minutes": base_total,
                    "reading_minutes": 0,
                    "practice_minutes": 0,
                    "verification_minutes": 0,
                    "completed_deduction_minutes": base_total,
                    "competency_multiplier": 1.0,
                    "calibration_mode": "completed",
                    "unit_minutes": unit_mins,
                    "practice_item_minutes": prac_mins,
                    "formula_note_vi": "Đã hoàn thành toàn bộ học phần thành phần của bài học (0 phút còn lại).",
                }

            if fast_track_cap_minutes is not None:
                eff = min(fast_track_cap_minutes, raw_remaining)
                return eff, {
                    "catalog_base_minutes": base_total,
                    "reading_minutes": min(15, rem_reading),
                    "practice_minutes": max(0, eff - min(15, rem_reading) - min(15, rem_verify)),
                    "verification_minutes": min(15, rem_verify),
                    "completed_deduction_minutes": deducted,
                    "competency_multiplier": round(eff / max(1, raw_remaining), 2),
                    "calibration_mode": "fast_track_cap",
                    "unit_minutes": unit_mins,
                    "practice_item_minutes": prac_mins,
                    "formula_note_vi": (
                        f"Chế độ ôn tập/kiểm chứng rút gọn: giới hạn tối đa {fast_track_cap_minutes} phút "
                        f"(từ gốc {base_total} phút)."
                    ),
                }

            is_already_strong = (
                bool(lesson_skills)
                and lesson_skills <= observed_strength_skills
                and g_rubric.get(lid, 0.0) == 0.0
                and r_replay.get(lid, 0.0) == 0.0
            )
            rubric_sev = g_rubric.get(lid, 0.0)
            has_replay_gap = r_replay.get(lid, 0.0) > 0.0

            if is_already_strong:
                multiplier = 0.50
                cal_mode = "strength_refresher"
                eff = _round_to_5_minutes(raw_remaining * multiplier, minimum=15)
                cal_reason = "Hệ số 0.50x (hồ sơ đã có điểm mạnh ở kỹ năng này, chỉ ôn lướt và kiểm chứng)"
            elif (rubric_sev >= 0.75 and has_replay_gap) or rubric_sev >= 0.90:
                multiplier = 1.15
                cal_mode = "deep_remediation"
                eff = _round_to_5_minutes(raw_remaining * multiplier, minimum=15)
                cal_reason = "Hệ số 1.15x (+15% thời lượng thực hành sửa lỗi sâu cho điểm thiếu mức ưu tiên cao)"
            elif (
                has_any_personalization_signal
                and request.mode != "full_track"
                and lid not in targets
                and rubric_sev == 0.0
                and j_jd.get(lid, 0.0) == 0.0
                and not has_replay_gap
            ):
                multiplier = 0.75
                cal_mode = "prerequisite_focus"
                eff = _round_to_5_minutes(raw_remaining * multiplier, minimum=15)
                cal_reason = "Hệ số 0.75x (bài nền tảng tiên quyết mở khóa bài mục tiêu, tập trung phần cốt lõi)"
            else:
                multiplier = 1.00
                cal_mode = "full_study"
                eff = raw_remaining
                cal_reason = "Hệ số 1.00x (học đầy đủ lý thuyết, thực hành và câu hỏi kiểm chứng)"

            note_parts = [
                f"Đọc {len(lesson_obj.units)} mục ({rem_reading}p)",
                f"Thực hành {len(lesson_obj.practices)} bài ({rem_practice}p)",
                f"Kiểm chứng ({rem_verify}p)",
            ]
            if deducted > 0:
                note_parts.append(f"Đã trừ {deducted}p mục đã hoàn thành")
            formula_note = f"{' + '.join(note_parts[:3])}"
            if deducted > 0:
                formula_note += f" (đã trừ {deducted}p hoàn thành)"
            formula_note += f" · {cal_reason} = {eff} phút ước tính."

            return eff, {
                "catalog_base_minutes": base_total,
                "reading_minutes": rem_reading,
                "practice_minutes": rem_practice,
                "verification_minutes": rem_verify,
                "completed_deduction_minutes": deducted,
                "competency_multiplier": multiplier,
                "calibration_mode": cal_mode,
                "unit_minutes": unit_mins,
                "practice_item_minutes": prac_mins,
                "formula_note_vi": formula_note,
            }

        duration_by_lid: dict[str, tuple[int, dict[str, Any]]] = {
            lid: _compute_lesson_duration(lid) for lid in ordered
        }
        total = sum(duration_by_lid[lid][0] for lid in ordered)
        weekly = (request.daily_study_minutes * request.study_days_per_week if request.daily_study_minutes is not None else request.hours_per_week * 60)

        effective_days: int | None = None
        if request.target_deadline_date is not None:
            ref_day: date = request.reference_date or datetime.now(_VN_TZ).date()
            effective_days = max(0, (request.target_deadline_date - ref_day).days)
            budget = int(round((effective_days / 7.0) * weekly))
        else:
            budget = weekly * request.weeks

        phases_order = self.catalog_phases(catalog)
        stage_by_phase = {phase: idx + 1 for idx, phase in enumerate(phases_order)}

        schedule: list[dict[str, Any]] = []
        remaining_budget = budget
        current_week, used = 1, 0
        planned: list[dict[str, Any]] = []
        stage_minutes: dict[int, int] = defaultdict(int)

        for lid in ordered:
            lesson = lessons[lid]
            eff_minutes, duration_breakdown = duration_by_lid[lid]
            stage_no = stage_by_phase.get(lesson.phase, 1)
            stage_minutes[stage_no] += eff_minutes
            remaining = eff_minutes
            allocated = 0
            while remaining > 0 and remaining_budget > 0:
                capacity = weekly - used
                amount = min(remaining, capacity, remaining_budget)
                schedule.append({"week": current_week, "lesson_id": lid, "minutes": amount})
                remaining -= amount
                remaining_budget -= amount
                allocated += amount
                used += amount
                if used == weekly:
                    current_week += 1
                    used = 0
            lesson_reasons = [_sanitize_vi(r) for r in reasons[lid]] or [
                _sanitize_vi(f"Thuộc chặng {lesson.phase} trong mục tiêu học bạn đã xác nhận.")
            ]
            why_text = lesson_reasons[0]
            planned.append(
                {
                    "lesson_id": lid,
                    "title": _sanitize_vi(_normalize_catalog_title_vi(lesson.title)),
                    "phase": lesson.phase,
                    "stage_number": stage_no,
                    "estimated_minutes": eff_minutes,
                    "catalog_estimated_minutes": lesson.estimated_minutes,
                    "duration_breakdown": duration_breakdown,
                    "allocated_minutes": allocated,
                    "remaining_minutes": remaining,
                    "priority": priorities.get(lid, 0.0),
                    "reasons": lesson_reasons,
                    "why_this_lesson": why_text,
                    "source_summary": self._lesson_source_summary(lesson, catalog),
                    "status": (
                        "scheduled"
                        if remaining == 0
                        else "partially_scheduled"
                        if allocated
                        else "deferred"
                    ),
                }
            )

        feasibility = self._compute_feasibility(
            request=request,
            available_minutes=budget,
            remaining_estimated_minutes=total,
            stage_minutes=stage_minutes,
            effective_days=effective_days,
        )

        if total > budget:
            warnings.append(feasibility.s9_message)
        if completed & profile_targets:
            warnings.append(
                "Một số bài đã tự đánh dấu vẫn liên quan điểm thiếu trong hồ sơ; tự đánh dấu không xóa bằng chứng đánh giá."
            )

        # Build 5 prerequisite stages for D10 PhaseRail
        planned_by_id = {item["lesson_id"]: item for item in planned}
        stages: list[dict[str, Any]] = []
        active_stage_assigned = False
        for idx, phase_name in enumerate(phases_order):
            stage_no = idx + 1
            cat_stage_ids = [l.id for l in catalog.lessons if l.phase == phase_name]
            stage_planned = [planned_by_id[lid] for lid in ordered if lessons[lid].phase == phase_name]
            relevant_ids = [item["lesson_id"] for item in stage_planned] + [
                lid for lid in cat_stage_ids if lid in completed
            ]
            # Deduplicate preserving order
            seen_rel: set[str] = set()
            dedup_rel: list[str] = []
            for lid in relevant_ids:
                if lid not in seen_rel:
                    seen_rel.add(lid)
                    dedup_rel.append(lid)

            done_in_stage = sum(1 for lid in dedup_rel if lid in completed)
            total_in_stage = len(dedup_rel)
            if total_in_stage > 0 and done_in_stage >= total_in_stage:
                st_status = "completed"
                st_label = "Hoàn thành"
            elif stage_planned and not active_stage_assigned:
                st_status = "in_progress"
                st_label = "Đang học"
                active_stage_assigned = True
            else:
                st_status = "upcoming"
                st_label = "Chưa học"

            stages.append(
                {
                    "stage_number": stage_no,
                    "phase": phase_name,
                    "status": st_status,
                    "status_label": st_label,
                    "completed_count": done_in_stage,
                    "total_count": total_in_stage,
                    "estimated_minutes": sum(item["estimated_minutes"] for item in stage_planned),
                    "lesson_ids": [item["lesson_id"] for item in stage_planned],
                    "catalog_lesson_ids": cat_stage_ids,
                    "lessons": stage_planned,
                }
            )

        merged_completed_keys = set(completed_keys_set) | {f"lesson:{lid}" for lid in completed}
        daily_tasks, daily_summary = self._build_daily_tasks(
            catalog=catalog,
            ordered_lesson_ids=ordered,
            stage_by_phase=stage_by_phase,
            is_python=is_python,
            completed_item_keys=merged_completed_keys,
        )

        return {
            "language": lang_code,
            "catalog_version": catalog.version,
            "track": request.track,
            "mode": request.mode,
            "plan_variant": plan_variant,
            "jd_analysis_id": request.jd_analysis_id,
            "target_deadline_date": (
                request.target_deadline_date.isoformat()
                if request.target_deadline_date is not None
                else None
            ),
            "completion_basis": "self_reported",
            "completed_lesson_ids": sorted(completed),
            "completed_item_keys": sorted(completed_keys_set),
            "confirmed_gap_lesson_ids": sorted(profile_targets),
            "review_criteria": {lid: sorted(types) for lid, types in review_criteria.items()},
            "weekly_minutes": weekly,
            "target_lesson_ids": sorted(targets),
            "total_estimated_minutes": total,
            "duration_calculation_model": "component_decomposition_and_competency_calibration/v1",
            "available_minutes": budget,
            "shortfall_minutes": max(0, total - budget),
            "feasible": total <= budget,
            "estimated_weeks": (total + weekly - 1) // weekly if total > 0 else 0,
            "feasibility": feasibility.to_dict(),
            "daily_tasks": daily_tasks,
            "daily_tasks_summary": daily_summary,
            "stages": stages,
            "ordered_lessons": planned,
            "schedule": schedule,
            "warnings": warnings,
            "privacy_note": (
                "Kế hoạch được tính tất định từ mục tiêu bạn xác nhận và hồ sơ của tài khoản hiện tại; "
                "đánh dấu hoàn thành là tự khai, không tự sửa điểm đánh giá phỏng vấn."
            ),
        }

    def refresh_saved_plan_progress(
        self,
        *,
        plan_payload: Mapping[str, Any],
        completed_item_keys: Iterable[str],
        language: str | None = None,
    ) -> dict[str, Any]:
        """Refresh daily_tasks, stage counts, and completed_item_keys on an active saved plan."""
        updated = dict(plan_payload)
        lang_str = language or str(updated.get("language") or "java")
        is_python = lang_str.lower() in ("python", "python_backend", "py")
        catalog = self.python_catalog if is_python else self.catalog
        lessons = self.python_lessons if is_python else self.lessons

        keys_set = {k.strip() for k in completed_item_keys if k and k.strip()}
        # Repository progress keys are the source of truth: users can uncheck a
        # lesson, so carrying forward the old projection would keep it completed.
        completed_lessons: set[str] = set()
        for k in keys_set:
            if k.startswith("lesson:") and k.removeprefix("lesson:") in lessons:
                completed_lessons.add(k.removeprefix("lesson:"))
            elif k in lessons:
                completed_lessons.add(k)

        ordered_ids = [
            str(item["lesson_id"])
            for item in updated.get("ordered_lessons", ())
            if str(item["lesson_id"]) not in completed_lessons
        ]
        phases_order = self.catalog_phases(catalog)
        stage_by_phase = {phase: idx + 1 for idx, phase in enumerate(phases_order)}

        merged_keys = keys_set | {f"lesson:{lid}" for lid in completed_lessons}
        existing_daily = list(updated.get("daily_tasks") or ())
        existing_daily_lesson = (
            str(existing_daily[0].get("lesson_id", "")) if existing_daily else ""
        )
        if existing_daily and existing_daily_lesson not in completed_lessons:
            daily_tasks = []
            for raw_task in existing_daily:
                t_copy = dict(raw_task)
                t_key = str(t_copy.get("item_key", ""))
                bare_key = t_key.split(":", maxsplit=1)[-1]
                is_done = t_key in merged_keys or bare_key in merged_keys
                t_copy["completed"] = is_done
                stage_no = int(t_copy.get("stage_number") or 1)
                t_kind = str(t_copy.get("kind", ""))
                if t_kind == "reading":
                    t_copy["badge_label"] = (
                        f"Chặng {stage_no} · Đã xong"
                        if is_done
                        else f"Chặng {stage_no} · Bài đọc gốc"
                    )
                elif t_kind == "exercise":
                    t_copy["badge_label"] = (
                        "Bài tập đã duyệt · Đã xong"
                        if is_done
                        else "Bài tập đã duyệt · Ưu tiên"
                    )
                else:
                    t_copy["badge_label"] = (
                        "Kho câu hỏi đã duyệt · Đã xong"
                        if is_done
                        else "Kho câu hỏi đã duyệt"
                    )
                daily_tasks.append(t_copy)
            done_count = sum(1 for t in daily_tasks if t.get("completed"))
            total_min = sum(int(t.get("estimated_minutes") or 0) for t in daily_tasks)
            next_open = next(
                (t for t in daily_tasks if not t.get("completed")),
                daily_tasks[0] if daily_tasks else None,
            )
            daily_summary = {
                "completed_count": done_count,
                "total_count": len(daily_tasks),
                "total_estimated_minutes": total_min,
                "header_label": (
                    f"Việc cần làm hôm nay ({done_count} / {len(daily_tasks)} hoàn thành · ~{total_min} phút ước tính)"
                ),
                "next_action_item_key": next_open["item_key"] if next_open else None,
                "next_action_url": next_open["action_url"] if next_open else None,
            }
        else:
            daily_tasks, daily_summary = self._build_daily_tasks(
                catalog=catalog,
                ordered_lesson_ids=ordered_ids,
                stage_by_phase=stage_by_phase,
                is_python=is_python,
                completed_item_keys=merged_keys,
            )

        # Recompute per-lesson remaining study minutes as sub-items or whole lessons are checked off!
        all_exercises, all_questions = self._load_exercises_and_questions()
        done_ex_skills: dict[str, int] = defaultdict(int)
        for ex in all_exercises:
            if ex.id in keys_set or f"exercise:{ex.id}" in keys_set:
                for sk in ex.related_skill_ids:
                    done_ex_skills[sk] = max(done_ex_skills[sk], min(30, max(15, ex.estimated_duration_minutes)))
        done_q_skills: set[str] = {
            sk
            for q_item in all_questions
            if q_item.id in keys_set or f"question:{q_item.id}" in keys_set
            for sk in q_item.skill_ids
        }

        refreshed_ordered_lessons: list[dict[str, Any]] = []
        recomputed_by_lid: dict[str, int] = {}
        for raw_item in updated.get("ordered_lessons", ()):
            item_copy = dict(raw_item)
            lid = str(item_copy.get("lesson_id", ""))
            lesson_obj = lessons.get(lid)
            if lesson_obj is None:
                refreshed_ordered_lessons.append(item_copy)
                continue
            if lid in completed_lessons:
                item_copy["estimated_minutes"] = 0
                item_copy["allocated_minutes"] = 0
                item_copy["remaining_minutes"] = 0
                item_copy["status"] = "scheduled"
                prev_bd = dict(item_copy.get("duration_breakdown") or {})
                prev_bd.update(
                    {
                        "reading_minutes": 0,
                        "practice_minutes": 0,
                        "verification_minutes": 0,
                        "completed_deduction_minutes": lesson_obj.estimated_minutes,
                        "calibration_mode": "completed",
                        "formula_note_vi": "Đã đánh dấu hoàn thành bài học (0 phút còn lại).",
                    }
                )
                item_copy["duration_breakdown"] = prev_bd
                recomputed_by_lid[lid] = 0
                refreshed_ordered_lessons.append(item_copy)
                continue

            decomp = decompose_lesson_base_minutes(lesson_obj)
            u_mins: dict[str, int] = decomp["unit_minutes"]
            p_mins: dict[str, int] = decomp["practice_minutes"]
            v_base = int(decomp["verification_base_minutes"])
            rem_r = sum(
                m for uid, m in u_mins.items() if uid not in keys_set and f"unit:{uid}" not in keys_set
            )
            any_p_done = any(pid in keys_set or f"practice:{pid}" in keys_set for pid in p_mins)
            rem_p = sum(
                m for pid, m in p_mins.items() if pid not in keys_set and f"practice:{pid}" not in keys_set
            )
            l_skills = set(_canonical_skills_for_lesson(lesson_obj, is_python=is_python))
            if not any_p_done and (l_skills & set(done_ex_skills)):
                credit = max((done_ex_skills[sk] for sk in (l_skills & set(done_ex_skills))), default=0)
                rem_p = max(0, rem_p - min(rem_p, credit))
            # A submitted task verifies only the assigned lesson, even for shared skills.
            if updated.get("question_locale"):
                verified = any(
                    task.get("lesson_id") == lid and task.get("question_id") and task["item_key"] in keys_set
                    for task in existing_daily
                )
            else:
                verified = bool(l_skills & done_q_skills)
            rem_v = 0 if verified else (v_base if (rem_r > 0 or rem_p > 0) else 0)
            raw_rem = rem_r + rem_p + rem_v

            prev_bd = dict(item_copy.get("duration_breakdown") or {})
            mult = float(prev_bd.get("competency_multiplier", 1.0) or 1.0)
            cal_mode = str(prev_bd.get("calibration_mode") or "full_study")
            if raw_rem == 0:
                next_eff = 0
            elif cal_mode == "fast_track_cap":
                next_eff = min(60, raw_rem)
            elif mult != 1.0:
                next_eff = _round_to_5_minutes(raw_rem * mult, minimum=15)
            else:
                next_eff = raw_rem

            deducted_now = max(0, lesson_obj.estimated_minutes - raw_rem)
            prev_bd.update(
                {
                    "catalog_base_minutes": lesson_obj.estimated_minutes,
                    "reading_minutes": rem_r,
                    "practice_minutes": rem_p,
                    "verification_minutes": rem_v,
                    "completed_deduction_minutes": deducted_now,
                }
            )
            item_copy["estimated_minutes"] = next_eff
            item_copy["duration_breakdown"] = prev_bd
            recomputed_by_lid[lid] = next_eff
            refreshed_ordered_lessons.append(item_copy)

        if refreshed_ordered_lessons:
            avail = int(updated.get("available_minutes") or 0)
            rem_budget = avail
            for item_copy in refreshed_ordered_lessons:
                eff_m = int(item_copy.get("estimated_minutes") or 0)
                alloc_m = min(eff_m, rem_budget)
                rem_m = max(0, eff_m - alloc_m)
                rem_budget = max(0, rem_budget - alloc_m)
                item_copy["allocated_minutes"] = alloc_m
                item_copy["remaining_minutes"] = rem_m
                item_copy["status"] = (
                    "scheduled"
                    if rem_m == 0
                    else "partially_scheduled"
                    if alloc_m > 0
                    else "deferred"
                )
            updated["ordered_lessons"] = refreshed_ordered_lessons
            new_total = sum(recomputed_by_lid.values())
            new_shortfall = max(0, new_total - avail)
            updated["total_estimated_minutes"] = new_total
            updated["shortfall_minutes"] = new_shortfall
            updated["feasible"] = new_total <= avail
            feas_raw = updated.get("feasibility")
            if isinstance(feas_raw, Mapping):
                feas_copy = dict(feas_raw)
                old_s9_msg = str(feas_copy.get("s9_message") or "")
                goal_chip_text = str(feas_copy.get("goal_chip_label") or "")
                hpw_match = re.search(r"(\d+)\s*giờ/tuần", goal_chip_text)
                hpw = int(hpw_match.group(1)) if hpw_match else 0
                weekly_min = int(updated.get("weekly_minutes") or hpw * 60)
                if weekly_min > 0:
                    hpw = weekly_min // 60
                    # The weekly view and the cards must use the same remaining allocations.
                    slots = []
                    used = 0
                    for lesson in refreshed_ordered_lessons:
                        left = lesson["allocated_minutes"]
                        while left > 0:
                            amount = min(left, weekly_min - used % weekly_min)
                            slots.append({"week": used // weekly_min + 1,
                                          "lesson_id": lesson["lesson_id"], "minutes": amount})
                            left -= amount
                            used += amount
                    updated["schedule"] = slots
                    updated["estimated_weeks"] = (
                        (new_total + weekly_min - 1) // weekly_min if new_total > 0 else 0
                    )
                feas_copy["remaining_estimated_minutes"] = new_total
                feas_copy["shortfall_minutes"] = new_shortfall
                need_h = _format_hours(new_total)
                avail_h = _format_hours(avail)
                deadline_iso = feas_copy.get("target_deadline_date") or updated.get("target_deadline_date")
                dd_mm: str | None = None
                if isinstance(deadline_iso, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", deadline_iso):
                    dd_mm = f"{deadline_iso[8:10]}/{deadline_iso[5:7]}"

                if new_total <= avail:
                    feas_copy["status"] = "feasible"
                    feas_copy["required_hours_per_week"] = None
                    feas_copy["minimum_weeks_at_current_pace"] = None
                    feas_copy["s9_title"] = "Quỹ thời gian đáp ứng lộ trình dự kiến"
                    feas_copy["s9_message"] = (
                        f"Phần còn lại cần khoảng {need_h} giờ (ước tính), nằm gọn trong quỹ khoảng {avail_h} giờ đã chọn."
                    )
                else:
                    feas_copy["s9_title"] = "Lịch hiện tại chưa đủ cho toàn bộ lộ trình"
                    if weekly_min > 0 and avail > 0:
                        weeks_avail = max(1.0 / 7.0, avail / float(weekly_min))
                        req_hpw = min(40, max(1, math.ceil((new_total / 60.0) / weeks_avail)))
                        min_weeks = max(1, math.ceil(new_total / weekly_min))
                        feas_copy["required_hours_per_week"] = req_hpw
                        feas_copy["minimum_weeks_at_current_pace"] = min_weeks
                        if dd_mm is not None:
                            feas_copy["s9_message"] = (
                                f"Phần còn lại cần khoảng {need_h} giờ (ước tính); với {hpw} giờ/tuần, "
                                f"trước {dd_mm} bạn có khoảng {avail_h} giờ (thiếu khoảng {new_shortfall} phút ước tính). "
                                f"Gợi ý: tăng nhịp học lên khoảng {req_hpw} giờ/tuần hoặc dời Chặng 5 sau buổi phỏng vấn."
                            )
                        else:
                            feas_copy["s9_message"] = (
                                f"Phần còn lại cần khoảng {need_h} giờ (ước tính), bạn có khoảng {avail_h} giờ "
                                f"(thiếu khoảng {new_shortfall} phút ước tính). Gợi ý: tăng lên khoảng {req_hpw} giờ/tuần "
                                f"hoặc kéo dài lên tối thiểu {min_weeks} tuần."
                            )
                    else:
                        feas_copy["s9_message"] = (
                            f"Phần còn lại cần khoảng {need_h} giờ (ước tính), bạn có khoảng {avail_h} giờ "
                            f"(thiếu khoảng {new_shortfall} phút ước tính). Gợi ý: tăng giờ học mỗi tuần hoặc kéo dài số tuần."
                        )
                updated["feasibility"] = feas_copy
                if isinstance(updated.get("warnings"), list):
                    refreshed_warnings = [
                        w
                        for w in updated["warnings"]
                        if w != old_s9_msg and not str(w).startswith("Phần còn lại cần khoảng ")
                    ]
                    if new_total > avail and feas_copy.get("s9_message"):
                        refreshed_warnings.append(str(feas_copy["s9_message"]))
                    updated["warnings"] = refreshed_warnings

        # Refresh stage statuses
        active_assigned = False
        refreshed_stages: list[dict[str, Any]] = []
        for raw_st in updated.get("stages", ()):
            st = dict(raw_st)
            st["lessons"] = [dict(item) for item in st.get("lessons", ())]
            st_lessons = [
                item
                for item in st["lessons"]
                if str(item.get("lesson_id")) not in completed_lessons
            ]
            for st_item in st_lessons:
                st_lid = str(st_item.get("lesson_id", ""))
                if st_lid in recomputed_by_lid:
                    st_item["estimated_minutes"] = recomputed_by_lid[st_lid]
            st["estimated_minutes"] = sum(int(item.get("estimated_minutes") or 0) for item in st_lessons)
            rel_ids = list(
                dict.fromkeys(
                    [str(item.get("lesson_id")) for item in raw_st.get("lessons", ())]
                    + [
                        lid
                        for lid in raw_st.get("catalog_lesson_ids", ())
                        if lid in completed_lessons
                    ]
                )
            )
            done_c = sum(1 for lid in rel_ids if lid in completed_lessons)
            tot_c = len(rel_ids)
            if tot_c > 0 and done_c >= tot_c:
                st["status"] = "completed"
                st["status_label"] = "Hoàn thành"
            elif st_lessons and not active_assigned:
                st["status"] = "in_progress"
                st["status_label"] = "Đang học"
                active_assigned = True
            else:
                st["status"] = "upcoming"
                st["status_label"] = "Chưa học"
            st["completed_count"] = done_c
            st["total_count"] = tot_c
            refreshed_stages.append(st)

        updated["completed_lesson_ids"] = sorted(completed_lessons)
        updated["completed_item_keys"] = sorted(keys_set)
        updated["daily_tasks"] = daily_tasks
        updated["daily_tasks_summary"] = daily_summary
        if refreshed_stages:
            updated["stages"] = refreshed_stages
        return updated


__all__ = [
    "CATALOG_PATH",
    "LearningPathService",
    "PYTHON_CATALOG_PATH",
    "decompose_lesson_base_minutes",
]
