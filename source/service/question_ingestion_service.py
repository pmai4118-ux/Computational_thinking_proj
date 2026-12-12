"""Automated Question Bank Ingestion Orchestrator, Staging/Approval Flow, and CLI.

Workflow:
1. ``generate``: Picks unused vetted open-source candidates (or explicit GitHub blob URL),
   fetches real commit SHA + SPDX license via ``GitHubSourceFetcher``, generates bilingual
   VI + EN Question Packs via ``QuestionPackGenerator``, validates through all 5 quality &
   AI calibration layers via ``QuestionPackValidator``, writes verified packs into
   ``data/staging/``, and emits a Pull Request Markdown review report.
2. ``validate``: Re-validates staged packs in ``data/staging/``.
3. ``approve``: Atomically promotes verified staged packs into ``data/seed/`` with an
   independent human ``reviewer_id`` and updates ``docs/THIRD_PARTY_NOTICES.md``, rolling
   back every modified file if final ``QuestionBankService`` or SQLite dry-run checks fail.
4. ``list``: Summarizes currently staged packs.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from datetime import UTC, datetime
import json
import logging
from pathlib import Path
import sys
import tempfile
from typing import Any

from source.Model.question_pack import (
    QuestionPackStatus,
    StagedQuestionPack,
    ValidationReport,
)
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.github_source_fetcher import (
    DEFAULT_WHITELIST_FILE,
    GitHubSourceFetcher,
    SourceFetchError,
)
from source.service.question_bank_service import (
    DEFAULT_SEED_DIR,
    QUESTION_FILES,
    QuestionBankService,
    SeedImportBlockedError,
)
from source.service.question_pack_generator import (
    QuestionGenerationError,
    QuestionPackGenerator,
    create_question_pack_generator,
)
from source.service.question_pack_validator import (
    QuestionPackValidator,
    create_calibration_interpreter,
)
from source.service.providers.interfaces import EvidenceInterpreter

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STAGING_DIR = REPO_ROOT / "data" / "staging"
DEFAULT_NOTICES_FILE = REPO_ROOT / "docs" / "THIRD_PARTY_NOTICES.md"
DEFAULT_HANDOFF_FILE = REPO_ROOT / "docs" / "QUESTION_PROVENANCE_HANDOFF.md"
DEFAULT_LOCALIZATION_DIR = REPO_ROOT / "data" / "localization"


@dataclass(frozen=True, slots=True)
class IngestionBatchResult:
    """Outcome of running one automated generation + 5-layer validation batch."""

    requested_pairs: int
    verified_packs: tuple[StagedQuestionPack, ...]
    rejected_packs: tuple[StagedQuestionPack, ...]
    fetch_errors: tuple[str, ...]
    saved_paths: tuple[Path, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "requested_pairs": self.requested_pairs,
            "verified_count": len(self.verified_packs),
            "rejected_count": len(self.rejected_packs),
            "fetch_errors": list(self.fetch_errors),
            "verified_pack_ids": [p.pack_id for p in self.verified_packs],
            "rejected_pack_ids": [p.pack_id for p in self.rejected_packs],
            "saved_paths": [str(p) for p in self.saved_paths],
        }


@dataclass(frozen=True, slots=True)
class ApprovalResult:
    """Outcome of promoting verified staged packs into `data/seed/`."""

    reviewer_id: str
    promoted_pack_ids: tuple[str, ...]
    added_question_ids: tuple[str, ...]
    added_source_ids: tuple[str, ...]
    updated_files: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "reviewer_id": self.reviewer_id,
            "promoted_pack_ids": list(self.promoted_pack_ids),
            "added_question_ids": list(self.added_question_ids),
            "added_source_ids": list(self.added_source_ids),
            "updated_files": list(self.updated_files),
        }


class ApprovalError(RuntimeError):
    """Raised when staged packs cannot be safely promoted into `data/seed/`."""


def _existing_prompt_summaries(seed_dir: Path) -> tuple[str, ...]:
    titles: list[str] = []
    for fname in QUESTION_FILES.values():
        path = seed_dir / "questions" / fname
        if not path.is_file():
            continue
        try:
            items = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for rec in items:
            if isinstance(rec, dict) and rec.get("language") == "en":
                prompt = str(rec.get("prompt") or "").strip()
                if prompt:
                    titles.append(f"{rec.get('id')}: {prompt[:110]}")
    return tuple(titles)


class QuestionIngestionService:
    """End-to-end automated ingestion, validation, staging, and atomic approval service."""

    def __init__(
        self,
        *,
        seed_dir: Path = DEFAULT_SEED_DIR,
        staging_dir: Path = DEFAULT_STAGING_DIR,
        whitelist_path: Path = DEFAULT_WHITELIST_FILE,
        notices_file: Path = DEFAULT_NOTICES_FILE,
        handoff_file: Path | None = None,
        localization_dir: Path | None = None,
        fetcher: GitHubSourceFetcher | None = None,
        generator: QuestionPackGenerator | None = None,
        interpreter: EvidenceInterpreter | None = None,
        skip_calibration: bool = False,
        calibrate_languages: tuple[str, ...] = ("vi",),
        max_repair_retries: int = 1,
    ) -> None:
        self._seed_dir = seed_dir
        self._staging_dir = staging_dir
        self._whitelist_path = whitelist_path
        self._notices_file = notices_file
        self._handoff_file = (
            handoff_file
            if handoff_file is not None
            else (DEFAULT_HANDOFF_FILE if seed_dir.resolve() == DEFAULT_SEED_DIR.resolve() else None)
        )
        self._localization_dir = (
            localization_dir
            if localization_dir is not None
            else (DEFAULT_LOCALIZATION_DIR if seed_dir.resolve() == DEFAULT_SEED_DIR.resolve() else None)
        )
        self._fetcher = fetcher or GitHubSourceFetcher(
            whitelist_path=whitelist_path,
            seed_dir=seed_dir,
            staging_dir=staging_dir,
        )
        self._generator = generator
        self._interpreter = interpreter
        self._skip_calibration = skip_calibration
        self._calibrate_languages = calibrate_languages
        self._max_repair_retries = max(0, max_repair_retries)

    def _make_validator(self) -> QuestionPackValidator:
        return QuestionPackValidator(
            seed_dir=self._seed_dir,
            staging_dir=self._staging_dir,
            interpreter=self._interpreter,
            skip_calibration=self._skip_calibration,
            calibrate_languages=self._calibrate_languages,
        )

    def generate_batch(
        self,
        *,
        count: int = 3,
        category: str = "all",
        source_url: str | None = None,
        difficulty: str = "applied",
        topic_focus: str | None = None,
    ) -> IngestionBatchResult:
        """Generate up to `count` verified bilingual (VI + EN) Question Packs into `data/staging/`."""
        if self._generator is None:
            raise QuestionGenerationError("No generator configured on QuestionIngestionService.")
        if count < 1 or count > 10:
            raise ValueError("count must be between 1 and 10 bilingual pairs per batch.")

        self._staging_dir.mkdir(parents=True, exist_ok=True)
        rejected_dir = self._staging_dir / "rejected"
        existing_titles = _existing_prompt_summaries(self._seed_dir)
        validator = self._make_validator()

        verified: list[StagedQuestionPack] = []
        rejected: list[StagedQuestionPack] = []
        fetch_errors: list[str] = []
        saved_paths: list[Path] = []

        materials = []
        if source_url:
            target_cat = category if category != "all" else "programming_knowledge"
            try:
                materials.append(
                    self._fetcher.fetch_from_github_url(
                        source_url,
                        category=target_cat,
                        difficulty=difficulty,
                        topic_focus=topic_focus,
                    )
                )
            except SourceFetchError as exc:
                fetch_errors.append(str(exc))
        else:
            # Select buffer candidates (+2) so transient failures don't under-deliver the weekly quota.
            candidates = self._fetcher.select_candidates(count=count + 2, category=category)
            if not candidates:
                fetch_errors.append(
                    f"No unused whitelist candidates left for category='{category}'. "
                    "Add new entries to data/seed/source_whitelist.json or pass --source-url."
                )
            for cand in candidates:
                if len(materials) >= count + 2:
                    break
                try:
                    materials.append(self._fetcher.fetch_candidate(cand))
                except SourceFetchError as exc:
                    logger.warning("Failed fetching candidate %s: %s", cand.candidate_id, exc)
                    fetch_errors.append(f"{cand.candidate_id}: {exc}")

        for material in materials:
            if len(verified) >= count:
                break
            pack: StagedQuestionPack | None = None
            report: ValidationReport | None = None
            correction_feedback: str | None = None

            for attempt in range(self._max_repair_retries + 1):
                try:
                    pack = self._generator.generate(
                        material,
                        existing_titles=existing_titles,
                        correction_feedback=correction_feedback,
                    )
                except QuestionGenerationError as exc:
                    correction_feedback = str(exc)
                    logger.warning(
                        "Generation attempt %d failed for %s: %s",
                        attempt + 1,
                        material.candidate_id,
                        exc,
                    )
                    if attempt >= self._max_repair_retries:
                        fetch_errors.append(f"{material.candidate_id} generation failed: {exc}")
                    continue

                report = validator.validate(pack)
                if report.passed:
                    break
                blocking = "; ".join(f"L{c.layer}/{c.name}: {c.details}" for c in report.blocking_errors)
                correction_feedback = blocking
                logger.warning(
                    "Validation attempt %d failed for %s: %s",
                    attempt + 1,
                    pack.pack_id,
                    blocking,
                )

            if pack is None or report is None:
                continue

            if report.passed:
                final_pack = replace(
                    pack,
                    status=QuestionPackStatus.VERIFIED_DRAFT,
                    validation_report=report,
                )
                out_path = self._staging_dir / f"{final_pack.pack_id}.json"
                out_path.write_text(
                    json.dumps(final_pack.to_dict(), ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                verified.append(final_pack)
                saved_paths.append(out_path)
            else:
                failed_pack = replace(
                    pack,
                    status=QuestionPackStatus.REJECTED,
                    validation_report=report,
                )
                rejected_dir.mkdir(parents=True, exist_ok=True)
                rej_path = rejected_dir / f"{failed_pack.pack_id}.json"
                rej_path.write_text(
                    json.dumps(failed_pack.to_dict(), ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                rejected.append(failed_pack)

        return IngestionBatchResult(
            requested_pairs=count,
            verified_packs=tuple(verified),
            rejected_packs=tuple(rejected),
            fetch_errors=tuple(fetch_errors),
            saved_paths=tuple(saved_paths),
        )

    def list_staged_packs(self) -> list[tuple[Path, StagedQuestionPack]]:
        """Return all active staged Question Packs in `data/staging/*.json`."""
        if not self._staging_dir.is_dir():
            return []
        packs: list[tuple[Path, StagedQuestionPack]] = []
        for path in sorted(self._staging_dir.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                packs.append((path, StagedQuestionPack.from_dict(payload)))
            except (OSError, ValueError, KeyError) as exc:
                logger.warning("Skipping unreadable staging file %s: %s", path.name, exc)
        return packs

    def validate_staged_packs(
        self,
        *,
        pack_ids: tuple[str, ...] | None = None,
    ) -> list[ValidationReport]:
        """Re-run all 5 validation layers on staged packs."""
        validator = self._make_validator()
        reports: list[ValidationReport] = []
        for path, pack in self.list_staged_packs():
            if pack_ids and pack.pack_id not in pack_ids:
                continue
            report = validator.validate(pack)
            updated_status = (
                QuestionPackStatus.VERIFIED_DRAFT
                if report.passed
                else QuestionPackStatus.REJECTED
            )
            updated = replace(pack, status=updated_status, validation_report=report)
            path.write_text(
                json.dumps(updated.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            reports.append(report)
        return reports

    def approve_packs(
        self,
        *,
        reviewer_id: str,
        pack_ids: tuple[str, ...] | None = None,
        all_verified: bool = False,
    ) -> ApprovalResult:
        """Atomically promote verified staged packs into `data/seed/` with human reviewer metadata."""
        clean_reviewer = reviewer_id.strip()
        if not clean_reviewer:
            raise ApprovalError("reviewer_id must be a non-empty independent reviewer identifier.")
        if not all_verified and not pack_ids:
            raise ApprovalError("Specify --pack <pack_id> or --all-verified.")

        staged = self.list_staged_packs()
        selected: list[tuple[Path, StagedQuestionPack]] = []
        for path, pack in staged:
            if all_verified and pack.status is QuestionPackStatus.VERIFIED_DRAFT:
                selected.append((path, pack))
            elif pack_ids and pack.pack_id in pack_ids:
                selected.append((path, pack))

        if not selected:
            raise ApprovalError("No matching verified staged Question Packs found in staging directory.")

        # Re-validate structural/dedup/syntax/SQLite gates on each selected pack before modifying anything.
        offline_validator = QuestionPackValidator(
            seed_dir=self._seed_dir,
            staging_dir=self._staging_dir,
            interpreter=None,
            skip_calibration=True,
        )
        for _path, pack in selected:
            if pack.status is not QuestionPackStatus.VERIFIED_DRAFT:
                raise ApprovalError(
                    f"Pack '{pack.pack_id}' has status '{pack.status.value}'; only 'verified_draft' packs can be approved."
                )
            curator = str((pack.question_vi.get("review") or {}).get("curator_id") or "")
            if clean_reviewer == curator:
                raise ApprovalError(
                    f"reviewer_id ('{clean_reviewer}') must differ from curator_id ('{curator}')."
                )
            recheck = offline_validator.validate(pack)
            if not recheck.passed:
                err_txt = "; ".join(f"L{c.layer}/{c.name}: {c.details}" for c in recheck.blocking_errors)
                raise ApprovalError(f"Pack '{pack.pack_id}' failed pre-approval safety gate: {err_txt}")

        # Snapshot all target seed & notices files for atomic rollback on any error.
        target_files: list[Path] = [
            self._seed_dir / "source_registry.json",
            self._seed_dir / "question_hints.json",
            self._seed_dir / "question_catalog_meta.json",
            self._seed_dir / "java_overrides.json",
            *(self._seed_dir / "questions" / fname for fname in QUESTION_FILES.values()),
        ]
        if self._notices_file.is_file():
            target_files.append(self._notices_file)
        if self._handoff_file is not None and self._handoff_file.is_file():
            target_files.append(self._handoff_file)
        loc_families_path: Path | None = None
        loc_public_path: Path | None = None
        loc_assessment_path: Path | None = None
        if self._localization_dir is not None and self._localization_dir.is_dir():
            for fname in ("question_families.json", "public.json", "assessment.json"):
                fp = self._localization_dir / fname
                if fp.is_file():
                    target_files.append(fp)
            if (self._localization_dir / "question_families.json").is_file():
                loc_families_path = self._localization_dir / "question_families.json"
            if (self._localization_dir / "public.json").is_file():
                loc_public_path = self._localization_dir / "public.json"
            if (self._localization_dir / "assessment.json").is_file():
                loc_assessment_path = self._localization_dir / "assessment.json"

        snapshots: dict[Path, str | None] = {
            path: (path.read_text(encoding="utf-8") if path.is_file() else None)
            for path in target_files
        }
        now_iso = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        promoted_ids: list[str] = []
        added_qids: list[str] = []
        added_sids: list[str] = []
        modified_files: set[Path] = set()

        try:
            # 1. Load mutable catalogs
            reg_path = self._seed_dir / "source_registry.json"
            registry: list[dict[str, Any]] = json.loads(reg_path.read_text(encoding="utf-8"))
            existing_sids = {str(item.get("id")) for item in registry if isinstance(item, dict)}

            hints_path = self._seed_dir / "question_hints.json"
            hints_doc: dict[str, Any] = (
                json.loads(hints_path.read_text(encoding="utf-8"))
                if hints_path.is_file()
                else {"schema_version": "question-hints/1.0", "questions": {}}
            )
            hints_map: dict[str, Any] = hints_doc.setdefault("questions", {})

            meta_path = self._seed_dir / "question_catalog_meta.json"
            meta_doc: dict[str, Any] = (
                json.loads(meta_path.read_text(encoding="utf-8"))
                if meta_path.is_file()
                else {"schema_version": "question-catalog-meta/1.0", "questions": {}}
            )
            meta_map: dict[str, Any] = meta_doc.setdefault("questions", {})

            java_path = self._seed_dir / "java_overrides.json"
            java_doc: dict[str, Any] = (
                json.loads(java_path.read_text(encoding="utf-8"))
                if java_path.is_file()
                else {
                    "schema_version": "java-overrides/1.0",
                    "question_overrides": {},
                    "criterion_label_overrides": {},
                    "hint_overrides": {},
                }
            )
            java_q_map: dict[str, Any] = java_doc.setdefault("question_overrides", {})

            category_docs: dict[str, list[dict[str, Any]]] = {}
            for cat, fname in QUESTION_FILES.items():
                category_docs[cat] = json.loads(
                    (self._seed_dir / "questions" / fname).read_text(encoding="utf-8")
                )

            notices_text = (
                self._notices_file.read_text(encoding="utf-8")
                if self._notices_file.is_file()
                else ""
            )
            notices_additions: list[str] = []
            handoff_text = (
                self._handoff_file.read_text(encoding="utf-8")
                if self._handoff_file is not None and self._handoff_file.is_file()
                else ""
            )
            handoff_additions: list[str] = []
            loc_families_doc = (
                json.loads(loc_families_path.read_text(encoding="utf-8"))
                if loc_families_path is not None
                else None
            )
            loc_public_doc = (
                json.loads(loc_public_path.read_text(encoding="utf-8"))
                if loc_public_path is not None
                else None
            )
            loc_assessment_doc = (
                json.loads(loc_assessment_path.read_text(encoding="utf-8"))
                if loc_assessment_path is not None
                else None
            )

            for _path, pack in selected:
                sid = str(pack.source_record["id"])
                if sid not in existing_sids:
                    registry.append(pack.source_record)
                    existing_sids.add(sid)
                    added_sids.append(sid)
                    modified_files.add(reg_path)
                    if notices_text and sid not in notices_text:
                        lic = pack.source_record.get("license") or {}
                        notices_additions.append(
                            f"\n### Auto-ingested Source (`{sid}`)\n"
                            f"- URL: `{pack.source_record.get('url')}`\n"
                            f"- File: `{pack.source_record.get('file_path')}` @ commit `{pack.source_record.get('revision')}`\n"
                            f"- License: `{lic.get('spdx_id')}` — `{lic.get('url')}`\n"
                            f"- Copyright Notice: {lic.get('required_notice')}\n"
                            f"- Approved Questions: `{pack.question_vi['id']}`, `{pack.question_en['id']}`\n"
                        )

                def stamp_approved(q_dict: dict[str, Any]) -> dict[str, Any]:
                    cloned = json.loads(json.dumps(q_dict))
                    curator = str((cloned.get("review") or {}).get("curator_id") or "auto-ingestion-bot")
                    cloned["review"] = {
                        "status": "approved",
                        "curator_id": curator,
                        "reviewer_id": clean_reviewer,
                        "reviewed_at": now_iso,
                        "checks": {
                            "source_and_license_verified": True,
                            "original_and_adaptation_preserved": True,
                            "technical_correctness_checked": True,
                            "rubric_levels_distinct": True,
                            "equivalent_answers_checked": True,
                            "review_cases_checked": True,
                        },
                    }
                    return cloned

                approved_vi = stamp_approved(pack.question_vi)
                approved_en = stamp_approved(pack.question_en)
                category_docs[pack.category].extend([approved_vi, approved_en])
                modified_files.add(self._seed_dir / "questions" / QUESTION_FILES[pack.category])
                added_qids.extend([str(approved_vi["id"]), str(approved_en["id"])])

                # Merge hints
                for qid_key, hint_list in (
                    (str(approved_vi["id"]), pack.hints_vi),
                    (str(approved_en["id"]), pack.hints_en),
                ):
                    if hint_list:
                        hints_map[qid_key] = {
                            "question_id": qid_key,
                            "model_id": pack.generator_model,
                            "prompt_version": "auto-ingestion/1",
                            "hints": hint_list,
                        }
                        modified_files.add(hints_path)

                # Merge decoupled catalog meta
                meta_map[pack.slug] = pack.catalog_meta
                modified_files.add(meta_path)

                # Merge decoupled Java override when present
                if isinstance(pack.java_override, dict):
                    java_q_map[pack.slug] = pack.java_override
                    modified_files.add(java_path)

                # Record provenance in docs/QUESTION_PROVENANCE_HANDOFF.md
                if handoff_text and str(approved_vi["id"]) not in handoff_text:
                    lic = pack.source_record.get("license") or {}
                    handoff_additions.append(
                        f"\n### Auto-Ingested Bilingual Pack (`{pack.pack_id}`)\n"
                        f"- Source: `{sid}` (`{pack.source_record.get('file_path')}` @ `{pack.source_record.get('revision')}`, `{lic.get('spdx_id')}`)\n"
                        f"- Reviewer: `{clean_reviewer}` (`{now_iso}`)\n"
                        f"- Registered Question IDs:\n"
                        f"  - `{approved_vi['id']}`\n"
                        f"  - `{approved_en['id']}`\n"
                    )

                # Register bilingual family & VI<->EN display translations in data/localization/
                if loc_families_doc is not None and loc_families_path is not None:
                    fams = loc_families_doc.setdefault("families", [])
                    existing_fids = {str(f.get("family_id")) for f in fams if isinstance(f, dict)}
                    if str(approved_vi["id"]) not in existing_fids:
                        fams.append(
                            {
                                "family_id": str(approved_vi["id"]),
                                "variants": {
                                    "vi": {
                                        "id": str(approved_vi["id"]),
                                        "version": int(approved_vi["version"]),
                                        "rubric_id": str(approved_vi["rubric"]["id"]),
                                        "rubric_version": int(approved_vi["rubric"]["version"]),
                                    },
                                    "en": {
                                        "id": str(approved_en["id"]),
                                        "version": int(approved_en["version"]),
                                        "rubric_id": str(approved_en["rubric"]["id"]),
                                        "rubric_version": int(approved_en["rubric"]["version"]),
                                    },
                                },
                                "presentation_translation_version": now_iso[:10],
                                "seed_equivalence_review": "auto_ingestion_bilingual_pair",
                                "english_display_adaptation_only": False,
                            }
                        )
                        modified_files.add(loc_families_path)

                text_pairs = _collect_bilingual_text_pairs(
                    approved_vi,
                    approved_en,
                    pack.hints_vi,
                    pack.hints_en,
                    pack.catalog_meta,
                )
                for loc_doc, loc_path in (
                    (loc_public_doc, loc_public_path),
                    (loc_assessment_doc, loc_assessment_path),
                ):
                    if loc_doc is not None and loc_path is not None and text_pairs:
                        locales = loc_doc.setdefault("locales", {})
                        vi_map = locales.setdefault("vi", {})
                        en_map = locales.setdefault("en", {})
                        for vi_txt, en_txt in text_pairs:
                            en_map[vi_txt] = en_txt
                            vi_map[en_txt] = vi_txt
                        modified_files.add(loc_path)

                promoted_ids.append(pack.pack_id)

            # 2. Write all updated JSON files
            if reg_path in modified_files:
                reg_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            for cat, fname in QUESTION_FILES.items():
                q_path = self._seed_dir / "questions" / fname
                if q_path in modified_files:
                    q_path.write_text(
                        json.dumps(category_docs[cat], ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
            if hints_path in modified_files:
                hints_path.write_text(json.dumps(hints_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if meta_path in modified_files:
                meta_path.write_text(json.dumps(meta_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if java_path in modified_files:
                java_path.write_text(json.dumps(java_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if notices_additions and self._notices_file.is_file():
                self._notices_file.write_text(
                    notices_text.rstrip() + "\n" + "".join(notices_additions),
                    encoding="utf-8",
                )
                modified_files.add(self._notices_file)
            if handoff_additions and self._handoff_file is not None and self._handoff_file.is_file():
                self._handoff_file.write_text(
                    handoff_text.rstrip() + "\n" + "".join(handoff_additions),
                    encoding="utf-8",
                )
                modified_files.add(self._handoff_file)
            for loc_doc, loc_path in (
                (loc_families_doc, loc_families_path),
                (loc_public_doc, loc_public_path),
                (loc_assessment_doc, loc_assessment_path),
            ):
                if loc_doc is not None and loc_path is not None and loc_path in modified_files:
                    loc_path.write_text(
                        json.dumps(loc_doc, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
            if any(p in modified_files for p in (loc_families_path, loc_public_path, loc_assessment_path) if p is not None):
                try:
                    from source.service import content_localization_service as _cls
                    _cls.families.cache_clear()
                    _cls.catalog.cache_clear()
                except Exception:
                    pass

            # 3. Final verification: full QuestionBankService.validate + fresh SQLite import!
            with tempfile.TemporaryDirectory(prefix="interview-approve-verify-") as tmp:
                tmp_db = Path(tmp) / "verify.sqlite3"
                try:
                    QuestionBankService().import_seed(SQLiteRepositoryStore(tmp_db), self._seed_dir)
                except SeedImportBlockedError as exc:
                    issues_str = "; ".join(f"[{i.code}] {i.record_id}: {i.message}" for i in exc.report.issues)
                    raise ApprovalError(f"Final seed verification blocked: {issues_str}") from exc

            # 4. Move approved staging files to data/staging/approved/
            approved_dir = self._staging_dir / "approved"
            approved_dir.mkdir(parents=True, exist_ok=True)
            for path, pack in selected:
                archived = replace(pack, status=QuestionPackStatus.APPROVED)
                dest = approved_dir / path.name
                dest.write_text(
                    json.dumps(archived.to_dict(), ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                path.unlink(missing_ok=True)

        except Exception:
            # Atomic rollback of every modified file
            for path, original_content in snapshots.items():
                if original_content is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_text(original_content, encoding="utf-8")
            raise

        return ApprovalResult(
            reviewer_id=clean_reviewer,
            promoted_pack_ids=tuple(promoted_ids),
            added_question_ids=tuple(added_qids),
            added_source_ids=tuple(added_sids),
            updated_files=tuple(sorted(str(p) for p in modified_files)),
        )


def _collect_bilingual_text_pairs(
    q_vi: dict[str, Any],
    q_en: dict[str, Any],
    hints_vi: list[dict[str, Any]],
    hints_en: list[dict[str, Any]],
    catalog_meta: dict[str, Any],
) -> list[tuple[str, str]]:
    """Collect exact bidirectional VI <-> EN display string pairs for data/localization/."""
    pairs: list[tuple[str, str]] = []

    def add_pair(vi_val: Any, en_val: Any) -> None:
        if (
            isinstance(vi_val, str)
            and isinstance(en_val, str)
            and vi_val.strip()
            and en_val.strip()
            and vi_val.strip() != en_val.strip()
        ):
            pairs.append((vi_val.strip(), en_val.strip()))

    add_pair(q_vi.get("prompt"), q_en.get("prompt"))
    add_pair(catalog_meta.get("card_title_vi"), catalog_meta.get("card_title_en"))
    add_pair(catalog_meta.get("card_summary_vi"), catalog_meta.get("card_summary_en"))

    c_vi = q_vi.get("constraints") or []
    c_en = q_en.get("constraints") or []
    if len(c_vi) == len(c_en):
        for a, b in zip(c_vi, c_en):
            add_pair(a, b)

    crit_vi = (q_vi.get("rubric") or {}).get("criteria") or []
    crit_en = (q_en.get("rubric") or {}).get("criteria") or []
    if len(crit_vi) == len(crit_en):
        for a, b in zip(crit_vi, crit_en):
            add_pair(a.get("label"), b.get("label"))
            add_pair(a.get("equivalent_answers"), b.get("equivalent_answers"))
            ev_a = a.get("expected_evidence") or []
            ev_b = b.get("expected_evidence") or []
            if len(ev_a) == len(ev_b):
                for ea, eb in zip(ev_a, ev_b):
                    add_pair(ea, eb)
            lvl_a = a.get("levels") or []
            lvl_b = b.get("levels") or []
            if len(lvl_a) == len(lvl_b):
                for la, lb in zip(lvl_a, lvl_b):
                    add_pair(la.get("description"), lb.get("description"))

    if len(hints_vi) == len(hints_en):
        for ha, hb in zip(
            sorted(hints_vi, key=lambda h: int(h.get("level", 0))),
            sorted(hints_en, key=lambda h: int(h.get("level", 0))),
        ):
            add_pair(ha.get("title"), hb.get("title"))
            add_pair(ha.get("content"), hb.get("content"))

    return pairs


def render_pr_summary(result: IngestionBatchResult) -> str:
    """Render a clean Markdown Pull Request body summarizing staged packs & calibration scores."""
    lines: list[str] = [
        "## Cập nhật Kho Câu Hỏi Tự Động (Weekly Question Bank Batch)",
        "",
        f"- **Số cặp song ngữ yêu cầu (`vi` + `en`)**: {result.requested_pairs}",
        f"- **Đạt toàn bộ 5 lớp kiểm định (`verified_draft`)**: {len(result.verified_packs)} cặp ({len(result.verified_packs) * 2} câu hỏi)",
        f"- **Bị loại tự động (`rejected`)**: {len(result.rejected_packs)}",
        "",
    ]
    if result.verified_packs:
        lines.extend(
            [
                "### 1. Danh sách Question Packs đã qua kiểm định",
                "",
                "| Pack ID | Nhóm | Độ khó | Câu hỏi (VI / EN) | Nguồn gốc & Giấy phép |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for p in result.verified_packs:
            src = p.source_record
            lic = src.get("license") or {}
            rev_short = str(src.get("revision", ""))[:10]
            lines.append(
                f"| `{p.pack_id}` | `{p.category}` | `{p.difficulty}` | "
                f"`{p.question_vi['id']}`<br>`{p.question_en['id']}` | "
                f"[{src.get('file_path')}@{rev_short}]({src.get('url')}) (`{lic.get('spdx_id')}`) |"
            )

        lines.extend(
            [
                "",
                "### 2. Bảng điểm chấm thử AI trên Rubric mới (Layer 4 Calibration)",
                "",
                "| Pack ID | Ngôn ngữ | Đáp án Tốt (Strong) | Đáp án Thiếu ý (Partial) | Đáp án Vô nghĩa (Nonsense) | Kết quả |",
                "| :--- | :---: | :---: | :---: | :---: | :---: |",
            ]
        )
        for p in result.verified_packs:
            rep = p.validation_report
            if rep and rep.calibration_scores:
                by_lang: dict[str, dict[str, Any]] = {}
                for s in rep.calibration_scores:
                    by_lang.setdefault(s.language, {})[s.tier] = s
                for lang, tiers in by_lang.items():
                    def fmt(tier_name: str) -> str:
                        item = tiers.get(tier_name)
                        if item is None or item.score_ratio is None:
                            return "N/A"
                        earned = item.earned_score if item.earned_score is not None else f"~{int(round(item.score_ratio * item.max_score))}"
                        return f"{earned}/{item.max_score} ({int(round(item.score_ratio * 100))}%)"

                    all_ok = all(t.passed for t in tiers.values())
                    lines.append(
                        f"| `{p.pack_id}` | `{lang}` | {fmt('strong')} | {fmt('partial')} | {fmt('nonsense')} | "
                        f"{'PASS' if all_ok else 'CHECK'} |"
                    )
            else:
                lines.append(f"| `{p.pack_id}` | `-` | skipped | skipped | skipped | OFFLINE |")

        lines.extend(
            [
                "",
                "### 3. Hướng dẫn duyệt & xuất bản vào `data/seed/`",
                "",
                "Các gói trên hiện nằm an toàn ở `data/staging/` và **chưa** ảnh hưởng dữ liệu live.",
                "Sau khi rà soát chuyên môn, người kiểm duyệt (khác `auto-ingestion-bot`) chạy 1 lệnh:",
                "",
                "```bash",
                "uv run --locked python -m source.service.question_ingestion_service approve --all-verified --reviewer <your-github-handle>",
                "```",
                "",
                "Sau đó commit + merge PR vào nhánh `dev` → hệ thống sẽ tự deploy lên VM và `sync_seed_catalog_if_needed()` tự nạp câu hỏi mới vào SQLite.",
            ]
        )

    if result.fetch_errors:
        lines.extend(["", "### Ghi chú / Cảnh báo trong đợt chạy", ""])
        for err in result.fetch_errors:
            lines.append(f"- {err}")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m source.service.question_ingestion_service",
        description="Automated open-source Question Pack ingestion, 5-layer validation, and approval CLI.",
    )
    parser.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED_DIR)
    parser.add_argument("--staging-dir", type=Path, default=DEFAULT_STAGING_DIR)
    parser.add_argument("--whitelist", type=Path, default=DEFAULT_WHITELIST_FILE)
    parser.add_argument("--notices-file", type=Path, default=DEFAULT_NOTICES_FILE)

    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Fetch open-source material, generate VI+EN Question Packs, and run 5-layer gates.")
    p_gen.add_argument("--count", type=int, default=3, help="Number of bilingual pairs (vi + en) to generate (default: 3).")
    p_gen.add_argument(
        "--category",
        choices=("all", *QUESTION_FILES.keys()),
        default="all",
        help="Target question category or 'all' for round-robin balance.",
    )
    p_gen.add_argument("--source-url", type=str, default=None, help="Optional explicit https://github.com/.../blob/... URL.")
    p_gen.add_argument("--difficulty", choices=("foundational", "applied"), default="applied")
    p_gen.add_argument("--topic-focus", type=str, default=None)
    p_gen.add_argument("--generator", choices=("auto", "agy", "gemini", "fixture"), default="auto")
    p_gen.add_argument("--evaluator", choices=("auto", "agy", "gemini", "fixture", "skip"), default="auto")
    p_gen.add_argument("--calibrate-both-langs", action="store_true")
    p_gen.add_argument("--max-retries", type=int, default=1)
    p_gen.add_argument("--pr-summary-out", type=Path, default=None)

    p_val = sub.add_parser("validate", help="Re-validate staged Question Packs in data/staging/.")
    p_val.add_argument("--pack", action="append", dest="packs", default=None)
    p_val.add_argument("--evaluator", choices=("auto", "agy", "gemini", "fixture", "skip"), default="skip")

    p_app = sub.add_parser("approve", help="Atomically promote verified staged packs into data/seed/.")
    p_app.add_argument("--pack", action="append", dest="packs", default=None)
    p_app.add_argument("--all-verified", action="store_true")
    p_app.add_argument("--reviewer", required=True, help="Independent reviewer handle (must differ from curator_id).")

    sub.add_parser("list", help="List currently staged Question Packs.")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.command == "list":
        svc = QuestionIngestionService(
            seed_dir=args.seed_dir,
            staging_dir=args.staging_dir,
            whitelist_path=args.whitelist,
            notices_file=args.notices_file,
        )
        rows = [
            {
                "pack_id": p.pack_id,
                "status": p.status.value,
                "category": p.category,
                "difficulty": p.difficulty,
                "question_vi": p.question_vi.get("id"),
                "question_en": p.question_en.get("id"),
                "source_id": p.source_record.get("id"),
                "license": (p.source_record.get("license") or {}).get("spdx_id"),
                "file": str(path),
            }
            for path, p in svc.list_staged_packs()
        ]
        print(json.dumps({"total": len(rows), "packs": rows}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "validate":
        interp = create_calibration_interpreter(args.evaluator)
        svc = QuestionIngestionService(
            seed_dir=args.seed_dir,
            staging_dir=args.staging_dir,
            whitelist_path=args.whitelist,
            notices_file=args.notices_file,
            interpreter=interp,
            skip_calibration=(interp is None),
        )
        reports = svc.validate_staged_packs(pack_ids=tuple(args.packs) if args.packs else None)
        payload = {"validated": len(reports), "all_passed": all(r.passed for r in reports), "reports": [r.to_dict() for r in reports]}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if payload["all_passed"] else 1

    if args.command == "approve":
        svc = QuestionIngestionService(
            seed_dir=args.seed_dir,
            staging_dir=args.staging_dir,
            whitelist_path=args.whitelist,
            notices_file=args.notices_file,
        )
        try:
            res = svc.approve_packs(
                reviewer_id=args.reviewer,
                pack_ids=tuple(args.packs) if args.packs else None,
                all_verified=args.all_verified,
            )
        except ApprovalError as exc:
            print(json.dumps({"approved": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
            return 1
        print(json.dumps({"approved": True, **res.to_dict()}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "generate":
        try:
            gen = create_question_pack_generator(args.generator)
            interp = create_calibration_interpreter(args.evaluator)
        except (QuestionGenerationError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
            return 1
        svc = QuestionIngestionService(
            seed_dir=args.seed_dir,
            staging_dir=args.staging_dir,
            whitelist_path=args.whitelist,
            notices_file=args.notices_file,
            generator=gen,
            interpreter=interp,
            skip_calibration=(interp is None),
            calibrate_languages=("vi", "en") if args.calibrate_both_langs else ("vi",),
            max_repair_retries=args.max_retries,
        )
        result = svc.generate_batch(
            count=args.count,
            category=args.category,
            source_url=args.source_url,
            difficulty=args.difficulty,
            topic_focus=args.topic_focus,
        )
        if args.pr_summary_out:
            args.pr_summary_out.parent.mkdir(parents=True, exist_ok=True)
            args.pr_summary_out.write_text(render_pr_summary(result), encoding="utf-8")
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.verified_packs else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "ApprovalError",
    "ApprovalResult",
    "DEFAULT_NOTICES_FILE",
    "DEFAULT_STAGING_DIR",
    "IngestionBatchResult",
    "QuestionIngestionService",
    "main",
    "render_pr_summary",
]
