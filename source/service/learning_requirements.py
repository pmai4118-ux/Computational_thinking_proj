"""Project verified JD spans onto the closed learning taxonomy, independently of AI prose."""

from __future__ import annotations

import re
from typing import Literal

from source.Model.job_posting import JDSectionKind, JDSectionSpan, JobAnalysisRecord
from source.Model.learning_path import LearningRequirement
from source.service.jd_preprocessor import PreprocessedJD, detect_heading_kind
from source.service.jd_taxonomy import TOPIC_SPECS_BY_ID


_Tier = Literal["must_have", "nice_to_have", "unknown"]
_REQUIRED = re.compile(
    r"\b(?:must(?:[- ]have)?|required|requirements?|mandatory|necessary|needed"
    r"|bắt buộc|yêu cầu|phải có)\b",
    re.I,
)
_OPTIONAL = re.compile(
    r"\b(nice[- ]to[- ]have|preferred|bonus|optional|a plus|advantage|ưu tiên|điểm cộng|lợi thế)\b", re.I
)
_NEGATED = re.compile(
    r"\b(?:not\s+(?:required|mandatory|necessary|needed|a\s+requirement)"
    r"|no\s+(?:[\w+#.-]+\s+)*experience\s+(?:is\s+)?(?:required|needed|necessary)"
    r"|không\s+(?:bắt buộc|yêu cầu|cần))\b",
    re.I,
)
_SEPARATOR = re.compile(r"[,;•|]|\.(?=\s)|\b(?:but|nhưng|and|và)\b", re.I)
_STACK = re.compile(r"\b(python|java)\b", re.I)
_ALTERNATIVE = re.compile(r"\b(?:or|hoặc)\b|\b(?:java|python)\s*/|/\s*(?:java|python)\b", re.I)
_RANK = {"must_have": 0, "nice_to_have": 1, "unknown": 2}
_IGNORED = {JDSectionKind.ABOUT_COMPANY, JDSectionKind.BOILERPLATE_OR_BENEFITS}


def _tier_at(jd: PreprocessedJD, line: JDSectionSpan, start: int, end: int, *, stack: bool = False) -> _Tier:
    """Classify the clause containing the original span, without moving its offsets.

    A comma can continue a list introduced by a marker. A new explicit marker
    overrides it. The preprocessor also uses MUST_HAVE for unsectioned text,
    so only an actual heading supplies a default.
    """
    heading = detect_heading_kind(line.heading_quote) if line.heading_quote else None
    default: _Tier = "unknown"
    if heading is JDSectionKind.MUST_HAVE:
        default = "must_have"
    elif heading is JDSectionKind.NICE_TO_HAVE:
        default = "nice_to_have"
    left = line.start_offset
    inherited = default
    for split in _SEPARATOR.finditer(jd.raw_text, left, line.end_offset):
        previous = jd.raw_text[left:split.start()]
        if split.group().casefold() in {"and", "và"}:
            # Keep shared modifiers together ("Java and Python preferred").
            # Separate independent requirements ("Java required and Python optional").
            following = jd.raw_text[split.end():line.end_offset].lstrip()
            if not (_REQUIRED.search(previous) or _OPTIONAL.search(previous) or _NEGATED.search(previous)
                    or _REQUIRED.match(following) or _OPTIONAL.match(following)
                    or _NEGATED.match(following)):
                continue
        if split.start() >= start:
            if split.start() < end:  # A broad AI quote may straddle conflicting clauses.
                return "unknown"
            right = split.start()
            break
        if split.group().casefold() not in {",", "and", "và"}:
            inherited = default
        elif _NEGATED.search(previous):
            inherited = "unknown"
        elif _OPTIONAL.search(previous):
            inherited = "nice_to_have"
        elif _REQUIRED.search(previous):
            inherited = "must_have"
        left = split.end()
    else:
        right = line.end_offset
    clause = jd.raw_text[left:right]
    if _NEGATED.search(clause):
        return "unknown"
    if stack and _ALTERNATIVE.search(clause):
        return "unknown"
    if _OPTIONAL.search(clause):
        return "nice_to_have"
    if _REQUIRED.search(clause):
        return "must_have"
    if left == line.start_offset and right == line.end_offset and line.kind is JDSectionKind.NICE_TO_HAVE:
        return "nice_to_have"
    return inherited


def required_technology(jd: PreprocessedJD) -> Literal["python", "java"] | None:
    required = set()
    for line in jd.line_spans:
        if line.kind in _IGNORED:
            continue
        for match in _STACK.finditer(jd.raw_text, line.start_offset, line.end_offset):
            if _tier_at(jd, line, match.start(), match.end(), stack=True) == "must_have":
                required.add(match.group().lower())
    if required == {"java"}:
        return "java"
    if required == {"python"}:
        return "python"
    return None


def learning_requirements(record: JobAnalysisRecord, jd: PreprocessedJD,
                          states: dict[str, str]) -> tuple[LearningRequirement, ...]:
    """Recheck persisted offsets, including legacy AI matches, against the original text."""
    rows = []
    for extraction in record.topic_extractions:
        spec = TOPIC_SPECS_BY_ID.get(extraction.topic_id)
        if not spec:
            continue
        candidates = []
        for span in extraction.evidence_spans:
            start, end = span.start_offset, span.end_offset
            if not 0 <= start < end <= len(jd.raw_text) or jd.raw_text[start:end] != span.quote:
                continue
            if span.source_kind == "llm_verified_quote" and spec.highlight_kind != "in_scope":
                continue
            line = next((s for s in jd.line_spans if s.start_offset <= start < s.end_offset), None)
            if not line or line.kind in _IGNORED:
                continue
            if end > line.end_offset:
                continue
            tier = _tier_at(jd, line, start, end)
            candidates.append((_RANK[tier], start, end, tier))
        if not candidates:
            continue
        _, start, end, tier = min(candidates)
        state = states.get(spec.topic_id)
        rows.append(LearningRequirement(
            topic_id=spec.topic_id, skill_ids=spec.related_skill_ids,
            label=spec.label_vi, label_en=spec.label_en, requirement_tier=tier,
            evidence_quote=jd.raw_text[start:end], start_offset=start, end_offset=end,
            profile_state=state if state in ("observed_strength", "needs_practice") else "insufficient_evidence",
        ))
    return tuple(sorted(rows, key=lambda r: (_RANK[r.requirement_tier], r.start_offset, r.topic_id)))
