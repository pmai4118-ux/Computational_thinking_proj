"""Read-only presentation translations. Never mutate stored answers or scoring inputs.

Public catalogs can be bootstrapped; assessment translations remain server-side.
All lookup is by exact source text (not a guessed/replaced question identifier).
"""
from __future__ import annotations

from functools import lru_cache
from dataclasses import asdict, is_dataclass
import json
import hashlib
import os
import tempfile
import re
from pathlib import Path
from typing import Any
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2] / "data" / "localization"
FEEDBACK_CACHE = Path(__file__).resolve().parents[2] / ".local" / "feedback-translations"
FREE_FIELDS = frozenset({"explanation", "observation", "unresolved_reason", "outcome_explanation", "message", "suggestion"})
VI_TEXT = re.compile(r"[àáạảãăắằặẳẵâấầậẩẫèéẹẻẽêếềệểễìíịỉĩòóọỏõôốồộổỗơớờợởỡùúụủũưứừựửữỳýỵỷỹđ]", re.I)
TEXT_FIELDS = frozenset({
    "prompt", "question_prompt", "question_title", "title", "label", "skill_label",
    "criterion_label", "description", "constraints", "question_constraints", "expected_evidence", "statement",
    "equivalent_answers", "equivalent_answers_note", "content", "phase", "instructions",
    "cost_note", "completion_note", "note", "notes", "verification_note", "rights_note",
    "date_policy", "scope_note", "review_note", "compatibility_note", "message",
    "explanation", "observation", "unresolved_reason", "reason", "summary", "gap",
    "recommendation", "rationale", "feedback", "strengths", "gaps", "next_steps", "suggestion", "outcome_explanation",
    "socratic_hints", "action", "action_label", "recovery_action", "taxonomy_label",
    "policy_summary", "alternate_variant_note", "probe_prompt", "choice_reason",
    "recommended_criterion_label", "priority_reason", "goal", "exercise_titles",
    "target_description", "kind_label", "rubric_band_label", "skill_labels",
})


def remember_feedback(source: str | None, translations: dict[str, str] | None) -> None:
    """Save bilingual output of the existing evaluation call, never call a translator.

    Files are private local sidecars. They are not public assets or scoring data.
    Reads occur only after the original record has passed ownership checks.
    """
    if not source or not translations or set(translations) != {"vi", "en"}:
        return
    if not all(isinstance(text, str) and 0 < len(text) <= 20000 for text in translations.values()):
        return
    if source not in translations.values():
        return
    key = hashlib.sha256(source.encode("utf-8")).hexdigest()
    path = FEEDBACK_CACHE / f"{key}.json"
    if path.exists():
        return
    FEEDBACK_CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=FEEDBACK_CACHE, delete=False) as handle:
        json.dump({"source_hash": key, "locales": translations}, handle, ensure_ascii=False)
        temp = handle.name
    os.replace(temp, path)
    _prose_parts.cache_clear()


