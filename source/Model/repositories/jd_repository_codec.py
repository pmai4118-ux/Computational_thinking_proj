"""JSON serialization/deserialization helpers for SQLite `job_analyses` columns."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
from typing import Any

from source.Model.ids import SkillId
from source.Model.job_posting import (
    AIEnrichmentStatus,
    JDAIEnrichment,
    JDAITopicGuidance,
    JDDetectedMetadata,
    JDSectionKind,
    JDSectionSpan,
    JDTopicEvidenceSpan,
    JDTopicExtraction,
    JDWorkflowItem,
    JobAnalysisRecord,
    JobPosting,
    JobSkillEvidence,
    RequirementTier,
    UnmatchedJobTerm,
)

_RETRYABLE_PROVIDER_CODES: frozenset[str] = frozenset(
    {
        "PROVIDER_TIMEOUT",
        "PROVIDER_QUOTA_EXCEEDED",
        "PROVIDER_OUTPUT_INVALID",
        "PROVIDER_INCOMPLETE_RESPONSE",
        "PROVIDER_HTTP_ERROR",
        "PROVIDER_NETWORK_ERROR",
    }
)


@dataclass(frozen=True, slots=True)
class EncodedJobAnalysisColumns:
    """Serialized column values ready for INSERT/UPDATE on `job_analyses`."""

    matched_skills_json: str
    unmatched_terms_json: str
    detected_meta_json: str | None
    topics_json: str
    ai_prep_json: str | None
    ai_prep_status: str
    ai_failure_code: str | None
    ai_failure_message: str | None


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _format_iso_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    utc_val = value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return utc_val.isoformat()


def encode_matched_skills(items: tuple[JobSkillEvidence, ...]) -> str:
    payload = [
        {
            "skill_id": str(item.skill_id),
            "matched_term": item.matched_term,
            "quote": item.quote,
            "start_offset": item.start_offset,
            "end_offset": item.end_offset,
        }
        for item in items
    ]
    return json.dumps(payload, ensure_ascii=False)


def decode_matched_skills(raw_json: str | None) -> tuple[JobSkillEvidence, ...]:
    if not raw_json or not raw_json.strip():
        return ()
    loaded = json.loads(raw_json)
    if not isinstance(loaded, list):
        return ()
    return tuple(
        JobSkillEvidence(
            skill_id=SkillId(str(entry["skill_id"])),
            matched_term=str(entry["matched_term"]),
            quote=str(entry["quote"]),
            start_offset=int(entry["start_offset"]),
            end_offset=int(entry["end_offset"]),
        )
        for entry in loaded
        if isinstance(entry, dict)
    )


def encode_unmatched_terms(items: tuple[UnmatchedJobTerm, ...]) -> str:
    payload = [
        {
            "term_label": item.term_label,
            "quote": item.quote,
            "start_offset": item.start_offset,
            "end_offset": item.end_offset,
            "reason": item.reason,
        }
        for item in items
    ]
    return json.dumps(payload, ensure_ascii=False)


def decode_unmatched_terms(raw_json: str | None) -> tuple[UnmatchedJobTerm, ...]:
    if not raw_json or not raw_json.strip():
        return ()
    loaded = json.loads(raw_json)
    if not isinstance(loaded, list):
        return ()
    return tuple(
        UnmatchedJobTerm(
            term_label=str(entry["term_label"]),
            quote=str(entry["quote"]),
            start_offset=int(entry["start_offset"]),
            end_offset=int(entry["end_offset"]),
            reason=str(entry["reason"]),
        )
        for entry in loaded
        if isinstance(entry, dict)
    )


def encode_detected_metadata(meta: JDDetectedMetadata | None) -> str | None:
    if meta is None:
        return None
    payload: dict[str, Any] = {
        "inferred_title": meta.inferred_title,
        "inferred_company": meta.inferred_company,
        "detected_seniority": meta.detected_seniority,
        "seniority_quote": meta.seniority_quote,
        "seniority_start_offset": meta.seniority_start_offset,
        "seniority_end_offset": meta.seniority_end_offset,
        "detected_language": meta.detected_language,
        "primary_stack": meta.primary_stack,
        "ignored_noise_line_count": meta.ignored_noise_line_count,
        "sections": [
            {
                "kind": section.kind.value,
                "start_offset": section.start_offset,
                "end_offset": section.end_offset,
                "heading_quote": section.heading_quote,
            }
            for section in meta.sections
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


def decode_detected_metadata(raw_json: str | None) -> JDDetectedMetadata | None:
    if not raw_json or not raw_json.strip():
        return None
    loaded = json.loads(raw_json)
    if not isinstance(loaded, dict):
        return None
    sections_raw = loaded.get("sections") or []
    sections = tuple(
        JDSectionSpan(
            kind=JDSectionKind(str(sec["kind"])),
            start_offset=int(sec["start_offset"]),
            end_offset=int(sec["end_offset"]),
            heading_quote=(
                str(sec["heading_quote"]) if sec.get("heading_quote") is not None else None
            ),
        )
        for sec in sections_raw
        if isinstance(sec, dict)
    )
    start_off = loaded.get("seniority_start_offset")
    end_off = loaded.get("seniority_end_offset")
    return JDDetectedMetadata(
        inferred_title=(
            str(loaded["inferred_title"]) if loaded.get("inferred_title") is not None else None
        ),
        inferred_company=(
            str(loaded["inferred_company"]) if loaded.get("inferred_company") is not None else None
        ),
        detected_seniority=str(loaded.get("detected_seniority") or "unspecified"),
        seniority_quote=(
            str(loaded["seniority_quote"]) if loaded.get("seniority_quote") is not None else None
        ),
        seniority_start_offset=int(start_off) if start_off is not None else None,
        seniority_end_offset=int(end_off) if end_off is not None else None,
        detected_language=str(loaded.get("detected_language") or "vi"),
        primary_stack=str(loaded.get("primary_stack") or "python"),
        ignored_noise_line_count=int(loaded.get("ignored_noise_line_count") or 0),
        sections=sections,
    )


def encode_topic_extractions(items: tuple[JDTopicExtraction, ...]) -> str:
    payload = [
        {
            "topic_id": item.topic_id,
            "requirement_tier": item.requirement_tier.value,
            "evidence_spans": [
                {
                    "quote": span.quote,
                    "start_offset": span.start_offset,
                    "end_offset": span.end_offset,
                    "matched_term": span.matched_term,
                    "section_kind": span.section_kind.value,
                    "source_kind": span.source_kind,
                }
                for span in item.evidence_spans
            ],
        }
        for item in items
    ]
    return json.dumps(payload, ensure_ascii=False)


def decode_topic_extractions(raw_json: str | None) -> tuple[JDTopicExtraction, ...]:
    if not raw_json or not raw_json.strip():
        return ()
    loaded = json.loads(raw_json)
    if not isinstance(loaded, list):
        return ()
    results: list[JDTopicExtraction] = []
    for entry in loaded:
        if not isinstance(entry, dict):
            continue
        spans_raw = entry.get("evidence_spans") or []
        spans = tuple(
            JDTopicEvidenceSpan(
                quote=str(span["quote"]),
                start_offset=int(span["start_offset"]),
                end_offset=int(span["end_offset"]),
                matched_term=str(span["matched_term"]),
                section_kind=JDSectionKind(str(span.get("section_kind") or "must_have")),
                source_kind=str(span.get("source_kind") or "deterministic_regex"),
            )
            for span in spans_raw
            if isinstance(span, dict)
        )
        if not spans:
            continue
        results.append(
            JDTopicExtraction(
                topic_id=str(entry["topic_id"]),
                requirement_tier=RequirementTier(str(entry.get("requirement_tier") or "must_have")),
                evidence_spans=spans,
            )
        )
    return tuple(results)


def encode_ai_enrichment(enrichment: JDAIEnrichment | None) -> str | None:
    if enrichment is None:
        return None
    payload: dict[str, Any] = {
        "role_summary": enrichment.role_summary,
        "seniority_note": enrichment.seniority_note,
        "prompt_version": enrichment.prompt_version,
        "model_id": enrichment.model_id,
        "demo_mode_label": enrichment.demo_mode_label,
        "generated_at": _format_iso_datetime(enrichment.generated_at),
        "workflows": [
            {
                "task_title": wf.task_title,
                "evidence_quote": wf.evidence_quote,
                "start_offset": wf.start_offset,
                "end_offset": wf.end_offset,
                "related_topic_ids": list(wf.related_topic_ids),
                "interview_angle": wf.interview_angle,
            }
            for wf in enrichment.workflows
        ],
        "topic_guidance": [
            {
                "topic_id": tg.topic_id,
                "role_usage_in_jd": tg.role_usage_in_jd,
                "subtopics_to_review": list(tg.subtopics_to_review),
                "likely_interview_angles": list(tg.likely_interview_angles),
                "practical_mini_task": tg.practical_mini_task,
                "evidence_quote": tg.evidence_quote,
                "start_offset": tg.start_offset,
                "end_offset": tg.end_offset,
            }
            for tg in enrichment.topic_guidance
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


def decode_ai_enrichment(raw_json: str | None) -> JDAIEnrichment | None:
    if not raw_json or not raw_json.strip():
        return None
    loaded = json.loads(raw_json)
    if not isinstance(loaded, dict) or not loaded.get("role_summary"):
        return None
    workflows_raw = loaded.get("workflows") or []
    workflows = tuple(
        JDWorkflowItem(
            task_title=str(wf["task_title"]),
            evidence_quote=str(wf["evidence_quote"]),
            start_offset=int(wf["start_offset"]),
            end_offset=int(wf["end_offset"]),
            related_topic_ids=tuple(str(tid) for tid in (wf.get("related_topic_ids") or ())),
            interview_angle=str(wf.get("interview_angle") or ""),
        )
        for wf in workflows_raw
        if isinstance(wf, dict)
    )
    guidance_raw = loaded.get("topic_guidance") or []
    guidance = tuple(
        JDAITopicGuidance(
            topic_id=str(tg["topic_id"]),
            role_usage_in_jd=str(tg["role_usage_in_jd"]),
            subtopics_to_review=tuple(str(s) for s in (tg.get("subtopics_to_review") or ())),
            likely_interview_angles=tuple(
                str(a) for a in (tg.get("likely_interview_angles") or ())
            ),
            practical_mini_task=(
                str(tg["practical_mini_task"])
                if tg.get("practical_mini_task") is not None
                else None
            ),
            evidence_quote=(
                str(tg["evidence_quote"]) if tg.get("evidence_quote") is not None else None
            ),
            start_offset=int(tg["start_offset"]) if tg.get("start_offset") is not None else None,
            end_offset=int(tg["end_offset"]) if tg.get("end_offset") is not None else None,
        )
        for tg in guidance_raw
        if isinstance(tg, dict)
    )
    return JDAIEnrichment(
        role_summary=str(loaded["role_summary"]),
        seniority_note=(
            str(loaded["seniority_note"]) if loaded.get("seniority_note") is not None else None
        ),
        workflows=workflows,
        topic_guidance=guidance,
        prompt_version=str(loaded.get("prompt_version") or ""),
        model_id=str(loaded.get("model_id") or ""),
        demo_mode_label=(
            str(loaded["demo_mode_label"]) if loaded.get("demo_mode_label") is not None else None
        ),
        generated_at=_parse_iso_datetime(loaded.get("generated_at")),
    )


def encode_job_analysis_columns(record: JobAnalysisRecord) -> EncodedJobAnalysisColumns:
    """Encode all derived columns of `JobAnalysisRecord` for `job_analyses` persistence."""
    return EncodedJobAnalysisColumns(
        matched_skills_json=encode_matched_skills(record.matched_skills),
        unmatched_terms_json=encode_unmatched_terms(record.unmatched_terms),
        detected_meta_json=encode_detected_metadata(record.detected_metadata),
        topics_json=encode_topic_extractions(record.topic_extractions),
        ai_prep_json=encode_ai_enrichment(record.ai_enrichment),
        ai_prep_status=record.ai_prep_status.value,
        ai_failure_code=record.ai_failure_code,
        ai_failure_message=record.ai_failure_message,
    )


def decode_job_analysis_columns(
    *,
    posting: JobPosting,
    matched_skills_json: str | None = None,
    unmatched_terms_json: str | None = None,
    detected_meta_json: str | None = None,
    topics_json: str | None = None,
    ai_prep_json: str | None = None,
    ai_prep_status: str | None = None,
    ai_failure_code: str | None = None,
    ai_failure_message: str | None = None,
    ai_retryable: bool | None = None,
) -> JobAnalysisRecord:
    """Reconstruct a full `JobAnalysisRecord` from `job_analyses` SQLite row columns."""
    raw_status = (ai_prep_status or AIEnrichmentStatus.PENDING.value).strip().lower()
    try:
        resolved_status = AIEnrichmentStatus(raw_status)
    except ValueError:
        resolved_status = AIEnrichmentStatus.PENDING

    resolved_retryable = (
        ai_retryable
        if ai_retryable is not None
        else bool(
            resolved_status is AIEnrichmentStatus.FAILED
            and ai_failure_code in _RETRYABLE_PROVIDER_CODES
        )
    )

    return JobAnalysisRecord(
        posting=posting,
        matched_skills=decode_matched_skills(matched_skills_json),
        unmatched_terms=decode_unmatched_terms(unmatched_terms_json),
        detected_metadata=decode_detected_metadata(detected_meta_json),
        topic_extractions=decode_topic_extractions(topics_json),
        ai_enrichment=decode_ai_enrichment(ai_prep_json),
        ai_prep_status=resolved_status,
        ai_failure_code=ai_failure_code,
        ai_failure_message=ai_failure_message,
        ai_retryable=resolved_retryable,
    )


__all__ = [
    "EncodedJobAnalysisColumns",
    "decode_ai_enrichment",
    "decode_detected_metadata",
    "decode_job_analysis_columns",
    "decode_matched_skills",
    "decode_topic_extractions",
    "decode_unmatched_terms",
    "encode_ai_enrichment",
    "encode_detected_metadata",
    "encode_job_analysis_columns",
    "encode_matched_skills",
    "encode_topic_extractions",
    "encode_unmatched_terms",
]
