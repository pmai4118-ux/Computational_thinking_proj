"""Deterministic offline fixture provider with visible demo-mode metadata (E02)."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Mapping

from source.Model.evaluation import CriterionStatus
from source.Model.ids import CriterionId
from source.Model.question import Criterion, Question, Rubric
from source.service.prompts import PROMPT_VERSION
from source.service.providers.interfaces import (
    CriterionObservation,
    InterpretationBatch,
    ProviderErrorKind,
    ProviderFailureError,
)

DEMO_MODE_LABEL = "D\u1eef li\u1ec7u minh h\u1ecda"
FIXTURE_MODEL_ID = "fixture"
_MAX_QUOTE_CHARS = 110
_MISSING_ATTACHMENT_MARKERS = (
    "t\u1ec7p \u0111\u00ednh k\u00e8m",
    "file \u0111\u00ednh k\u00e8m",
    "link github",
    "xem file",
)
_STUB_MARKERS = (
    "ng\u1eafn",
    "synthetic",
    "ki\u1ec3m th\u1eed",
    "th\u1eed nghi\u1ec7m",
)
_HEDGING_MARKERS = (
    "ch\u01b0a nh\u1edb",
    "ch\u01b0a r\u00f5",
    "kh\u00f4ng ch\u1eafc",
    "em \u0111o\u00e1n",
    "not sure",
    "don't remember",
    "dont remember",
    "i don't know",
    "i dont know",
)
_WORD_RE = re.compile(
    r"[a-zA-Z0-9_\u00c0-\u024f\u1e00-\u1eff]+",
    re.UNICODE,
)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_GENERIC_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "both", "by", "can", "code",
        "cua", "c\u1ee7a", "c\u00e1c", "c\u1ea7n", "ch\u1ea1y", "ch\u1ec9", "cho", "c\u00f3",
        "c\u00f9ng", "d\u00f9ng", "\u0111\u00e3", "\u0111ang", "\u0111\u1ec3", "\u0111\u00f3", "\u0111\u00fang",
        "\u0111\u01b0\u1ee3c", "each", "em", "for", "from", "gi\u00fap", "h\u00e0m", "hay",
        "h\u1ec7", "ho\u1eb7c", "h\u01a1n", "if", "in", "index", "into", "is", "it",
        "khi", "kh\u00f4ng", "l\u00e0", "l\u00e0m", "l\u1ea1i", "l\u00ean", "m\u00e0", "m\u00ecnh",
        "m\u1ed7i", "m\u1ed9t", "n\u00e0y", "n\u00ean", "n\u1ebfu", "nhanh", "nh\u01b0", "nh\u1eefng",
        "of", "on", "or", "ph\u1ea3i", "qua", "ra", "r\u1ea5t", "r\u1ed3i", "sau", "s\u1ebd",
        "so", "system", "ta", "th\u00eam", "theo", "the", "th\u00ec", "this", "th\u1ed1ng",
        "to", "t\u1ed1i", "t\u00f4i", "tr\u00ean", "trong", "t\u1eeb", "\u01b0u", "use", "using",
        "v\u00e0", "v\u00e0o", "v\u1edbi", "was", "when", "will", "with",
    }
)


def _code_spans(text: str, offset: int = 0) -> list[tuple[int, int]]:
    return [(offset + m.start(), offset + m.end()) for m in _INLINE_CODE_RE.finditer(text)]


def _inside_any_span(pos: int, spans: list[tuple[int, int]]) -> tuple[int, int] | None:
    for s, e in spans:
        if s < pos < e:
            return (s, e)
    return None


def _bounded_quote_span(
    answer_text: str,
    seg_start: int,
    seg_end: int,
    *,
    max_chars: int = _MAX_QUOTE_CHARS,
) -> tuple[str, int, int]:
    """Return a clean word-boundary verbatim `(quote, start, end)` without splitting inline backticks."""
    n = len(answer_text)
    start = max(0, min(seg_start, n))
    end = max(start, min(seg_end, n))
    while start < end and answer_text[start].isspace():
        start += 1
    while end > start and answer_text[end - 1].isspace():
        end -= 1
    if start >= end:
        first_non_ws = len(answer_text) - len(answer_text.lstrip())
        last_non_ws = len(answer_text.rstrip())
        start = min(first_non_ws, max(0, n - 1))
        end = max(start + 1, last_non_ws) if n > 0 else 0
        if start >= end:
            return answer_text, 0, n

    spans = _code_spans(answer_text[start:end], offset=start)
    if end - start > max_chars:
        limit = start + max_chars
        enclosing = _inside_any_span(limit, spans)
        if enclosing is not None:
            bt_start, bt_end = enclosing
            if bt_end <= end and bt_end - start <= max(max_chars + 24, _MAX_QUOTE_CHARS):
                limit = bt_end
            elif answer_text[start:bt_start].strip():
                limit = bt_start
            else:
                inner_start = bt_start + 1
                while inner_start < bt_end - 1 and answer_text[inner_start].isspace():
                    inner_start += 1
                if inner_start < bt_end - 1:
                    start = inner_start
                    limit = min(bt_end - 1, start + max_chars)
        if limit < n and not answer_text[limit].isspace() and _inside_any_span(limit, spans) is None:
            candidate_ws = [
                idx
                for idx in range(start, limit)
                if answer_text[idx].isspace() and _inside_any_span(idx, spans) is None
            ]
            if candidate_ws and candidate_ws[-1] - start >= 12:
                limit = candidate_ws[-1]
        elif limit < n and not answer_text[limit].isspace():
            candidate_ws = [
                idx for idx in range(start, limit) if answer_text[idx].isspace()
            ]
            if candidate_ws and candidate_ws[-1] > start:
                limit = candidate_ws[-1]
        while limit > start and answer_text[limit - 1].isspace():
            limit -= 1
        if limit > start:
            end = limit

    return answer_text[start:end], start, end


def _domain_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in _WORD_RE.finditer(text.lower()):
        tok = match.group(0).strip("_")
        if len(tok) >= 2 and tok not in _GENERIC_STOPWORDS and not tok.isdigit():
            tokens.add(tok)
    return tokens


def _extract_candidate_segments(answer_text: str) -> list[tuple[int, int]]:
    """Split an answer into meaningful clause/bullet/sentence spans while protecting inline backticks."""
    n = len(answer_text)
    all_code = _code_spans(answer_text)
    # 1. Split on line breaks and inline parenthesized list markers like (1), (2) outside code spans.
    split_boundaries: list[tuple[int, int]] = []
    for m in re.finditer(r"\n+|(?<=\s)(?=\(\d+\)\s+)", answer_text):
        if _inside_any_span(m.start(), all_code) is None:
            split_boundaries.append((m.start(), m.end()))

    primary: list[tuple[int, int]] = []
    cursor = 0
    for b_start, b_end in split_boundaries:
        if b_start > cursor:
            primary.append((cursor, b_start))
        cursor = max(cursor, b_end)
    if cursor < n:
        primary.append((cursor, n))

    # 2. Split long blocks on sentence boundaries (`. `, `! `, `? `, `; `) outside code spans.
    refined: list[tuple[int, int]] = []
    for p_start, p_end in primary:
        sub = answer_text[p_start:p_end]
        if len(sub.strip()) > 95 or len(primary) < 3:
            sub_cursor = p_start
            for sm in re.finditer(r"(?<=[.!?;])\s+", sub):
                abs_s = p_start + sm.start()
                abs_e = p_start + sm.end()
                if _inside_any_span(abs_s, all_code) is None and abs_s - sub_cursor >= 22:
                    refined.append((sub_cursor, abs_s))
                    sub_cursor = abs_e
            if sub_cursor < p_end:
                refined.append((sub_cursor, p_end))
        else:
            refined.append((p_start, p_end))

    # 3. Clean whitespace and merge tiny leading headers (e.g. "1)") into the following span.
    cleaned: list[tuple[int, int]] = []
    for s, e in refined:
        while s < e and answer_text[s].isspace():
            s += 1
        while e > s and answer_text[e - 1].isspace():
            e -= 1
        if e <= s:
            continue
        if cleaned and (cleaned[-1][1] - cleaned[-1][0] < 16):
            prev_s, _ = cleaned.pop()
            cleaned.append((prev_s, e))
        else:
            cleaned.append((s, e))

    # 4. If a single long unpunctuated run-on remains, divide into word-boundary windows.
    if len(cleaned) == 1 and (cleaned[0][1] - cleaned[0][0]) > 140:
        s0, e0 = cleaned[0]
        total_len = e0 - s0
        target_parts = min(3, max(2, total_len // 75))
        step = total_len // target_parts
        windows: list[tuple[int, int]] = []
        cur = s0
        for part_idx in range(target_parts - 1):
            approx = cur + step
            ws_pos = approx
            while ws_pos < e0 and (
                not answer_text[ws_pos].isspace() or _inside_any_span(ws_pos, all_code) is not None
            ):
                ws_pos += 1
            if ws_pos >= e0 - 18:
                break
            windows.append((cur, ws_pos))
            cur = ws_pos + 1
            del part_idx
        if cur < e0:
            windows.append((cur, e0))
        if len(windows) >= 2:
            cleaned = [
                (ws_s, ws_e)
                for ws_s, ws_e in windows
                if answer_text[ws_s:ws_e].strip()
            ]

    return cleaned or [(0, n)]


def _select_criterion_quotes(
    rubric: Rubric,
    answer_text: str,
) -> list[tuple[str, int, int]]:
    segments = _extract_candidate_segments(answer_text)
    seg_tokens = [_domain_tokens(answer_text[s:e]) for s, e in segments]
    seg_lower = [answer_text[s:e].lower() for s, e in segments]
    used_indices: set[int] = set()
    selected: list[tuple[str, int, int]] = []

    for c_idx, criterion in enumerate(rubric.criteria):
        crit_source = f"{criterion.label} {' '.join(criterion.expected_evidence)}"
        crit_tokens = _domain_tokens(crit_source)
        code_literals = [
            m.group(0)[1:-1].strip().lower()
            for m in _INLINE_CODE_RE.finditer(crit_source)
            if len(m.group(0)) > 2
        ]

        best_seg_idx = min(c_idx, len(segments) - 1)
        best_score = -1e9
        for s_idx in range(len(segments)):
            overlap = float(len(crit_tokens & seg_tokens[s_idx]))
            for lit in code_literals:
                if lit and lit in seg_lower[s_idx]:
                    overlap += 2.5
            # Slight positional tie-breaker so ordered points map naturally to ordered criteria.
            positional = 0.15 if s_idx == min(c_idx, len(segments) - 1) else 0.0
            reuse_penalty = -50.0 if (s_idx in used_indices and len(segments) > len(used_indices)) else 0.0
            total_score = overlap + positional + reuse_penalty
            if total_score > best_score:
                best_score = total_score
                best_seg_idx = s_idx

        used_indices.add(best_seg_idx)
        seg_s, seg_e = segments[best_seg_idx]
        selected.append(_bounded_quote_span(answer_text, seg_s, seg_e))

    return selected


class FixtureProvider:
    """Offline `EvidenceInterpreter` returning deterministic fixture outputs.

    Supports both pre-recorded JSON fixtures keyed by `(question.id, answer_text)` or
    explicit `fixture_key`, and a deterministic fallback heuristic for arbitrary
    synthetic answers during offline UI development, always tagging outputs with
    `demo_mode_label="Du lieu minh hoa"`.
    """

    def __init__(
        self,
        *,
        records: Mapping[str, Mapping[str, object]] | None = None,
        demo_mode_label: str = DEMO_MODE_LABEL,
        prompt_version: str = PROMPT_VERSION,
    ) -> None:
        self._records = dict(records or {})
        self.demo_mode_label = demo_mode_label
        self.prompt_version = prompt_version

    @classmethod
    def from_json_file(cls, path: Path | str) -> FixtureProvider:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            records=raw.get("records") or {},
            demo_mode_label=raw.get("demo_mode_label", DEMO_MODE_LABEL),
            prompt_version=raw.get("prompt_version", PROMPT_VERSION),
        )

    def interpret(
        self,
        *,
        question: Question,
        rubric: Rubric,
        answer_text: str,
        fixture_key: str | None = None,
    ) -> InterpretationBatch:
        matched_entry = self._lookup_entry(question.id, answer_text, fixture_key)
        if matched_entry is not None:
            simulated_err = matched_entry.get("simulate_error")
            if isinstance(simulated_err, Mapping):
                raise ProviderFailureError(
                    str(simulated_err.get("code", ProviderErrorKind.TIMEOUT)),
                    str(simulated_err.get("message", "Simulated provider error.")),
                    retryable=bool(simulated_err.get("retryable", True)),
                )
            raw_obs = matched_entry.get("observations")
            if isinstance(raw_obs, list):
                observations = tuple(
                    CriterionObservation(
                        criterion_id=CriterionId(str(item["criterion_id"])),
                        status=CriterionStatus(str(item["status"])),
                        explanation=str(item["explanation"]),
                        quote=item.get("quote"),
                        start_offset=item.get("start_offset"),
                        end_offset=item.get("end_offset"),
                        observation=item.get("observation"),
                        unresolved_reason=item.get("unresolved_reason"),
                        satisfied_expected_indexes=(
                            tuple(int(idx) for idx in item["satisfied_expected_indexes"])
                            if item.get("satisfied_expected_indexes") is not None
                            else None
                        ),
                    )
                    for item in raw_obs
                )
                return InterpretationBatch(
                    observations=observations,
                    model_id=FIXTURE_MODEL_ID,
                    prompt_version=self.prompt_version,
                    demo_mode_label=self.demo_mode_label,
                    elapsed_ms=1,
                )

        # Deterministic offline fallback for arbitrary synthetic text during development
        return self._synthesize_demo_batch(rubric=rubric, answer_text=answer_text)

    def _lookup_entry(
        self,
        question_id: str,
        answer_text: str,
        fixture_key: str | None,
    ) -> Mapping[str, object] | None:
        if fixture_key is not None:
            direct = self._records.get(fixture_key) or self._records.get(
                f"{question_id}::{fixture_key}"
            )
            if direct is not None:
                return direct
        for key, entry in self._records.items():
            if key.startswith(f"{question_id}::") and entry.get("answer_text") == answer_text:
                return entry
        return None

    def _synthesize_demo_batch(
        self,
        *,
        rubric: Rubric,
        answer_text: str,
    ) -> InterpretationBatch:
        lowered = answer_text.lower()
        stripped = answer_text.strip()
        stripped_len = len(stripped)
        word_count = len(stripped.split())
        default_quote, default_start, default_end = _bounded_quote_span(
            answer_text, 0, len(answer_text)
        )

        is_missing_attachment = any(marker in lowered for marker in _MISSING_ATTACHMENT_MARKERS)
        is_stub = stripped_len < 48 or (
            stripped_len < 80 and any(marker in lowered for marker in _STUB_MARKERS)
        )
        is_hedging = not is_stub and any(marker in lowered for marker in _HEDGING_MARKERS)

        is_vague_prose = False
        if not is_missing_attachment and not is_stub and not is_hedging and 48 <= stripped_len < 80 and word_count >= 9:
            ans_tokens = _domain_tokens(answer_text)
            rubric_tokens: set[str] = set()
            for crit in rubric.criteria:
                rubric_tokens |= _domain_tokens(
                    f"{crit.label} {' '.join(crit.expected_evidence)}"
                )
            is_vague_prose = len(ans_tokens & rubric_tokens) == 0

        criterion_quotes = (
            _select_criterion_quotes(rubric, answer_text)
            if (stripped_len >= 80 and not is_missing_attachment and not is_hedging)
            else None
        )

        observations: list[CriterionObservation] = []
        for idx, criterion in enumerate(rubric.criteria):
            if is_missing_attachment:
                observations.append(
                    CriterionObservation(
                        criterion_id=criterion.id,
                        status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                        explanation="B\u1ea3n minh h\u1ecda ghi nh\u1eadn c\u00e2u tr\u1ea3 l\u1eddi vi\u1ec7n d\u1eabn t\u00e0i li\u1ec7u ngo\u00e0i ch\u01b0a c\u00f3 trong phi\u00ean.",
                        quote=default_quote,
                        start_offset=default_start,
                        end_offset=default_end,
                        unresolved_reason="T\u00e0i li\u1ec7u \u0111\u01b0\u1ee3c vi\u1ec7n d\u1eabn ch\u01b0a c\u00f3 trong v\u0103n b\u1ea3n c\u00e2u tr\u1ea3 l\u1eddi.",
                        satisfied_expected_indexes=(),
                    )
                )
            elif is_hedging:
                observations.append(
                    CriterionObservation(
                        criterion_id=criterion.id,
                        status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                        explanation="Nhận xét đối chiếu mẫu (chế độ ngoại tuyến): câu trả lời còn bỏ ngỏ hoặc chưa nêu khẳng định kỹ thuật đủ rõ để chấm điểm.",
                        quote=default_quote,
                        start_offset=default_start,
                        end_offset=default_end,
                        unresolved_reason="Câu trả lời đang nêu phỏng đoán hoặc chưa đủ chi tiết cơ chế kỹ thuật để xác minh tiêu chí này.",
                        satisfied_expected_indexes=(),
                    )
                )
            elif is_vague_prose:
                observations.append(
                    CriterionObservation(
                        criterion_id=criterion.id,
                        status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                        explanation="Nh\u1eadn x\u00e9t \u0111\u1ed1i chi\u1ebfu m\u1eabu (ch\u1ebf \u0111\u1ed9 ngo\u1ea1i tuy\u1ebfn): c\u00e2u tr\u1ea3 l\u1eddi c\u00f2n kh\u00e1i qu\u00e1t, ch\u01b0a n\u00eau \u0111\u1ee7 c\u01a1 ch\u1ebf k\u1ef9 thu\u1eadt c\u1ee5 th\u1ec3 \u0111\u1ec3 ch\u1ea5m \u0111i\u1ec3m.",
                        quote=default_quote,
                        start_offset=default_start,
                        end_offset=default_end,
                        unresolved_reason="C\u00e2u tr\u1ea3 l\u1eddi ch\u01b0a n\u00eau c\u01a1 ch\u1ebf ho\u1eb7c b\u1eb1ng ch\u1ee9ng k\u1ef9 thu\u1eadt c\u1ee5 th\u1ec3 g\u1eafn v\u1edbi ti\u00eau ch\u00ed n\u00e0y.",
                        satisfied_expected_indexes=(),
                    )
                )
            elif criterion_quotes is not None:
                c_quote, c_start, c_end = criterion_quotes[idx]
                observations.append(
                    CriterionObservation(
                        criterion_id=criterion.id,
                        status=CriterionStatus.MET,
                        explanation="Nh\u1eadn x\u00e9t \u0111\u1ed1i chi\u1ebfu m\u1eabu (ch\u1ebf \u0111\u1ed9 ngo\u1ea1i tuy\u1ebfn) cho ti\u00eau ch\u00ed n\u00e0y.",
                        quote=c_quote,
                        start_offset=c_start,
                        end_offset=c_end,
                        satisfied_expected_indexes=tuple(
                            range(len(criterion.expected_evidence))
                        ),
                    )
                )
            else:
                observations.append(
                    CriterionObservation(
                        criterion_id=criterion.id,
                        status=CriterionStatus.UNMET,
                        explanation="Nh\u1eadn x\u00e9t \u0111\u1ed1i chi\u1ebfu m\u1eabu (ch\u1ebf \u0111\u1ed9 ngo\u1ea1i tuy\u1ebfn): c\u00e2u tr\u1ea3 l\u1eddi ng\u1eafn ch\u01b0a bao ph\u1ee7 \u0111\u1ee7 b\u1eb1ng ch\u1ee9ng k\u1ef9 thu\u1eadt.",
                        quote=default_quote,
                        start_offset=default_start,
                        end_offset=default_end,
                        satisfied_expected_indexes=(),
                    )
                )

        return InterpretationBatch(
            observations=tuple(observations),
            model_id=FIXTURE_MODEL_ID,
            prompt_version=self.prompt_version,
            demo_mode_label=self.demo_mode_label,
            elapsed_ms=1,
        )


__all__ = ["DEMO_MODE_LABEL", "FIXTURE_MODEL_ID", "FixtureProvider"]
