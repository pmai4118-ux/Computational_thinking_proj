"""Hybrid LinkedIn JD analysis, 3-group D11 preparation pack, and cross-feature seeds."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
import inspect
import re
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import uuid4

from source.Model.competency_profile import (
    CompetencyProfileEntry,
    CompetencyState,
    compute_criterion_display_status,
)
from source.Model.evaluation import CriterionStatus, EvaluationStatus
from source.Model.exercise import Exercise
from source.Model.ids import ExerciseId, QuestionId, SkillId
from source.Model.interview import Answer, Session
from source.Model.learning_path import LearningRequirement
from source.service.learning_requirements import learning_requirements, required_technology
from source.Model.job_posting import (
    AIEnrichmentStatus,
    JDAITopicGuidance,
    JDDetectedMetadata,
    JDSectionKind,
    JDTopicEvidenceSpan,
    JDTopicExtraction,
    JDWorkflowItem,
    JobAnalysisRecord,
    JobPosting,
    JobSkillEvidence,
    RequirementTier,
    UnmatchedJobTerm,
)
from source.Model.question import Question
from source.Model.repositories.interfaces import (
    ContentRepository,
    EvaluationRepository,
    JobPostingRepository,
    SessionRepository,
)
from source.service.competency_profile_service import CompetencyProfileService
from source.service.content_localization_service import translate as translate_content
from source.service.jd_preprocessor import PreprocessedJD, preprocess_linkedin_jd
from source.service.jd_taxonomy import (
    JDTopicSpec,
    LESSON_CATALOG_METADATA,
    LessonCatalogEntry,
    PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS,
    TOPIC_SPECS_BY_ID,
    extract_jd_taxonomy,
    get_topic_question_ids,
    is_python_runtime_specific_question,
)
from source.service.question_metadata_service import get_card_copy
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError
from source.service.providers.jd_provider import FixtureJDPrepAdvisor, JDPrepAdvisor

NORMALIZATION_VERSION = "jd_hybrid/v2"
MAX_JD_TEXT_LENGTH = 30_000
_MAX_IN_PROCESS_RECORD_CACHE = 128

_CRITERION_TYPE_LABELS: dict[str, str] = {
    "behavior_explanation": "Giải thích hành vi mã",
    "contract_preservation": "Giữ hợp đồng & hành vi bên gọi",
    "test_design": "Thiết kế ca kiểm thử",
    "failure_analysis": "Phân tích lỗi & tranh chấp",
    "invariant_preservation": "Bảo vệ bất biến dữ liệu",
    "correctness_argument": "Lập luận tính đúng đắn",
    "complexity_analysis": "Phân tích độ phức tạp",
}

_CRITERION_TYPE_LABELS_EN: dict[str, str] = {
    "behavior_explanation": "Code behavior explanation",
    "contract_preservation": "Caller & API contract preservation",
    "test_design": "Test case design",
    "failure_analysis": "Failure & concurrency analysis",
    "invariant_preservation": "Data invariant preservation",
    "correctness_argument": "Correctness reasoning",
    "complexity_analysis": "Complexity analysis",
}

_REQUIREMENT_TIER_LABELS: dict[str, str] = {
    "must_have": "Bắt buộc",
    "nice_to_have": "Điểm cộng",
    "context_only": "Ngữ cảnh tham khảo",
}

_REQUIREMENT_TIER_LABELS_EN: dict[str, str] = {
    "must_have": "Core requirement",
    "nice_to_have": "Nice-to-have",
    "context_only": "Reference context",
}

_PROFILE_STATE_LABELS: dict[str, str] = {
    "observed_strength": "Đã vững trong hồ sơ",
    "needs_practice": "Cần luyện thêm",
    "unresolved": "Chưa đủ bằng chứng",
    "unobserved": "Chưa kiểm tra",
}

_PROFILE_STATE_LABELS_EN: dict[str, str] = {
    "observed_strength": "Grounded in profile",
    "needs_practice": "Needs practice",
    "unresolved": "Insufficient evidence",
    "unobserved": "Untested",
}

_SKILL_LABELS_EN: dict[str, str] = {
    "skill.programming.code_semantics": "Explaining Code Behavior & Semantics",
    "skill.backend.data_consistency": "Maintaining Backend Data Consistency",
    "skill.algorithms.correctness_and_complexity": "Algorithmic Correctness & Complexity",
    "skill.engineering.code_review_and_verification": "Code Review & Edge-Case Verification",
}

_EXERCISE_TRANSLATIONS_EN: dict[str, tuple[str, str]] = {
    "exercise.programming.mutable_defaults_and_binding": (
        "Isolating Mutable Defaults and Late-Bound Closure Variables in Python",
        "Practice distinguishing definition-time vs call-time binding in Python while preserving caller parameter contracts (~25 min est.).",
    ),
    "exercise.backend.atomic_transaction_locking": (
        "Preserving Data Invariants with Atomic Updates and Canonical Row Locking",
        "Analyze check-then-act race windows and multi-row lock cycles across DB connections, then implement atomic updates preserving balance/stock invariants (~30 min est.).",
    ),
    "exercise.backend.rollback_invariant_test": (
        "Writing Concurrency and Rollback Invariant Tests for Inventory Deductions",
        "Design two independent verification tests: (1) concurrent requests competing for the last unit in stock and (2) injected failure proving full rollback (~25 min est.).",
    ),
    "exercise.algorithms.loop_invariant_and_bounds": (
        "Loop Invariants, Complexity Bounds, and Array/Stack Edge-Case Matrices",
        "Write a 3-step correctness argument (initialization, maintenance, termination), analyze time/space bounds, and verify boundary inputs (~30 min est.).",
    ),
    "exercise.engineering.contract_and_security_review": (
        "Independent Review of Suggested Code: Output Contracts, Complexity & SQL Parameterization",
        "Audit suggested code against function contracts (empty-input behavior, Big-O guarantees, parameterized SQL) and write counterexample tests (~25 min est.).",
    ),
}

_LEGACY_QUESTION_TITLES: dict[str, tuple[str, str]] = {
    "algo.c04.balanced_brackets_stack.v1": (
        "Kiểm tra dấu ngoặc bằng ngăn xếp",
        "Validate brackets using a stack",
    ),
    "algo.c04.bisect_left_bounds.v1": (
        "Tìm vị trí chèn bằng tìm kiếm nhị phân",
        "Find insertion index with binary search",
    ),
    "case.c03.inventory_race.v1": (
        "Hai yêu cầu, một sản phẩm cuối cùng",
        "Two concurrent requests, one last item in stock",
    ),
    "case.c03.transfer_deadlock.v1": (
        "Tránh deadlock khi chuyển tiền",
        "Prevent deadlocks during wallet transfers",
    ),
    "prog.c02.closure_late_binding.v1": (
        "Closure và thời điểm gắn giá trị",
        "Closures and late variable binding",
    ),
    "prog.c02.mutable_default_arg.v1": (
        "Tham số mặc định có thể thay đổi",
        "Mutable default arguments in Python",
    ),
    "review.c05.binary_search_precheck.v1": (
        "Điều kiện trước khi tìm kiếm nhị phân",
        "Preconditions before binary search",
    ),
    "review.c05.sql_query_parameterization.v1": (
        "Truy vấn SQL với tham số an toàn",
        "Safe parameterized SQL queries",
    ),
}

_QUESTION_VARIANT_RE = re.compile(r"\.(?:vi|en)\.(v\d+)$")
_VI_DIACRITIC_RE = re.compile(
    r"[àáạảãăắằặẳẵâấầậẩẫèéẹẻẽêếềệểễìíịỉĩòóọỏõôốồộổỗơớờợởỡùúụủũưứừựửữỳýỵỷỹđ]",
    re.I,
)


def _question_family_stem(qid: QuestionId | str) -> str:
    return _QUESTION_VARIANT_RE.sub(r".\1", str(qid))


@dataclass(frozen=True, slots=True)
class _TopicQuestionEval:
    """Latest completed question evaluation for an owner, preserving session track & family stem."""

    question_id: QuestionId
    question_stem: str
    session_track: str
    evaluated_at: datetime
    met_count: int
    partial_count: int
    unmet_count: int
    unresolved_count: int
    weak_criterion_types: tuple[str, ...]
    gap_ratio: float


class JobAnalysisError(ValueError):
    """Base error for JD import and skill-gap workflows."""


class JobAnalysisNotFoundError(JobAnalysisError):
    """Raised when a requested job analysis ID does not exist."""


class JobAnalysisForbiddenError(JobAnalysisError):
    """Raised when a job analysis belongs to a different browser/account owner."""


class JobAnalysisConflictError(JobAnalysisError):
    """Raised when AI preparation enrichment is already in progress for the JD."""


@dataclass(frozen=True, slots=True)
class SkillGapItem:
    """Legacy 4-skill gap item preserved for full API backward compatibility."""

    skill_id: SkillId
    skill_label: str
    profile_state: str  # "observed_strength" | "needs_practice" | "unresolved" | "unobserved"
    evidence: tuple[JobSkillEvidence, ...]
    weak_criterion_types: tuple[str, ...]
    recommended_exercises: tuple[Exercise, ...]
    explanation: str


@dataclass(frozen=True, slots=True)
class JDHighlightSpan:
    """Non-overlapping highlight span for Figma `D11` left-pane JD reader."""

    start_offset: int
    end_offset: int
    quote: str
    highlight_kind: Literal["in_scope", "out_of_scope"]
    topic_id: str
    topic_label: str
    requirement_tier: str


@dataclass(frozen=True, slots=True)
class JDRecommendedQuestion:
    """Approved bank question mapped deterministically to a JD topic (no answer leaked)."""

    question_id: QuestionId
    version: int
    category: str
    difficulty: str
    language: str
    prompt_excerpt: str
    rubric_criteria_labels: tuple[str, ...]
    has_decision_replay: bool
    title: str = ""


@dataclass(frozen=True, slots=True)
class JDStrengthTopicItem:
    """Group 1 (`Đã có căn cứ trong hồ sơ`) item on Figma `D11`."""

    topic_id: str
    topic_label: str
    related_skill_ids: tuple[SkillId, ...]
    profile_state: Literal["observed_strength"]
    status_label: str
    requirement_tier: Literal["must_have", "nice_to_have"]
    requirement_label: str
    evidence: tuple[JDTopicEvidenceSpan, ...]
    explanation: str


@dataclass(frozen=True, slots=True)
class JDNeedsTrainingTopicItem:
    """Group 2 (`Cần luyện thêm`) actionable preparation item ordered by deterministic `P(t)`."""

    topic_id: str
    topic_label: str
    coverage_kind: Literal["assessed_in_bank", "roadmap_and_checklist"]
    related_skill_ids: tuple[SkillId, ...]
    profile_state: Literal["needs_practice", "unresolved", "unobserved"]
    status_label: str
    score: None
    weak_criterion_types: tuple[str, ...]
    priority_score: float
    requirement_tier: Literal["must_have", "nice_to_have"]
    requirement_label: str
    evidence: tuple[JDTopicEvidenceSpan, ...]
    jd_role_usage: str
    subtopics_to_review: tuple[str, ...]
    likely_interview_angles: tuple[str, ...]
    practical_mini_task: str | None
    recommended_questions: tuple[JDRecommendedQuestion, ...]
    recommended_exercises: tuple[Exercise, ...]
    recommended_lessons: tuple[LessonCatalogEntry, ...]
    explanation: str


@dataclass(frozen=True, slots=True)
class JDOutOfScopeTopicItem:
    """Group 3 (`Ngoài phạm vi bộ câu hỏi hiện tại`) transparent dashed-box item on `D11`."""

    topic_id: str
    topic_label: str
    requirement_tier: Literal["must_have", "nice_to_have", "context_only"]
    requirement_label: str
    evidence: tuple[JDTopicEvidenceSpan, ...]
    orientation_note: str


@dataclass(frozen=True, slots=True)
class JDSessionSeed:
    """Cross-feature handoff seed from JD analysis into `D03` 6-7 question sessions / diagnostic."""

    analysis_id: str
    recommended_track: Literal["python_backend", "java_backend"]
    detected_seniority: str
    skill_weights: dict[SkillId, float]
    must_have_skill_ids: tuple[SkillId, ...]
    priority_criterion_types: tuple[str, ...]
    candidate_question_ids: tuple[QuestionId, ...]
    topic_ids: tuple[str, ...]
    topic_weights: dict[str, float]

    @property
    def must_have_skills(self) -> tuple[SkillId, ...]:
        return self.must_have_skill_ids


@dataclass(frozen=True, slots=True)
class JDLearningSeed:
    """Cross-feature handoff seed from JD analysis into `D10` 5-stage personalized learning path."""

    analysis_id: str
    recommended_language: Literal["python", "java"] | None
    recommended_technology: Literal["python", "java"] | None
    recommended_track: Literal["python_backend", "java_backend"] | None
    topics: tuple[LearningRequirement, ...]
    target_lesson_ids: tuple[str, ...]
    lesson_priorities: dict[str, float]
    lesson_reasons: dict[str, tuple[str, ...]]
    topic_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "analysis_id": self.analysis_id,
            "recommended_language": self.recommended_language,
            "recommended_technology": self.recommended_technology,
            "topics": [row.model_dump(mode="json") for row in self.topics],
            "recommended_track": self.recommended_track,
            "target_lesson_ids": self.target_lesson_ids,
            "lesson_priorities": dict(self.lesson_priorities),
            "lesson_reasons": {k: tuple(v) for k, v in self.lesson_reasons.items()},
            "topic_ids": self.topic_ids,
        }

    def get(self, key: str, default: Any = None) -> Any:
        return self.to_dict().get(key, default)


@dataclass(frozen=True, slots=True)
class JDPreparationPack:
    """Complete structured preparation payload powering Figma `D11` 3 comparison groups."""

    role_summary: str
    seniority_note: str | None
    recommended_track: Literal["python_backend", "java_backend"]
    recommended_language: Literal["python", "java"]
    workflows: tuple[JDWorkflowItem, ...]
    grounded_strengths: tuple[JDStrengthTopicItem, ...]
    needs_training_items: tuple[JDNeedsTrainingTopicItem, ...]
    out_of_scope_items: tuple[JDOutOfScopeTopicItem, ...]
    session_seed: JDSessionSeed
    learning_seed: JDLearningSeed


@dataclass(frozen=True, slots=True)
class JobGapReport:
    """Complete JD gap & preparation report returned by `JobAnalysisService`."""

    record: JobAnalysisRecord
    skill_gaps: tuple[SkillGapItem, ...]
    matched_catalog_skill_count: int
    strength_count: int
    needs_practice_count: int
    unobserved_count: int
    unresolved_count: int
    unmatched_term_count: int
    summary_note: str
    highlight_spans: tuple[JDHighlightSpan, ...] = ()
    preparation_pack: JDPreparationPack | None = None


def _clean_optional(value: str | None, *, max_length: int) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if len(stripped) > max_length:
        raise JobAnalysisError(f"Trường thông tin vượt quá {max_length} ký tự.")
    return stripped


def _validate_source_url(raw_url: str | None) -> str | None:
    cleaned = _clean_optional(raw_url, max_length=1000)
    if cleaned is None:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise JobAnalysisError("Liên kết nguồn JD phải bắt đầu bằng http:// hoặc https:// hợp lệ.")
    return cleaned


def _order_exercises_with_prerequisites(
    target_ids: tuple[ExerciseId, ...],
    exercises_by_id: dict[ExerciseId, Exercise],
) -> tuple[Exercise, ...]:
    """Return exercises in deterministic prerequisite-first topological order."""
    ordered: list[Exercise] = []
    visited: set[ExerciseId] = set()
    visiting: set[ExerciseId] = set()

    def visit(ex_id: ExerciseId) -> None:
        if ex_id in visited or ex_id in visiting:
            return
        ex = exercises_by_id.get(ex_id)
        if ex is None:
            return
        visiting.add(ex_id)
        for prereq_id in ex.prerequisite_ids:
            visit(prereq_id)
        visiting.remove(ex_id)
        visited.add(ex_id)
        ordered.append(ex)

    for tid in target_ids:
        visit(tid)
    return tuple(ordered)


def compute_topic_priority_score(
    *,
    requirement_tier: RequirementTier,
    profile_state: str,
    coverage_kind: str,
    max_selection_priority: float,
    in_workflow: bool,
) -> float:
    """Compute deterministic priority score `P(t)` in `[0, 100]` (never invented by LLM)."""
    w_tier = {
        RequirementTier.MUST_HAVE: 1.0,
        RequirementTier.NICE_TO_HAVE: 0.55,
        RequirementTier.CONTEXT_ONLY: 0.25,
    }.get(requirement_tier, 0.55)

    if profile_state == "needs_practice":
        clamped_sel = max(0.0, min(1.0, max_selection_priority))
        w_gap = 0.75 + 0.25 * clamped_sel
    elif profile_state == "unresolved":
        # Distinct from needs_practice (0 score) and unobserved; requires verification without penalty.
        w_gap = 0.70
    elif profile_state == "unobserved":
        w_gap = 0.65 if coverage_kind == "assessed_in_bank" else 0.50
    else:
        w_gap = 0.15

    w_workflow = 1.0 if in_workflow else 0.30
    return round(100.0 * (0.45 * w_tier + 0.40 * w_gap + 0.15 * w_workflow), 2)


def _prompt_excerpt(prompt: str, max_chars: int = 160) -> str:
    single_line = " ".join(prompt.split())
    if len(single_line) <= max_chars:
        return single_line
    limit = max(1, max_chars - 1)
    cut = single_line[:limit]
    if not single_line[limit].isspace():
        ws = cut.rfind(" ")
        if ws >= max(16, limit // 2):
            cut = cut[:ws]
    return cut.rstrip(" ,;:-") + "…"


class JobAnalysisService:
    """Import raw JD text, extract 2-tier topics, enrich safely via AI, and compute D11 prep pack."""

    def __init__(
        self,
        *,
        content_repo: ContentRepository,
        job_repo: JobPostingRepository,
        profile_service: CompetencyProfileService,
        jd_advisor: JDPrepAdvisor | None = None,
        session_repo: SessionRepository | None = None,
        evaluation_repo: EvaluationRepository | None = None,
    ) -> None:
        self._content_repo = content_repo
        self._job_repo = job_repo
        self._profile_service = profile_service
        self._jd_advisor = jd_advisor
        self._session_repo = session_repo
        self._evaluation_repo = evaluation_repo
        self._recent_records: OrderedDict[str, JobAnalysisRecord] = OrderedDict()

    @staticmethod
    def _call_advisor(
        advisor: JDPrepAdvisor,
        *,
        posting: JobPosting,
        preprocessed: PreprocessedJD,
        topic_extractions: tuple[JDTopicExtraction, ...],
        preferred_language: str = "vi",
    ) -> Any:
        try:
            params = inspect.signature(advisor.advise).parameters
        except (TypeError, ValueError):
            params = {}
        if "preferred_language" in params:
            return advisor.advise(
                posting=posting,
                preprocessed=preprocessed,
                topic_extractions=topic_extractions,
                preferred_language=preferred_language,
            )
        return advisor.advise(
            posting=posting,
            preprocessed=preprocessed,
            topic_extractions=topic_extractions,
        )

    def _remember_record(self, record: JobAnalysisRecord) -> None:
        pid = record.posting.id
        self._recent_records[pid] = record
        self._recent_records.move_to_end(pid)
        while len(self._recent_records) > _MAX_IN_PROCESS_RECORD_CACHE:
            self._recent_records.popitem(last=False)

    def _hydrate_record(self, record: JobAnalysisRecord) -> tuple[JobAnalysisRecord, PreprocessedJD]:
        """Ensure legacy or partially-persisted rows carry full v2 metadata & topic extractions."""
        cached = self._recent_records.get(record.posting.id)
        if (
            cached is not None
            and cached.posting.owner_token_hash == record.posting.owner_token_hash
            and record.detected_metadata is None
            and not record.topic_extractions
            and record.ai_enrichment is None
            and record.ai_prep_status is AIEnrichmentStatus.PENDING
        ):
            record = cached

        preprocessed = preprocess_linkedin_jd(record.posting.raw_text)
        if record.detected_metadata is not None and record.topic_extractions:
            topic_ids = {ext.topic_id for ext in record.topic_extractions}
            if "topic.devops.docker_ci_deployment" in topic_ids and any(
                ut.term_label == "Docker / Container" for ut in record.unmatched_terms
            ):
                cleaned_unmatched = tuple(
                    ut for ut in record.unmatched_terms if ut.term_label != "Docker / Container"
                )
                record = replace(record, unmatched_terms=cleaned_unmatched)
            return record, preprocessed

        known_skill_ids = {skill.id for skill in self._content_repo.list_skills()}
        tax = extract_jd_taxonomy(preprocessed, known_skill_ids=known_skill_ids)
        hydrated = JobAnalysisRecord(
            posting=record.posting,
            matched_skills=record.matched_skills or tax.matched_skills,
            unmatched_terms=record.unmatched_terms or tax.unmatched_terms,
            detected_metadata=record.detected_metadata or preprocessed.metadata,
            topic_extractions=record.topic_extractions or tax.topic_extractions,
            ai_enrichment=record.ai_enrichment,
            ai_prep_status=record.ai_prep_status,
            ai_failure_code=record.ai_failure_code,
            ai_failure_message=record.ai_failure_message,
            ai_retryable=record.ai_retryable,
        )
        return hydrated, preprocessed

    @staticmethod
    def _project_matched_skills_from_topics(
        topic_extractions: tuple[JDTopicExtraction, ...],
        known_skill_ids: set[SkillId],
        existing_skills: tuple[JobSkillEvidence, ...],
    ) -> tuple[JobSkillEvidence, ...]:
        by_key: dict[tuple[SkillId, int, int], JobSkillEvidence] = {
            (ev.skill_id, ev.start_offset, ev.end_offset): ev for ev in existing_skills
        }
        for ext in topic_extractions:
            if ext.requirement_tier is RequirementTier.CONTEXT_ONLY:
                continue
            spec = TOPIC_SPECS_BY_ID.get(ext.topic_id)
            if spec is None:
                continue
            for skill_id in spec.related_skill_ids:
                if known_skill_ids and skill_id not in known_skill_ids:
                    continue
                for sp in ext.evidence_spans:
                    key = (skill_id, sp.start_offset, sp.end_offset)
                    if key not in by_key:
                        by_key[key] = JobSkillEvidence(
                            skill_id=skill_id,
                            matched_term=spec.label_vi,
                            quote=sp.quote,
                            start_offset=sp.start_offset,
                            end_offset=sp.end_offset,
                        )
        return tuple(sorted(by_key.values(), key=lambda ev: (str(ev.skill_id), ev.start_offset, ev.end_offset)))

    def analyze_jd(
        self,
        *,
        owner_token_hash: str,
        raw_text: str,
        title: str | None = None,
        company: str | None = None,
        source_url: str | None = None,
        published_at: str | None = None,
        ai_mode: Literal["inline", "deterministic_only"] = "inline",
        preferred_language: Literal["vi", "en"] = "vi",
    ) -> JobGapReport:
        if not owner_token_hash or not owner_token_hash.strip():
            raise JobAnalysisError("Thiếu định danh tài khoản để lưu phân tích JD.")
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise JobAnalysisError("Vui lòng dán nội dung mô tả công việc (JD) trước khi phân tích.")
        if len(raw_text) > MAX_JD_TEXT_LENGTH:
            raise JobAnalysisError(
                f"Nội dung JD quá dài ({len(raw_text)} ký tự; tối đa {MAX_JD_TEXT_LENGTH} ký tự)."
            )

        clean_title = _clean_optional(title, max_length=200)
        clean_company = _clean_optional(company, max_length=200)
        clean_url = _validate_source_url(source_url)
        clean_published = _clean_optional(published_at, max_length=64)

        known_skill_ids = {skill.id for skill in self._content_repo.list_skills()}
        preprocessed = preprocess_linkedin_jd(raw_text)
        tax_result = extract_jd_taxonomy(preprocessed, known_skill_ids=known_skill_ids)

        # Keep JobPosting.raw_text 100% immutable and title/company None when omitted by caller!
        posting = JobPosting(
            id=f"jd.{uuid4().hex[:12]}",
            owner_token_hash=owner_token_hash,
            raw_text=raw_text,
            collected_at=datetime.now(UTC),
            normalization_version=NORMALIZATION_VERSION,
            title=clean_title,
            company=clean_company,
            source_url=clean_url,
            published_at=clean_published,
        )

        run_ai = self._jd_advisor is not None and ai_mode == "inline"
        initial_record = JobAnalysisRecord(
            posting=posting,
            matched_skills=tax_result.matched_skills,
            unmatched_terms=tax_result.unmatched_terms,
            detected_metadata=preprocessed.metadata,
            topic_extractions=tax_result.topic_extractions,
            ai_enrichment=None,
            ai_prep_status=AIEnrichmentStatus.GENERATING if run_ai else AIEnrichmentStatus.PENDING,
        )
        # Save deterministic extraction first so a subsequent AI failure/timeout never loses the JD!
        saved = self._job_repo.save_job_analysis(initial_record)
        self._remember_record(saved)

        if run_ai and self._jd_advisor is not None:
            try:
                adv_result = self._call_advisor(
                    self._jd_advisor,
                    posting=posting,
                    preprocessed=preprocessed,
                    topic_extractions=tax_result.topic_extractions,
                    preferred_language=preferred_language,
                )
                merged_skills = self._project_matched_skills_from_topics(
                    adv_result.topic_extractions,
                    known_skill_ids,
                    tax_result.matched_skills,
                )
                enriched_record = JobAnalysisRecord(
                    posting=posting,
                    matched_skills=merged_skills,
                    unmatched_terms=tax_result.unmatched_terms,
                    detected_metadata=preprocessed.metadata,
                    topic_extractions=adv_result.topic_extractions,
                    ai_enrichment=adv_result.enrichment,
                    ai_prep_status=AIEnrichmentStatus.COMPLETED,
                    ai_failure_code=None,
                    ai_failure_message=None,
                    ai_retryable=False,
                )
                saved = self._job_repo.save_job_analysis(enriched_record)
                self._remember_record(saved)
            except ProviderFailureError as error:
                failed_record = JobAnalysisRecord(
                    posting=posting,
                    matched_skills=tax_result.matched_skills,
                    unmatched_terms=tax_result.unmatched_terms,
                    detected_metadata=preprocessed.metadata,
                    topic_extractions=tax_result.topic_extractions,
                    ai_enrichment=None,
                    ai_prep_status=AIEnrichmentStatus.FAILED,
                    ai_failure_code=error.code,
                    ai_failure_message=error.message,
                    ai_retryable=error.retryable,
                )
                saved = self._job_repo.save_job_analysis(failed_record)
                self._remember_record(saved)

        return self._build_gap_report(
            saved,
            owner_token_hash,
            preferred_language=preferred_language,
            preprocessed_override=preprocessed,
        )

    def retry_ai_enrichment(
        self,
        *,
        analysis_id: str,
        owner_token_hash: str,
        preferred_language: Literal["vi", "en"] = "vi",
    ) -> JobGapReport:
        """Re-run AI enrichment over a saved JD record without requiring the user to re-paste text."""
        raw_record = self._job_repo.get_job_analysis(analysis_id)
        if raw_record is None:
            raise JobAnalysisNotFoundError(f"Không tìm thấy bản phân tích JD '{analysis_id}'.")
        if raw_record.posting.owner_token_hash != owner_token_hash:
            raise JobAnalysisForbiddenError("Bản phân tích JD này thuộc tài khoản khác.")

        record, preprocessed = self._hydrate_record(raw_record)
        if record.ai_prep_status is AIEnrichmentStatus.GENERATING:
            raise JobAnalysisConflictError(
                "Bản phân tích JD này đang trong quá trình xử lý AI; vui lòng đợi hoàn tất."
            )
        if self._jd_advisor is None:
            raise ProviderFailureError(
                ProviderErrorKind.CONFIG,
                "Chưa cấu hình bộ cố vấn AI cho tính năng phân tích sâu JD.",
                retryable=False,
            )

        generating_record = JobAnalysisRecord(
            posting=record.posting,
            matched_skills=record.matched_skills,
            unmatched_terms=record.unmatched_terms,
            detected_metadata=record.detected_metadata,
            topic_extractions=record.topic_extractions,
            ai_enrichment=record.ai_enrichment,
            ai_prep_status=AIEnrichmentStatus.GENERATING,
            ai_failure_code=None,
            ai_failure_message=None,
            ai_retryable=False,
        )
        self._job_repo.save_job_analysis(generating_record)
        self._remember_record(generating_record)

        known_skill_ids = {skill.id for skill in self._content_repo.list_skills()}
        try:
            adv_result = self._call_advisor(
                self._jd_advisor,
                posting=record.posting,
                preprocessed=preprocessed,
                topic_extractions=record.topic_extractions,
                preferred_language=preferred_language,
            )
        except ProviderFailureError as error:
            failed_record = JobAnalysisRecord(
                posting=record.posting,
                matched_skills=record.matched_skills,
                unmatched_terms=record.unmatched_terms,
                detected_metadata=record.detected_metadata,
                topic_extractions=record.topic_extractions,
                ai_enrichment=None,
                ai_prep_status=AIEnrichmentStatus.FAILED,
                ai_failure_code=error.code,
                ai_failure_message=error.message,
                ai_retryable=error.retryable,
            )
            self._job_repo.save_job_analysis(failed_record)
            self._remember_record(failed_record)
            raise

        merged_skills = self._project_matched_skills_from_topics(
            adv_result.topic_extractions,
            known_skill_ids,
            record.matched_skills,
        )
        completed_record = JobAnalysisRecord(
            posting=record.posting,
            matched_skills=merged_skills,
            unmatched_terms=record.unmatched_terms,
            detected_metadata=record.detected_metadata,
            topic_extractions=adv_result.topic_extractions,
            ai_enrichment=adv_result.enrichment,
            ai_prep_status=AIEnrichmentStatus.COMPLETED,
            ai_failure_code=None,
            ai_failure_message=None,
            ai_retryable=False,
        )
        saved = self._job_repo.save_job_analysis(completed_record)
        self._remember_record(saved)
        return self._build_gap_report(
            saved,
            owner_token_hash,
            preferred_language=preferred_language,
            preprocessed_override=preprocessed,
        )

    def get_owned_report(
        self,
        *,
        analysis_id: str,
        owner_token_hash: str,
        preferred_language: Literal["vi", "en"] = "vi",
    ) -> JobGapReport:
        raw_record = self._job_repo.get_job_analysis(analysis_id)
        if raw_record is None:
            raise JobAnalysisNotFoundError(f"Không tìm thấy bản phân tích JD '{analysis_id}'.")
        if raw_record.posting.owner_token_hash != owner_token_hash:
            raise JobAnalysisForbiddenError("Bản phân tích JD này thuộc trình duyệt khác.")
        hydrated, preprocessed = self._hydrate_record(raw_record)
        return self._build_gap_report(
            hydrated,
            owner_token_hash,
            preferred_language=preferred_language,
            preprocessed_override=preprocessed,
        )

    def rename_analysis(
        self,
        *,
        analysis_id: str,
        owner_token_hash: str,
        title: str | None,
        preferred_language: Literal["vi", "en"] = "vi",
    ) -> JobGapReport:
        """Update the user-chosen title (or reset to auto-derived title when cleared) on an owned JD analysis."""
        raw_record = self._job_repo.get_job_analysis(analysis_id)
        if raw_record is None:
            raise JobAnalysisNotFoundError(f"Không tìm thấy bản phân tích JD '{analysis_id}'.")
        if raw_record.posting.owner_token_hash != owner_token_hash:
            raise JobAnalysisForbiddenError("Bản phân tích JD này thuộc trình duyệt khác.")
        cleaned_title = _clean_optional(
            " ".join(title.strip().split()) if title and title.strip() else None,
            max_length=120,
        )
        hydrated, preprocessed = self._hydrate_record(raw_record)
        updated_posting = replace(hydrated.posting, title=cleaned_title)
        updated_record = replace(hydrated, posting=updated_posting)
        saved = self._job_repo.save_job_analysis(updated_record)
        self._remember_record(saved)
        return self._build_gap_report(
            saved,
            owner_token_hash,
            preferred_language=preferred_language,
            preprocessed_override=preprocessed,
        )

    def list_owner_analyses(self, *, owner_token_hash: str) -> tuple[JobAnalysisRecord, ...]:
        if not owner_token_hash:
            return ()
        records = self._job_repo.list_job_analyses_by_owner(owner_token_hash)
        return tuple(self._hydrate_record(rec)[0] for rec in records)

    def get_session_seed(self, analysis_id: str, owner_token_hash: str) -> JDSessionSeed:
        """Return deterministic session-selection weights and candidate approved QuestionIds for `D03`."""
        report = self.get_owned_report(analysis_id=analysis_id, owner_token_hash=owner_token_hash)
        assert report.preparation_pack is not None
        return report.preparation_pack.session_seed

    def get_learning_seed(self, analysis_id: str, owner_token_hash: str) -> JDLearningSeed:
        """Return deterministic target roadmap lessons and JD evidence reasons for `D10`."""
        report = self.get_owned_report(analysis_id=analysis_id, owner_token_hash=owner_token_hash)
        assert report.preparation_pack is not None
        return report.preparation_pack.learning_seed

    def _load_approved_questions_by_id(self) -> dict[QuestionId, Question]:
        by_id: dict[QuestionId, Question] = {}
        for lang in ("vi", "en"):
            for question in self._content_repo.list_approved_questions(
                role="backend_developer",
                level="intern_fresher",
                language=lang,
            ):
                by_id[question.id] = question
        return by_id

    @staticmethod
    def _build_highlight_spans(
        raw_text: str,
        topic_extractions: tuple[JDTopicExtraction, ...],
        *,
        preferred_language: Literal["vi", "en"] = "vi",
    ) -> tuple[JDHighlightSpan, ...]:
        is_en = preferred_language == "en"
        candidates: list[JDHighlightSpan] = []
        for ext in topic_extractions:
            spec = TOPIC_SPECS_BY_ID.get(ext.topic_id)
            if spec is None:
                continue
            label = spec.label_en if is_en else spec.label_vi
            for sp in ext.evidence_spans:
                if 0 <= sp.start_offset < sp.end_offset <= len(raw_text) and raw_text[sp.start_offset : sp.end_offset] == sp.quote:
                    candidates.append(
                        JDHighlightSpan(
                            start_offset=sp.start_offset,
                            end_offset=sp.end_offset,
                            quote=sp.quote,
                            highlight_kind=spec.highlight_kind,
                            topic_id=spec.topic_id,
                            topic_label=label,
                            requirement_tier=ext.requirement_tier.value,
                        )
                    )
        # Prefer in_scope over out_of_scope, then longer span, then earlier offset; strip overlaps cleanly.
        candidates.sort(
            key=lambda item: (
                0 if item.highlight_kind == "in_scope" else 1,
                -(item.end_offset - item.start_offset),
                item.start_offset,
                item.topic_id,
            )
        )
        chosen: list[JDHighlightSpan] = []
        for cand in candidates:
            if any(not (cand.end_offset <= existing.start_offset or cand.start_offset >= existing.end_offset) for existing in chosen):
                continue
            chosen.append(cand)
        chosen.sort(key=lambda item: (item.start_offset, item.end_offset))
        return tuple(chosen)

    def _collect_owner_question_evaluations(
        self, owner_token_hash: str
    ) -> tuple[_TopicQuestionEval, ...]:
        """Collect latest completed evaluations per `(track, question_stem)` for strict JD grounding."""
        if self._session_repo is None or self._evaluation_repo is None or not owner_token_hash:
            return ()

        def _utc_ts(val: datetime | None) -> datetime:
            if val is None:
                return datetime.min.replace(tzinfo=UTC)
            return val.replace(tzinfo=UTC) if val.tzinfo is None else val.astimezone(UTC)

        sessions: list[Session] = sorted(
            self._session_repo.list_sessions_by_owner(owner_token_hash),
            key=lambda s: (_utc_ts(s.created_at), str(s.id)),
        )
        latest_by_track_stem: dict[tuple[str, str], _TopicQuestionEval] = {}

        for session in sessions:
            latest_answers: dict[object, Answer] = {}
            for answer in self._session_repo.list_answers_for_session(session.id):
                if answer.question_ref not in session.question_refs:
                    continue
                prev = latest_answers.get(answer.question_ref)
                if prev is None or answer.revision > prev.revision:
                    latest_answers[answer.question_ref] = answer

            track_norm = (session.track or "python_backend").strip().lower()
            for answer in latest_answers.values():
                evaluation = self._evaluation_repo.get_completed_evaluation_for_answer(answer.ref)
                if evaluation is None or evaluation.status is not EvaluationStatus.COMPLETED:
                    continue
                if evaluation.question_ref != answer.question_ref or evaluation.rubric_ref != answer.rubric_ref:
                    continue
                rubric = self._content_repo.get_rubric(answer.rubric_ref)
                criteria_by_id = (
                    {crit.id: crit for crit in rubric.criteria} if rubric is not None else {}
                )

                met_c = 0
                partial_c = 0
                unmet_c = 0
                unresolved_c = 0
                earned_pts = 0
                max_pts = 0
                weak_types: list[str] = []

                for check in evaluation.criterion_checks:
                    crit = criteria_by_id.get(check.criterion_id)
                    ctype = crit.criterion_type if (crit is not None and crit.criterion_type) else ""
                    if crit is not None and crit.max_score > 0:
                        disp = compute_criterion_display_status(check.score, crit.max_score)
                        if check.score is not None:
                            earned_pts += max(0, min(crit.max_score, check.score))
                            max_pts += crit.max_score
                    else:
                        if check.status is CriterionStatus.MET:
                            disp = "met"
                        elif check.status is CriterionStatus.UNMET:
                            disp = "unmet"
                        else:
                            disp = "unresolved"

                    if disp == "met":
                        met_c += 1
                    elif disp == "partial":
                        partial_c += 1
                        if ctype and ctype not in weak_types:
                            weak_types.append(ctype)
                    elif disp == "unmet":
                        unmet_c += 1
                        if ctype and ctype not in weak_types:
                            weak_types.append(ctype)
                    else:
                        unresolved_c += 1

                if met_c + partial_c + unmet_c + unresolved_c == 0:
                    continue

                gap_ratio = (
                    max(0.0, min(1.0, 1.0 - (earned_pts / max_pts)))
                    if max_pts > 0 and (unmet_c + partial_c > 0)
                    else (0.75 if (unmet_c + partial_c > 0) else 0.0)
                )
                q_stem = _question_family_stem(answer.question_ref.id)
                eval_ts = _utc_ts(evaluation.evaluated_at or answer.submitted_at)
                key = (track_norm, q_stem)
                existing = latest_by_track_stem.get(key)
                if existing is None or eval_ts >= existing.evaluated_at:
                    latest_by_track_stem[key] = _TopicQuestionEval(
                        question_id=answer.question_ref.id,
                        question_stem=q_stem,
                        session_track=track_norm,
                        evaluated_at=eval_ts,
                        met_count=met_c,
                        partial_count=partial_c,
                        unmet_count=unmet_c,
                        unresolved_count=unresolved_c,
                        weak_criterion_types=tuple(weak_types),
                        gap_ratio=gap_ratio,
                    )

        return tuple(
            sorted(
                latest_by_track_stem.values(),
                key=lambda item: (item.evaluated_at, item.session_track, item.question_stem),
            )
        )

    @staticmethod
    def _evaluate_topic_from_question_evals(
        spec: JDTopicSpec,
        owner_evals: tuple[_TopicQuestionEval, ...],
        *,
        primary_stack: str,
        is_en: bool = False,
    ) -> tuple[str, tuple[str, ...], float, str]:
        """Strict topic-level grounding requiring >= 1 matching question-family + track evaluation."""
        if spec.coverage_kind != "assessed_in_bank" or not spec.related_skill_ids:
            return (
                "unobserved",
                (),
                0.0,
                (
                    "This topic does not yet have direct rubric-scored essay questions in the bank. Review the concepts below."
                    if is_en
                    else "Chủ đề này chưa có câu hỏi tự luận chấm điểm trực tiếp trong kho hiện tại. Bạn có thể ôn các khái niệm bên dưới."
                ),
            )

        spec_stems = {
            _question_family_stem(qid)
            for qid in (
                *get_topic_question_ids(spec, "vi"),
                *get_topic_question_ids(spec, "en"),
            )
        }
        matching: list[_TopicQuestionEval] = []
        for ev in owner_evals:
            if ev.question_stem not in spec_stems:
                continue
            if spec.topic_id.startswith("topic.java.") and ev.session_track != "java_backend":
                continue
            if spec.topic_id.startswith("topic.python.") and ev.session_track != "python_backend":
                continue
            if primary_stack == "java" and is_python_runtime_specific_question(ev.question_id):
                continue
            matching.append(ev)

        if not matching:
            if spec.topic_id.startswith("topic.java."):
                return (
                    "unobserved",
                    (),
                    0.0,
                    (
                        "JD requires this Java topic, and you have no completed Java Backend session answers covering its question family yet."
                        if is_en
                        else "JD yêu cầu chủ đề Java này nhưng bạn chưa có bài làm đã chấm thuộc nhánh Java Backend cho nhóm câu hỏi tương ứng."
                    ),
                )
            return (
                "unobserved",
                (),
                0.0,
                (
                    "JD requires this topic, which has not yet been tested in your completed interview answers."
                    if is_en
                    else "JD yêu cầu chủ đề này nhưng bạn chưa có bài làm đã chấm thuộc nhóm câu hỏi tương ứng."
                ),
            )

        if any(ev.unmet_count > 0 or ev.partial_count > 0 for ev in matching):
            weak_types = tuple(
                dict.fromkeys(
                    ct
                    for ev in matching
                    if (ev.unmet_count > 0 or ev.partial_count > 0)
                    for ct in ev.weak_criterion_types
                    if ct
                )
            )
            label_map = _CRITERION_TYPE_LABELS_EN if is_en else _CRITERION_TYPE_LABELS
            weak_labels = tuple(label_map.get(ct, ct) for ct in weak_types)
            max_sel_prio = max(
                (ev.gap_ratio for ev in matching if ev.unmet_count + ev.partial_count > 0),
                default=0.5,
            )
            if weak_labels:
                expl = (
                    f"Recent evaluated answers on this topic need improvement in: {', '.join(weak_labels)}."
                    if is_en
                    else f"Hồ sơ hiện ghi nhận cần luyện thêm ở tiêu chí: {', '.join(weak_labels)}."
                )
            else:
                expl = (
                    "Recent evaluated answers on this topic still have unmet or partial rubric criteria."
                    if is_en
                    else "Bài làm gần nhất thuộc chủ đề này vẫn còn tiêu chí chưa đạt trọn vẹn."
                )
            return ("needs_practice", weak_types, max_sel_prio, expl)

        if any(ev.unresolved_count > 0 for ev in matching) or sum(ev.met_count for ev in matching) == 0:
            return (
                "unresolved",
                (),
                0.0,
                (
                    "Recent evaluations on this topic remain at insufficient evidence (score = None, never counted as 0); practice further to confirm readiness."
                    if is_en
                    else "Các lượt chấm gần nhất còn ở trạng thái chưa đủ bằng chứng (score = None, không quy thành 0 điểm); nên luyện thêm để xác nhận năng lực."
                ),
            )

        if spec.topic_id == "topic.backend.polyglot_runtime":
            return (
                "unobserved",
                (),
                0.25,
                (
                    "You have solid transferable backend reasoning, but the current question bank does not directly evaluate C#, Go, or Node.js runtime specifics."
                    if is_en
                    else "Bạn có nền tảng tư duy Backend tốt, nhưng kho câu hỏi hiện chưa chấm trực tiếp đặc thù runtime C# / Golang / Node.js nên giữ trạng thái chưa kiểm tra."
                ),
            )

        return (
            "observed_strength",
            (),
            0.0,
            (
                f"Grounded by {len(matching)} evaluated interview {'answer' if len(matching) == 1 else 'answers'} on this topic with all rubric criteria met."
                if is_en
                else f"Đã có căn cứ từ {len(matching)} bài làm đã chấm thuộc đúng nhóm câu hỏi này với toàn bộ tiêu chí đạt yêu cầu."
            ),
        )

    @staticmethod
    def _evaluate_topic_profile_state(
        spec: JDTopicSpec,
        profile_by_skill: dict[SkillId, list[CompetencyProfileEntry]],
        *,
        primary_stack: str,
        is_en: bool = False,
    ) -> tuple[str, tuple[str, ...], float, str]:
        """Classify topic against `CompetencyProfileEntry` keeping `unresolved` (`score=None`) != `0`."""
        if spec.coverage_kind != "assessed_in_bank" or not spec.related_skill_ids:
            return (
                "unobserved",
                (),
                0.0,
                (
                    "This topic does not yet have direct rubric-scored essay questions in the bank. Review the concepts below."
                    if is_en
                    else "Chủ đề này chưa có câu hỏi tự luận chấm điểm trực tiếp trong kho hiện tại. Bạn có thể ôn các khái niệm bên dưới."
                ),
            )

        all_skill_entries: list[CompetencyProfileEntry] = []
        for sid in spec.related_skill_ids:
            all_skill_entries.extend(profile_by_skill.get(sid, ()))

        if not all_skill_entries:
            return (
                "unobserved",
                (),
                0.0,
                (
                    "JD requires this topic, but you have no completed interview sessions measuring the corresponding skill group yet."
                    if is_en
                    else "JD yêu cầu chủ đề này nhưng bạn chưa có lượt phỏng vấn hoàn tất nào đo nhóm kỹ năng tương ứng."
                ),
            )

        targeted_entries = [
            entry
            for entry in all_skill_entries
            if not spec.target_criterion_types or entry.criterion_type in spec.target_criterion_types
        ]
        entries = targeted_entries if targeted_entries else all_skill_entries
        max_sel_priority = max((entry.selection_priority for entry in entries), default=0.0)

        if any(entry.state is CompetencyState.NEEDS_PRACTICE for entry in entries):
            weak_types = tuple(
                dict.fromkeys(
                    entry.criterion_type
                    for entry in entries
                    if entry.state is CompetencyState.NEEDS_PRACTICE
                )
            )
            label_map = _CRITERION_TYPE_LABELS_EN if is_en else _CRITERION_TYPE_LABELS
            weak_labels = tuple(label_map.get(ct, ct) for ct in weak_types)
            return (
                "needs_practice",
                weak_types,
                max_sel_priority,
                (
                    f"Your profile currently records gaps in: {', '.join(weak_labels)}."
                    if is_en
                    else f"Hồ sơ hiện ghi nhận cần luyện thêm ở tiêu chí: {', '.join(weak_labels)}."
                ),
            )

        if any(entry.state is CompetencyState.OBSERVED_STRENGTH for entry in entries):
            # Never claim cross-language or polyglot runtime mastery from generic/Python profile entries!
            if spec.topic_id == "topic.backend.polyglot_runtime":
                return (
                    "unobserved",
                    (),
                    0.30,
                    (
                        "Transferable backend fundamentals look solid, but C#, Go, or Node.js runtime specifics are not directly scored here."
                        if is_en
                        else "Bạn có nền tảng tư duy Backend tốt, nhưng kho câu hỏi hiện chưa chấm trực tiếp đặc thù runtime C# / Golang / Node.js."
                    ),
                )
            if spec.topic_id.startswith("topic.java."):
                return (
                    "unobserved",
                    (),
                    0.35,
                    (
                        "You have solid backend/algorithmic foundations, but JVM/Spring specifics have not been directly verified in a Java session yet."
                        if is_en
                        else "Bạn đã có nền tảng tư duy Backend/thuật toán tốt, nhưng kho câu hỏi hiện chưa xác nhận trực tiếp phiên Java/Spring nên cần tự ôn kỹ phần đặc thù JVM."
                    ),
                )
            if primary_stack == "java" and spec.topic_id.startswith("topic.python."):
                return (
                    "unobserved",
                    (),
                    0.35,
                    (
                        "Python runtime specifics have not been directly verified for this profile."
                        if is_en
                        else "Phần đặc thù Python runtime chưa được xác nhận trực tiếp trên hồ sơ hiện tại."
                    ),
                )
            return (
                "observed_strength",
                (),
                max_sel_priority,
                (
                    "Recent evaluated criteria linked to this skill in your profile meet expectations."
                    if is_en
                    else "Các tiêu chí đánh giá liên quan gần nhất trong hồ sơ của bạn đang đạt yêu cầu."
                ),
            )

        return (
            "unresolved",
            (),
            max_sel_priority,
            (
                "Recent evaluations remain at insufficient evidence (score = None, never counted as 0); practice further to confirm readiness."
                if is_en
                else "Các lượt chấm gần nhất còn ở trạng thái chưa đủ bằng chứng (score = None, không quy thành 0 điểm); nên luyện thêm để xác nhận năng lực."
            ),
        )

    @staticmethod
    def _resolve_question_for_language(
        qid: QuestionId,
        approved_questions: dict[QuestionId, Question],
        preferred_language: Literal["vi", "en"],
    ) -> Question | None:
        direct = approved_questions.get(qid)
        if direct is not None and direct.language == preferred_language:
            return direct
        raw_str = str(qid)
        if preferred_language == "en":
            en_cand = QuestionId(re.sub(r"\.(?:vi\.)?(v\d+)$", r".en.\1", raw_str))
            if en_cand in approved_questions:
                return approved_questions[en_cand]
        else:
            for vi_cand in (
                QuestionId(re.sub(r"\.en\.(v\d+)$", r".vi.\1", raw_str)),
                QuestionId(re.sub(r"\.en\.(v\d+)$", r".\1", raw_str)),
            ):
                if vi_cand in approved_questions:
                    return approved_questions[vi_cand]
        return direct

    @staticmethod
    def _localize_exercises(
        exercises: tuple[Exercise, ...], *, is_en: bool
    ) -> tuple[Exercise, ...]:
        if not is_en:
            return exercises
        localized: list[Exercise] = []
        for ex in exercises:
            mapped = _EXERCISE_TRANSLATIONS_EN.get(str(ex.id))
            if mapped is not None:
                localized.append(replace(ex, title=mapped[0], summary=mapped[1]))
            else:
                localized.append(
                    replace(
                        ex,
                        title=translate_content(ex.title, "en", assessment=False),
                        summary=translate_content(ex.summary, "en", assessment=False),
                    )
                )
        return tuple(localized)

    def _build_gap_report(
        self,
        record: JobAnalysisRecord,
        owner_token_hash: str,
        *,
        preferred_language: Literal["vi", "en"] = "vi",
        preprocessed_override: PreprocessedJD | None = None,
    ) -> JobGapReport:
        is_en = preferred_language == "en"
        tier_labels = _REQUIREMENT_TIER_LABELS_EN if is_en else _REQUIREMENT_TIER_LABELS
        state_labels = _PROFILE_STATE_LABELS_EN if is_en else _PROFILE_STATE_LABELS
        criterion_labels = _CRITERION_TYPE_LABELS_EN if is_en else _CRITERION_TYPE_LABELS

        preprocessed = preprocessed_override or preprocess_linkedin_jd(record.posting.raw_text)
        metadata: JDDetectedMetadata = record.detected_metadata or preprocessed.metadata

        skill_map = {skill.id: skill.label for skill in self._content_repo.list_skills()}
        profile_entries = self._profile_service.refresh(owner_token_hash)
        profile_by_skill: dict[SkillId, list[CompetencyProfileEntry]] = {}
        for entry in profile_entries:
            profile_by_skill.setdefault(entry.skill_id, []).append(entry)

        strict_session_grounding = (
            self._session_repo is not None and self._evaluation_repo is not None
        )
        owner_question_evals = (
            self._collect_owner_question_evaluations(owner_token_hash)
            if strict_session_grounding
            else ()
        )

        all_exercises = list(self._content_repo.list_approved_exercises())
        exercises_by_id: dict[ExerciseId, Exercise] = {ex.id: ex for ex in all_exercises}
        approved_questions = self._load_approved_questions_by_id()

        # Regenerate localized FixtureJDPrepAdvisor guidance on the fly when fixture model was cached!
        active_enrichment = record.ai_enrichment
        if active_enrichment is not None and (
            active_enrichment.model_id == "fixture"
            or active_enrichment.model_id.startswith("fixture")
        ):
            active_enrichment = (
                FixtureJDPrepAdvisor()
                .advise(
                    posting=record.posting,
                    preprocessed=preprocessed,
                    topic_extractions=record.topic_extractions,
                    preferred_language=preferred_language,
                )
                .enrichment
            )

        # Build Figma `D11` 3 Comparison Groups & Seeds first so strict topic grounding also informs legacy skill gaps.
        recommended_language: Literal["python", "java"] = (
            "java" if metadata.primary_stack == "java" else "python"
        )
        recommended_track: Literal["python_backend", "java_backend"] = (
            "java_backend" if recommended_language == "java" else "python_backend"
        )

        ai_guidance_by_topic: dict[str, JDAITopicGuidance] = {}
        workflows: tuple[JDWorkflowItem, ...] = ()
        if active_enrichment is not None:
            if not (
                is_en
                and any(_VI_DIACRITIC_RE.search(wf.task_title) for wf in active_enrichment.workflows)
            ):
                workflows = active_enrichment.workflows
            for tg in active_enrichment.topic_guidance:
                ai_guidance_by_topic[tg.topic_id] = tg

        workflow_topic_ids: set[str] = {
            tid for wf in workflows for tid in wf.related_topic_ids
        }

        in_scope_extractions = [
            ext
            for ext in record.topic_extractions
            if ext.topic_id in TOPIC_SPECS_BY_ID
            and TOPIC_SPECS_BY_ID[ext.topic_id].highlight_kind == "in_scope"
        ]
        has_non_context_in_scope = any(
            ext.requirement_tier is not RequirementTier.CONTEXT_ONLY for ext in in_scope_extractions
        )

        grounded_strengths: list[JDStrengthTopicItem] = []
        needs_training_with_sort: list[tuple[tuple[float, int, int, str], JDNeedsTrainingTopicItem]] = []
        out_of_scope_items: list[JDOutOfScopeTopicItem] = []

        topic_priority_map: dict[str, float] = {}

        for ext in record.topic_extractions:
            spec = TOPIC_SPECS_BY_ID.get(ext.topic_id)
            if spec is None:
                continue
            spec_label = spec.label_en if is_en else spec.label_vi

            if spec.highlight_kind == "out_of_scope":
                tier_str: Literal["must_have", "nice_to_have", "context_only"] = (
                    "must_have"
                    if ext.requirement_tier is RequirementTier.MUST_HAVE
                    else (
                        "nice_to_have"
                        if ext.requirement_tier is RequirementTier.NICE_TO_HAVE
                        else "context_only"
                    )
                )
                oos_note = (
                    (spec.out_of_scope_note_en or spec.out_of_scope_note)
                    if is_en
                    else spec.out_of_scope_note
                )
                out_of_scope_items.append(
                    JDOutOfScopeTopicItem(
                        topic_id=spec.topic_id,
                        topic_label=spec_label,
                        requirement_tier=tier_str,
                        requirement_label=tier_labels[tier_str],
                        evidence=ext.evidence_spans,
                        orientation_note=oos_note,
                    )
                )
                continue

            # Downweight pure `about_company` mentions when real requirement sections exist.
            if ext.requirement_tier is RequirementTier.CONTEXT_ONLY and has_non_context_in_scope:
                continue

            effective_tier: Literal["must_have", "nice_to_have"] = (
                "must_have" if ext.requirement_tier is RequirementTier.MUST_HAVE else "nice_to_have"
            )
            if strict_session_grounding:
                profile_state, weak_criterions, max_sel_prio, explanation = (
                    self._evaluate_topic_from_question_evals(
                        spec,
                        owner_question_evals,
                        primary_stack=metadata.primary_stack,
                        is_en=is_en,
                    )
                )
            else:
                profile_state, weak_criterions, max_sel_prio, explanation = (
                    self._evaluate_topic_profile_state(
                        spec,
                        profile_by_skill,
                        primary_stack=metadata.primary_stack,
                        is_en=is_en,
                    )
                )
            in_workflow = (
                ext.topic_id in workflow_topic_ids
                or any(sp.section_kind is JDSectionKind.RESPONSIBILITIES for sp in ext.evidence_spans)
            )
            p_score = compute_topic_priority_score(
                requirement_tier=(
                    RequirementTier.MUST_HAVE
                    if effective_tier == "must_have"
                    else RequirementTier.NICE_TO_HAVE
                ),
                profile_state=profile_state,
                coverage_kind=spec.coverage_kind,
                max_selection_priority=max_sel_prio,
                in_workflow=in_workflow,
            )
            topic_priority_map[spec.topic_id] = p_score

            if profile_state == "observed_strength":
                grounded_strengths.append(
                    JDStrengthTopicItem(
                        topic_id=spec.topic_id,
                        topic_label=spec_label,
                        related_skill_ids=spec.related_skill_ids,
                        profile_state="observed_strength",
                        status_label=state_labels["observed_strength"],
                        requirement_tier=effective_tier,
                        requirement_label=tier_labels[effective_tier],
                        evidence=ext.evidence_spans,
                        explanation=explanation,
                    )
                )
                continue

            # Assemble actionable D11 training item (`needs_practice` | `unresolved` | `unobserved`).
            ai_guide = ai_guidance_by_topic.get(spec.topic_id)
            if (
                is_en
                and ai_guide is not None
                and _VI_DIACRITIC_RE.search(ai_guide.role_usage_in_jd)
            ):
                ai_guide = None

            lead_quote = ext.evidence_spans[0].quote
            if is_en:
                tier_desc = "core requirement" if effective_tier == "must_have" else "nice-to-have"
                default_role = spec.default_role_usage_en or spec.default_role_usage
                jd_role_usage = (
                    ai_guide.role_usage_in_jd
                    if ai_guide is not None and ai_guide.role_usage_in_jd
                    else f"JD mentions '{lead_quote}' ({tier_desc}): {default_role}"
                )
                subtopics = (
                    ai_guide.subtopics_to_review
                    if ai_guide is not None and len(ai_guide.subtopics_to_review) >= 2
                    else (spec.default_subtopics_to_review_en or spec.default_subtopics_to_review)
                )
                angles = (
                    ai_guide.likely_interview_angles
                    if ai_guide is not None and ai_guide.likely_interview_angles
                    else (spec.default_interview_angles_en or spec.default_interview_angles)
                )
                mini_task = (
                    ai_guide.practical_mini_task
                    if ai_guide is not None and ai_guide.practical_mini_task
                    else (spec.default_mini_task_en or spec.default_mini_task)
                )
            else:
                tier_vn = "yêu cầu bắt buộc" if effective_tier == "must_have" else "điểm cộng"
                jd_role_usage = (
                    ai_guide.role_usage_in_jd
                    if ai_guide is not None and ai_guide.role_usage_in_jd
                    else f"JD đề cập '{lead_quote}' ({tier_vn}): {spec.default_role_usage}"
                )
                subtopics = (
                    ai_guide.subtopics_to_review
                    if ai_guide is not None and len(ai_guide.subtopics_to_review) >= 2
                    else spec.default_subtopics_to_review
                )
                angles = (
                    ai_guide.likely_interview_angles
                    if ai_guide is not None and ai_guide.likely_interview_angles
                    else spec.default_interview_angles
                )
                mini_task = (
                    ai_guide.practical_mini_task
                    if ai_guide is not None and ai_guide.practical_mini_task
                    else spec.default_mini_task
                )

            # Map approved bank questions (filtering Python-runtime internals when Java track is active).
            topic_qids_vi = get_topic_question_ids(spec, "vi")
            topic_qids_en = get_topic_question_ids(spec, "en")
            raw_qids = (
                (*topic_qids_en, *topic_qids_vi)
                if is_en
                else (*topic_qids_vi, *topic_qids_en)
            )
            rec_questions: list[JDRecommendedQuestion] = []
            seen_stems: set[str] = set()
            for qid in raw_qids:
                if recommended_track == "java_backend" and is_python_runtime_specific_question(qid):
                    continue
                q_obj = self._resolve_question_for_language(
                    qid, approved_questions, preferred_language
                )
                if q_obj is None:
                    continue
                if recommended_track == "java_backend" and is_python_runtime_specific_question(q_obj.id):
                    continue
                stem = _question_family_stem(q_obj.id)
                if stem in seen_stems:
                    continue
                seen_stems.add(stem)

                rubric = self._content_repo.get_rubric(q_obj.rubric_ref)
                criteria_labels = (
                    tuple(
                        translate_content(crit.label, preferred_language, assessment=False)
                        for crit in rubric.criteria
                    )
                    if rubric is not None
                    else ()
                )
                localized_prompt = translate_content(
                    q_obj.prompt, preferred_language, assessment=False
                )
                dynamic_card = get_card_copy(str(q_obj.id), preferred_language)
                legacy_title = _LEGACY_QUESTION_TITLES.get(stem)
                if dynamic_card is not None:
                    q_title = dynamic_card[0]
                elif legacy_title is not None:
                    q_title = legacy_title[1] if is_en else legacy_title[0]
                else:
                    q_title = _prompt_excerpt(localized_prompt, max_chars=72)

                rec_questions.append(
                    JDRecommendedQuestion(
                        question_id=q_obj.id,
                        version=q_obj.version,
                        category=q_obj.category,
                        difficulty=q_obj.difficulty,
                        language=q_obj.language,
                        prompt_excerpt=_prompt_excerpt(localized_prompt),
                        rubric_criteria_labels=criteria_labels,
                        has_decision_replay=(
                            q_obj.category == "technical_case" and q_obj.replay_grounding is not None
                        ),
                        title=q_title,
                    )
                )
                if len(rec_questions) >= 3:
                    break

            rec_exercises = self._localize_exercises(
                _order_exercises_with_prerequisites(spec.exercise_ids, exercises_by_id),
                is_en=is_en,
            )

            lesson_ids_for_stack = (
                spec.java_lesson_ids or spec.python_lesson_ids
                if recommended_language == "java"
                else spec.python_lesson_ids or spec.java_lesson_ids
            )
            rec_lessons = tuple(
                (
                    replace(LESSON_CATALOG_METADATA[lid], title=LESSON_CATALOG_METADATA[lid].title_en)
                    if (is_en and LESSON_CATALOG_METADATA[lid].title_en)
                    else LESSON_CATALOG_METADATA[lid]
                )
                for lid in lesson_ids_for_stack
                if lid in LESSON_CATALOG_METADATA
            )

            cov_kind: Literal["assessed_in_bank", "roadmap_and_checklist"] = (
                "assessed_in_bank"
                if spec.coverage_kind == "assessed_in_bank"
                else "roadmap_and_checklist"
            )
            narrowed_state: Literal["needs_practice", "unresolved", "unobserved"] = (
                "needs_practice"
                if profile_state == "needs_practice"
                else ("unresolved" if profile_state == "unresolved" else "unobserved")
            )
            item_obj = JDNeedsTrainingTopicItem(
                topic_id=spec.topic_id,
                topic_label=spec_label,
                coverage_kind=cov_kind,
                related_skill_ids=spec.related_skill_ids,
                profile_state=narrowed_state,
                status_label=state_labels[narrowed_state],
                score=None,
                weak_criterion_types=weak_criterions,
                priority_score=p_score,
                requirement_tier=effective_tier,
                requirement_label=tier_labels[effective_tier],
                evidence=ext.evidence_spans,
                jd_role_usage=jd_role_usage,
                subtopics_to_review=subtopics,
                likely_interview_angles=angles,
                practical_mini_task=mini_task,
                recommended_questions=tuple(rec_questions),
                recommended_exercises=rec_exercises,
                recommended_lessons=rec_lessons,
                explanation=explanation,
            )
            sort_key = (
                -p_score,
                0 if effective_tier == "must_have" else 1,
                ext.evidence_spans[0].start_offset,
                spec.topic_id,
            )
            needs_training_with_sort.append((sort_key, item_obj))

        grounded_strengths.sort(
            key=lambda item: (
                0 if item.requirement_tier == "must_have" else 1,
                item.evidence[0].start_offset,
                item.topic_id,
            )
        )
        needs_training_with_sort.sort(key=lambda pair: pair[0])
        needs_training_items = tuple(pair[1] for pair in needs_training_with_sort)
        out_of_scope_items.sort(
            key=lambda item: (
                0 if item.requirement_tier == "must_have" else 1,
                item.evidence[0].start_offset,
                item.topic_id,
            )
        )

        # Legacy 4-Skill Gap Items (100% backward-compatible & aligned with strict grounding).
        grounded_skill_ids_from_topics = {
            sid for s_item in grounded_strengths for sid in s_item.related_skill_ids
        }
        evidence_by_skill: dict[SkillId, list[JobSkillEvidence]] = {}
        for ev in record.matched_skills:
            evidence_by_skill.setdefault(ev.skill_id, []).append(ev)

        gaps: list[SkillGapItem] = []
        for skill_id, ev_list in evidence_by_skill.items():
            raw_label = skill_map.get(skill_id, str(skill_id))
            label = (
                _SKILL_LABELS_EN.get(
                    str(skill_id),
                    translate_content(raw_label, "en", assessment=False),
                )
                if is_en
                else raw_label
            )
            entries = profile_by_skill.get(skill_id, [])
            related_ex_ids = tuple(
                ex.id for ex in all_exercises if skill_id in ex.related_skill_ids
            )
            related_exercises = self._localize_exercises(
                _order_exercises_with_prerequisites(related_ex_ids, exercises_by_id),
                is_en=is_en,
            )
            if not entries:
                state = "unobserved"
                weak_types: tuple[str, ...] = ()
                explanation = (
                    "JD requires this skill, which has not yet been measured in completed sessions."
                    if is_en
                    else "JD có yêu cầu kỹ năng này nhưng bạn chưa có lượt phỏng vấn hoàn tất nào đo kỹ năng này."
                )
            elif any(e.state is CompetencyState.NEEDS_PRACTICE for e in entries):
                state = "needs_practice"
                weak_types = tuple(
                    dict.fromkeys(
                        e.criterion_type for e in entries if e.state is CompetencyState.NEEDS_PRACTICE
                    )
                )
                weak_labels = tuple(
                    criterion_labels.get(criterion_type, criterion_type)
                    for criterion_type in weak_types
                )
                explanation = (
                    f"Profile currently records practice areas in: {', '.join(weak_labels)}."
                    if is_en
                    else f"Hồ sơ hiện ghi nhận điểm cần luyện ở nhóm tiêu chí: {', '.join(weak_labels)}."
                )
            elif any(e.state is CompetencyState.OBSERVED_STRENGTH for e in entries):
                if strict_session_grounding and skill_id not in grounded_skill_ids_from_topics:
                    state = "unobserved"
                    weak_types = ()
                    explanation = (
                        "You have answered other questions in this skill group, but none directly matching the JD's specific topics and track yet."
                        if is_en
                        else "Bạn đã có bài làm ở câu hỏi khác cùng nhóm kỹ năng, nhưng chưa kiểm tra trực tiếp chủ đề/nhánh ngôn ngữ mà JD này yêu cầu."
                    )
                else:
                    state = "observed_strength"
                    weak_types = ()
                    explanation = (
                        "Most recent evaluated criteria for this skill in your profile meet expectations."
                        if is_en
                        else "Các tiêu chí đã quan sát gần nhất của kỹ năng này trong hồ sơ đang đạt yêu cầu."
                    )
            else:
                state = "unresolved"
                weak_types = ()
                explanation = (
                    "Recent evaluations remain at insufficient evidence (never counted as 0); practice further to confirm."
                    if is_en
                    else "Các lượt chấm gần nhất còn ở trạng thái chưa đủ căn cứ (không tính là 0 điểm); nên luyện thêm để xác nhận."
                )

            gaps.append(
                SkillGapItem(
                    skill_id=skill_id,
                    skill_label=label,
                    profile_state=state,
                    evidence=tuple(ev_list),
                    weak_criterion_types=weak_types,
                    recommended_exercises=related_exercises if state != "observed_strength" else (),
                    explanation=explanation,
                )
            )

        strength_count = sum(1 for item in gaps if item.profile_state == "observed_strength")
        needs_practice_count = sum(1 for item in gaps if item.profile_state == "needs_practice")
        unobserved_count = sum(1 for item in gaps if item.profile_state == "unobserved")
        unresolved_count = sum(1 for item in gaps if item.profile_state == "unresolved")

        # 3. Build deterministic `session_seed` & `learning_seed`.
        ordered_topic_ids = tuple(item.topic_id for item in needs_training_items) + tuple(
            item.topic_id for item in grounded_strengths
        )

        raw_skill_weights: dict[SkillId, float] = {}
        must_have_skills_list: list[SkillId] = []
        prio_criterions_list: list[str] = []
        candidate_qids_list: list[QuestionId] = []

        for item in needs_training_items:
            spec = TOPIC_SPECS_BY_ID[item.topic_id]
            for sid in item.related_skill_ids:
                raw_skill_weights[sid] = raw_skill_weights.get(sid, 0.0) + item.priority_score
                if item.requirement_tier == "must_have" and sid not in must_have_skills_list:
                    must_have_skills_list.append(sid)
            for ct in spec.target_criterion_types:
                if ct not in prio_criterions_list:
                    prio_criterions_list.append(ct)
            for q_rec in item.recommended_questions:
                if q_rec.question_id not in candidate_qids_list:
                    candidate_qids_list.append(q_rec.question_id)

        for s_item in grounded_strengths:
            p_val = topic_priority_map.get(s_item.topic_id, 20.0)
            spec = TOPIC_SPECS_BY_ID[s_item.topic_id]
            for sid in s_item.related_skill_ids:
                raw_skill_weights[sid] = raw_skill_weights.get(sid, 0.0) + p_val * 0.4
                if s_item.requirement_tier == "must_have" and sid not in must_have_skills_list:
                    must_have_skills_list.append(sid)
            for qid in get_topic_question_ids(spec, "en" if is_en else "vi"):
                if recommended_track == "java_backend" and is_python_runtime_specific_question(qid):
                    continue
                resolved_q = self._resolve_question_for_language(
                    qid, approved_questions, preferred_language
                )
                if resolved_q is not None and resolved_q.id not in candidate_qids_list:
                    if recommended_track == "java_backend" and is_python_runtime_specific_question(resolved_q.id):
                        continue
                    candidate_qids_list.append(resolved_q.id)

        total_sw = sum(raw_skill_weights.values())
        normalized_skill_weights = (
            {sid: round(val / total_sw, 4) for sid, val in raw_skill_weights.items()}
            if total_sw > 0.0
            else {}
        )
        total_tw = sum(topic_priority_map.values())
        normalized_topic_weights = (
            {tid: round(val / total_tw, 4) for tid, val in topic_priority_map.items()}
            if total_tw > 0.0
            else {}
        )

        session_seed = JDSessionSeed(
            analysis_id=record.posting.id,
            recommended_track=recommended_track,
            detected_seniority=metadata.detected_seniority,
            skill_weights=normalized_skill_weights,
            must_have_skill_ids=tuple(must_have_skills_list),
            priority_criterion_types=tuple(prio_criterions_list),
            candidate_question_ids=tuple(candidate_qids_list),
            topic_ids=ordered_topic_ids,
            topic_weights=normalized_topic_weights,
        )

        # Build `learning_seed` ordered by lesson ID stage sequence while tracking priority & verbatim JD reasons.
        study_language = required_technology(preprocessed)
        study_topics = learning_requirements(record, preprocessed, {
            item.topic_id: item.profile_state for item in (*needs_training_items, *grounded_strengths)
        })
        lesson_priorities: dict[str, float] = {}
        lesson_reasons_acc: dict[str, list[str]] = {}
        for item in needs_training_items:
            for lesson in item.recommended_lessons:
                if lesson.language != study_language:
                    continue
                norm_p = round(min(1.0, item.priority_score / 100.0), 4)
                if norm_p > lesson_priorities.get(lesson.lesson_id, 0.0):
                    lesson_priorities[lesson.lesson_id] = norm_p
                quote_snippet = item.evidence[0].quote
                if is_en:
                    reason_str = (
                        f"JD mentions '{quote_snippet}' ({item.requirement_label.lower()}, "
                        f"profile status: {item.status_label.lower()})."
                    )
                else:
                    reason_str = (
                        f"JD yêu cầu '{quote_snippet}' ({item.requirement_label.lower()}, "
                        f"trạng thái hồ sơ: {item.status_label.lower()})."
                    )
                bucket = lesson_reasons_acc.setdefault(lesson.lesson_id, [])
                if reason_str not in bucket:
                    bucket.append(reason_str)

        target_lesson_ids = tuple(
            sorted(
                lesson_priorities.keys(),
                key=lambda lid: (-lesson_priorities[lid], lid),
            )
        )
        learning_seed = JDLearningSeed(
            analysis_id=record.posting.id,
            recommended_language=study_language,
            recommended_technology=study_language,
            recommended_track=f"{study_language}_backend" if study_language else None,
            topics=study_topics,
            target_lesson_ids=target_lesson_ids,
            lesson_priorities=lesson_priorities,
            lesson_reasons={lid: tuple(reasons) for lid, reasons in lesson_reasons_acc.items()},
            topic_ids=ordered_topic_ids,
        )

        # Deterministic role_summary fallback when AI enrichment has not run, failed, or had wrong locale.
        use_ai_summary = (
            active_enrichment is not None
            and bool(active_enrichment.role_summary)
            and not (is_en and _VI_DIACRITIC_RE.search(active_enrichment.role_summary))
        )
        if use_ai_summary and active_enrichment is not None:
            role_summary = active_enrichment.role_summary
            seniority_note = (
                None
                if (
                    is_en
                    and active_enrichment.seniority_note
                    and _VI_DIACRITIC_RE.search(active_enrichment.seniority_note)
                )
                else active_enrichment.seniority_note
            )
        else:
            display_title = record.posting.title or metadata.inferred_title or "Backend Developer"
            stack_name = "Java Backend" if recommended_language == "java" else "Python Backend"
            focus_labels = [
                item.topic_label
                for item in (*needs_training_items[:3], *grounded_strengths[:2])
            ][:3]
            if is_en:
                if focus_labels:
                    role_summary = (
                        f"{display_title} ({stack_name}) role focusing on {', '.join(focus_labels)}."
                    )
                else:
                    role_summary = f"Technical requirement breakdown for {display_title} ({stack_name})."
                seniority_note = (
                    f"Seniority excerpt in JD: '{metadata.seniority_quote}'."
                    if metadata.seniority_quote
                    else None
                )
            else:
                if focus_labels:
                    role_summary = (
                        f"Vị trí {display_title} ({stack_name}) tập trung vào {', '.join(focus_labels)}."
                    )
                else:
                    role_summary = f"Phân tích yêu cầu kỹ thuật cho vị trí {display_title} ({stack_name})."
                seniority_note = (
                    f"Trích dẫn cấp độ trong JD: '{metadata.seniority_quote}'."
                    if metadata.seniority_quote
                    else None
                )

        preparation_pack = JDPreparationPack(
            role_summary=role_summary,
            seniority_note=seniority_note,
            recommended_track=recommended_track,
            recommended_language=recommended_language,
            workflows=workflows,
            grounded_strengths=tuple(grounded_strengths),
            needs_training_items=needs_training_items,
            out_of_scope_items=tuple(out_of_scope_items),
            session_seed=session_seed,
            learning_seed=learning_seed,
        )

        highlight_spans = self._build_highlight_spans(
            record.posting.raw_text,
            record.topic_extractions,
            preferred_language=preferred_language,
        )

        confirmed_gap_topics = sum(
            1 for item in needs_training_items if item.profile_state == "needs_practice"
        )
        untested_topics = len(needs_training_items) - confirmed_gap_topics

        if not gaps and not needs_training_items and not out_of_scope_items:
            summary_note = (
                "No technical keywords matching the canonical backend catalog were detected in this JD."
                if is_en
                else "Chưa tìm thấy từ khóa kỹ thuật khớp với từ điển chuẩn hóa hiện tại trong đoạn JD này."
            )
        elif not gaps and not needs_training_items:
            summary_note = (
                "All detected requirements lie outside the current question bank; no readiness score is inferred."
                if is_en
                else "Các yêu cầu tìm thấy đều nằm ngoài bộ câu hỏi hiện tại; hệ thống không suy diễn mức độ phù hợp."
            )
        elif is_en:
            summary_note = (
                f"Matched {len(grounded_strengths) + len(needs_training_items)} in-scope technical groups "
                f"({len(grounded_strengths)} grounded in profile, {confirmed_gap_topics} needing practice, "
                f"{untested_topics} untested) and {len(out_of_scope_items)} groups outside the current question bank."
            )
        else:
            summary_note = (
                f"Phân tích được {len(grounded_strengths) + len(needs_training_items)} chủ đề kỹ thuật trong phạm vi "
                f"({len(grounded_strengths)} đã có căn cứ trong hồ sơ, {confirmed_gap_topics} cần luyện thêm, "
                f"{untested_topics} chưa kiểm tra) "
                f"và {len(out_of_scope_items)} chủ đề ngoài phạm vi bộ câu hỏi hiện tại."
            )

        return JobGapReport(
            record=record,
            skill_gaps=tuple(gaps),
            matched_catalog_skill_count=len(gaps),
            strength_count=strength_count,
            needs_practice_count=needs_practice_count,
            unobserved_count=unobserved_count,
            unresolved_count=unresolved_count,
            unmatched_term_count=len(record.unmatched_terms),
            summary_note=summary_note,
            highlight_spans=highlight_spans,
            preparation_pack=preparation_pack,
        )


_SENIORITY_TITLE_LABELS: dict[str, str] = {
    "intern_fresher": "Intern / Fresher",
    "intern": "Intern",
    "fresher": "Fresher",
    "junior": "Junior",
    "mid_senior": "Senior",
}


_CANONICAL_JD_SKILL_CASING: dict[str, str] = {
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "spring boot": "Spring Boot",
    "spring security": "Spring Security",
    "spring mvc": "Spring MVC",
    "spring": "Spring",
    "hibernate": "Hibernate",
    "jpa": "JPA",
    "jdbc": "JDBC",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "sqlite": "SQLite",
    "sql": "SQL",
    "nosql": "NoSQL",
    "sqlalchemy": "SQLAlchemy",
    "mongodb": "MongoDB",
    "redis": "Redis",
    "elasticsearch": "Elasticsearch",
    "kafka": "Kafka",
    "rabbitmq": "RabbitMQ",
    "docker": "Docker",
    "docker compose": "Docker Compose",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "ci/cd": "CI/CD",
    "github actions": "GitHub Actions",
    "rest": "REST API",
    "rest api": "REST API",
    "restful": "RESTful API",
    "restful api": "RESTful API",
    "graphql": "GraphQL",
    "grpc": "gRPC",
    "jwt": "JWT",
    "oauth": "OAuth",
    "oauth2": "OAuth2",
    "pytest": "Pytest",
    "junit": "JUnit",
    "mockito": "Mockito",
    "asyncio": "Asyncio",
    "pydantic": "Pydantic",
    "nginx": "Nginx",
    "linux": "Linux",
    "git": "Git",
    "golang": "Golang",
    "go": "Go",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "microservices": "Microservices",
    "microservice": "Microservices",
    "transaction": "Transaction",
    "transactions": "Transaction",
    "race condition": "Race Condition",
    "rate limiting": "Rate Limiting",
    "rate limit": "Rate Limiting",
    "caching": "Caching",
    "cache": "Caching",
    "indexing": "SQL Indexing",
    "index": "SQL Indexing",
    "unit test": "Unit Test",
    "unit testing": "Unit Test",
    "integration test": "Integration Test",
    "integration testing": "Integration Test",
    "webhook": "Webhook",
    "webhooks": "Webhook",
    "outbox": "Outbox",
    "message queue": "Message Queue",
    "concurrency": "Concurrency",
    "multithreading": "Multithreading",
    "clean architecture": "Clean Architecture",
    "system design": "System Design",
    "security": "Security",
    "authentication": "Auth",
    "authorization": "Auth",
}

_GENERIC_JD_TITLE_STOPWORDS: frozenset[str] = frozenset(
    {
        "python",
        "java",
        "backend",
        "back-end",
        "developer",
        "engineer",
        "software",
        "api",
        "apis",
        "test",
        "tests",
        "testing",
        "database",
        "databases",
        "code",
        "server",
        "system",
        "web",
        "data",
        "hệ thống",
        "dữ liệu",
        "lập trình",
        "ứng dụng",
        "kinh nghiệm",
        "thiết kế",
        "phát triển",
        "xây dựng",
        "tối ưu",
    }
)


def _normalize_jd_title_term(raw: str) -> str:
    cleaned = " ".join(raw.strip(" \t•▪◦-*–—#:,;()[]\"'“”").split())
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if lowered in _CANONICAL_JD_SKILL_CASING:
        return _CANONICAL_JD_SKILL_CASING[lowered]
    if cleaned.islower() and len(cleaned) <= 24:
        return cleaned.title() if cleaned.isascii() else cleaned[0].upper() + cleaned[1:]
    return cleaned


def _term_already_in_text(term: str, haystack: str) -> bool:
    if not term or not haystack:
        return False
    low_t = term.casefold()
    low_h = haystack.casefold()
    if low_t in low_h:
        return True
    # Treat e.g. "PostgreSQL" vs "Postgres", "REST API" vs "RESTful API" as overlapping.
    canonical_t = _CANONICAL_JD_SKILL_CASING.get(low_t, term).casefold()
    if canonical_t in low_h:
        return True
    return False


def _short_topic_title_label(topic_id: str, *, is_en: bool) -> str:
    spec = TOPIC_SPECS_BY_ID.get(topic_id)
    if spec is None:
        return ""
    raw = spec.label_en if is_en else spec.label_vi
    # Keep the concise leading phrase before parenthetical details.
    short = re.split(r"\s*[\(\[—–]\s*", raw, maxsplit=1)[0].strip(" ,;:-")
    if len(short) > 28:
        short = re.split(r"\s*[,/]\s*", short, maxsplit=1)[0].strip()
    return short[:28].rstrip(" ,;:-")


def _extract_jd_role_base(
    record: JobAnalysisRecord,
    *,
    preferred_language: Literal["vi", "en"] = "vi",
) -> str:
    meta = record.detected_metadata
    if meta is not None and meta.inferred_title and meta.inferred_title.strip():
        return " ".join(meta.inferred_title.strip().split())

    is_en = preferred_language == "en"
    stack = meta.primary_stack if meta is not None else "python"
    if stack == "java":
        role_base = "Java Backend Developer" if is_en else "Java Backend"
    elif stack == "polyglot_backend":
        role_base = "Backend Developer (Python / Java)" if is_en else "Backend (Python / Java)"
    elif stack == "other":
        role_base = "Software / Backend Developer" if is_en else "Kỹ sư Phần mềm / Backend"
    else:
        role_base = "Python Backend Developer" if is_en else "Python Backend"

    sen_key = meta.detected_seniority if meta is not None else "unspecified"
    sen_label = _SENIORITY_TITLE_LABELS.get(sen_key, "")
    return f"{role_base} ({sen_label})" if sen_label else role_base


def _extract_jd_title_skills(
    record: JobAnalysisRecord,
    *,
    preferred_language: Literal["vi", "en"] = "vi",
    exclude_text: str = "",
) -> list[str]:
    """Extract ordered, concise, distinct skill/technology keywords grounded in the JD."""
    is_en = preferred_language == "en"
    skills: list[str] = []
    seen_lower: set[str] = set()

    def _add(raw_term: str, *, allow_generic: bool = False) -> bool:
        term = _normalize_jd_title_term(raw_term)
        if not term or len(term) > 28:
            return False
        norm = term.casefold()
        if norm in seen_lower:
            return False
        if not allow_generic and norm in _GENERIC_JD_TITLE_STOPWORDS:
            return False
        if _term_already_in_text(term, exclude_text):
            return False
        seen_lower.add(norm)
        skills.append(term)
        return True

    ordered_exts = sorted(
        record.topic_extractions,
        key=lambda e: (
            0 if e.requirement_tier.value == "must_have" else 1,
            -len(e.evidence_spans),
            e.topic_id,
        ),
    )

    # Pass 1: pick the sharpest concrete matched quote (`ev.quote`) per extracted topic first,
    # falling back to short canonical topic label only when the quote is verbose/generic.
    for ext in ordered_exts:
        added_for_topic = False
        for ev in ext.evidence_spans:
            for raw_cand in (ev.quote, ev.matched_term):
                cand = (raw_cand or "").strip()
                if cand and len(cand) <= 24 and _add(cand):
                    added_for_topic = True
                    break
            if added_for_topic:
                break
        if not added_for_topic:
            short_lbl = _short_topic_title_label(ext.topic_id, is_en=is_en)
            if short_lbl:
                _add(short_lbl, allow_generic=True)

    # Pass 2: pick additional distinct concrete terms from multi-span topics.
    for ext in ordered_exts:
        for ev in ext.evidence_spans:
            for raw_cand in (ev.quote, ev.matched_term):
                cand = (raw_cand or "").strip()
                if cand and len(cand) <= 24:
                    _add(cand)

    # Pass 3: include out-of-scope technologies (Kubernetes, GraphQL, AWS, Go, RabbitMQ, etc.).
    for term_rec in record.unmatched_terms:
        for raw_cand in (term_rec.quote, term_rec.term_label):
            cand = (raw_cand or "").strip()
            if cand and len(cand) <= 24 and _add(cand):
                break

    return skills


def derive_default_jd_title(
    record: JobAnalysisRecord,
    *,
    preferred_language: Literal["vi", "en"] = "vi",
) -> str:
    """Derive a concise, skill-grounded Gemini/ChatGPT-style JD title when `posting.title` is unset."""
    if record.posting.title and record.posting.title.strip():
        return " ".join(record.posting.title.strip().split())

    role_part = _extract_jd_role_base(record, preferred_language=preferred_language)
    skills = _extract_jd_title_skills(
        record,
        preferred_language=preferred_language,
        exclude_text=role_part,
    )

    if skills:
        max_skills = 3 if len(role_part) <= 36 else 2
        picked: list[str] = []
        for sk in skills:
            candidate_joined = ", ".join([*picked, sk])
            if picked and len(role_part) + 3 + len(candidate_joined) > 88:
                break
            picked.append(sk)
            if len(picked) >= max_skills:
                break
        if picked:
            return f"{role_part} · {', '.join(picked)}"

    # If AI enrichment produced a concise workflow title, use it to make the session descriptive.
    if record.ai_enrichment is not None:
        for wf in record.ai_enrichment.workflows:
            wf_title = " ".join(wf.task_title.strip(" \t•▪◦-*–—#:").split())
            if 4 <= len(wf_title) <= 44 and not _term_already_in_text(wf_title, role_part):
                return f"{role_part} · {wf_title}"

    # Fallback: clean first meaningful non-duplicate line from raw_text.
    for raw_line in record.posting.raw_text.splitlines():
        cleaned = " ".join(raw_line.strip(" \t•▪◦-*–—#:").split())
        if len(cleaned) >= 4 and not _term_already_in_text(cleaned, role_part):
            low = cleaned.casefold()
            if low in {"mô tả công việc", "yêu cầu công việc", "yêu cầu", "job description", "requirements"}:
                continue
            snippet = cleaned[:56].rstrip(" ,;:-") + ("…" if len(cleaned) > 56 else "")
            return f"{role_part} · {snippet}"

    return role_part


def resolve_unique_jd_titles(
    records: Iterable[JobAnalysisRecord],
    *,
    preferred_language: Literal["vi", "en"] = "vi",
) -> dict[str, str]:
    """Assign strictly unique, human-readable titles across all JD sessions of an owner.

    Processes records chronologically (oldest first) so existing session titles stay stable
    when newer JDs are added. When two sessions share the same base title, differentiates
    semantically first (company, extra analyzed skill, AI workflow focus, date) before
    falling back to clean ordinal numbering (`#2`, `#3`, ...).
    """
    ordered = sorted(
        records,
        key=lambda rec: (rec.posting.collected_at, rec.posting.id),
    )
    used: set[str] = set()
    dates_by_base: dict[str, set[str]] = {}
    skills_by_base: dict[str, set[str]] = {}
    workflows_by_base: dict[str, set[str]] = {}
    raw_texts_by_base: dict[str, set[str]] = {}
    resolved: dict[str, str] = {}

    for rec in ordered:
        base = derive_default_jd_title(rec, preferred_language=preferred_language)
        base_key = base.casefold()
        date_tag = rec.posting.collected_at.strftime("%d/%m") if rec.posting.collected_at is not None else ""
        norm_raw = " ".join(rec.posting.raw_text.split()).casefold()
        rec_skill_list = _extract_jd_title_skills(rec, preferred_language=preferred_language)
        rec_all_skills = {s.casefold() for s in rec_skill_list}
        rec_workflows = (
            {
                " ".join(wf.task_title.strip(" \t•▪◦-*–—#:").split()).casefold()
                for wf in rec.ai_enrichment.workflows
                if wf.task_title.strip()
            }
            if rec.ai_enrichment is not None
            else set()
        )
        if base_key not in used:
            used.add(base_key)
            dates_by_base.setdefault(base_key, set()).add(date_tag)
            skills_by_base.setdefault(base_key, set()).update(rec_all_skills)
            workflows_by_base.setdefault(base_key, set()).update(rec_workflows)
            raw_texts_by_base.setdefault(base_key, set()).add(norm_raw)
            resolved[rec.posting.id] = base
            continue

        chosen: str | None = None
        is_exact_duplicate_jd = norm_raw in raw_texts_by_base.get(base_key, set())
        meta = rec.detected_metadata
        company = (
            rec.posting.company
            or (meta.inferred_company if meta is not None else None)
            or ""
        ).strip()

        # Tier 1: differentiate with company name when not an exact duplicate JD.
        if not is_exact_duplicate_jd and company and not _term_already_in_text(company, base):
            cand = f"{base} ({company})"
            if cand.casefold() not in used:
                chosen = cand

        # Tier 2: differentiate with a genuinely NEW analyzed skill not present in earlier
        # sessions that shared this base title (avoids renaming exact duplicate JDs arbitrarily).
        if not is_exact_duplicate_jd and chosen is None:
            prior_skills = skills_by_base.get(base_key, set())
            role_part = _extract_jd_role_base(rec, preferred_language=preferred_language)
            for extra in rec_skill_list:
                if extra.casefold() in prior_skills or _term_already_in_text(extra, base):
                    continue
                cand = f"{base}, {extra}" if " · " in base else f"{base} · {extra}"
                if len(cand) > 96 and role_part and not _term_already_in_text(extra, role_part):
                    cand = f"{role_part} · {extra}"
                if cand.casefold() not in used:
                    chosen = cand
                    break

        # Tier 3: differentiate with a genuinely NEW concise AI workflow title (word-boundary safe)
        # only when the JD text itself differs from earlier sessions sharing this base title.
        if not is_exact_duplicate_jd and chosen is None and rec.ai_enrichment is not None:
            prior_workflows = workflows_by_base.get(base_key, set())
            role_part = _extract_jd_role_base(rec, preferred_language=preferred_language)
            for wf in rec.ai_enrichment.workflows:
                wf_title = " ".join(wf.task_title.strip(" \t•▪◦-*–—#:").split())
                if not wf_title or wf_title.casefold() in prior_workflows:
                    continue
                if len(wf_title) > 42:
                    cut = wf_title[:42].rsplit(" ", 1)[0].rstrip(" ,;:-") or wf_title[:42].rstrip(" ,;:-")
                    short_wf = f"{cut}…"
                else:
                    short_wf = wf_title
                cand = f"{role_part} · {short_wf}"
                if cand.casefold() not in used:
                    chosen = cand
                    break

        # Tier 4: differentiate by collection date (dd/mm) ONLY when created on a different day
        # than earlier sessions sharing this base title.
        if chosen is None and date_tag and date_tag not in dates_by_base.get(base_key, set()):
            cand = f"{base} ({date_tag})"
            if cand.casefold() not in used:
                chosen = cand

        # Tier 5: guaranteed unique ordinal suffix (#2, #3, ...).
        if chosen is None:
            seq = 2
            while True:
                cand = f"{base} (#{seq})"
                if cand.casefold() not in used:
                    chosen = cand
                    break
                seq += 1

        used.add(chosen.casefold())
        dates_by_base.setdefault(base_key, set()).add(date_tag)
        skills_by_base.setdefault(base_key, set()).update(rec_all_skills)
        workflows_by_base.setdefault(base_key, set()).update(rec_workflows)
        raw_texts_by_base.setdefault(base_key, set()).add(norm_raw)
        resolved[rec.posting.id] = chosen

    return resolved


__all__ = [
    "JDHighlightSpan",
    "JDLearningSeed",
    "JDNeedsTrainingTopicItem",
    "JDOutOfScopeTopicItem",
    "JDPreparationPack",
    "JDRecommendedQuestion",
    "JDSessionSeed",
    "JDStrengthTopicItem",
    "JobAnalysisConflictError",
    "JobAnalysisError",
    "JobAnalysisForbiddenError",
    "JobAnalysisNotFoundError",
    "JobAnalysisService",
    "JobGapReport",
    "MAX_JD_TEXT_LENGTH",
    "NORMALIZATION_VERSION",
    "SkillGapItem",
    "compute_topic_priority_score",
    "derive_default_jd_title",
    "resolve_unique_jd_titles",
]
