"""Domain models for job-posting import, LinkedIn sectioning, and JD preparation analysis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from source.Model.ids import SkillId


class RequirementTier(StrEnum):
    """Whether a detected JD topic is required, bonus, or background company context."""

    MUST_HAVE = "must_have"
    NICE_TO_HAVE = "nice_to_have"
    CONTEXT_ONLY = "context_only"


class JDSectionKind(StrEnum):
    """Structural section labels classified non-destructively over original JD offsets."""

    HEADER_META = "header_meta"
    ABOUT_COMPANY = "about_company"
    RESPONSIBILITIES = "responsibilities"
    MUST_HAVE = "must_have"
    NICE_TO_HAVE = "nice_to_have"
    BOILERPLATE_OR_BENEFITS = "boilerplate_or_benefits"


class AIEnrichmentStatus(StrEnum):
    """Lifecycle state of optional AI preparation enrichment for a saved JD record."""

    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class JobPosting:
    """Immutable original job posting record with provenance metadata kept separate from derived analysis."""

    id: str
    owner_token_hash: str
    raw_text: str
    collected_at: datetime
    normalization_version: str
    title: str | None = None
    company: str | None = None
    source_url: str | None = None
    published_at: str | None = None

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("JobPosting.id must not be empty.")
        if not self.owner_token_hash.strip():
            raise ValueError("JobPosting.owner_token_hash must not be empty.")
        if not self.raw_text.strip():
            raise ValueError("JobPosting.raw_text must not be empty.")
        if not self.normalization_version.strip():
            raise ValueError("JobPosting.normalization_version must not be empty.")


@dataclass(frozen=True, slots=True)
class JobSkillEvidence:
    """Normalized catalog skill linked to an exact verbatim span in the original JD."""

    skill_id: SkillId
    matched_term: str
    quote: str
    start_offset: int
    end_offset: int

    def __post_init__(self) -> None:
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("JobSkillEvidence offsets must satisfy 0 <= start_offset < end_offset.")
        if not self.quote:
            raise ValueError("JobSkillEvidence.quote must not be empty.")


@dataclass(frozen=True, slots=True)
class UnmatchedJobTerm:
    """Recognized technical term in the JD that lies outside the current MVP skill catalog."""

    term_label: str
    quote: str
    start_offset: int
    end_offset: int
    reason: str

    def __post_init__(self) -> None:
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("UnmatchedJobTerm offsets must satisfy 0 <= start_offset < end_offset.")
        if not self.quote:
            raise ValueError("UnmatchedJobTerm.quote must not be empty.")


@dataclass(frozen=True, slots=True)
class JDSectionSpan:
    """Contiguous character range inside JobPosting.raw_text assigned to one JDSectionKind."""

    kind: JDSectionKind
    start_offset: int
    end_offset: int
    heading_quote: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, JDSectionKind):
            raise ValueError("JDSectionSpan.kind must be a JDSectionKind member.")
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("JDSectionSpan offsets must satisfy 0 <= start_offset < end_offset.")


@dataclass(frozen=True, slots=True)
class JDDetectedMetadata:
    """Derived metadata inferred from raw LinkedIn text without mutating JobPosting fields."""

    inferred_title: str | None = None
    inferred_company: str | None = None
    detected_seniority: str = "unspecified"
    seniority_quote: str | None = None
    seniority_start_offset: int | None = None
    seniority_end_offset: int | None = None
    detected_language: str = "vi"
    primary_stack: str = "python"
    ignored_noise_line_count: int = 0
    sections: tuple[JDSectionSpan, ...] = ()

    def __post_init__(self) -> None:
        if self.ignored_noise_line_count < 0:
            raise ValueError("JDDetectedMetadata.ignored_noise_line_count must be >= 0.")
        if (self.seniority_start_offset is None) != (self.seniority_end_offset is None):
            raise ValueError(
                "JDDetectedMetadata seniority offsets must both be provided or both be None."
            )
        if (
            self.seniority_start_offset is not None
            and self.seniority_end_offset is not None
            and (self.seniority_start_offset < 0 or self.seniority_end_offset <= self.seniority_start_offset)
        ):
            raise ValueError("JDDetectedMetadata seniority offsets must satisfy 0 <= start < end.")


@dataclass(frozen=True, slots=True)
class JDTopicEvidenceSpan:
    """Exact verbatim span inside JobPosting.raw_text supporting a canonical TopicId."""

    quote: str
    start_offset: int
    end_offset: int
    matched_term: str
    section_kind: JDSectionKind = JDSectionKind.MUST_HAVE
    source_kind: str = "deterministic_regex"

    def __post_init__(self) -> None:
        if not isinstance(self.section_kind, JDSectionKind):
            raise ValueError("JDTopicEvidenceSpan.section_kind must be a JDSectionKind member.")
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("JDTopicEvidenceSpan offsets must satisfy 0 <= start_offset < end_offset.")
        if not self.quote:
            raise ValueError("JDTopicEvidenceSpan.quote must not be empty.")
        if not self.matched_term.strip():
            raise ValueError("JDTopicEvidenceSpan.matched_term must not be empty.")


@dataclass(frozen=True, slots=True)
class JDTopicExtraction:
    """Normalized technical topic extracted from a JD with requirement tier and verbatim evidence."""

    topic_id: str
    requirement_tier: RequirementTier
    evidence_spans: tuple[JDTopicEvidenceSpan, ...] = ()

    def __post_init__(self) -> None:
        if not self.topic_id.strip():
            raise ValueError("JDTopicExtraction.topic_id must not be empty.")
        if not isinstance(self.requirement_tier, RequirementTier):
            raise ValueError("JDTopicExtraction.requirement_tier must be a RequirementTier member.")
        if not self.evidence_spans:
            raise ValueError("JDTopicExtraction.evidence_spans must contain at least one span.")


@dataclass(frozen=True, slots=True)
class JDWorkflowItem:
    """Engineering responsibility extracted from the JD anchored to a verified verbatim quote."""

    task_title: str
    evidence_quote: str
    start_offset: int
    end_offset: int
    related_topic_ids: tuple[str, ...] = ()
    interview_angle: str = ""

    def __post_init__(self) -> None:
        if not self.task_title.strip():
            raise ValueError("JDWorkflowItem.task_title must not be empty.")
        if not self.evidence_quote:
            raise ValueError("JDWorkflowItem.evidence_quote must not be empty.")
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError("JDWorkflowItem offsets must satisfy 0 <= start_offset < end_offset.")


@dataclass(frozen=True, slots=True)
class JDAITopicGuidance:
    """Verified AI-generated role context and study focus for one canonical TopicId."""

    topic_id: str
    role_usage_in_jd: str
    subtopics_to_review: tuple[str, ...] = ()
    likely_interview_angles: tuple[str, ...] = ()
    practical_mini_task: str | None = None
    evidence_quote: str | None = None
    start_offset: int | None = None
    end_offset: int | None = None

    def __post_init__(self) -> None:
        if not self.topic_id.strip():
            raise ValueError("JDAITopicGuidance.topic_id must not be empty.")
        if not self.role_usage_in_jd.strip():
            raise ValueError("JDAITopicGuidance.role_usage_in_jd must not be empty.")
        if (self.start_offset is None) != (self.end_offset is None):
            raise ValueError("JDAITopicGuidance offsets must both be set or both be None.")
        if (
            self.start_offset is not None
            and self.end_offset is not None
            and (self.start_offset < 0 or self.end_offset <= self.start_offset)
        ):
            raise ValueError("JDAITopicGuidance offsets must satisfy 0 <= start_offset < end_offset.")


@dataclass(frozen=True, slots=True)
class JDAIEnrichment:
    """Post-verified AI preparation guidance paired with model/prompt provenance."""

    role_summary: str
    seniority_note: str | None = None
    workflows: tuple[JDWorkflowItem, ...] = ()
    topic_guidance: tuple[JDAITopicGuidance, ...] = ()
    prompt_version: str = ""
    model_id: str = ""
    demo_mode_label: str | None = None
    generated_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.role_summary.strip():
            raise ValueError("JDAIEnrichment.role_summary must not be empty.")


@dataclass(frozen=True, slots=True)
class JobAnalysisRecord:
    """Saved pairing of an immutable JobPosting and its versioned derived skill/topic extraction."""

    posting: JobPosting
    matched_skills: tuple[JobSkillEvidence, ...] = ()
    unmatched_terms: tuple[UnmatchedJobTerm, ...] = ()
    detected_metadata: JDDetectedMetadata | None = None
    topic_extractions: tuple[JDTopicExtraction, ...] = ()
    ai_enrichment: JDAIEnrichment | None = None
    ai_prep_status: AIEnrichmentStatus = AIEnrichmentStatus.PENDING
    ai_failure_code: str | None = None
    ai_failure_message: str | None = None
    ai_retryable: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.ai_prep_status, AIEnrichmentStatus):
            raise ValueError("JobAnalysisRecord.ai_prep_status must be an AIEnrichmentStatus member.")


__all__ = [
    "AIEnrichmentStatus",
    "JDAIEnrichment",
    "JDAITopicGuidance",
    "JDDetectedMetadata",
    "JDSectionKind",
    "JDSectionSpan",
    "JDTopicEvidenceSpan",
    "JDTopicExtraction",
    "JDWorkflowItem",
    "JobAnalysisRecord",
    "JobPosting",
    "JobSkillEvidence",
    "RequirementTier",
    "UnmatchedJobTerm",
]
