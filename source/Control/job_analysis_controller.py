"""Controller and REST endpoints for LinkedIn JD analysis & D11 preparation pack."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from source.Control.interview_controller import (
    ApiControllerError,
    OWNER_COOKIE_NAME,
    apply_owner_cookie,
    ensure_owner_cookie_token,
    hash_owner_token,
)
from source.Control.schemas import ApiErrorResponse, ErrorCode
from source.Model.job_posting import JDDetectedMetadata
from source.service.job_analysis_service import (
    JDNeedsTrainingTopicItem,
    JDOutOfScopeTopicItem,
    JDPreparationPack,
    JDStrengthTopicItem,
    JobAnalysisConflictError,
    JobAnalysisError,
    JobAnalysisForbiddenError,
    JobAnalysisNotFoundError,
    JobAnalysisService,
    JobGapReport,
    MAX_JD_TEXT_LENGTH,
    SkillGapItem,
    derive_default_jd_title,
    resolve_unique_jd_titles,
)
from source.service.diagnostic_selection_service import topic_has_direct_interview_questions
from source.service.jd_preprocessor import has_explicit_requirement_tiers
from source.service.jd_taxonomy import JD_TOPIC_SPECS, TOPIC_SPECS_BY_ID
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError

_LANG_COOKIE_NAME = "interviewus.lang"
_UNMATCHED_NOTE_EN_BY_LABEL: dict[str, str] = {
    spec.legacy_unmatched_label: (spec.out_of_scope_note_en or spec.out_of_scope_note)
    for spec in JD_TOPIC_SPECS
    if spec.legacy_unmatched_label
}


def _normalize_preferred_language(raw: str | None) -> Literal["vi", "en"]:
    if raw and raw.strip().casefold() == "en":
        return "en"
    return "vi"


def _resolve_request_language(
    request: Request, *, explicit: str | None = None
) -> Literal["vi", "en"]:
    for candidate in (
        explicit,
        request.query_params.get("lang"),
        request.headers.get("x-display-locale"),
        request.cookies.get(_LANG_COOKIE_NAME),
    ):
        if candidate is None:
            continue
        norm = candidate.strip().casefold()
        if norm == "en":
            return "en"
        if norm == "vi":
            return "vi"
    return "vi"


class CreateJobAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    raw_text: str = Field(min_length=1, max_length=MAX_JD_TEXT_LENGTH)
    title: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=1000)
    published_at: str | None = Field(default=None, max_length=64)
    ai_mode: Literal["inline", "deterministic_only"] = "inline"
    preferred_language: Literal["vi", "en"] = "vi"


class RenameJobAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str | None = Field(default=None, max_length=120)


class RenameJobAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analysis_id: str
    title: str | None = None
    display_title: str


class JobEvidenceDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    skill_id: str
    matched_term: str
    quote: str
    start_offset: int
    end_offset: int


class UnmatchedJobTermDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    term_label: str
    quote: str
    start_offset: int
    end_offset: int
    reason: str


class JobExerciseHintDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    exercise_id: str
    title: str
    summary: str
    estimated_duration_minutes: int | None = None


class JobSkillGapDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    skill_id: str
    skill_label: str
    profile_state: str
    evidence: tuple[JobEvidenceDTO, ...] = ()
    weak_criterion_types: tuple[str, ...] = ()
    recommended_exercises: tuple[JobExerciseHintDTO, ...] = ()
    explanation: str


class JDDetectedMetadataDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    inferred_title: str | None = None
    inferred_company: str | None = None
    detected_seniority: str = "unspecified"
    seniority_quote: str | None = None
    seniority_start_offset: int | None = None
    seniority_end_offset: int | None = None
    detected_language: str = "vi"
    primary_stack: str = "python"
    ignored_noise_line_count: int = 0


class JDHighlightSpanDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    start_offset: int
    end_offset: int
    quote: str
    highlight_kind: Literal["in_scope", "out_of_scope"]
    topic_id: str
    topic_label: str
    requirement_tier: str


class JDTopicEvidenceDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    quote: str
    start_offset: int
    end_offset: int
    matched_term: str
    section_kind: str
    source_kind: str = "deterministic_regex"


class JDWorkflowDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_title: str
    evidence_quote: str
    start_offset: int
    end_offset: int
    related_topic_ids: tuple[str, ...] = ()
    interview_angle: str = ""


class JDRecommendedQuestionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    question_id: str
    version: int
    category: str
    difficulty: str
    language: str
    prompt_excerpt: str
    rubric_criteria_labels: tuple[str, ...] = ()
    has_decision_replay: bool = False
    title: str = ""


class JDRecommendedLessonDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    lesson_id: str
    language: Literal["python", "java"]
    title: str
    estimated_minutes: int


class JDStrengthItemDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    topic_id: str
    topic_label: str
    related_skill_ids: tuple[str, ...] = ()
    profile_state: Literal["observed_strength"] = "observed_strength"
    status_label: str
    requirement_tier: Literal["must_have", "nice_to_have"]
    requirement_label: str
    evidence: tuple[JDTopicEvidenceDTO, ...] = ()
    explanation: str


class JDNeedsTrainingItemDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    topic_id: str
    topic_label: str
    coverage_kind: Literal["assessed_in_bank", "roadmap_and_checklist"]
    related_skill_ids: tuple[str, ...] = ()
    profile_state: Literal["needs_practice", "unresolved", "unobserved"]
    status_label: str
    score: None = None
    weak_criterion_types: tuple[str, ...] = ()
    priority_score: float
    requirement_tier: Literal["must_have", "nice_to_have"]
    requirement_label: str
    evidence: tuple[JDTopicEvidenceDTO, ...] = ()
    jd_role_usage: str
    subtopics_to_review: tuple[str, ...] = ()
    likely_interview_angles: tuple[str, ...] = ()
    practical_mini_task: str | None = None
    recommended_questions: tuple[JDRecommendedQuestionDTO, ...] = ()
    recommended_exercises: tuple[JobExerciseHintDTO, ...] = ()
    recommended_lessons: tuple[JDRecommendedLessonDTO, ...] = ()
    explanation: str


class JDOutOfScopeItemDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    topic_id: str
    topic_label: str
    requirement_tier: Literal["must_have", "nice_to_have", "context_only"]
    requirement_label: str
    evidence: tuple[JDTopicEvidenceDTO, ...] = ()
    orientation_note: str


class JDSessionSeedDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analysis_id: str
    recommended_track: Literal["python_backend", "java_backend"]
    detected_seniority: str
    skill_weights: dict[str, float] = Field(default_factory=dict)
    must_have_skill_ids: tuple[str, ...] = ()
    priority_criterion_types: tuple[str, ...] = ()
    candidate_question_ids: tuple[str, ...] = ()
    topic_ids: tuple[str, ...] = ()
    topic_weights: dict[str, float] = Field(default_factory=dict)


class JDLearningSeedDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analysis_id: str
    recommended_language: Literal["python", "java"] | None
    recommended_track: Literal["python_backend", "java_backend"] | None
    target_lesson_ids: tuple[str, ...] = ()
    lesson_priorities: dict[str, float] = Field(default_factory=dict)
    lesson_reasons: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    topic_ids: tuple[str, ...] = ()


class JDPreparationPackDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    role_summary: str
    seniority_note: str | None = None
    recommended_track: Literal["python_backend", "java_backend"]
    recommended_language: Literal["python", "java"]
    workflows: tuple[JDWorkflowDTO, ...] = ()
    grounded_strengths: tuple[JDStrengthItemDTO, ...] = ()
    needs_training_items: tuple[JDNeedsTrainingItemDTO, ...] = ()
    out_of_scope_items: tuple[JDOutOfScopeItemDTO, ...] = ()
    session_seed: JDSessionSeedDTO
    learning_seed: JDLearningSeedDTO


class JobAnalysisSummaryDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analysis_id: str
    title: str | None = None
    inferred_title: str | None = None
    display_title: str = ""
    company: str | None = None
    inferred_company: str | None = None
    source_url: str | None = None
    published_at: str | None = None
    collected_at: datetime
    normalization_version: str
    matched_skill_count: int
    unmatched_term_count: int
    in_scope_topic_count: int = 0
    must_have_topic_count: int = 0
    ai_prep_status: str = "pending"


class JobAnalysisDetailDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analysis_id: str
    title: str | None = None
    display_title: str = ""
    company: str | None = None
    raw_text: str
    source_url: str | None = None
    published_at: str | None = None
    collected_at: datetime
    normalization_version: str
    matched_catalog_skill_count: int
    strength_count: int
    needs_practice_count: int
    unobserved_count: int
    unresolved_count: int
    unmatched_term_count: int
    summary_note: str
    skill_gaps: tuple[JobSkillGapDTO, ...] = ()
    unmatched_terms: tuple[UnmatchedJobTermDTO, ...] = ()
    ai_prep_status: str = "pending"
    ai_failure_code: str | None = None
    ai_failure_message: str | None = None
    ai_retryable: bool = False
    model_id: str | None = None
    prompt_version: str | None = None
    demo_mode_label: str | None = None
    detected_metadata: JDDetectedMetadataDTO | None = None
    highlight_spans: tuple[JDHighlightSpanDTO, ...] = ()
    preparation_pack: JDPreparationPackDTO | None = None
    primary_cta_url: str = ""
    learning_path_cta_url: str = ""


class JobAnalysisListDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    analyses: tuple[JobAnalysisSummaryDTO, ...] = ()


def _map_provider_error_to_http(error: ProviderFailureError) -> ApiControllerError:
    status_by_code = {
        ProviderErrorKind.TIMEOUT.value: status.HTTP_504_GATEWAY_TIMEOUT,
        ProviderErrorKind.QUOTA.value: status.HTTP_429_TOO_MANY_REQUESTS,
        ProviderErrorKind.CONFIG.value: status.HTTP_503_SERVICE_UNAVAILABLE,
        ProviderErrorKind.INPUT_LIMIT.value: status.HTTP_422_UNPROCESSABLE_CONTENT,
    }
    http_status = status_by_code.get(error.code, status.HTTP_502_BAD_GATEWAY)
    try:
        err_code = ErrorCode(error.code)
    except ValueError:
        err_code = ErrorCode.EVALUATION_FAILED
    recovery = (
        "Bản phân tích JD gốc vẫn được giữ nguyên; bạn có thể thử phân tích sâu lại bằng AI sau ít phút."
        if error.retryable
        else "Bản phân tích JD xác định vẫn hoạt động đầy đủ; kiểm tra cấu hình Antigravity CLI nếu cần gợi ý AI."
    )
    return ApiControllerError(
        http_status,
        ApiErrorResponse(
            error_code=err_code,
            message=error.message,
            retryable=error.retryable,
            recovery_action=recovery,
        ),
    )


class JobAnalysisController:
    def __init__(self, service: JobAnalysisService) -> None:
        self._service = service

    @staticmethod
    def _gap_to_dto(item: SkillGapItem) -> JobSkillGapDTO:
        return JobSkillGapDTO(
            skill_id=str(item.skill_id),
            skill_label=item.skill_label,
            profile_state=item.profile_state,
            evidence=tuple(
                JobEvidenceDTO(
                    skill_id=str(ev.skill_id),
                    matched_term=ev.matched_term,
                    quote=ev.quote,
                    start_offset=ev.start_offset,
                    end_offset=ev.end_offset,
                )
                for ev in item.evidence
            ),
            weak_criterion_types=item.weak_criterion_types,
            recommended_exercises=tuple(
                JobExerciseHintDTO(
                    exercise_id=str(ex.id),
                    title=ex.title,
                    summary=ex.summary,
                    estimated_duration_minutes=ex.estimated_duration_minutes,
                )
                for ex in item.recommended_exercises
            ),
            explanation=item.explanation,
        )

    @staticmethod
    def _detected_meta_to_dto(meta: JDDetectedMetadata | None) -> JDDetectedMetadataDTO | None:
        if meta is None:
            return None
        return JDDetectedMetadataDTO(
            inferred_title=meta.inferred_title,
            inferred_company=meta.inferred_company,
            detected_seniority=meta.detected_seniority,
            seniority_quote=meta.seniority_quote,
            seniority_start_offset=meta.seniority_start_offset,
            seniority_end_offset=meta.seniority_end_offset,
            detected_language=meta.detected_language,
            primary_stack=meta.primary_stack,
            ignored_noise_line_count=meta.ignored_noise_line_count,
        )

    @staticmethod
    def _strength_to_dto(item: JDStrengthTopicItem) -> JDStrengthItemDTO:
        return JDStrengthItemDTO(
            topic_id=item.topic_id,
            topic_label=item.topic_label,
            related_skill_ids=tuple(str(sid) for sid in item.related_skill_ids),
            profile_state="observed_strength",
            status_label=item.status_label,
            requirement_tier=item.requirement_tier,
            requirement_label=item.requirement_label,
            evidence=tuple(
                JDTopicEvidenceDTO(
                    quote=sp.quote,
                    start_offset=sp.start_offset,
                    end_offset=sp.end_offset,
                    matched_term=sp.matched_term,
                    section_kind=sp.section_kind.value,
                    source_kind=sp.source_kind,
                )
                for sp in item.evidence
            ),
            explanation=item.explanation,
        )

    @staticmethod
    def _needs_training_to_dto(item: JDNeedsTrainingTopicItem) -> JDNeedsTrainingItemDTO:
        return JDNeedsTrainingItemDTO(
            topic_id=item.topic_id,
            topic_label=item.topic_label,
            coverage_kind=item.coverage_kind,
            related_skill_ids=tuple(str(sid) for sid in item.related_skill_ids),
            profile_state=item.profile_state,
            status_label=item.status_label,
            score=None,
            weak_criterion_types=item.weak_criterion_types,
            priority_score=item.priority_score,
            requirement_tier=item.requirement_tier,
            requirement_label=item.requirement_label,
            evidence=tuple(
                JDTopicEvidenceDTO(
                    quote=sp.quote,
                    start_offset=sp.start_offset,
                    end_offset=sp.end_offset,
                    matched_term=sp.matched_term,
                    section_kind=sp.section_kind.value,
                    source_kind=sp.source_kind,
                )
                for sp in item.evidence
            ),
            jd_role_usage=item.jd_role_usage,
            subtopics_to_review=item.subtopics_to_review,
            likely_interview_angles=item.likely_interview_angles,
            practical_mini_task=item.practical_mini_task,
            recommended_questions=tuple(
                JDRecommendedQuestionDTO(
                    question_id=str(q.question_id),
                    version=q.version,
                    category=q.category,
                    difficulty=q.difficulty,
                    language=q.language,
                    prompt_excerpt=q.prompt_excerpt,
                    rubric_criteria_labels=q.rubric_criteria_labels,
                    has_decision_replay=q.has_decision_replay,
                    title=q.title,
                )
                for q in item.recommended_questions
            ),
            recommended_exercises=tuple(
                JobExerciseHintDTO(
                    exercise_id=str(ex.id),
                    title=ex.title,
                    summary=ex.summary,
                    estimated_duration_minutes=ex.estimated_duration_minutes,
                )
                for ex in item.recommended_exercises
            ),
            recommended_lessons=tuple(
                JDRecommendedLessonDTO(
                    lesson_id=les.lesson_id,
                    language=les.language,
                    title=les.title,
                    estimated_minutes=les.estimated_minutes,
                )
                for les in item.recommended_lessons
            ),
            explanation=item.explanation,
        )

    @staticmethod
    def _out_of_scope_to_dto(item: JDOutOfScopeTopicItem) -> JDOutOfScopeItemDTO:
        return JDOutOfScopeItemDTO(
            topic_id=item.topic_id,
            topic_label=item.topic_label,
            requirement_tier=item.requirement_tier,
            requirement_label=item.requirement_label,
            evidence=tuple(
                JDTopicEvidenceDTO(
                    quote=sp.quote,
                    start_offset=sp.start_offset,
                    end_offset=sp.end_offset,
                    matched_term=sp.matched_term,
                    section_kind=sp.section_kind.value,
                    source_kind=sp.source_kind,
                )
                for sp in item.evidence
            ),
            orientation_note=item.orientation_note,
        )

    @classmethod
    def _prep_pack_to_dto(cls, pack: JDPreparationPack | None) -> JDPreparationPackDTO | None:
        if pack is None:
            return None
        return JDPreparationPackDTO(
            role_summary=pack.role_summary,
            seniority_note=pack.seniority_note,
            recommended_track=pack.recommended_track,
            recommended_language=pack.recommended_language,
            workflows=tuple(
                JDWorkflowDTO(
                    task_title=wf.task_title,
                    evidence_quote=wf.evidence_quote,
                    start_offset=wf.start_offset,
                    end_offset=wf.end_offset,
                    related_topic_ids=wf.related_topic_ids,
                    interview_angle=wf.interview_angle,
                )
                for wf in pack.workflows
            ),
            grounded_strengths=tuple(cls._strength_to_dto(s) for s in pack.grounded_strengths),
            needs_training_items=tuple(
                cls._needs_training_to_dto(t) for t in pack.needs_training_items
            ),
            out_of_scope_items=tuple(cls._out_of_scope_to_dto(o) for o in pack.out_of_scope_items),
            session_seed=JDSessionSeedDTO(
                analysis_id=pack.session_seed.analysis_id,
                recommended_track=pack.session_seed.recommended_track,
                detected_seniority=pack.session_seed.detected_seniority,
                skill_weights={
                    str(sid): weight for sid, weight in pack.session_seed.skill_weights.items()
                },
                must_have_skill_ids=tuple(str(sid) for sid in pack.session_seed.must_have_skill_ids),
                priority_criterion_types=pack.session_seed.priority_criterion_types,
                candidate_question_ids=tuple(
                    str(qid) for qid in pack.session_seed.candidate_question_ids
                ),
                topic_ids=pack.session_seed.topic_ids,
                topic_weights=dict(pack.session_seed.topic_weights),
            ),
            learning_seed=JDLearningSeedDTO(
                analysis_id=pack.learning_seed.analysis_id,
                recommended_language=pack.learning_seed.recommended_language,
                recommended_track=pack.learning_seed.recommended_track,
                target_lesson_ids=pack.learning_seed.target_lesson_ids,
                lesson_priorities=dict(pack.learning_seed.lesson_priorities),
                lesson_reasons=dict(pack.learning_seed.lesson_reasons),
                topic_ids=pack.learning_seed.topic_ids,
            ),
        )

    @classmethod
    def _report_to_dto(
        cls,
        report: JobGapReport,
        *,
        preferred_language: Literal["vi", "en"] = "vi",
        resolved_display_title: str | None = None,
    ) -> JobAnalysisDetailDTO:
        is_en = preferred_language == "en"
        rec = report.record
        posting = rec.posting
        ai_enrichment = rec.ai_enrichment
        return JobAnalysisDetailDTO(
            analysis_id=posting.id,
            title=posting.title,
            display_title=(
                resolved_display_title
                or derive_default_jd_title(rec, preferred_language=preferred_language)
            ),
            company=posting.company,
            raw_text=posting.raw_text,
            source_url=posting.source_url,
            published_at=posting.published_at,
            collected_at=posting.collected_at,
            normalization_version=posting.normalization_version,
            matched_catalog_skill_count=report.matched_catalog_skill_count,
            strength_count=report.strength_count,
            needs_practice_count=report.needs_practice_count,
            unobserved_count=report.unobserved_count,
            unresolved_count=report.unresolved_count,
            unmatched_term_count=report.unmatched_term_count,
            summary_note=report.summary_note,
            skill_gaps=tuple(cls._gap_to_dto(item) for item in report.skill_gaps),
            unmatched_terms=tuple(
                UnmatchedJobTermDTO(
                    term_label=term.term_label,
                    quote=term.quote,
                    start_offset=term.start_offset,
                    end_offset=term.end_offset,
                    reason=(
                        _UNMATCHED_NOTE_EN_BY_LABEL.get(
                            term.term_label,
                            "This term lies outside the current rubric-scored question bank; no readiness score is inferred.",
                        )
                        if is_en
                        else term.reason
                    ),
                )
                for term in rec.unmatched_terms
            ),
            ai_prep_status=rec.ai_prep_status.value,
            ai_failure_code=rec.ai_failure_code,
            ai_failure_message=rec.ai_failure_message,
            ai_retryable=rec.ai_retryable,
            model_id=ai_enrichment.model_id if ai_enrichment is not None else None,
            prompt_version=ai_enrichment.prompt_version if ai_enrichment is not None else None,
            demo_mode_label=ai_enrichment.demo_mode_label if ai_enrichment is not None else None,
            detected_metadata=cls._detected_meta_to_dto(rec.detected_metadata),
            highlight_spans=tuple(
                JDHighlightSpanDTO(
                    start_offset=sp.start_offset,
                    end_offset=sp.end_offset,
                    quote=sp.quote,
                    highlight_kind=sp.highlight_kind,
                    topic_id=sp.topic_id,
                    topic_label=sp.topic_label,
                    requirement_tier=sp.requirement_tier,
                )
                for sp in report.highlight_spans
            ),
            preparation_pack=cls._prep_pack_to_dto(report.preparation_pack),
            primary_cta_url=f"/setup?jd_analysis_id={posting.id}",
        )

    def _resolve_display_title_for_owner(
        self,
        report: JobGapReport,
        *,
        owner_hash: str,
        preferred_language: Literal["vi", "en"],
    ) -> str:
        rec = report.record
        if not owner_hash:
            return derive_default_jd_title(rec, preferred_language=preferred_language)
        owner_records = list(self._service.list_owner_analyses(owner_token_hash=owner_hash))
        if not any(item.posting.id == rec.posting.id for item in owner_records):
            owner_records.append(rec)
        unique_titles = resolve_unique_jd_titles(
            owner_records, preferred_language=preferred_language
        )
        return unique_titles.get(rec.posting.id) or derive_default_jd_title(
            rec, preferred_language=preferred_language
        )

    def create(
        self,
        payload: CreateJobAnalysisRequest,
        *,
        owner_token: str,
        preferred_language: str | None = None,
    ) -> JobAnalysisDetailDTO:
        lang = _normalize_preferred_language(preferred_language or payload.preferred_language)
        owner_hash = hash_owner_token(owner_token)
        try:
            report = self._service.analyze_jd(
                owner_token_hash=owner_hash,
                raw_text=payload.raw_text,
                title=payload.title,
                company=payload.company,
                source_url=payload.source_url,
                published_at=payload.published_at,
                ai_mode=payload.ai_mode,
                preferred_language=lang,
            )
        except JobAnalysisError as error:
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message=str(error),
                    retryable=False,
                    recovery_action="Kiểm tra nội dung JD (tối đa 30.000 ký tự) và liên kết nguồn rồi gửi lại.",
                ),
            ) from error
        display_title = self._resolve_display_title_for_owner(
            report, owner_hash=owner_hash, preferred_language=lang
        )
        return self._report_to_dto(
            report, preferred_language=lang, resolved_display_title=display_title
        )

    def get(
        self,
        analysis_id: str,
        *,
        owner_token: str | None,
        preferred_language: str | None = None,
    ) -> JobAnalysisDetailDTO:
        lang = _normalize_preferred_language(preferred_language)
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            report = self._service.get_owned_report(
                analysis_id=analysis_id,
                owner_token_hash=owner_hash,
                preferred_language=lang,
            )
        except JobAnalysisNotFoundError as error:
            raise ApiControllerError(
                status.HTTP_404_NOT_FOUND,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message=str(error),
                    retryable=False,
                    recovery_action="Quay lại trang Phân tích JD để tạo phân tích mới.",
                ),
            ) from error
        except JobAnalysisForbiddenError as error:
            raise ApiControllerError(
                status.HTTP_403_FORBIDDEN,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_FORBIDDEN,
                    message=str(error),
                    retryable=False,
                    recovery_action="Chỉ tài khoản đã tạo phân tích JD này mới có quyền đọc.",
                ),
            ) from error
        display_title = self._resolve_display_title_for_owner(
            report, owner_hash=owner_hash, preferred_language=lang
        )
        return self._report_to_dto(
            report, preferred_language=lang, resolved_display_title=display_title
        )

    def rename(
        self,
        analysis_id: str,
        payload: RenameJobAnalysisRequest,
        *,
        owner_token: str | None,
        preferred_language: Literal["vi", "en"] = "vi",
    ) -> RenameJobAnalysisResponse:
        if not owner_token or not owner_token.strip():
            raise ApiControllerError(
                status.HTTP_403_FORBIDDEN,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_FORBIDDEN,
                    message="Bản phân tích JD này chỉ có thể đổi tên trên trình duyệt đã tạo.",
                    recovery_action="Hãy đăng nhập đúng tài khoản sở hữu bản phân tích này.",
                ),
            )
        owner_hash = hash_owner_token(owner_token.strip())
        lang = _normalize_preferred_language(preferred_language)
        try:
            report = self._service.rename_analysis(
                analysis_id=analysis_id,
                owner_token_hash=owner_hash,
                title=payload.title,
                preferred_language=lang,
            )
        except JobAnalysisNotFoundError as error:
            raise ApiControllerError(
                status.HTTP_404_NOT_FOUND,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_NOT_FOUND,
                    message=str(error),
                    recovery_action="Quay lại danh sách JD gần đây để chọn bản phân tích hợp lệ.",
                ),
            ) from error
        except JobAnalysisForbiddenError as error:
            raise ApiControllerError(
                status.HTTP_403_FORBIDDEN,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_FORBIDDEN,
                    message=str(error),
                    recovery_action="Hãy đổi tên bản phân tích JD do chính tài khoản của bạn tạo.",
                ),
            ) from error
        except JobAnalysisError as error:
            raise ApiControllerError(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message=str(error),
                    recovery_action="Nhập tên ngắn gọn tối đa 120 ký tự rồi thử lại.",
                ),
            ) from error
        display_title = self._resolve_display_title_for_owner(
            report, owner_hash=owner_hash, preferred_language=lang
        )
        return RenameJobAnalysisResponse(
            analysis_id=report.record.posting.id,
            title=report.record.posting.title,
            display_title=display_title,
        )

    def retry_ai_prep(
        self,
        analysis_id: str,
        *,
        owner_token: str | None,
        preferred_language: str | None = None,
    ) -> JobAnalysisDetailDTO:
        lang = _normalize_preferred_language(preferred_language)
        owner_hash = hash_owner_token(owner_token) if owner_token else ""
        try:
            report = self._service.retry_ai_enrichment(
                analysis_id=analysis_id,
                owner_token_hash=owner_hash,
                preferred_language=lang,
            )
        except JobAnalysisNotFoundError as error:
            raise ApiControllerError(
                status.HTTP_404_NOT_FOUND,
                ApiErrorResponse(
                    error_code=ErrorCode.INVALID_INPUT,
                    message=str(error),
                    retryable=False,
                    recovery_action="Quay lại trang Phân tích JD để tạo phân tích mới.",
                ),
            ) from error
        except JobAnalysisForbiddenError as error:
            raise ApiControllerError(
                status.HTTP_403_FORBIDDEN,
                ApiErrorResponse(
                    error_code=ErrorCode.SESSION_FORBIDDEN,
                    message=str(error),
                    retryable=False,
                    recovery_action="Chỉ tài khoản đã tạo phân tích JD này mới có quyền thử lại.",
                ),
            ) from error
        except JobAnalysisConflictError as error:
            raise ApiControllerError(
                status.HTTP_409_CONFLICT,
                ApiErrorResponse(
                    error_code=ErrorCode.EVALUATION_IN_PROGRESS,
                    message=str(error),
                    retryable=True,
                    recovery_action="Đợi tiến trình AI hiện tại hoàn tất rồi tải lại kết quả.",
                ),
            ) from error
        except ProviderFailureError as error:
            raise _map_provider_error_to_http(error) from error
        display_title = self._resolve_display_title_for_owner(
            report, owner_hash=owner_hash, preferred_language=lang
        )
        return self._report_to_dto(
            report, preferred_language=lang, resolved_display_title=display_title
        )

    @staticmethod
    def has_grounded_requirement_tiers(raw_text: str) -> bool:
        """Return True when the JD text explicitly defines requirement/nice-to-have tiers."""
        return has_explicit_requirement_tiers(raw_text)

    def list_for_owner(
        self,
        *,
        owner_token: str | None,
        preferred_language: str | None = None,
    ) -> JobAnalysisListDTO:
        if not owner_token:
            return JobAnalysisListDTO()
        lang = _normalize_preferred_language(preferred_language)
        records = self._service.list_owner_analyses(owner_token_hash=hash_owner_token(owner_token))
        unique_titles = resolve_unique_jd_titles(records, preferred_language=lang)
        summaries: list[JobAnalysisSummaryDTO] = []
        for rec in records:
            in_scope_exts = [
                ext
                for ext in rec.topic_extractions
                if ext.topic_id in TOPIC_SPECS_BY_ID
                and TOPIC_SPECS_BY_ID[ext.topic_id].highlight_kind == "in_scope"
            ]
            must_have_count = sum(
                1 for ext in in_scope_exts if ext.requirement_tier.value == "must_have"
            )
            summaries.append(
                JobAnalysisSummaryDTO(
                    analysis_id=rec.posting.id,
                    title=rec.posting.title,
                    inferred_title=(
                        rec.detected_metadata.inferred_title
                        if rec.detected_metadata is not None
                        else None
                    ),
                    display_title=(
                        unique_titles.get(rec.posting.id)
                        or derive_default_jd_title(rec, preferred_language=lang)
                    ),
                    company=rec.posting.company,
                    inferred_company=(
                        rec.detected_metadata.inferred_company
                        if rec.detected_metadata is not None
                        else None
                    ),
                    source_url=rec.posting.source_url,
                    published_at=rec.posting.published_at,
                    collected_at=rec.posting.collected_at,
                    normalization_version=rec.posting.normalization_version,
                    matched_skill_count=len({ev.skill_id for ev in rec.matched_skills}),
                    unmatched_term_count=len(rec.unmatched_terms),
                    in_scope_topic_count=len(in_scope_exts),
                    must_have_topic_count=must_have_count,
                    ai_prep_status=rec.ai_prep_status.value,
                )
            )
        return JobAnalysisListDTO(analyses=tuple(summaries))


def build_job_analysis_router(controller: JobAnalysisController) -> APIRouter:
    router = APIRouter(prefix="/api/jd-analyses", tags=["jd-analysis"])

    @router.post("", response_model=JobAnalysisDetailDTO, status_code=status.HTTP_201_CREATED)
    def create_analysis(
        payload: CreateJobAnalysisRequest, request: Request, response: Response
    ) -> JobAnalysisDetailDTO:
        token, created = ensure_owner_cookie_token(request.cookies.get(OWNER_COOKIE_NAME))
        if created:
            apply_owner_cookie(response, token)
        explicit_lang = (
            payload.preferred_language
            if "preferred_language" in payload.model_fields_set
            else None
        )
        lang = _resolve_request_language(request, explicit=explicit_lang)
        return controller.create(payload, owner_token=token, preferred_language=lang)

    @router.get("", response_model=JobAnalysisListDTO)
    def list_analyses(request: Request) -> JobAnalysisListDTO:
        return controller.list_for_owner(
            owner_token=request.cookies.get(OWNER_COOKIE_NAME),
            preferred_language=_resolve_request_language(request),
        )

    @router.get("/{analysis_id}", response_model=JobAnalysisDetailDTO)
    def get_analysis(analysis_id: str, request: Request) -> JobAnalysisDetailDTO:
        lang = _resolve_request_language(request)
        return controller.get(
            analysis_id,
            owner_token=request.cookies.get(OWNER_COOKIE_NAME),
            preferred_language=lang,
        )

    @router.patch("/{analysis_id}/title", response_model=RenameJobAnalysisResponse)
    def rename_analysis(
        analysis_id: str, payload: RenameJobAnalysisRequest, request: Request
    ) -> RenameJobAnalysisResponse:
        lang = _resolve_request_language(request)
        return controller.rename(
            analysis_id,
            payload,
            owner_token=request.cookies.get(OWNER_COOKIE_NAME),
            preferred_language=lang,
        )

    @router.post("/{analysis_id}/retry-ai-prep", response_model=JobAnalysisDetailDTO)
    def retry_analysis_ai_prep(analysis_id: str, request: Request) -> JobAnalysisDetailDTO:
        lang = _resolve_request_language(request)
        return controller.retry_ai_prep(
            analysis_id,
            owner_token=request.cookies.get(OWNER_COOKIE_NAME),
            preferred_language=lang,
        )

    return router


def filter_jd_setup_priority_skills(
    detail: JobAnalysisDetailDTO,
    *,
    track: str,
    language: str,
) -> tuple[dict[str, str], ...]:
    """Return only JD-extracted topics that have direct, track-compatible questions in the bank."""
    pack = detail.preparation_pack
    if pack is None:
        return ()
    lang_key = "en" if language == "en" else "vi"
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in pack.needs_training_items:
        tid = str(getattr(item, "topic_id", "") or "").strip()
        label = str(getattr(item, "topic_label", "") or "").strip()
        cov = str(getattr(item, "coverage_kind", "") or "")
        rec_qs = getattr(item, "recommended_questions", ()) or ()
        if (
            tid
            and label
            and cov == "assessed_in_bank"
            and bool(rec_qs)
            and topic_has_direct_interview_questions(tid, track=track, language=lang_key)
            and tid not in seen
        ):
            seen.add(tid)
            items.append({"topic_id": tid, "label": label})
    for s_item in pack.grounded_strengths:
        tid = str(getattr(s_item, "topic_id", "") or "").strip()
        label = str(getattr(s_item, "topic_label", "") or "").strip()
        if (
            tid
            and label
            and topic_has_direct_interview_questions(tid, track=track, language=lang_key)
            and tid not in seen
        ):
            seen.add(tid)
            items.append({"topic_id": tid, "label": label})
    return tuple(items)


__all__ = [
    "CreateJobAnalysisRequest",
    "JDDetectedMetadataDTO",
    "JDHighlightSpanDTO",
    "JDLearningSeedDTO",
    "JDNeedsTrainingItemDTO",
    "JDOutOfScopeItemDTO",
    "JDPreparationPackDTO",
    "JDRecommendedLessonDTO",
    "JDRecommendedQuestionDTO",
    "JDSessionSeedDTO",
    "JDStrengthItemDTO",
    "JDTopicEvidenceDTO",
    "JDWorkflowDTO",
    "JobAnalysisController",
    "JobAnalysisDetailDTO",
    "JobAnalysisListDTO",
    "JobAnalysisSummaryDTO",
    "JobEvidenceDTO",
    "JobExerciseHintDTO",
    "JobSkillGapDTO",
    "RenameJobAnalysisRequest",
    "RenameJobAnalysisResponse",
    "UnmatchedJobTermDTO",
    "build_job_analysis_router",
    "filter_jd_setup_priority_skills",
]
