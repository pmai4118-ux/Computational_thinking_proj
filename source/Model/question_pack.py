"""Domain models for staged automated Question Packs and validation reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class QuestionPackStatus(StrEnum):
    """Lifecycle status of an automatically staged bilingual Question Pack."""

    DRAFT = "draft"
    VERIFIED_DRAFT = "verified_draft"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class WhitelistCandidate:
    """One vetted open-source repository file or directory entry."""

    candidate_id: str
    owner: str
    repo: str
    file_path: str
    category: str
    difficulty: str
    topic_focus: str
    spdx_id: str
    license_file: str
    authors: tuple[str, ...]
    required_notice_template: str
    branch: str = "main"
    jd_topic_ids: tuple[str, ...] = ()
    python_runtime_specific: bool = False
    section_hint: str | None = None


@dataclass(frozen=True, slots=True)
class FetchedSourceMaterial:
    """Verified open-source excerpt pinned to a real 40-char GitHub commit SHA."""

    candidate_id: str
    source_id: str
    owner: str
    repo: str
    file_path: str
    revision: str
    url: str
    license_spdx_id: str
    license_url: str
    authors: tuple[str, ...]
    required_notice: str
    collected_at: str
    title: str
    raw_excerpt: str
    code_excerpt: str | None
    category: str
    difficulty: str
    topic_focus: str
    jd_topic_ids: tuple[str, ...] = ()
    python_runtime_specific: bool = False

    def to_source_registry_record(self) -> dict[str, Any]:
        """Serialize into the exact `source-record/0.1-proposal` contract."""
        original_content: dict[str, Any] = {"question_text": self.raw_excerpt}
        if self.code_excerpt and self.code_excerpt.strip():
            original_content["code"] = self.code_excerpt.strip()
        return {
            "schema_version": "source-record/0.1-proposal",
            "example_only": False,
            "id": self.source_id,
            "title": self.title,
            "url": self.url,
            "file_path": self.file_path,
            "revision": self.revision,
            "authors": list(self.authors),
            "collected_at": self.collected_at,
            "original_language": "en",
            "original_content": original_content,
            "license": {
                "spdx_id": self.license_spdx_id,
                "url": self.license_url,
                "required_notice": self.required_notice,
                "status": "verified",
            },
        }


@dataclass(frozen=True, slots=True)
class CalibrationSample:
    """Synthetic golden calibration answer used solely to smoke-test rubric discrimination."""

    tier: str  # "strong" | "partial" | "nonsense"
    answer_text_vi: str
    answer_text_en: str
    expected_min_ratio: float
    expected_max_ratio: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CalibrationSample:
        return cls(
            tier=str(data["tier"]),
            answer_text_vi=str(data["answer_text_vi"]),
            answer_text_en=str(data["answer_text_en"]),
            expected_min_ratio=float(data["expected_min_ratio"]),
            expected_max_ratio=float(data["expected_max_ratio"]),
        )


@dataclass(frozen=True, slots=True)
class GateCheckResult:
    """Outcome of a single automated validation gate check."""

    layer: int
    name: str
    passed: bool
    severity: str  # "error" | "warning" | "info"
    details: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GateCheckResult:
        return cls(
            layer=int(data["layer"]),
            name=str(data["name"]),
            passed=bool(data["passed"]),
            severity=str(data.get("severity", "error")),
            details=str(data.get("details", "")),
        )


@dataclass(frozen=True, slots=True)
class CalibrationScoreSummary:
    """Real evaluator calibration outcome for one answer tier on the staged rubric."""

    tier: str
    language: str
    earned_score: int | None
    max_score: int
    score_ratio: float | None
    unresolved_count: int
    passed: bool
    note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CalibrationScoreSummary:
        return cls(
            tier=str(data["tier"]),
            language=str(data["language"]),
            earned_score=(
                int(data["earned_score"])
                if data.get("earned_score") is not None
                else None
            ),
            max_score=int(data["max_score"]),
            score_ratio=(
                float(data["score_ratio"])
                if data.get("score_ratio") is not None
                else None
            ),
            unresolved_count=int(data.get("unresolved_count", 0)),
            passed=bool(data["passed"]),
            note=str(data.get("note", "")),
        )


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Aggregated outcome across all 5 automated quality & safety gate layers."""

    pack_id: str
    passed: bool
    checks: tuple[GateCheckResult, ...] = ()
    calibration_scores: tuple[CalibrationScoreSummary, ...] = ()

    @property
    def blocking_errors(self) -> tuple[GateCheckResult, ...]:
        return tuple(c for c in self.checks if not c.passed and c.severity == "error")

    def to_dict(self) -> dict[str, Any]:
        return {
            "pack_id": self.pack_id,
            "passed": self.passed,
            "checks": [c.to_dict() for c in self.checks],
            "calibration_scores": [s.to_dict() for s in self.calibration_scores],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ValidationReport:
        return cls(
            pack_id=str(data["pack_id"]),
            passed=bool(data["passed"]),
            checks=tuple(GateCheckResult.from_dict(item) for item in data.get("checks", ())),
            calibration_scores=tuple(
                CalibrationScoreSummary.from_dict(item)
                for item in data.get("calibration_scores", ())
            ),
        )


@dataclass(frozen=True, slots=True)
class StagedQuestionPack:
    """Self-contained bilingual Question Pack staged in `data/staging/` awaiting human review."""

    pack_id: str
    slug: str
    category: str
    difficulty: str
    status: QuestionPackStatus
    created_at: str
    generator_model: str
    candidate_id: str
    source_record: dict[str, Any]
    question_vi: dict[str, Any]
    question_en: dict[str, Any]
    hints_vi: list[dict[str, Any]]
    hints_en: list[dict[str, Any]]
    catalog_meta: dict[str, Any]
    java_override: dict[str, Any] | None = None
    calibration_samples: tuple[CalibrationSample, ...] = ()
    validation_report: ValidationReport | None = None
    schema_version: str = "staged-question-pack/1.0"
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "pack_id": self.pack_id,
            "slug": self.slug,
            "category": self.category,
            "difficulty": self.difficulty,
            "status": str(self.status.value),
            "created_at": self.created_at,
            "generator_model": self.generator_model,
            "candidate_id": self.candidate_id,
            "source_record": self.source_record,
            "question_vi": self.question_vi,
            "question_en": self.question_en,
            "hints_vi": self.hints_vi,
            "hints_en": self.hints_en,
            "catalog_meta": self.catalog_meta,
            "java_override": self.java_override,
            "calibration_samples": [s.to_dict() for s in self.calibration_samples],
            "validation_report": (
                self.validation_report.to_dict() if self.validation_report is not None else None
            ),
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StagedQuestionPack:
        raw_report = data.get("validation_report")
        return cls(
            schema_version=str(data.get("schema_version", "staged-question-pack/1.0")),
            pack_id=str(data["pack_id"]),
            slug=str(data["slug"]),
            category=str(data["category"]),
            difficulty=str(data["difficulty"]),
            status=QuestionPackStatus(str(data["status"])),
            created_at=str(data["created_at"]),
            generator_model=str(data.get("generator_model", "unknown")),
            candidate_id=str(data.get("candidate_id", "")),
            source_record=dict(data["source_record"]),
            question_vi=dict(data["question_vi"]),
            question_en=dict(data["question_en"]),
            hints_vi=list(data.get("hints_vi", [])),
            hints_en=list(data.get("hints_en", [])),
            catalog_meta=dict(data.get("catalog_meta", {})),
            java_override=(
                dict(data["java_override"])
                if isinstance(data.get("java_override"), dict)
                else None
            ),
            calibration_samples=tuple(
                CalibrationSample.from_dict(item)
                for item in data.get("calibration_samples", ())
            ),
            validation_report=(
                ValidationReport.from_dict(raw_report)
                if isinstance(raw_report, dict)
                else None
            ),
            notes=list(data.get("notes", [])),
        )


__all__ = [
    "CalibrationSample",
    "CalibrationScoreSummary",
    "FetchedSourceMaterial",
    "GateCheckResult",
    "QuestionPackStatus",
    "StagedQuestionPack",
    "ValidationReport",
    "WhitelistCandidate",
]