def feedback_translation(source: str, locale: str) -> str | None:
    key = hashlib.sha256(source.encode("utf-8")).hexdigest()
    try:
        cached = json.loads((FEEDBACK_CACHE / f"{key}.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, OSError):
        return None
    if cached.get("source_hash") == key:
        value = cached.get("locales", {}).get(locale)
        if isinstance(value, str) and value.strip():
            return value
    return None
# A key named text inside an answer/evidence must never be translated.
PROTECTED_FIELDS = frozenset({
    "answer_text", "text", "student_answer", "current_answer", "current_draft", "draft",
    "quote", "additional_quotes", "answer_quote", "code", "question_code", "starter_code",
    "original_content", "raw_text", "source", "sources", "source_metadata", "display_name",
    "code_language", "language", "url", "href", "login_url", "redirect_url", "source_url", "translation_originals",
    "response_text", "outcome_quote", "custom_proposal",
    "seniority_quote", "evidence_quote", "matched_term", "inferred_title", "inferred_company", "company",
})


@lru_cache(maxsize=3)
def catalog(scope: str = "public") -> dict[str, dict[str, str]]:
    if scope not in {"public", "assessment"}:
        raise ValueError("Unknown translation scope")
    data = json.loads((ROOT / f"{scope}.json").read_text(encoding="utf-8"))
    if data["schema_version"] != "display-locales/1":
        raise ValueError("Unsupported content catalog version")
    return data["locales"]


_DETERMINISTIC_PROSE_PAIRS: tuple[tuple[str, str], ...] = (
    (
        "Chưa đủ căn cứ để cho điểm.",
        "Insufficient evidence to assign a score.",
    ),
    (
        "Bản minh họa ghi nhận câu trả lời viện dẫn tài liệu ngoài chưa có trong phiên.",
        "Demo mode recorded that the answer references an external document not present in this session.",
    ),
    (
        "Tài liệu được viện dẫn chưa có trong văn bản câu trả lời.",
        "The referenced document is not included in the answer text.",
    ),
    (
        "Nhận xét đối chiếu mẫu (chế độ ngoại tuyến): câu trả lời còn bỏ ngỏ hoặc chưa nêu khẳng định kỹ thuật đủ rõ để chấm điểm.",
        "Sample offline feedback: the answer remains open-ended or lacks clear technical claims to assign a score.",
    ),
    (
        "Câu trả lời đang nêu phỏng đoán hoặc chưa đủ chi tiết cơ chế kỹ thuật để xác minh tiêu chí này.",
        "The answer states a guess or lacks sufficient technical detail to verify this criterion.",
    ),
    (
        "Nhận xét đối chiếu mẫu (chế độ ngoại tuyến): câu trả lời còn khái quát, chưa nêu đủ cơ chế kỹ thuật cụ thể để chấm điểm.",
        "Sample offline feedback: the answer is too general and lacks concrete technical mechanisms to assign a score.",
    ),
    (
        "Câu trả lời chưa nêu cơ chế hoặc bằng chứng kỹ thuật cụ thể gắn với tiêu chí này.",
        "The answer does not specify concrete technical mechanisms or evidence tied to this criterion.",
    ),
    (
        "Nhận xét đối chiếu mẫu (chế độ ngoại tuyến) cho tiêu chí này.",
        "Sample offline feedback for this criterion.",
    ),
    (
        "Nhận xét đối chiếu mẫu (chế độ ngoại tuyến): câu trả lời ngắn chưa bao phủ đủ bằng chứng kỹ thuật.",
        "Sample offline feedback: this short answer does not yet cover sufficient technical evidence.",
    ),
    (
        "Nhận xét đối chiếu mẫu (chế độ ngoại tuyến): câu trả lời chưa đúng trọng tâm hoặc chưa đủ bằng chứng kỹ thuật cho tiêu chí này.",
        "Sample offline feedback: the answer is off-topic or lacks sufficient technical evidence for this criterion.",
    ),
    (
        "Kết quả chế độ minh họa offline cho tiêu chí này.",
        "Offline demo mode result for this criterion.",
    ),
    (
        "Kết quả chế độ minh họa offline: câu trả lời ngắn chưa bao phủ đủ bằng chứng kỹ thuật.",
        "Offline demo mode result: this short answer does not yet cover sufficient technical evidence.",
    ),
    (
        "Kết quả chế độ minh họa offline: câu trả lời chưa đúng trọng tâm hoặc chưa đủ bằng chứng kỹ thuật cho tiêu chí này.",
        "Offline demo mode result: the answer is off-topic or lacks sufficient technical evidence for this criterion.",
    ),
)


@lru_cache(maxsize=2)
def _prose_parts(locale: str):
    table = {**catalog("public")[locale], **catalog("assessment")[locale]}
    for vi_text, en_text in _DETERMINISTIC_PROSE_PAIRS:
        if locale == "en":
            table[vi_text] = en_text
        else:
            table[en_text] = vi_text
    # Reuse exact private feedback translations inside deterministic messages
    # such as "score. rubric level. explanation". These never enter public JSON.
    for path in FEEDBACK_CACHE.glob("*.json"):
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            values = cached.get("locales", {})
            target = values.get(locale)
            if not isinstance(target, str):
                continue
            source = next((value for value in values.values() if isinstance(value, str)
                           and hashlib.sha256(value.encode("utf-8")).hexdigest() == cached.get("source_hash")), None)
            if source:
                table[source] = target
        except (ValueError, OSError):
            continue
    table = {key: value for key, value in table.items() if len(key) >= 9 and key != value}
    return re.compile("|".join(re.escape(key) for key in sorted(table, key=len, reverse=True))), table


def translate(text: str, locale: str, *, assessment: bool = False, prose: bool = False) -> str:
    if locale not in {"vi", "en"} or not isinstance(text, str):
        return text
    for scope in (("assessment", "public") if assessment else ("public",)):
        translated = catalog(scope)[locale].get(text)
        if translated is not None:
            return translated
    if assessment:
        cached = feedback_translation(text, locale)
        if cached is not None:
            return cached
        if prose:
            pattern, table = _prose_parts(locale)
            result = pattern.sub(lambda match: table[match.group()], text)
            if locale == "en":
                result = re.sub(r"(?<=\d) điểm\.", " points.", result)
                result = re.sub(
                    r"Khi sửa phần (.+?) trong câu này, hãy đối chiếu với yêu cầu sau: ",
                    r"When revising \1 in this answer, check against the following requirement: ",
                    result,
                )
            else:
                result = re.sub(r"(?<=\d) points\.", " điểm.", result)
                result = re.sub(
                    r"When revising (.+?) in this answer, check against the following requirement: ",
                    r"Khi sửa phần \1 trong câu này, hãy đối chiếu với yêu cầu sau: ",
                    result,
                )
            return result
    return text


def present(value: Any, locale: str, *, assessment: bool = True, field: str = "") -> Any:
    """Build a detached presentation; immutable identifiers/numbers pass through."""
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="python")
    elif is_dataclass(value) and not isinstance(value, type):
        value = asdict(value)
    if isinstance(value, dict):
        result = {key: item if key in PROTECTED_FIELDS else present(item, locale, assessment=assessment, field=key)
                  for key, item in value.items()}
        # Never silently mix an unavailable free-form translation into the target
        # language. Retain a separately identified original for read-only access.
        originals = {}
        for key in FREE_FIELDS:
            source = value.get(key)
            if isinstance(source, str) and source.strip():
                rendered = result.get(key, source)
                # Keep short quoted input literals verbatim, even in translated
                # feedback. They are evidence of what was typed, not UI prose.
                prose_only = re.sub(r'''`[^`]*`|(["'])[^"'\n]{0,40}\1''', "", rendered)
                wrong_locale = bool(VI_TEXT.search(prose_only)) if locale == "en" else not bool(VI_TEXT.search(prose_only))
                # An exact bilingual entry can legitimately retain quoted user
                # literals or technical tokens from the other language.
                exact_translation = wrong_locale and (
                    any(source in catalog(scope)[locale] for scope in (("assessment", "public") if assessment else ("public",)))
                    or (assessment and feedback_translation(source, locale) is not None)
                )
                if wrong_locale and not exact_translation:
                    originals[key] = source
                    result[key] = ("A translation of this feedback is not available yet. You can view the original."
                                   if locale == "en" else "Bản dịch nhận xét này chưa sẵn sàng. Bạn có thể xem nguyên bản.")
        if originals:
            result["translation_originals"] = originals
        return result
    if isinstance(value, (tuple, list)):
        return [present(item, locale, assessment=assessment, field=field) for item in value]
    if isinstance(value, str) and field in TEXT_FIELDS:
        return translate(value, locale, assessment=assessment, prose=field in FREE_FIELDS | {"message", "suggestion", "rationale", "reason", "scope_note", "policy_summary", "alternate_variant_note", "probe_prompt", "choice_reason", "title", "priority_reason", "goal"})
    return value


@lru_cache(maxsize=1)
def families() -> tuple[dict, ...]:
    return tuple(json.loads((ROOT / "question_families.json").read_text(encoding="utf-8"))["families"])


def bank(payload: dict, locale: str) -> dict:
    """One card per family, preferring the source variant matching the display locale."""
    indexed = {item["id"]: item for item in payload["questions"]}
    chosen = []
    seen = set()
    for family in families():
        refs = family["variants"]
        ref = refs.get(locale) or refs.get("vi") or refs.get("en")
        item = indexed.get(ref["id"]) if ref else None
        if item is None:
            item = next((indexed.get(r["id"]) for r in refs.values() if r["id"] in indexed), None)
        if item is not None:
            chosen.append({**item, "display_language": locale, "source_language": item["language"]})
            seen.update(r["id"] for r in refs.values())
    chosen.extend({**item, "display_language": locale, "source_language": item["language"]}
                  for item in payload["questions"] if item["id"] not in seen)
    return present({**payload, "questions": chosen, "total": len(chosen)}, locale, assessment=False)
