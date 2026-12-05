"""Hybrid LinkedIn JD analysis, 3-group D11 preparation pack, and cross-feature seeds."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import uuid4

from source.Model.competency_profile import CompetencyProfileEntry, CompetencyState
from source.Model.exercise import Exercise
from source.Model.ids import ExerciseId, QuestionId, SkillId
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
from source.Model.repositories.interfaces import ContentRepository, JobPostingRepository
from source.service.competency_profile_service import CompetencyProfileService
from source.service.jd_preprocessor import PreprocessedJD, preprocess_linkedin_jd
from source.service.jd_taxonomy import (
    JDTopicSpec,
    LESSON_CATALOG_METADATA,
    LessonCatalogEntry,
    PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS,
    TOPIC_SPECS_BY_ID,
    extract_jd_taxonomy,
)
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError
from source.service.providers.jd_provider import JDPrepAdvisor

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

_REQUIREMENT_TIER_LABELS: dict[str, str] = {
    "must_have": "Bắt buộc",
    "nice_to_have": "Điểm cộng",
    "context_only": "Ngữ cảnh tham khảo",
}

_PROFILE_STATE_LABELS: dict[str, str] = {
    "observed_strength": "Đã vững trong hồ sơ",
    "needs_practice": "Cần luyện thêm",
    "unresolved": "Chưa đủ bằng chứng",
    "unobserved": "Chưa kiểm tra",
}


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
    recommended_language: Literal["python", "java"]
    recommended_technology: Literal["python", "java"]
    recommended_track: Literal["python_backend", "java_backend"]
    target_lesson_ids: tuple[str, ...]
    lesson_priorities: dict[str, float]
    lesson_reasons: dict[str, tuple[str, ...]]
    topic_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "analysis_id": self.analysis_id,
            "recommended_language": self.recommended_language,
            "recommended_technology": self.recommended_technology,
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
    ) -> None:
        self._content_repo = content_repo
        self._job_repo = job_repo
        self._profile_service = profile_service
        self._jd_advisor = jd_advisor
        self._recent_records: OrderedDict[str, JobAnalysisRecord] = OrderedDict()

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
                adv_result = self._jd_advisor.advise(
                    posting=posting,
                    preprocessed=preprocessed,
                    topic_extractions=tax_result.topic_extractions,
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
            adv_result = self._jd_advisor.advise(
                posting=record.posting,
                preprocessed=preprocessed,
                topic_extractions=record.topic_extractions,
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
    ) -> tuple[JDHighlightSpan, ...]:
        candidates: list[JDHighlightSpan] = []
        for ext in topic_extractions:
            spec = TOPIC_SPECS_BY_ID.get(ext.topic_id)
            if spec is None:
                continue
            for sp in ext.evidence_spans:
                if 0 <= sp.start_offset < sp.end_offset <= len(raw_text) and raw_text[sp.start_offset : sp.end_offset] == sp.quote:
                    candidates.append(
                        JDHighlightSpan(
                            start_offset=sp.start_offset,
                            end_offset=sp.end_offset,
                            quote=sp.quote,
                            highlight_kind=spec.highlight_kind,
                            topic_id=spec.topic_id,
                            topic_label=spec.label_vi,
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

    @staticmethod
    def _evaluate_topic_profile_state(
        spec: JDTopicSpec,
        profile_by_skill: dict[SkillId, list[CompetencyProfileEntry]],
        *,
        primary_stack: str,
    ) -> tuple[str, tuple[str, ...], float, str]:
        """Classify topic against `CompetencyProfileEntry` keeping `unresolved` (`score=None`) != `0`."""
        if spec.coverage_kind != "assessed_in_bank" or not spec.related_skill_ids:
            return (
                "unobserved",
                (),
                0.0,
                "Chủ đề này chưa có câu hỏi tự luận chấm điểm trực tiếp trong kho hiện tại; nên ôn theo lộ trình bài học và danh sách khái niệm bên dưới.",
            )

        all_skill_entries: list[CompetencyProfileEntry] = []
        for sid in spec.related_skill_ids:
            all_skill_entries.extend(profile_by_skill.get(sid, ()))

        if not all_skill_entries:
            return (
                "unobserved",
                (),
                0.0,
                "JD yêu cầu chủ đề này nhưng bạn chưa có lượt phỏng vấn hoàn tất nào đo nhóm kỹ năng tương ứng.",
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
            weak_labels = tuple(_CRITERION_TYPE_LABELS.get(ct, ct) for ct in weak_types)
            return (
                "needs_practice",
                weak_types,
                max_sel_priority,
                f"Hồ sơ hiện ghi nhận cần luyện thêm ở tiêu chí: {', '.join(weak_labels)}.",
            )

        if any(entry.state is CompetencyState.OBSERVED_STRENGTH for entry in entries):
            # Never claim Java runtime syntax mastery solely from Python questions!
            if primary_stack == "java" and spec.topic_id in {
                "topic.java.jvm_oop_collections",
                "topic.java.spring_boot_jpa",
            }:
                return (
                    "unobserved",
                    (),
                    0.35,
                    "Bạn đã có nền tảng tư duy Backend/thuật toán tốt, nhưng kho câu hỏi hiện chưa chấm trực tiếp cú pháp Java/Spring nên cần tự ôn kỹ phần đặc thù JVM.",
                )
            return (
                "observed_strength",
                (),
                max_sel_priority,
                "Các tiêu chí đánh giá liên quan gần nhất trong hồ sơ của bạn đang đạt yêu cầu.",
            )

        return (
            "unresolved",
            (),
            max_sel_priority,
            "Các lượt chấm gần nhất còn ở trạng thái chưa đủ bằng chứng (score = None, không quy thành 0 điểm); nên luyện thêm để xác nhận năng lực.",
        )

    def _build_gap_report(
        self,
        record: JobAnalysisRecord,
        owner_token_hash: str,
        *,
        preferred_language: Literal["vi", "en"] = "vi",
        preprocessed_override: PreprocessedJD | None = None,
    ) -> JobGapReport:
        preprocessed = preprocessed_override or preprocess_linkedin_jd(record.posting.raw_text)
        metadata: JDDetectedMetadata = record.detected_metadata or preprocessed.metadata

        skill_map = {skill.id: skill.label for skill in self._content_repo.list_skills()}
        profile_entries = self._profile_service.refresh(owner_token_hash)
        profile_by_skill: dict[SkillId, list[CompetencyProfileEntry]] = {}
        for entry in profile_entries:
            profile_by_skill.setdefault(entry.skill_id, []).append(entry)

        all_exercises = list(self._content_repo.list_approved_exercises())
        exercises_by_id: dict[ExerciseId, Exercise] = {ex.id: ex for ex in all_exercises}
        approved_questions = self._load_approved_questions_by_id()

        # 1. Legacy 4-Skill Gap Items (100% backward-compatible).
        evidence_by_skill: dict[SkillId, list[JobSkillEvidence]] = {}
        for ev in record.matched_skills:
            evidence_by_skill.setdefault(ev.skill_id, []).append(ev)

        gaps: list[SkillGapItem] = []
        for skill_id, ev_list in evidence_by_skill.items():
            label = skill_map.get(skill_id, str(skill_id))
            entries = profile_by_skill.get(skill_id, [])
            related_ex_ids = tuple(
                ex.id for ex in all_exercises if skill_id in ex.related_skill_ids
            )
            related_exercises = _order_exercises_with_prerequisites(related_ex_ids, exercises_by_id)
            if not entries:
                state = "unobserved"
                weak_types: tuple[str, ...] = ()
                explanation = (
                    "JD có yêu cầu kỹ năng này nhưng bạn chưa có lượt phỏng vấn hoàn tất nào đo kỹ năng này."
                )
            elif any(e.state is CompetencyState.NEEDS_PRACTICE for e in entries):
                state = "needs_practice"
                weak_types = tuple(
                    dict.fromkeys(
                        e.criterion_type for e in entries if e.state is CompetencyState.NEEDS_PRACTICE
                    )
                )
                weak_labels = tuple(
                    _CRITERION_TYPE_LABELS.get(criterion_type, criterion_type)
                    for criterion_type in weak_types
                )
                explanation = (
                    f"Hồ sơ hiện ghi nhận điểm cần luyện ở nhóm tiêu chí: {', '.join(weak_labels)}."
                )
            elif any(e.state is CompetencyState.OBSERVED_STRENGTH for e in entries):
                state = "observed_strength"
                weak_types = ()
                explanation = (
                    "Các tiêu chí đã quan sát gần nhất của kỹ năng này trong hồ sơ đang đạt yêu cầu."
                )
            else:
                state = "unresolved"
                weak_types = ()
                explanation = (
                    "Các lượt chấm gần nhất còn ở trạng thái chưa đủ căn cứ (không tính là 0 điểm); nên luyện thêm để xác nhận."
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

        # 2. Build Figma `D11` 3 Comparison Groups & Seeds.
        recommended_language: Literal["python", "java"] = (
            "java" if metadata.primary_stack == "java" else "python"
        )
        recommended_track: Literal["python_backend", "java_backend"] = (
            "java_backend" if recommended_language == "java" else "python_backend"
        )

        ai_guidance_by_topic: dict[str, JDAITopicGuidance] = {}
        workflows: tuple[JDWorkflowItem, ...] = ()
        if record.ai_enrichment is not None:
            workflows = record.ai_enrichment.workflows
            for tg in record.ai_enrichment.topic_guidance:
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
                out_of_scope_items.append(
                    JDOutOfScopeTopicItem(
                        topic_id=spec.topic_id,
                        topic_label=spec.label_vi,
                        requirement_tier=tier_str,
                        requirement_label=_REQUIREMENT_TIER_LABELS[tier_str],
                        evidence=ext.evidence_spans,
                        orientation_note=spec.out_of_scope_note,
                    )
                )
                continue

            # Downweight pure `about_company` mentions when real requirement sections exist.
            if ext.requirement_tier is RequirementTier.CONTEXT_ONLY and has_non_context_in_scope:
                continue

            effective_tier: Literal["must_have", "nice_to_have"] = (
                "must_have" if ext.requirement_tier is RequirementTier.MUST_HAVE else "nice_to_have"
            )
            profile_state, weak_criterions, max_sel_prio, explanation = (
                self._evaluate_topic_profile_state(
                    spec,
                    profile_by_skill,
                    primary_stack=metadata.primary_stack,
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
                        topic_label=spec.label_vi,
                        related_skill_ids=spec.related_skill_ids,
                        profile_state="observed_strength",
                        status_label=_PROFILE_STATE_LABELS["observed_strength"],
                        requirement_tier=effective_tier,
                        requirement_label=_REQUIREMENT_TIER_LABELS[effective_tier],
                        evidence=ext.evidence_spans,
                        explanation=explanation,
                    )
                )
                continue

            # Assemble actionable D11 training item (`needs_practice` | `unresolved` | `unobserved`).
            ai_guide = ai_guidance_by_topic.get(spec.topic_id)
            lead_quote = ext.evidence_spans[0].quote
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
            raw_qids = (
                (*spec.question_ids_en, *spec.question_ids_vi)
                if preferred_language == "en"
                else (*spec.question_ids_vi, *spec.question_ids_en)
            )
            rec_questions: list[JDRecommendedQuestion] = []
            seen_qids: set[QuestionId] = set()
            for qid in raw_qids:
                if qid in seen_qids:
                    continue
                if recommended_track == "java_backend" and qid in PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS:
                    continue
                q_obj = approved_questions.get(qid)
                if q_obj is None:
                    continue
                if q_obj.language != preferred_language and any(
                     approved_questions.get(other_qid) is not None
                    and approved_questions[other_qid].language == preferred_language
                    for other_qid in raw_qids
                ):
                    continue
                seen_qids.add(qid)
                rubric = self._content_repo.get_rubric(q_obj.rubric_ref)
                criteria_labels = (
                    tuple(crit.label for crit in rubric.criteria) if rubric is not None else ()
                )
                rec_questions.append(
                    JDRecommendedQuestion(
                        question_id=q_obj.id,
                        version=q_obj.version,
                        category=q_obj.category,
                        difficulty=q_obj.difficulty,
                        language=q_obj.language,
                        prompt_excerpt=_prompt_excerpt(q_obj.prompt),
                        rubric_criteria_labels=criteria_labels,
                        has_decision_replay=(
                            q_obj.category == "technical_case" and q_obj.replay_grounding is not None
                        ),
                    )
                )
                if len(rec_questions) >= 3:
                    break

            rec_exercises = _order_exercises_with_prerequisites(spec.exercise_ids, exercises_by_id)

            lesson_ids_for_stack = (
                spec.java_lesson_ids or spec.python_lesson_ids
                if recommended_language == "java"
                else spec.python_lesson_ids or spec.java_lesson_ids
            )
            rec_lessons = tuple(
                LESSON_CATALOG_METADATA[lid]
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
                topic_label=spec.label_vi,
                coverage_kind=cov_kind,
                related_skill_ids=spec.related_skill_ids,
                profile_state=narrowed_state,
                status_label=_PROFILE_STATE_LABELS[narrowed_state],
                score=None,
                weak_criterion_types=weak_criterions,
                priority_score=p_score,
                requirement_tier=effective_tier,
                requirement_label=_REQUIREMENT_TIER_LABELS[effective_tier],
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
            for qid in (
                spec.question_ids_en if preferred_language == "en" else spec.question_ids_vi
            ):
                if recommended_track == "java_backend" and qid in PYTHON_RUNTIME_SPECIFIC_QUESTION_IDS:
                    continue
                if qid in approved_questions and qid not in candidate_qids_list:
                    candidate_qids_list.append(qid)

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
        lesson_priorities: dict[str, float] = {}
        lesson_reasons_acc: dict[str, list[str]] = {}
        for item in needs_training_items:
            for lesson in item.recommended_lessons:
                if lesson.language != recommended_language:
                    continue
                norm_p = round(min(1.0, item.priority_score / 100.0), 4)
                if norm_p > lesson_priorities.get(lesson.lesson_id, 0.0):
                    lesson_priorities[lesson.lesson_id] = norm_p
                quote_snippet = item.evidence[0].quote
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
            recommended_language=recommended_language,
            recommended_technology=recommended_language,
            recommended_track=recommended_track,
            target_lesson_ids=target_lesson_ids,
            lesson_priorities=lesson_priorities,
            lesson_reasons={lid: tuple(reasons) for lid, reasons in lesson_reasons_acc.items()},
            topic_ids=ordered_topic_ids,
        )

        # Deterministic role_summary fallback when AI enrichment has not run or failed.
        if record.ai_enrichment is not None and record.ai_enrichment.role_summary:
            role_summary = record.ai_enrichment.role_summary
            seniority_note = record.ai_enrichment.seniority_note
        else:
            display_title = record.posting.title or metadata.inferred_title or "Backend Developer"
            stack_name = "Java Backend" if recommended_language == "java" else "Python Backend"
            focus_labels = [
                item.topic_label
                for item in (*needs_training_items[:3], *grounded_strengths[:2])
            ][:3]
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
        )

        if not gaps and not needs_training_items and not out_of_scope_items:
            summary_note = (
                "Chưa tìm thấy từ khóa kỹ thuật khớp với từ điển chuẩn hóa hiện tại trong đoạn JD này."
            )
        elif not gaps and not needs_training_items:
            summary_note = (
                "Các yêu cầu tìm thấy đều nằm ngoài bộ câu hỏi hiện tại; hệ thống không suy diễn mức độ phù hợp."
            )
        else:
            summary_note = (
                f"Phân tích được {len(grounded_strengths) + len(needs_training_items)} chủ đề kỹ thuật trong phạm vi "
                f"({len(grounded_strengths)} đã có căn cứ trong hồ sơ, {len(needs_training_items)} cần luyện thêm) "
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
]
