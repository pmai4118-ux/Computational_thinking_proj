"""Deterministic diagnostic and multi-slot session question selection service."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from math import sqrt
import re
from typing import Any

from source.Model.ids import QuestionId, SkillId, VersionedRef
from source.Model.interview import SessionKind
from source.Model.job_posting import JobAnalysisRecord
from source.Model.question import Question
from source.Model.repositories.interfaces import ContentRepository, JobPostingRepository
from source.service.coverage import missing_slot_coverage, slot_accepts_question
from source.service.jd_taxonomy import (
    TOPIC_SPECS_BY_ID,
    get_dynamic_topic_question_ids,
    get_topic_question_ids,
    is_python_runtime_specific_question,
)

SKILL_PROGRAMMING = SkillId("skill.programming.code_semantics")
SKILL_DATA_CONSISTENCY = SkillId("skill.backend.data_consistency")
SKILL_ALGORITHMS = SkillId("skill.algorithms.correctness_and_complexity")
SKILL_CODE_REVIEW = SkillId("skill.engineering.code_review_and_verification")

CANONICAL_SKILLS: tuple[SkillId, ...] = (
    SKILL_PROGRAMMING,
    SKILL_DATA_CONSISTENCY,
    SKILL_ALGORITHMS,
    SKILL_CODE_REVIEW,
)

SKILL_TO_CATEGORY: dict[SkillId, str] = {
    SKILL_PROGRAMMING: "programming_knowledge",
    SKILL_DATA_CONSISTENCY: "technical_case",
    SKILL_ALGORITHMS: "algorithm_explanation",
    SKILL_CODE_REVIEW: "ai_code_review",
}

CATEGORY_TO_SKILL: dict[str, SkillId] = {
    category: skill_id for skill_id, category in SKILL_TO_CATEGORY.items()
}

SUPPORTED_TRACKS: frozenset[str] = frozenset({"python_backend", "java_backend"})
SUPPORTED_SESSION_LEVELS: frozenset[str] = frozenset({"intern", "fresher", "intern_fresher"})

# Python-runtime-specific question slugs excluded from primary Java Backend selection.
_PYTHON_RUNTIME_SLUGS: tuple[str, ...] = (
    "mutable_default_arg",
    "closure_late_binding",
    "gil_multithreading",
    "generators_yield",
    "legb_nonlocal_global",
    "context_manager_with",
    "decorators_functools_wraps",
    "gc_reference_counting",
    "asyncio_blocking_event_loop",
    "asyncio_gather_timeout_leak",
    "mutable_class_attribute_bug",
    "blocking_requests_in_async_route",
)

_PYTHON_RUNTIME_PROMPT_MARKERS: tuple[str, ...] = (
    "global interpreter lock",
    "cpython",
    "functools.wraps",
    "__enter__",
    "__exit__",
    "asyncio.gather",
    "nonlocal ",
)

_TOKEN_RE = re.compile(r"[a-z0-9_+#]+")


@dataclass(frozen=True, slots=True)
class SelectionSlotSpec:
    """Slot constraint for Kuhn bipartite coverage and Submodular greedy selection."""

    slot_id: str
    category: str
    skill_id: SkillId
    allowed_categories: tuple[str, ...] = ()
    allowed_skill_ids: tuple[SkillId, ...] = ()
    preferred_difficulty: str | None = None
    require_replay_grounding: bool = False

    def __post_init__(self) -> None:
        if not self.allowed_categories:
            object.__setattr__(self, "allowed_categories", (self.category,))
        if not self.allowed_skill_ids:
            object.__setattr__(self, "allowed_skill_ids", (self.skill_id,))


@dataclass(frozen=True, slots=True)
class JDSessionSeed:
    """Normalized JD signal consumed by Mode B question selection."""

    analysis_id: str
    recommended_track: str | None = None
    skill_weights: Mapping[SkillId, float] = field(default_factory=dict)
    must_have_skills: tuple[SkillId, ...] = ()
    nice_to_have_skills: tuple[SkillId, ...] = ()
    candidate_question_ids: frozenset[QuestionId] = frozenset()
    topic_keywords: frozenset[str] = frozenset()
    included_topic_ids: tuple[str, ...] = ()
    excluded_topic_ids: tuple[str, ...] = ()
    excluded_question_ids: frozenset[QuestionId] = frozenset()
    topic_question_map: Mapping[str, frozenset[QuestionId]] = field(default_factory=dict)


_STEM_SUFFIX_RE = re.compile(r"\.(?:vi|en)\.v\d+$|\.v\d+$", re.I)

# Unmapped bank questions whose core concept still belongs to an assessed JD topic
# when a learner explicitly excludes that topic.
_EXTRA_TOPIC_EXCLUSION_STEMS: Mapping[str, frozenset[str]] = {
    "topic.python.core_oop_typing": frozenset(
        {
            "prog.bt.oop_encapsulation_property",
            "review.bt.mutable_default_list",
        }
    ),
}


# Topics whose legacy static question lists only borrow generic transferable questions
# rather than directly testing that technology/domain (e.g., C#/Go/Node, Java/JVM/Spring,
# Logging/Monitoring). They stay excluded from interview-setup priority chips unless
# genuine dynamic questions for that topic are later ingested into the bank.
_PROXY_ONLY_JD_TOPIC_IDS: frozenset[str] = frozenset(
    {
        "topic.backend.polyglot_runtime",
        "topic.java.jvm_oop_collections",
        "topic.java.spring_boot_jpa",
        "topic.observability.logging_monitoring",
    }
)


def topic_has_direct_interview_questions(
    topic_id: str,
    *,
    track: str = "python_backend",
    language: str = "vi",
    approved_question_ids: frozenset[QuestionId] | None = None,
) -> bool:
    """Return True only if `topic_id` has real, directly-relevant questions in the bank for `track`."""
    spec = TOPIC_SPECS_BY_ID.get(topic_id)
    if spec is None or spec.coverage_kind != "assessed_in_bank":
        return False
    if track == "python_backend" and topic_id.startswith("topic.java."):
        return False
    if track == "java_backend" and topic_id.startswith("topic.python."):
        return False

    lang_key = "en" if language == "en" else "vi"
    if topic_id in _PROXY_ONLY_JD_TOPIC_IDS:
        candidate_ids = get_dynamic_topic_question_ids(topic_id, lang_key)
    else:
        candidate_ids = get_topic_question_ids(spec, lang_key)

    eligible_ids = [
        qid
        for qid in candidate_ids
        if not (track == "java_backend" and is_python_runtime_specific_question(qid))
        and (approved_question_ids is None or qid in approved_question_ids)
    ]
    return bool(eligible_ids)


def _question_stem_key(question_id: str) -> str:
    return _STEM_SUFFIX_RE.sub("", str(question_id).strip().lower())


def _topic_question_ids_and_stems(topic_id: str) -> tuple[frozenset[QuestionId], frozenset[str]]:
    spec = TOPIC_SPECS_BY_ID.get(topic_id)
    if spec is None:
        return (frozenset(), frozenset())
    qids = frozenset(
        (*get_topic_question_ids(spec, "vi"), *get_topic_question_ids(spec, "en"))
    )
    stems = frozenset(
        {
            *(_question_stem_key(str(qid)) for qid in qids),
            *_EXTRA_TOPIC_EXCLUSION_STEMS.get(topic_id, frozenset()),
        }
    )
    return (qids, stems)


def apply_jd_topic_exclusions(
    seed: JDSessionSeed,
    excluded_topic_ids: Sequence[str] | None,
    *,
    language: str = "vi",
) -> JDSessionSeed:
    """Filter a JD session seed so excluded JD topics are hard-excluded and kept topics are prioritized."""
    raw_excluded = tuple(
        dict.fromkeys(
            tid.strip()
            for tid in (excluded_topic_ids or ())
            if isinstance(tid, str) and tid.strip() in TOPIC_SPECS_BY_ID
        )
    )
    excluded_set = frozenset(raw_excluded)

    excluded_qids: set[QuestionId] = set(seed.excluded_question_ids)
    excluded_stems: set[str] = {_question_stem_key(str(qid)) for qid in excluded_qids}
    for tid in raw_excluded:
        qids, stems = _topic_question_ids_and_stems(tid)
        excluded_qids.update(qids)
        excluded_stems.update(stems)
        for extra_stem in _EXTRA_TOPIC_EXCLUSION_STEMS.get(tid, frozenset()):
            excluded_qids.add(QuestionId(f"{extra_stem}.vi.v1"))
            excluded_qids.add(QuestionId(f"{extra_stem}.en.v1"))
            excluded_qids.add(QuestionId(f"{extra_stem}.v1"))

    effective_track = seed.recommended_track or "python_backend"
    base_included = tuple(
        tid
        for tid in seed.included_topic_ids
        if tid in TOPIC_SPECS_BY_ID
        and tid not in excluded_set
        and topic_has_direct_interview_questions(tid, track=effective_track, language=language)
    )

    lang_key = "en" if language == "en" else "vi"
    topic_qmap: dict[str, frozenset[QuestionId]] = {}
    kept_candidate_qids: set[QuestionId] = set()
    kept_skill_weights: dict[SkillId, float] = {}
    kept_must_have: list[SkillId] = []
    kept_keywords: set[str] = set()

    for tid in base_included:
        spec = TOPIC_SPECS_BY_ID[tid]
        qids_all = (*get_topic_question_ids(spec, lang_key), *get_topic_question_ids(spec, "vi"), *get_topic_question_ids(spec, "en"))
        allowed_for_topic = frozenset(
            qid
            for qid in qids_all
            if qid not in excluded_qids and _question_stem_key(str(qid)) not in excluded_stems
        )
        if allowed_for_topic:
            topic_qmap[tid] = allowed_for_topic
            kept_candidate_qids.update(allowed_for_topic)
        for sid in spec.related_skill_ids:
            kept_skill_weights[sid] = kept_skill_weights.get(sid, 0.0) + 1.5
            if sid not in kept_must_have:
                kept_must_have.append(sid)
        kept_keywords.update(_TOKEN_RE.findall(tid.lower().replace(".", " ")))
        kept_keywords.update(_TOKEN_RE.findall(spec.label_en.lower()))

    if not excluded_set:
        merged_candidates = frozenset(seed.candidate_question_ids) | frozenset(kept_candidate_qids)
        return JDSessionSeed(
            analysis_id=seed.analysis_id,
            recommended_track=seed.recommended_track,
            skill_weights=seed.skill_weights,
            must_have_skills=seed.must_have_skills,
            nice_to_have_skills=seed.nice_to_have_skills,
            candidate_question_ids=merged_candidates,
            topic_keywords=seed.topic_keywords,
            included_topic_ids=base_included,
            excluded_topic_ids=(),
            excluded_question_ids=frozenset(),
            topic_question_map=topic_qmap,
        )

    filtered_candidates = (
        frozenset(kept_candidate_qids)
        if kept_candidate_qids
        else frozenset(
            qid
            for qid in seed.candidate_question_ids
            if qid not in excluded_qids and _question_stem_key(str(qid)) not in excluded_stems
        )
    )
    return JDSessionSeed(
        analysis_id=seed.analysis_id,
        recommended_track=seed.recommended_track,
        skill_weights=kept_skill_weights,
        must_have_skills=tuple(kept_must_have),
        nice_to_have_skills=(),
        candidate_question_ids=filtered_candidates,
        topic_keywords=frozenset(kept_keywords),
        included_topic_ids=base_included,
        excluded_topic_ids=raw_excluded,
        excluded_question_ids=frozenset(excluded_qids),
        topic_question_map=topic_qmap,
    )


@dataclass(frozen=True, slots=True)
class QuestionSelectionPlan:
    """Selected ordered question references and transparent metadata."""

    question_refs: tuple[VersionedRef[QuestionId], ...]
    session_kind: SessionKind
    track: str
    blueprint_id: str
    selection_notice: str | None = None


JDSeedResolver = Callable[[str, str], Any]


def resolve_target_question_count(
    *,
    level: str = "intern_fresher",
    jd_analysis_id: str | None = None,
    target_question_count: int | None = None,
) -> int:
    """Deterministically resolve 6 vs 7 questions for a multi-question session.

    - Explicit `target_question_count` (6 or 7) wins when provided.
    - `fresher` or any JD-linked session (`jd_analysis_id is not None`) -> 7 questions.
    - `intern` or default `intern_fresher` without JD -> 6 questions.
    """
    if target_question_count is not None:
        if target_question_count not in (6, 7):
            raise ValueError("target_question_count must be 6 or 7.")
        return target_question_count
    if jd_analysis_id is not None or level == "fresher":
        return 7
    return 6


def concept_cluster_for_question(question: Question) -> str:
    """Map a question to its canonical cross-category concept cluster."""
    qid = str(question.id).lower()
    prompt_lower = question.prompt.lower()

    if "n_plus_one" in qid or "n+1" in prompt_lower:
        return "n_plus_one"
    if "asyncio" in qid or "async_route" in qid:
        return "asyncio"
    if "mutable_default" in qid or "mutable_class_attribute" in qid:
        return "mutable_default"
    if "bisect_left" in qid or "binary_search" in qid:
        return "binary_search"
    if (
        "optimistic_vs_pessimistic_lock" in qid
        or "inventory_race" in qid
        or "select_for_update" in qid
    ):
        return "locking"
    if "cache_aside" in qid or "lru_cache" in qid:
        return "caching"

    cleaned = re.sub(r"\.(vi|en)\.v\d+$|\.v\d+$", "", qid)
    parts = cleaned.split(".")
    if len(parts) >= 3:
        return "_".join(parts[2:])
    return cleaned


def is_java_transferable_question(question: Question) -> bool:
    """Return True if `question` tests transferable Backend/SQL/Algo/Security concepts."""
    qid = str(question.id).lower()
    if any(slug in qid for slug in _PYTHON_RUNTIME_SLUGS):
        return False
    if question.category in ("technical_case", "algorithm_explanation"):
        return True
    combined = f"{question.prompt}\n{question.code or ''}".lower()
    if any(marker in combined for marker in _PYTHON_RUNTIME_PROMPT_MARKERS):
        return False
    return True


def question_lesson_stages(question: Question, track: str = "python_backend") -> frozenset[str]:
    """Map `(question, track)` to prerequisite learning stages (`stage_1`..`stage_5`) and lessons."""
    cluster = concept_cluster_for_question(question)
    qid = str(question.id).lower()
    is_java = track == "java_backend"

    if question.category == "programming_knowledge":
        if question.difficulty == "foundational":
            return frozenset({"stage_1", "JB01" if is_java else "PY01", "JB02" if is_java else "PY02"})
        if cluster == "asyncio" or "gil" in qid:
            return frozenset({"stage_3", "JB05" if is_java else "PY06"})
        return frozenset({"stage_1", "stage_2", "JB03" if is_java else "PY03", "JB04" if is_java else "PY04"})

    if question.category == "algorithm_explanation":
        if question.difficulty == "foundational":
            return frozenset({"stage_1", "stage_2", "JB03" if is_java else "PY02"})
        if cluster == "caching":
            return frozenset({"stage_4", "JB19" if is_java else "PY09"})
        return frozenset({"stage_2", "stage_3", "JB04" if is_java else "PY08"})

    if question.category == "technical_case":
        if cluster in {"caching"} or "rate_limiter" in qid:
            return frozenset({"stage_4", "JB19" if is_java else "PY09"})
        if "outbox" in qid or "webhook" in qid or "job_queue" in qid:
            return frozenset({"stage_3", "stage_4", "JB20" if is_java else "PY07"})
        return frozenset({"stage_2", "stage_3", "JB10" if is_java else "PY07"})

    # ai_code_review
    if "jwt" in qid or "hmac" in qid or "path_traversal" in qid or "sql_query" in qid:
        return frozenset({"stage_5", "JB16" if is_java else "PY12"})
    if question.difficulty == "foundational":
        return frozenset({"stage_4", "JB06" if is_java else "PY10"})
    return frozenset({"stage_4", "stage_5", "JB18" if is_java else "PY10", "JB21" if is_java else "PY11"})


def question_concept_tokens(question: Question) -> frozenset[str]:
    """Extract normalized technical tokens from question slug, cluster, and category."""
    cluster = concept_cluster_for_question(question)
    qid_clean = re.sub(r"\.(vi|en)\.v\d+$|\.v\d+$", "", str(question.id).lower())
    tokens = set(_TOKEN_RE.findall(qid_clean.replace(".", " ")))
    tokens.update(_TOKEN_RE.findall(cluster))
    if "sql" in tokens or "orm" in tokens or "deadlock" in tokens or "lock" in tokens:
        tokens.update({"sql", "postgres", "transaction", "orm", "database", "locking"})
    if "cache" in tokens or "lru" in tokens or cluster == "caching":
        tokens.update({"redis", "cache", "caching"})
    if "webhook" in tokens or "outbox" in tokens or "queue" in tokens:
        tokens.update({"kafka", "rabbitmq", "queue", "webhook", "messaging", "outbox"})
    if "jwt" in tokens or "hmac" in tokens or "traversal" in tokens:
        tokens.update({"jwt", "auth", "security", "owasp"})
    if "cursor" in tokens or "pagination" in tokens or "rate" in tokens:
        tokens.update({"rest", "api", "fastapi", "spring", "pagination"})
    if "asyncio" in tokens or "async" in tokens:
        tokens.update({"async", "asyncio", "concurrency"})
    return frozenset(tokens)


def coerce_jd_session_seed(
    *,
    jd_analysis_id: str,
    owner_token_hash: str,
    raw_seed: Any = None,
    jd_seed_resolver: JDSeedResolver | None = None,
    job_repo: JobPostingRepository | None = None,
) -> JDSessionSeed | None:
    """Resolve `JDSessionSeed` from explicit seed, service callback, or `JobPostingRepository`."""
    source = raw_seed
    if source is None and jd_seed_resolver is not None:
        source = jd_seed_resolver(jd_analysis_id, owner_token_hash)

    if isinstance(source, JDSessionSeed):
        return source

    if source is not None:
        getter = (lambda k, d=None: source.get(k, d)) if isinstance(source, Mapping) else (
            lambda k, d=None: getattr(source, k, d)
        )
        raw_weights = getter("skill_weights", {}) or {}
        skill_weights = {
            SkillId(str(k)): float(v)
            for k, v in (raw_weights.items() if isinstance(raw_weights, Mapping) else ())
            if float(v) > 0
        }
        must_have = tuple(
            SkillId(str(s))
            for s in (getter("must_have_skills", ()) or getter("must_have_skill_ids", ()) or ())
        )
        nice_to_have = tuple(
            SkillId(str(s))
            for s in (getter("nice_to_have_skills", ()) or getter("nice_to_have_skill_ids", ()) or ())
        )
        cand_qids = frozenset(
            QuestionId(str(q)) for q in (getter("candidate_question_ids", ()) or ())
        )
        topic_raw: list[str] = []
        raw_topic_ids = tuple(
            dict.fromkeys(
                str(val).strip()
                for val in (getter("topic_ids", ()) or ())
                if str(val).strip() in TOPIC_SPECS_BY_ID
            )
        )
        for field_name in ("topic_ids", "topic_keywords", "keywords"):
            vals = getter(field_name, ()) or ()
            for val in vals:
                topic_raw.extend(_TOKEN_RE.findall(str(val).lower().replace(".", " ")))
        return JDSessionSeed(
            analysis_id=jd_analysis_id,
            recommended_track=getter("recommended_track"),
            skill_weights=skill_weights,
            must_have_skills=must_have,
            nice_to_have_skills=nice_to_have,
            candidate_question_ids=cand_qids,
            topic_keywords=frozenset(topic_raw),
            included_topic_ids=raw_topic_ids,
        )

    if job_repo is not None:
        record: JobAnalysisRecord | None = job_repo.get_job_analysis(jd_analysis_id)
        if record is not None and record.posting.owner_token_hash == owner_token_hash:
            counts: dict[SkillId, float] = {}
            keywords: set[str] = set()
            for match in record.matched_skills:
                counts[match.skill_id] = counts.get(match.skill_id, 0.0) + 2.0
                keywords.update(_TOKEN_RE.findall(match.matched_term.lower()))
                keywords.update(_TOKEN_RE.findall(match.quote.lower()))
            raw_lower = record.posting.raw_text.lower()
            recommended_track: str | None = None
            if any(tok in raw_lower for tok in ("spring boot", "java", "hibernate", "jpa", "jvm")):
                if "python" not in raw_lower and "fastapi" not in raw_lower and "django" not in raw_lower:
                    recommended_track = "java_backend"
            return JDSessionSeed(
                analysis_id=jd_analysis_id,
                recommended_track=recommended_track,
                skill_weights=counts,
                must_have_skills=tuple(counts.keys()),
                topic_keywords=frozenset(keywords),
            )

    return None


def allocate_sainte_lague_slots(
    weights: Mapping[SkillId, float],
    extra_slots: int,
    *,
    base_counts: Mapping[SkillId, int] | None = None,
    max_per_skill: int = 3,
) -> tuple[SkillId, ...]:
    """Allocate `extra_slots` proportionally via Sainte-Lague odd divisors (1, 3, 5, ...)."""
    if extra_slots <= 0:
        return ()

    effective_weights = {skill: max(0.0, float(weights.get(skill, 0.0))) for skill in CANONICAL_SKILLS}
    if all(val == 0.0 for val in effective_weights.values()):
        # Balanced fallback across core backend pillars when JD has no in-scope matches.
        effective_weights = {
            SKILL_DATA_CONSISTENCY: 2.0,
            SKILL_PROGRAMMING: 1.5,
            SKILL_CODE_REVIEW: 1.5,
            SKILL_ALGORITHMS: 1.2,
        }

    allocated_extra: dict[SkillId, int] = {skill: 0 for skill in CANONICAL_SKILLS}
    current_total: dict[SkillId, int] = {
        skill: int((base_counts or {}).get(skill, 1)) for skill in CANONICAL_SKILLS
    }
    priority_order = {
        SKILL_DATA_CONSISTENCY: 0,
        SKILL_PROGRAMMING: 1,
        SKILL_CODE_REVIEW: 2,
        SKILL_ALGORITHMS: 3,
    }

    chosen_skills: list[SkillId] = []
    for _ in range(extra_slots):
        candidates = [
            skill
            for skill in CANONICAL_SKILLS
            if current_total[skill] < max_per_skill
        ]
        if not candidates:
            break
        best_skill = max(
            candidates,
            key=lambda s: (
                round(effective_weights[s] / (2 * allocated_extra[s] + 1), 8),
                effective_weights[s],
                -priority_order[s],
            ),
        )
        allocated_extra[best_skill] += 1
        current_total[best_skill] += 1
        chosen_skills.append(best_skill)

    return tuple(chosen_skills)


def _java_selection_notice(language: str, *, supplemented: int = 0, total: int = 6) -> str:
    if supplemented > 0:
        matched = total - supplemented
        if language == "en":
            return (
                f"Java Backend matched {matched} transferable questions and supplemented "
                f"{supplemented} foundational questions at the same level to complete {total} questions."
            )
        return (
            f"Lộ trình Java Backend hiện khớp {matched} câu hỏi Kiến trúc, SQL, Thuật toán và Bảo mật dùng chung; "
            f"hệ thống bổ sung {supplemented} câu nền tảng cùng cấp độ để đủ {total} câu đánh giá."
        )
    if language == "en":
        return (
            "Java Backend selects transferable Backend Architecture, SQL, Transaction, "
            "Algorithm, and Security questions from the reviewed bank (excluding Python-runtime-specific items)."
        )
    return (
        "Lộ trình Java Backend sử dụng bộ câu hỏi Kiến trúc Backend, SQL, Giao dịch, "
        "Thuật toán và Bảo mật dùng chung đã kiểm duyệt (đã loại bỏ các câu hỏi đặc thù runtime Python)."
    )


def _fallback_selection_notice(language: str, *, matched: int, total: int) -> str:
    supplemented = total - matched
    if language == "en":
        return (
            f"Reviewed bank matched {matched} filtered questions; supplemented "
            f"{supplemented} questions at the same level to complete {total} questions."
        )
    return (
        f"Kho câu hỏi đã duyệt hiện có {matched} câu khớp sát bộ lọc; hệ thống bổ sung "
        f"{supplemented} câu nền tảng Backend cùng cấp độ để đảm bảo đủ {total} câu đánh giá."
    )


class DiagnosticSelectionService:
    """Deterministic Submodular greedy selector for Diagnostic (Mode A/B) and 6-7 Q sessions."""

    def __init__(self, *, content_repo: ContentRepository) -> None:
        self._content_repo = content_repo

    def build_diagnostic_slots(
        self,
        *,
        target_count: int,
        jd_seed: JDSessionSeed | None = None,
    ) -> tuple[SelectionSlotSpec, ...]:
        """Build 6-7 scaffolded slots for Mode A (role-only) or Mode B (JD-seeded)."""
        if jd_seed is not None:
            # Mode B: 4 core pillars + Sainte-Lague JD-weighted slots (default 7 Q).
            raw_weights = dict(jd_seed.skill_weights)
            for skill_id in jd_seed.must_have_skills:
                raw_weights[skill_id] = raw_weights.get(skill_id, 0.0) + 2.0
            for skill_id in jd_seed.nice_to_have_skills:
                raw_weights[skill_id] = raw_weights.get(skill_id, 0.0) + 1.0

            pillars = (
                SelectionSlotSpec(
                    slot_id="pillar_prog",
                    category="programming_knowledge",
                    skill_id=SKILL_PROGRAMMING,
                    preferred_difficulty=(
                        "applied" if raw_weights.get(SKILL_PROGRAMMING, 0.0) >= 2.0 else "foundational"
                    ),
                ),
                SelectionSlotSpec(
                    slot_id="pillar_algo",
                    category="algorithm_explanation",
                    skill_id=SKILL_ALGORITHMS,
                    preferred_difficulty=(
                        "applied" if raw_weights.get(SKILL_ALGORITHMS, 0.0) >= 2.0 else "foundational"
                    ),
                ),
                SelectionSlotSpec(
                    slot_id="pillar_review",
                    category="ai_code_review",
                    skill_id=SKILL_CODE_REVIEW,
                    preferred_difficulty=(
                        "applied" if raw_weights.get(SKILL_CODE_REVIEW, 0.0) >= 2.0 else "foundational"
                    ),
                ),
                SelectionSlotSpec(
                    slot_id="pillar_case",
                    category="technical_case",
                    skill_id=SKILL_DATA_CONSISTENCY,
                    preferred_difficulty="applied",
                    require_replay_grounding=True,
                ),
            )
            extra_skills = allocate_sainte_lague_slots(
                raw_weights,
                max(0, target_count - 4),
                base_counts={s: 1 for s in CANONICAL_SKILLS},
                max_per_skill=3,
            )
            extra_slots = tuple(
                SelectionSlotSpec(
                    slot_id=f"jd_probe_{idx + 1}",
                    category=SKILL_TO_CATEGORY[skill_id],
                    skill_id=skill_id,
                    preferred_difficulty="applied",
                )
                for idx, skill_id in enumerate(extra_skills)
            )
            return pillars + extra_slots

        # Mode A: Scaffolded difficulty (3 foundational anchors -> 3..4 applied probes).
        base_six = (
            SelectionSlotSpec(
                slot_id="anchor_prog",
                category="programming_knowledge",
                skill_id=SKILL_PROGRAMMING,
                preferred_difficulty="foundational",
            ),
            SelectionSlotSpec(
                slot_id="anchor_algo",
                category="algorithm_explanation",
                skill_id=SKILL_ALGORITHMS,
                preferred_difficulty="foundational",
            ),
            SelectionSlotSpec(
                slot_id="anchor_review",
                category="ai_code_review",
                skill_id=SKILL_CODE_REVIEW,
                preferred_difficulty="foundational",
            ),
            SelectionSlotSpec(
                slot_id="core_case",
                category="technical_case",
                skill_id=SKILL_DATA_CONSISTENCY,
                preferred_difficulty="applied",
                require_replay_grounding=True,
            ),
            SelectionSlotSpec(
                slot_id="probe_logic",
                category="algorithm_explanation",
                skill_id=SKILL_ALGORITHMS,
                allowed_categories=("programming_knowledge", "algorithm_explanation"),
                allowed_skill_ids=(SKILL_PROGRAMMING, SKILL_ALGORITHMS),
                preferred_difficulty="applied",
            ),
            SelectionSlotSpec(
                slot_id="probe_system",
                category="ai_code_review",
                skill_id=SKILL_CODE_REVIEW,
                allowed_categories=("ai_code_review", "technical_case"),
                allowed_skill_ids=(SKILL_CODE_REVIEW, SKILL_DATA_CONSISTENCY),
                preferred_difficulty="applied",
            ),
        )
        if target_count <= 6:
            return base_six[:target_count]

        seventh = SelectionSlotSpec(
            slot_id="probe_calibration",
            category="technical_case",
            skill_id=SKILL_DATA_CONSISTENCY,
            allowed_categories=(
                "technical_case",
                "algorithm_explanation",
                "programming_knowledge",
                "ai_code_review",
            ),
            allowed_skill_ids=CANONICAL_SKILLS,
            preferred_difficulty="applied",
        )
        return (*base_six, seventh)

    def build_standard_slots(
        self,
        *,
        target_count: int,
        level: str = "intern_fresher",
        jd_seed: JDSessionSeed | None = None,
        skill_gap_weights: Mapping[SkillId, float] | None = None,
    ) -> tuple[SelectionSlotSpec, ...]:
        """Build 6-7 slots for standard practice sessions (level & gap/JD aware)."""
        if jd_seed is not None:
            return self.build_diagnostic_slots(target_count=target_count, jd_seed=jd_seed)

        is_fresher = level == "fresher"
        core_four = (
            SelectionSlotSpec(
                slot_id="std_prog",
                category="programming_knowledge",
                skill_id=SKILL_PROGRAMMING,
                preferred_difficulty="applied" if is_fresher else "foundational",
            ),
            SelectionSlotSpec(
                slot_id="std_case",
                category="technical_case",
                skill_id=SKILL_DATA_CONSISTENCY,
                preferred_difficulty="applied",
                require_replay_grounding=True,
            ),
            SelectionSlotSpec(
                slot_id="std_algo",
                category="algorithm_explanation",
                skill_id=SKILL_ALGORITHMS,
                preferred_difficulty="applied" if is_fresher else "foundational",
            ),
            SelectionSlotSpec(
                slot_id="std_review",
                category="ai_code_review",
                skill_id=SKILL_CODE_REVIEW,
                preferred_difficulty="foundational",
            ),
        )
        extra_count = max(0, target_count - 4)
        if skill_gap_weights and any(v > 0 for v in skill_gap_weights.values()):
            extra_skills = allocate_sainte_lague_slots(
                skill_gap_weights,
                extra_count,
                base_counts={s: 1 for s in CANONICAL_SKILLS},
                max_per_skill=2,
            )
            extra_slots = tuple(
                SelectionSlotSpec(
                    slot_id=f"std_gap_{idx + 1}",
                    category=SKILL_TO_CATEGORY[skill_id],
                    skill_id=skill_id,
                    preferred_difficulty="applied",
                )
                for idx, skill_id in enumerate(extra_skills)
            )
            return core_four + extra_slots

        depth_two = (
            SelectionSlotSpec(
                slot_id="std_depth_1",
                category="programming_knowledge",
                skill_id=SKILL_PROGRAMMING,
                allowed_categories=("programming_knowledge", "algorithm_explanation"),
                allowed_skill_ids=(SKILL_PROGRAMMING, SKILL_ALGORITHMS),
                preferred_difficulty="applied",
            ),
            SelectionSlotSpec(
                slot_id="std_depth_2",
                category="ai_code_review",
                skill_id=SKILL_CODE_REVIEW,
                allowed_categories=("ai_code_review", "technical_case"),
                allowed_skill_ids=(SKILL_CODE_REVIEW, SKILL_DATA_CONSISTENCY),
                preferred_difficulty="applied",
            ),
        )
        if target_count <= 6:
            return (*core_four, *depth_two)[:target_count]
        seventh = SelectionSlotSpec(
            slot_id="std_depth_3",
            category="technical_case",
            skill_id=SKILL_DATA_CONSISTENCY,
            allowed_categories=(
                "technical_case",
                "algorithm_explanation",
                "programming_knowledge",
                "ai_code_review",
            ),
            allowed_skill_ids=CANONICAL_SKILLS,
            preferred_difficulty="applied",
        )
        return (*core_four, *depth_two, seventh)

    def select_questions(
        self,
        *,
        eligible_questions: Sequence[Question],
        session_kind: SessionKind,
        language: str,
        level: str = "intern_fresher",
        track: str = "python_backend",
        target_count: int = 6,
        usage_counts: Mapping[QuestionId, int] | None = None,
        gap_priority: Mapping[SkillId, Mapping[str, float]] | None = None,
        jd_seed: JDSessionSeed | None = None,
    ) -> QuestionSelectionPlan:
        """Select `target_count` questions maximizing Submodular coverage & diversity."""
        resolved_usage = usage_counts or {}
        resolved_gaps = gap_priority or {}

        skill_gap_totals: dict[SkillId, float] = {
            skill_id: sum(crit_map.values())
            for skill_id, crit_map in resolved_gaps.items()
        }

        if session_kind is SessionKind.DIAGNOSTIC:
            slots = self.build_diagnostic_slots(target_count=target_count, jd_seed=jd_seed)
            base_bp = "blueprint.backend_intern_fresher.diagnostic_v1"
        else:
            slots = self.build_standard_slots(
                target_count=target_count,
                level=level,
                jd_seed=jd_seed,
                skill_gap_weights=skill_gap_totals,
            )
            base_bp = (
                "blueprint.backend_intern_fresher.deep_seven"
                if target_count >= 7
                else "blueprint.backend_intern_fresher.standard_six"
            )
        blueprint_id = f"{base_bp}.en" if language == "en" else base_bp

        # Hard-exclude questions belonging to any JD topics explicitly removed by the learner.
        effective_eligible = list(eligible_questions)
        if jd_seed is not None and jd_seed.excluded_question_ids:
            excluded_stems = {_question_stem_key(str(qid)) for qid in jd_seed.excluded_question_ids}
            non_excluded = [
                q
                for q in effective_eligible
                if q.id not in jd_seed.excluded_question_ids
                and _question_stem_key(str(q.id)) not in excluded_stems
            ]
            if len(non_excluded) >= target_count:
                effective_eligible = non_excluded

        # Filter primary pool for Java Backend transferable questions when requested.
        if track == "java_backend":
            primary_pool = [q for q in effective_eligible if is_java_transferable_question(q)]
        else:
            primary_pool = list(effective_eligible)

        # When JD exclusions remove topics from some pillar skills, relax affected slots so
        # selection stays strictly inside the non-excluded pool and prioritizes kept JD topics.
        if jd_seed is not None and jd_seed.excluded_topic_ids:
            included_skills = tuple(
                dict.fromkeys(
                    sid
                    for tid in jd_seed.included_topic_ids
                    if tid in TOPIC_SPECS_BY_ID
                    for sid in TOPIC_SPECS_BY_ID[tid].related_skill_ids
                    if sid in SKILL_TO_CATEGORY
                )
            )
            included_cats = tuple(dict.fromkeys(SKILL_TO_CATEGORY[s] for s in included_skills))
            all_avail_cats = tuple(dict.fromkeys(q.category for q in primary_pool)) or tuple(CATEGORY_TO_SKILL.keys())
            all_avail_skills = tuple(dict.fromkeys(CATEGORY_TO_SKILL[c] for c in all_avail_cats if c in CATEGORY_TO_SKILL)) or CANONICAL_SKILLS
            has_replay = any(q.replay_grounding is not None for q in primary_pool)

            focused_slots: list[SelectionSlotSpec] = []
            for slot in slots:
                slot_has_kept_skill = not included_skills or slot.skill_id in included_skills
                if slot_has_kept_skill:
                    focused_slots.append(
                        SelectionSlotSpec(
                            slot_id=slot.slot_id,
                            category=slot.category,
                            skill_id=slot.skill_id,
                            allowed_categories=slot.allowed_categories,
                            allowed_skill_ids=slot.allowed_skill_ids,
                            preferred_difficulty=slot.preferred_difficulty,
                            require_replay_grounding=slot.require_replay_grounding and has_replay,
                        )
                    )
                else:
                    focused_slots.append(
                        SelectionSlotSpec(
                            slot_id=slot.slot_id,
                            category=included_cats[0] if included_cats else slot.category,
                            skill_id=included_skills[0] if included_skills else slot.skill_id,
                            allowed_categories=included_cats or all_avail_cats,
                            allowed_skill_ids=included_skills or all_avail_skills,
                            preferred_difficulty=slot.preferred_difficulty,
                            require_replay_grounding=False,
                        )
                    )
            candidate_slots = tuple(focused_slots)
            if not missing_slot_coverage(candidate_slots, primary_pool):
                slots = candidate_slots
            elif missing_slot_coverage(slots, primary_pool):
                slots = tuple(
                    SelectionSlotSpec(
                        slot_id=slot.slot_id,
                        category=slot.category,
                        skill_id=slot.skill_id,
                        allowed_categories=all_avail_cats,
                        allowed_skill_ids=all_avail_skills,
                        preferred_difficulty=slot.preferred_difficulty,
                        require_replay_grounding=False,
                    )
                    for slot in slots
                )

        primary_ids = {q.id for q in primary_pool}
        using_fallback_pool = bool(missing_slot_coverage(slots, primary_pool))
        working_pool = list(effective_eligible) if using_fallback_pool else primary_pool

        # Map each candidate question to the included JD topics it covers (matched by ID or family stem).
        included_topics_by_qid: dict[QuestionId, frozenset[str]] = {}
        if jd_seed is not None and jd_seed.topic_question_map:
            topic_stems = {
                tid: {_question_stem_key(str(qid)) for qid in qids}
                for tid, qids in jd_seed.topic_question_map.items()
            }
            for q in working_pool:
                q_stem = _question_stem_key(str(q.id))
                matched_tids = tuple(
                    tid
                    for tid, qids in jd_seed.topic_question_map.items()
                    if q.id in qids or q_stem in topic_stems[tid]
                )
                if matched_tids:
                    included_topics_by_qid[q.id] = frozenset(matched_tids)

        # Normalize JD skill weights w_tilde(s) in [1.0, 2.0].
        raw_jd_weights: dict[SkillId, float] = {s: 0.0 for s in CANONICAL_SKILLS}
        if jd_seed is not None:
            for s, w in jd_seed.skill_weights.items():
                if s in raw_jd_weights:
                    raw_jd_weights[s] += float(w)
            for s in jd_seed.must_have_skills:
                if s in raw_jd_weights:
                    raw_jd_weights[s] += 2.0
            for s in jd_seed.nice_to_have_skills:
                if s in raw_jd_weights:
                    raw_jd_weights[s] += 1.0
        max_jd_w = max(raw_jd_weights.values(), default=0.0)
        normalized_skill_weights: dict[SkillId, float] = {
            s: (1.0 + (raw_jd_weights[s] / (max_jd_w + 1e-9)) if max_jd_w > 0 else 1.0)
            + 0.8 * min(1.0, skill_gap_totals.get(s, 0.0))
            for s in CANONICAL_SKILLS
        }

        crit_types_by_qid: dict[QuestionId, tuple[str, ...]] = {}
        for q in working_pool:
            rubric = self._content_repo.get_rubric(q.rubric_ref)
            if rubric is None:
                crit_types_by_qid[q.id] = ()
            else:
                crit_types_by_qid[q.id] = tuple(
                    dict.fromkeys(
                        c.criterion_type for c in rubric.criteria if c.criterion_type
                    )
                )

        max_per_category = (
            target_count
            if (jd_seed is not None and jd_seed.excluded_topic_ids)
            else (3 if jd_seed is not None else 2)
        )
        chosen: list[Question] = []
        chosen_ids: set[QuestionId] = set()
        chosen_clusters: set[str] = set()
        covered_jd_topics: set[str] = set()
        skill_counts: dict[SkillId, int] = {s: 0 for s in CANONICAL_SKILLS}
        crit_counts: dict[str, int] = {}
        category_counts: dict[str, int] = {}
        covered_lessons: set[str] = set()
        total_stage_norm = 12.0 if track == "python_backend" else 16.0

        for idx, slot in enumerate(slots):
            remaining_slots = slots[idx + 1 :]
            base_candidates = [
                q
                for q in working_pool
                if q.id not in chosen_ids and slot_accepts_question(slot, q)
            ]

            # Prefer candidates respecting replay_grounding, concept_cluster uniqueness,
            # and category balance, relaxing soft constraints only if needed.
            filtered_tiers: list[list[Question]] = [
                [
                    q
                    for q in base_candidates
                    if concept_cluster_for_question(q) not in chosen_clusters
                    and category_counts.get(q.category, 0) < max_per_category
                    and (not slot.require_replay_grounding or q.replay_grounding is not None)
                ],
                [
                    q
                    for q in base_candidates
                    if concept_cluster_for_question(q) not in chosen_clusters
                ],
                base_candidates,
            ]

            def submodular_score(question: Question) -> float:
                # 1. Concave skill coverage marginal gain
                delta_skill = sum(
                    normalized_skill_weights.get(s, 1.0)
                    * (sqrt(skill_counts.get(s, 0) + 1) - sqrt(skill_counts.get(s, 0)))
                    for s in question.skill_ids
                )
                # 2. Criterion type marginal coverage gain across all 7 criterion types
                q_crits = crit_types_by_qid.get(question.id, ())
                delta_crit = (
                    sum(1.0 / (1.0 + crit_counts.get(ct, 0)) for ct in q_crits)
                    / max(1, len(q_crits))
                )
                # Add gap criterion bonus when learner has confirmed rubric gaps
                gap_bonus = sum(
                    resolved_gaps.get(s, {}).get(ct, 0.0)
                    for s in question.skill_ids
                    for ct in q_crits
                )
                # 3. Prerequisite learning stage gain
                q_lessons = question_lesson_stages(question, track)
                new_lessons = len(q_lessons - covered_lessons)
                delta_lesson = new_lessons / total_stage_norm
                # 4. Scaffolded difficulty calibration
                phi_diff = (
                    1.0
                    if slot.preferred_difficulty is not None
                    and question.difficulty == slot.preferred_difficulty
                    else 0.0
                )
                # 5. JD topic/question overlap + active topic coverage bonus
                psi_jd = 0.0
                jd_topic_bonus = 0.0
                if jd_seed is not None:
                    q_inc_topics = included_topics_by_qid.get(question.id, frozenset())
                    uncovered_inc = q_inc_topics - covered_jd_topics
                    if uncovered_inc:
                        jd_topic_bonus = 6.5 * min(2, len(uncovered_inc))
                    elif q_inc_topics and jd_seed.excluded_topic_ids:
                        jd_topic_bonus = 2.5
                    if question.id in jd_seed.candidate_question_ids or q_inc_topics:
                        psi_jd = 1.0
                    elif jd_seed.topic_keywords:
                        q_tokens = question_concept_tokens(question)
                        overlap = len(q_tokens & jd_seed.topic_keywords)
                        psi_jd = min(1.0, overlap / max(1, min(4, len(q_tokens))))
                # 6. Primary pool preference (when fallback pool had to be opened)
                primary_bonus = 6.0 if (using_fallback_pool and question.id in primary_ids) else 0.0
                # 7. Owner exposure penalty
                exposure = float(resolved_usage.get(question.id, 0))

                return (
                    3.0 * delta_skill
                    + 2.0 * delta_crit
                    + 1.2 * gap_bonus
                    + 1.5 * delta_lesson
                    + 1.5 * phi_diff
                    + 2.5 * psi_jd
                    + jd_topic_bonus
                    + primary_bonus
                    - 4.0 * exposure
                )

            picked: Question | None = None
            for tier in filtered_tiers:
                if not tier:
                    continue
                ranked = sorted(
                    tier,
                    key=lambda q: (
                        -round(submodular_score(q), 6),
                        resolved_usage.get(q.id, 0),
                        str(q.id),
                    ),
                )
                for candidate in ranked:
                    remaining_pool = [
                        q
                        for q in working_pool
                        if q.id not in chosen_ids and q.id != candidate.id
                    ]
                    if not missing_slot_coverage(remaining_slots, remaining_pool):
                        picked = candidate
                        break
                if picked is not None:
                    break

            if picked is None:
                raise RuntimeError(f"Unable to satisfy slot {slot.slot_id} from eligible pool.")

            chosen.append(picked)
            chosen_ids.add(picked.id)
            chosen_clusters.add(concept_cluster_for_question(picked))
            category_counts[picked.category] = category_counts.get(picked.category, 0) + 1
            for s in picked.skill_ids:
                skill_counts[s] = skill_counts.get(s, 0) + 1
            for ct in crit_types_by_qid.get(picked.id, ()):
                crit_counts[ct] = crit_counts.get(ct, 0) + 1
            covered_lessons.update(question_lesson_stages(picked, track))
            covered_jd_topics.update(included_topics_by_qid.get(picked.id, ()))

        supplemented = sum(1 for q in chosen if q.id not in primary_ids)
        notice: str | None = None
        if track == "java_backend":
            notice = _java_selection_notice(
                language, supplemented=supplemented, total=len(chosen)
            )
        elif supplemented > 0:
            notice = _fallback_selection_notice(
                language, matched=len(chosen) - supplemented, total=len(chosen)
            )

        return QuestionSelectionPlan(
            question_refs=tuple(q.ref for q in chosen),
            session_kind=session_kind,
            track=track,
            blueprint_id=blueprint_id,
            selection_notice=notice,
        )


__all__ = [
    "CANONICAL_SKILLS",
    "CATEGORY_TO_SKILL",
    "DiagnosticSelectionService",
    "JDSeedResolver",
    "JDSessionSeed",
    "QuestionSelectionPlan",
    "SKILL_ALGORITHMS",
    "SKILL_CODE_REVIEW",
    "SKILL_DATA_CONSISTENCY",
    "SKILL_PROGRAMMING",
    "SKILL_TO_CATEGORY",
    " SUPPORTED_SESSION_LEVELS".strip(),
    "SUPPORTED_TRACKS",
    "SelectionSlotSpec",
    "allocate_sainte_lague_slots",
    "apply_jd_topic_exclusions",
    "coerce_jd_session_seed",
    "concept_cluster_for_question",
    "is_java_transferable_question",
    "question_concept_tokens",
    "question_lesson_stages",
    "resolve_target_question_count",
    "topic_has_direct_interview_questions",
]
