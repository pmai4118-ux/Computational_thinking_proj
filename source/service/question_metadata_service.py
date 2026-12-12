"""Data-driven catalog metadata loader decoupling new questions from hardcoded code maps.

Reads optional per-question metadata from ``data/seed/question_catalog_meta.json``:
- localized question bank card title and summary (fallback-safe with legacy template map),
- JD taxonomy topic bindings (``jd_topic_ids``),
- track applicability (``python_runtime_specific``, ``supported_tracks``).
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re
from typing import Any

from source.Model.ids import QuestionId

logger = logging.getLogger(__name__)

DEFAULT_CATALOG_META_FILE = (
    Path(__file__).resolve().parents[2] / "data" / "seed" / "question_catalog_meta.json"
)
_SLUG_SUFFIX_RE = re.compile(r"\.(?:vi|en)\.v\d+$|\.v\d+$")


@dataclass(frozen=True, slots=True)
class QuestionCatalogMetaEntry:
    """Supplemental presentation and routing metadata for one canonical question family."""

    slug: str
    card_title_vi: str | None = None
    card_summary_vi: str | None = None
    card_title_en: str | None = None
    card_summary_en: str | None = None
    jd_topic_ids: tuple[str, ...] = ()
    python_runtime_specific: bool = False
    supported_tracks: tuple[str, ...] = ("python_backend",)
    question_id_vi: QuestionId | None = None
    question_id_en: QuestionId | None = None


def canonical_catalog_slug(question_id: str) -> str:
    """Normalize a localized or versioned QuestionId to its canonical family slug."""
    return _SLUG_SUFFIX_RE.sub("", str(question_id).strip().lower())


def _clean_optional_str(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _clean_str_tuple(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())


def load_catalog_metadata(
    meta_path: Path = DEFAULT_CATALOG_META_FILE,
) -> dict[str, QuestionCatalogMetaEntry]:
    """Load supplemental question catalog metadata from JSON; return empty map if absent."""
    if not meta_path.is_file():
        return {}
    try:
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        logger.warning("Could not parse %s (%s); ignoring supplemental catalog meta.", meta_path, exc)
        return {}

    raw_questions = payload.get("questions", {}) if isinstance(payload, dict) else {}
    if not isinstance(raw_questions, dict):
        return {}

    entries: dict[str, QuestionCatalogMetaEntry] = {}
    for raw_key, raw_entry in raw_questions.items():
        if not isinstance(raw_key, str) or not isinstance(raw_entry, dict):
            continue
        slug = canonical_catalog_slug(raw_key)
        if not slug:
            continue
        qid_vi_raw = _clean_optional_str(raw_entry.get("question_id_vi"))
        qid_en_raw = _clean_optional_str(raw_entry.get("question_id_en"))
        tracks = _clean_str_tuple(raw_entry.get("supported_tracks")) or ("python_backend",)
        entries[slug] = QuestionCatalogMetaEntry(
            slug=slug,
            card_title_vi=_clean_optional_str(raw_entry.get("card_title_vi")),
            card_summary_vi=_clean_optional_str(raw_entry.get("card_summary_vi")),
            card_title_en=_clean_optional_str(raw_entry.get("card_title_en")),
            card_summary_en=_clean_optional_str(raw_entry.get("card_summary_en")),
            jd_topic_ids=_clean_str_tuple(raw_entry.get("jd_topic_ids")),
            python_runtime_specific=bool(raw_entry.get("python_runtime_specific", False)),
            supported_tracks=tracks,
            question_id_vi=QuestionId(qid_vi_raw) if qid_vi_raw else None,
            question_id_en=QuestionId(qid_en_raw) if qid_en_raw else None,
        )
    return entries


class _CachedCatalogMetaStore:
    """Mtime-aware cache so data/seed updates are picked up cleanly without stale reads."""

    def __init__(self, path: Path = DEFAULT_CATALOG_META_FILE) -> None:
        self._path = path
        self._mtime_ns: int | None = None
        self._entries: dict[str, QuestionCatalogMetaEntry] = {}

    def entries(self, path: Path | None = None) -> dict[str, QuestionCatalogMetaEntry]:
        target = path or self._path
        if target != self._path:
            return load_catalog_metadata(target)
        try:
            stat = target.stat()
            mtime_ns = stat.st_mtime_ns
        except OSError:
            self._mtime_ns = None
            self._entries = {}
            return {}
        if self._mtime_ns != mtime_ns:
            self._entries = load_catalog_metadata(target)
            self._mtime_ns = mtime_ns
        return self._entries


_DEFAULT_STORE = _CachedCatalogMetaStore()


def get_catalog_meta_entry(
    question_id: str,
    *,
    meta_path: Path | None = None,
) -> QuestionCatalogMetaEntry | None:
    """Look up supplemental metadata for a QuestionId by canonical slug."""
    entries = _DEFAULT_STORE.entries(meta_path)
    return entries.get(canonical_catalog_slug(question_id))


def get_card_copy(
    question_id: str,
    language: str,
    *,
    meta_path: Path | None = None,
) -> tuple[str, str] | None:
    """Return ``(title, summary)`` for a question bank card when configured in JSON."""
    entry = get_catalog_meta_entry(question_id, meta_path=meta_path)
    if entry is None:
        return None
    if language == "en":
        title = entry.card_title_en or entry.card_title_vi
        summary = entry.card_summary_en or entry.card_summary_vi or ""
    else:
        title = entry.card_title_vi or entry.card_title_en
        summary = entry.card_summary_vi or entry.card_summary_en or ""
    if not title:
        return None
    return (title, summary)


def get_dynamic_topic_question_ids(
    topic_id: str,
    language: str,
    *,
    meta_path: Path | None = None,
) -> tuple[QuestionId, ...]:
    """Return dynamic QuestionIds bound to ``topic_id`` in ``question_catalog_meta.json``."""
    entries = _DEFAULT_STORE.entries(meta_path)
    result: list[QuestionId] = []
    for entry in entries.values():
        if topic_id not in entry.jd_topic_ids:
            continue
        qid = entry.question_id_en if language == "en" else entry.question_id_vi
        if qid is None:
            qid = entry.question_id_vi or entry.question_id_en
        if qid is not None and qid not in result:
            result.append(qid)
    return tuple(result)


def get_dynamic_python_runtime_specific_ids(
    *,
    meta_path: Path | None = None,
) -> frozenset[QuestionId]:
    """Return dynamic QuestionIds marked Python-runtime-specific in catalog metadata."""
    entries = _DEFAULT_STORE.entries(meta_path)
    ids: set[QuestionId] = set()
    for entry in entries.values():
        if not entry.python_runtime_specific:
            continue
        if entry.question_id_vi is not None:
            ids.add(entry.question_id_vi)
        if entry.question_id_en is not None:
            ids.add(entry.question_id_en)
    return frozenset(ids)


__all__ = [
    "DEFAULT_CATALOG_META_FILE",
    "QuestionCatalogMetaEntry",
    "canonical_catalog_slug",
    "get_card_copy",
    "get_catalog_meta_entry",
    "get_dynamic_python_runtime_specific_ids",
    "get_dynamic_topic_question_ids",
    "load_catalog_metadata",
]
