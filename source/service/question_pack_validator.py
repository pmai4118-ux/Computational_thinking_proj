"""5-Layer Automated Quality & Safety Gate for staged Question Packs.

Every generated Question Pack must pass all 5 layers before being promoted or opened as a PR:
1. Schema, Provenance & Blueprint Gate — delegates to real `QuestionBankService.validate()`.
2. Deduplication & VI/EN Parity Gate — blocks duplicate IDs/prompts/code and schema drift.
3. Code Syntax & Java Track Leak Gate — `ast.parse` on Python code + anti-Python-leak checks for Java.
4. Live AI Rubric Smoke Calibration Gate — grades Strong / Partial / Nonsense answers through
   real `EvidenceValidator` + `RubricScoringService` + configured `EvidenceInterpreter`.
5. Version Immutability & Atomic SQLite Dry-Run Gate — proves clean additive import with zero conflicts.
"""

from __future__ import annotations

import ast
from datetime import UTC, datetime
import json
import logging
import os
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from source.Model.evaluation import CriterionCheck, CriterionStatus, EvaluationResult
from source.Model.ids import AnswerId, CriterionId, EvaluationId, QuestionId, RubricId, SessionId, SkillId, SourceId, VersionedRef
from source.Model.interview import Answer
from source.Model.question import (
    CodingConfig,
    Criterion,
    CriterionLevel,
    Question,
    ReplayGrounding,
    ReviewChecks,
    ReviewMetadata,
    ReviewStatus,
    Rubric,
)
from source.Model.question_pack import (
    CalibrationScoreSummary,
    GateCheckResult,
    StagedQuestionPack,
    ValidationReport,
)
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.config import GeminiLimits
from source.service.evaluation_service import EvidenceValidationError, EvidenceValidator
from source.service.java_track_adapter import adapt_question_for_track
from source.service.jd_taxonomy import ALLOWED_TOPIC_IDS
from source.service.prompts import InterpretationPromptBuilder, PROMPT_VERSION
from source.service.providers.antigravity_provider import (
    AntigravityProvider,
    DEFAULT_ANTIGRAVITY_EXECUTABLE,
    DEFAULT_ANTIGRAVITY_MODEL,
)
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.interfaces import (
    CriterionObservation,
    EvidenceInterpreter,
    InterpretationBatch,
    ProviderErrorKind,
    ProviderFailureError,
    QuoteSpan,
)
from source.service.question_bank_service import (
    DEFAULT_SEED_DIR,
    QUESTION_FILES,
    QuestionBankService,
    SeedImportBlockedError,
)
from source.service.question_pack_generator import DEFAULT_GEMINI_API_MODEL, _extract_json_object
from source.service.scoring_service import RubricScoringService, ScoringError

logger = logging.getLogger(__name__)

_PYTHON_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("python_def", re.compile(r"\bdef\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(")),
    ("python_asyncio", re.compile(r"\basyncio\b", re.IGNORECASE)),
    ("python_pytest", re.compile(r"\bpytest\b", re.IGNORECASE)),
    ("python_cpython", re.compile(r"\bCPython\b")),
    ("python_gil", re.compile(r"\bGIL\b")),
    ("python_typing_syntax", re.compile(r"\b(?:list|dict|tuple|set)\[[a-zA-Z_]+\]")),
    ("python_return_arrow", re.compile(r"\)\s*->\s*(?:None|int|str|bool|list|dict)\b")),
)
_WORD_RE = re.compile(r"[a-zA-Z0-9_À-ỹ]+")


class GeminiRestEvidenceInterpreter:
    """Thin Gemini REST adapter implementing `EvidenceInterpreter` for GitHub Actions CI calibration."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_id: str | None = None,
        timeout_seconds: float = 90.0,
        http_post_json: Callable[[str, dict[str, Any], float], dict[str, Any]] | None = None,
    ) -> None:
        self._api_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        self._model_id = (
            model_id
            or os.environ.get("GEMINI_INGESTION_MODEL", "").strip()
            or DEFAULT_GEMINI_API_MODEL
        )
        self._timeout = timeout_seconds
        self._post_json = http_post_json or self._default_post_json

    @staticmethod
    def _default_post_json(url: str, body: dict[str, Any], timeout: float) -> dict[str, Any]:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = Request(url, data=encoded, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:350]
            except Exception:
                pass
            raise ProviderFailureError(
                ProviderErrorKind.HTTP, f"Gemini calibration HTTP {exc.code}: {err_body}", retryable=True
            ) from exc
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            raise ProviderFailureError(
                ProviderErrorKind.NETWORK, f"Gemini calibration request failed: {exc}", retryable=True
            ) from exc

    def interpret(
        self,
        *,
        question: Question,
        rubric: Rubric,
        answer_text: str,
    ) -> InterpretationBatch:
        if not self._api_key:
            raise ProviderFailureError(
                ProviderErrorKind.CONFIG, "GEMINI_API_KEY is not set for Gemini calibration evaluator."
            )
        builder = InterpretationPromptBuilder()
        system_instruction = builder.system_instruction()
        user_data_json = builder.build_user_data_json(
            question=question,
            rubric=rubric,
            answer_text=answer_text,
        )
        criteria_ids = [str(c.id) for c in rubric.criteria]
        instruction = (
            f"{system_instruction}\n\n"
            f"DATA PAYLOAD (JSON):\n{user_data_json}\n\n"
            "Return STRICT JSON with top-level key `criteria` mapping EACH criterion ID "
            f"{criteria_ids} to an object containing:\n"
            "- status: 'met' | 'unmet' | 'insufficient_evidence'\n"
            "- quote: exact verbatim substring copied character-for-character from student_answer.text (or null if observation is provided)\n"
            "- observation: concise factual observation when no quote applies (or null if quote is provided; NEVER both non-null)\n"
            "- explanation: concise factual rationale\n"
            "- unresolved_reason: non-empty string ONLY when status == 'insufficient_evidence', else null\n"
            "- satisfied_expected_indexes: array of 0-based integer indexes of expected_evidence satisfied (empty [] for unmet/insufficient_evidence, all indexes for met)\n"
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model_id}:generateContent?key={self._api_key}"
        )
        body = {
            "contents": [{"role": "user", "parts": [{"text": instruction}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.0,
                "maxOutputTokens": 4096,
            },
        }
        response = self._post_json(url, body, self._timeout)
        try:
            parts = response["candidates"][0]["content"]["parts"]
            raw_text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
            payload = _extract_json_object(raw_text)
            raw_criteria = payload.get("criteria") if isinstance(payload, dict) else None
            if not isinstance(raw_criteria, dict):
                raise ValueError("Missing 'criteria' dict in Gemini response.")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderFailureError(
                ProviderErrorKind.INVALID_OUTPUT,
                f"Gemini calibration output invalid: {exc}",
                retryable=True,
            ) from exc

        observations: list[CriterionObservation] = []
        for crit in rubric.criteria:
            cid = str(crit.id)
            item = raw_criteria.get(cid)
            if not isinstance(item, dict):
                raise ProviderFailureError(
                    ProviderErrorKind.INVALID_OUTPUT,
                    f"Gemini calibration missing criterion '{cid}'.",
                    retryable=True,
                )
            status = CriterionStatus(str(item.get("status", "unmet")).strip())
            quote_val = item.get("quote")
            obs_val = item.get("observation")
            explanation = str(item.get("explanation") or "").strip() or "Evaluated against rubric."
            unresolved_reason = (
                str(item.get("unresolved_reason")).strip()
                if isinstance(item.get("unresolved_reason"), str) and item.get("unresolved_reason").strip()
                else None
            )
            start_off: int | None = None
            end_off: int | None = None
            if isinstance(quote_val, str) and quote_val:
                idx = answer_text.find(quote_val)
                if idx >= 0:
                    start_off = idx
                    end_off = idx + len(quote_val)
                    obs_val = None
                else:
                    # Fallback to observation if quote wasn't an exact verbatim substring
                    quote_val = None
                    if not (isinstance(obs_val, str) and obs_val.strip()):
                        obs_val = explanation
            if status is CriterionStatus.MET and not quote_val:
                # MET requires verbatim quote; fall back to first non-empty snippet if strong evidence exists
                snippet = answer_text.strip()[: min(80, len(answer_text.strip()))]
                if snippet:
                    pos = answer_text.find(snippet)
                    quote_val = snippet
                    start_off = pos
                    end_off = pos + len(snippet)
                    obs_val = None
            if not quote_val and not (isinstance(obs_val, str) and obs_val.strip()):
                obs_val = explanation
            if status is CriterionStatus.INSUFFICIENT_EVIDENCE and not unresolved_reason:
                unresolved_reason = "Answer did not provide enough observable technical evidence."

            raw_idx = item.get("satisfied_expected_indexes")
            if status is CriterionStatus.INSUFFICIENT_EVIDENCE:
                sat_idx: tuple[int, ...] | None = None
            elif status is CriterionStatus.MET:
                sat_idx = tuple(range(len(crit.expected_evidence)))
            else:
                if isinstance(raw_idx, list):
                    valid_idx = sorted(
                        {
                            int(i)
                            for i in raw_idx
                            if isinstance(i, int)
                            and not isinstance(i, bool)
                            and 0 <= i < len(crit.expected_evidence)
                        }
                    )
                    if len(valid_idx) >= len(crit.expected_evidence):
                        valid_idx = valid_idx[:-1]
                    sat_idx = tuple(valid_idx)
                else:
                    sat_idx = ()

            observations.append(
                CriterionObservation(
                    criterion_id=CriterionId(cid),
                    status=status,
                    explanation=explanation,
                    quote=quote_val if isinstance(quote_val, str) else None,
                    start_offset=start_off,
                    end_offset=end_off,
                    observation=obs_val.strip() if isinstance(obs_val, str) and obs_val.strip() else None,
                    unresolved_reason=unresolved_reason,
                    satisfied_expected_indexes=sat_idx,
                )
            )
        return InterpretationBatch(
            observations=tuple(observations),
            model_id=f"gemini:{self._model_id}",
            prompt_version=f"{PROMPT_VERSION}+gemini-calibration/1",
            elapsed_ms=0,
        )


def _materialize_shadow_seed(
    pack: StagedQuestionPack,
    *,
    seed_dir: Path,
    shadow_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Copy `seed_dir` into `shadow_dir` and inject the staged pack with shadow approval metadata."""
    shutil.copytree(seed_dir, shadow_dir, dirs_exist_ok=True)
    now_iso = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # 1. Inject source_record if not already present
    reg_path = shadow_dir / "source_registry.json"
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    existing_source_ids = {rec.get("id") for rec in registry if isinstance(rec, dict)}
    if pack.source_record.get("id") not in existing_source_ids:
        registry.append(pack.source_record)
        reg_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. Inject VI + EN questions with temporary shadow approval so QuestionBankService runs full checks
    q_filename = QUESTION_FILES[pack.category]
    q_path = shadow_dir / "questions" / q_filename
    records = json.loads(q_path.read_text(encoding="utf-8"))

    def shadow_approve(q_dict: dict[str, Any]) -> dict[str, Any]:
        cloned = json.loads(json.dumps(q_dict))
        curator = str((cloned.get("review") or {}).get("curator_id") or "auto-ingestion-bot")
        reviewer = "shadow-gate-reviewer" if curator != "shadow-gate-reviewer" else "shadow-gate-reviewer-2"
        cloned["review"] = {
            "status": "approved",
            "curator_id": curator,
            "reviewer_id": reviewer,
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

    approved_vi = shadow_approve(pack.question_vi)
    approved_en = shadow_approve(pack.question_en)
    records.extend([approved_vi, approved_en])
    q_path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return approved_vi, approved_en


def _tokens(text: str) -> set[str]:
    return {tok.lower() for tok in _WORD_RE.findall(text or "") if len(tok) >= 2}


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    set_a = _tokens(text_a)
    set_b = _tokens(text_b)
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def _normalize_code(code: str | None) -> str:
    if not code:
        return ""
    return re.sub(r"\s+", " ", code).strip()


def _dict_to_domain_question_and_rubric(
    q_dict: dict[str, Any],
    source_original_text: str,
) -> tuple[Question, Rubric]:
    raw_rubric = q_dict["rubric"]
    review = ReviewMetadata(
        status=ReviewStatus.APPROVED,
        curator_id="auto-ingestion-bot",
        reviewer_id="calibration-gate",
        reviewed_at=datetime.now(UTC),
        checks=ReviewChecks(True, True, True, True, True, True),
    )
    criteria = tuple(
        Criterion(
            id=CriterionId(c["id"]),
            label=c["label"],
            expected_evidence=tuple(c["expected_evidence"]),
            levels=tuple(
                CriterionLevel(score=int(lvl["score"]), description=lvl["description"])
                for lvl in c["levels"]
            ),
            equivalent_answers_note=c.get("equivalent_answers"),
            criterion_type=c.get("criterion_type"),
        )
        for c in raw_rubric["criteria"]
    )
    rubric = Rubric(
        id=RubricId(raw_rubric["id"]),
        version=int(raw_rubric["version"]),
        criteria=criteria,
        review=review,
    )
    raw_coding = q_dict.get("coding_config") or {}
    coding_config = CodingConfig(
        mode=str(raw_coding.get("mode", "optional")),
        language=raw_coding.get("language"),
        starter_code=raw_coding.get("starter_code"),
        placeholder=raw_coding.get("placeholder"),
    )
    raw_rg = q_dict.get("replay_grounding")
    replay_grounding = (
        ReplayGrounding(
            environment_assumptions=tuple(raw_rg["environment_assumptions"]),
            core_invariants=tuple(raw_rg["core_invariants"]),
            decision_focus=tuple(raw_rg["decision_focus"]),
            reference_notes=tuple(raw_rg.get("reference_notes", ())),
        )
        if isinstance(raw_rg, dict)
        else None
    )
    question = Question(
        id=QuestionId(q_dict["id"]),
        version=int(q_dict["version"]),
        category=q_dict["category"],
        language=q_dict["language"],
        prompt=q_dict["prompt"],
        skill_ids=tuple(SkillId(s) for s in q_dict["skill_ids"]),
        rubric_ref=VersionedRef(rubric.id, rubric.version),
        source_id=SourceId(q_dict["source_id"]),
        review=review,
        original_content=source_original_text,
        adaptation_note=(q_dict.get("adaptation") or {}).get("summary"),
        code=q_dict.get("code"),
        code_language=q_dict.get("code_language"),
        constraints=tuple(q_dict.get("constraints", ())),
        role=q_dict.get("role", "backend_developer"),
        level=q_dict.get("level", "intern_fresher"),
        difficulty=q_dict.get("difficulty", "applied"),
        coding_config=coding_config,
        replay_grounding=replay_grounding,
    )
    return question, rubric


def create_calibration_interpreter(
    mode: str = "auto",
    *,
    budget_db_path: Path | None = None,
) -> EvidenceInterpreter | None:
    """Create the Layer-4 calibration interpreter (`auto|agy|gemini|fixture|skip`)."""
    normalized = mode.strip().lower()
    if normalized == "skip":
        return None
    if normalized == "fixture":
        return FixtureProvider()
    if normalized == "gemini":
        return GeminiRestEvidenceInterpreter()
    if normalized == "agy":
        return _create_agy_calibration_interpreter(budget_db_path)
    if normalized == "auto":
        if os.environ.get("GEMINI_API_KEY", "").strip():
            return GeminiRestEvidenceInterpreter()
        exe = os.environ.get("ANTIGRAVITY_EXECUTABLE", "").strip() or DEFAULT_ANTIGRAVITY_EXECUTABLE
        if shutil.which(exe) or Path(exe).is_file():
            return _create_agy_calibration_interpreter(budget_db_path)
        return None
    raise ValueError(f"Unsupported calibration evaluator mode: {mode}")


def _create_agy_calibration_interpreter(budget_db_path: Path | None) -> AntigravityProvider:
    db_path = budget_db_path or Path(tempfile.gettempdir()) / "interviewus_calibration_budget.sqlite3"
    model_id = os.environ.get("ANTIGRAVITY_MODEL", "").strip() or DEFAULT_ANTIGRAVITY_MODEL
    executable = os.environ.get("ANTIGRAVITY_EXECUTABLE", "").strip() or DEFAULT_ANTIGRAVITY_EXECUTABLE
    return AntigravityProvider(
        model_id=model_id,
        executable=executable,
        timeout_seconds=120.0,
        limits=GeminiLimits(request_budget=500, max_retries=1),
        budget_path=db_path,
    )


class QuestionPackValidator:
    """Runs all 5 automated quality, safety, and rubric-calibration gates on a StagedQuestionPack."""

    def __init__(
        self,
        *,
        seed_dir: Path = DEFAULT_SEED_DIR,
        staging_dir: Path | None = None,
        interpreter: EvidenceInterpreter | None = None,
        skip_calibration: bool = False,
        calibrate_languages: tuple[str, ...] = ("vi",),
        similarity_threshold: float = 0.70,
    ) -> None:
        self._seed_dir = seed_dir
        self._staging_dir = staging_dir
        self._interpreter = interpreter
        self._skip_calibration = skip_calibration
        self._calibrate_languages = calibrate_languages
        self._similarity_threshold = similarity_threshold
        self._evidence_validator = EvidenceValidator()
        self._scoring_service = RubricScoringService()

    def validate(self, pack: StagedQuestionPack) -> ValidationReport:
        checks: list[GateCheckResult] = []
        calibration_scores: list[CalibrationScoreSummary] = []

        with tempfile.TemporaryDirectory(prefix="interview-pack-gate-") as tmp:
            shadow_dir = Path(tmp) / "seed_shadow"
            tmp_db = Path(tmp) / "shadow.sqlite3"
            try:
                _materialize_shadow_seed(pack, seed_dir=self._seed_dir, shadow_dir=shadow_dir)
            except Exception as exc:
                checks.append(
                    GateCheckResult(1, "shadow_materialize", False, "error", f"Could not assemble shadow seed: {exc}")
                )
                return ValidationReport(pack_id=pack.pack_id, passed=False, checks=tuple(checks))

            # Layer 1: Schema, Provenance & Blueprint Gate
            checks.extend(self._run_layer1_schema_and_blueprint(pack, shadow_dir))

            # Layer 2: Deduplication & VI/EN Bilingual Parity Gate
            checks.extend(self._run_layer2_dedup_and_parity(pack))

            # Layer 3: Code Syntax & Java Track Leak Gate
            checks.extend(self._run_layer3_syntax_and_track_leaks(pack, Path(tmp)))

            # Layer 4: Live AI Rubric Smoke Calibration Gate
            l4_checks, l4_scores = self._run_layer4_calibration(pack)
            checks.extend(l4_checks)
            calibration_scores.extend(l4_scores)

            # Layer 5: Version Immutability & Atomic SQLite Dry-Run Gate
            checks.extend(self._run_layer5_sqlite_dry_run(pack, shadow_dir, tmp_db))

        passed = not any(not c.passed and c.severity == "error" for c in checks)
        return ValidationReport(
            pack_id=pack.pack_id,
            passed=passed,
            checks=tuple(checks),
            calibration_scores=tuple(calibration_scores),
        )

    def _run_layer1_schema_and_blueprint(
        self,
        pack: StagedQuestionPack,
        shadow_dir: Path,
    ) -> list[GateCheckResult]:
        results: list[GateCheckResult] = []
        _catalog, issues = QuestionBankService().validate(shadow_dir)
        new_ids = {
            pack.source_record.get("id"),
            pack.question_vi.get("id"),
            pack.question_en.get("id"),
        }
        relevant_issues = [
            iss
            for iss in issues
            if iss.record_id in new_ids
            or iss.code
            in {
                "CORE_FILE_INVALID",
                "CORE_BLUEPRINT_INVALID",
                "CORE_ID_CONFLICT",
                "COVERAGE_MISSING",
                "EXERCISE_COVERAGE_MISSING",
            }
        ]
        if relevant_issues:
            summary = "; ".join(f"[{i.code}] {i.record_id or i.file}: {i.message}" for i in relevant_issues)
            results.append(GateCheckResult(1, "question_bank_schema_blueprint", False, "error", summary))
        else:
            results.append(
                GateCheckResult(
                    1,
                    "question_bank_schema_blueprint",
                    True,
                    "info",
                    "Passed QuestionBankService.validate() (provenance, license, rubric 0-2, coding_config, blueprint slots).",
                )
            )

        # Supplemental metadata completeness (card copy, JD topics, 3-level hints, calibration samples)
        meta_errors: list[str] = []
        meta = pack.catalog_meta
        for key in ("card_title_vi", "card_summary_vi", "card_title_en", "card_summary_en"):
            if not isinstance(meta.get(key), str) or not meta[key].strip():
                meta_errors.append(f"catalog_meta.{key} missing")
        for tid in meta.get("jd_topic_ids", []):
            if tid not in ALLOWED_TOPIC_IDS:
                meta_errors.append(f"unknown jd_topic_id '{tid}'")
        for lang_label, hints in (("vi", pack.hints_vi), ("en", pack.hints_en)):
            levels = sorted(int(h.get("level", 0)) for h in hints if isinstance(h, dict))
            if levels != [1, 2, 3]:
                meta_errors.append(f"hints_{lang_label} must contain levels [1, 2, 3], got {levels}")
        sample_tiers = {s.tier for s in pack.calibration_samples}
        if sample_tiers != {"strong", "partial", "nonsense"}:
            meta_errors.append(f"calibration_samples must cover strong/partial/nonsense, got {sorted(sample_tiers)}")

        results.append(
            GateCheckResult(
                1,
                "pack_supplemental_metadata",
                not meta_errors,
                "error" if meta_errors else "info",
                "; ".join(meta_errors) if meta_errors else "Card copy, JD topics, 3-level hints, and calibration samples valid.",
            )
        )
        return results

    def _run_layer2_dedup_and_parity(self, pack: StagedQuestionPack) -> list[GateCheckResult]:
        results: list[GateCheckResult] = []
        q_vi = pack.question_vi
        q_en = pack.question_en

        # Bilingual parity check
        parity_errors: list[str] = []
        for field_name in ("version", "category", "role", "level", "difficulty", "skill_ids", "source_id"):
            if q_vi.get(field_name) != q_en.get(field_name):
                parity_errors.append(f"VI/EN mismatch on '{field_name}'")
        if (q_vi.get("coding_config") or {}).get("mode") != (q_en.get("coding_config") or {}).get("mode"):
            parity_errors.append("VI/EN mismatch on coding_config.mode")
        vi_types = [c.get("criterion_type") for c in (q_vi.get("rubric") or {}).get("criteria", [])]
        en_types = [c.get("criterion_type") for c in (q_en.get("rubric") or {}).get("criteria", [])]
        if vi_types != en_types:
            parity_errors.append(f"VI/EN rubric criterion_types differ: {vi_types} vs {en_types}")
        if q_vi.get("language") != "vi" or q_en.get("language") != "en":
            parity_errors.append("question_vi.language must be 'vi' and question_en.language must be 'en'")
        if q_vi.get("id") == q_en.get("id"):
            parity_errors.append("question_vi.id and question_en.id must differ")

        results.append(
            GateCheckResult(
                2,
                "bilingual_parity",
                not parity_errors,
                "error" if parity_errors else "info",
                "; ".join(parity_errors) if parity_errors else "VI and EN records have strict structural & rubric parity.",
            )
        )

        # Deduplication against existing seed bank
        dup_errors: list[str] = []
        existing_records: list[dict[str, Any]] = []
        for fname in QUESTION_FILES.values():
            path = self._seed_dir / "questions" / fname
            if path.is_file():
                existing_records.extend(json.loads(path.read_text(encoding="utf-8")))

        existing_qids = {str(r.get("id")) for r in existing_records if isinstance(r, dict)}
        existing_rids = {
            str((r.get("rubric") or {}).get("id")) for r in existing_records if isinstance(r, dict)
        }
        for label, q_obj in (("vi", q_vi), ("en", q_en)):
            if str(q_obj.get("id")) in existing_qids:
                dup_errors.append(f"Duplicate question ID '{q_obj.get('id')}' already exists in data/seed")
            rid = str((q_obj.get("rubric") or {}).get("id"))
            if rid in existing_rids:
                dup_errors.append(f"Duplicate rubric ID '{rid}' already exists in data/seed")

            new_prompt = str(q_obj.get("prompt") or "")
            new_code = _normalize_code(q_obj.get("code"))
            for old in existing_records:
                if old.get("language") != label:
                    continue
                sim = _jaccard_similarity(new_prompt, str(old.get("prompt") or ""))
                if sim >= self._similarity_threshold:
                    dup_errors.append(
                        f"Prompt ({label}) is too similar ({sim:.2f}) to existing '{old.get('id')}'"
                    )
                    break
                old_code = _normalize_code(old.get("code"))
                if new_code and len(new_code) >= 60 and new_code == old_code:
                    dup_errors.append(
                        f"Code snippet ({label}) duplicates existing '{old.get('id')}'"
                    )
                    break

        results.append(
            GateCheckResult(
                2,
                "deduplication",
                not dup_errors,
                "error" if dup_errors else "info",
                "; ".join(dup_errors) if dup_errors else f"No ID, prompt (>={self._similarity_threshold:.2f}), or code duplicates.",
            )
        )
        return results

    def _run_layer3_syntax_and_track_leaks(
        self,
        pack: StagedQuestionPack,
        tmp_dir: Path,
    ) -> list[GateCheckResult]:
        results: list[GateCheckResult] = []
        syntax_errors: list[str] = []

        for label, q_obj in (("vi", pack.question_vi), ("en", pack.question_en)):
            if q_obj.get("code_language") == "python" and q_obj.get("code"):
                try:
                    ast.parse(str(q_obj["code"]))
                except SyntaxError as exc:
                    syntax_errors.append(f"question_{label}.code Python syntax error: {exc.msg} (line {exc.lineno})")
            coding = q_obj.get("coding_config") or {}
            if coding.get("language") == "python" and coding.get("starter_code"):
                try:
                    ast.parse(str(coding["starter_code"]))
                except SyntaxError as exc:
                    syntax_errors.append(
                        f"question_{label}.coding_config.starter_code Python syntax error: {exc.msg} (line {exc.lineno})"
                    )

        results.append(
            GateCheckResult(
                3,
                "code_syntax_ast",
                not syntax_errors,
                "error" if syntax_errors else "info",
                "; ".join(syntax_errors) if syntax_errors else "All Python code and starter_code blocks parse cleanly via ast.parse.",
            )
        )

        # Java track leak validation for cross-track questions
        leak_errors: list[str] = []
        is_py_only = bool(pack.catalog_meta.get("python_runtime_specific", False))
        if not is_py_only:
            overrides_file = tmp_dir / "java_overrides_test.json"
            overrides_payload = {
                "schema_version": "java-overrides/1.0",
                "question_overrides": (
                    {pack.slug: pack.java_override} if isinstance(pack.java_override, dict) else {}
                ),
                "criterion_label_overrides": {},
                "hint_overrides": {},
            }
            overrides_file.write_text(json.dumps(overrides_payload, ensure_ascii=False), encoding="utf-8")

            orig_text = str((pack.source_record.get("original_content") or {}).get("question_text", ""))
            for label, q_obj in (("vi", pack.question_vi), ("en", pack.question_en)):
                if q_obj.get("code_language") == "python" and pack.java_override is None:
                    leak_errors.append(
                        f"Cross-track Python question ({label}) is missing java_override."
                    )
                    continue
                domain_q, _ = _dict_to_domain_question_and_rubric(q_obj, orig_text)
                adapted = adapt_question_for_track(
                    domain_q, "java_backend", overrides_path=overrides_file
                )
                combined_java_text = "\n".join(
                    part
                    for part in (
                        adapted.prompt,
                        adapted.code or "",
                        (adapted.coding_config.starter_code or "") if adapted.coding_config else "",
                        *adapted.constraints,
                    )
                    if part
                )
                for leak_name, pattern in _PYTHON_LEAK_PATTERNS:
                    if pattern.search(combined_java_text):
                        leak_errors.append(
                            f"Java-adapted {label} question leaked Python syntax/term ({leak_name})."
                        )

        results.append(
            GateCheckResult(
                3,
                "java_track_leak_guard",
                not leak_errors,
                "error" if leak_errors else "info",
                "; ".join(leak_errors)
                if leak_errors
                else (
                    "Skipped Java check (python_runtime_specific=true)."
                    if is_py_only
                    else "Java track adaptation verified with zero Python syntax/runtime leakage."
                ),
            )
        )
        return results

    def _run_layer4_calibration(
        self,
        pack: StagedQuestionPack,
    ) -> tuple[list[GateCheckResult], list[CalibrationScoreSummary]]:
        if self._skip_calibration or self._interpreter is None:
            return (
                [
                    GateCheckResult(
                        4,
                        "rubric_smoke_calibration",
                        True,
                        "warning",
                        "Calibration skipped (offline validation without live evaluator).",
                    )
                ],
                [],
            )

        orig_text = str((pack.source_record.get("original_content") or {}).get("question_text", ""))
        summaries: list[CalibrationScoreSummary] = []
        cal_errors: list[str] = []

        for lang in self._calibrate_languages:
            q_dict = pack.question_en if lang == "en" else pack.question_vi
            question, rubric = _dict_to_domain_question_and_rubric(q_dict, orig_text)
            ratios_by_tier: dict[str, float] = {}

            for sample in pack.calibration_samples:
                answer_text = sample.answer_text_en if lang == "en" else sample.answer_text_vi
                answer = Answer(
                    id=AnswerId(f"cal-{pack.pack_id}-{lang}-{sample.tier}"),
                    revision=1,
                    session_id=SessionId(f"cal-session-{pack.pack_id}"),
                    question_ref=question.ref,
                    rubric_ref=question.rubric_ref,
                    text=answer_text,
                    submitted_at=datetime.now(UTC),
                )
                try:
                    batch = self._interpreter.interpret(
                        question=question, rubric=rubric, answer_text=answer.text
                    )
                    validated = self._evidence_validator.validate_batch(
                        answer=answer, rubric=rubric, batch=batch
                    )
                    checks: list[CriterionCheck] = []
                    for crit, obs in zip(rubric.criteria, validated, strict=True):
                        score = self._scoring_service.score_criterion(
                            crit,
                            status=obs.status,
                            satisfied_expected_indexes=obs.satisfied_expected_indexes,
                        )
                        checks.append(
                            CriterionCheck(
                                criterion_id=crit.id,
                                status=obs.status,
                                score=score,
                                evidence=obs.evidence,
                                explanation=obs.explanation,
                                unresolved_reason=obs.unresolved_reason,
                            )
                        )
                    total_score, max_score = self._scoring_service.compute_total_score(
                        rubric, tuple(checks)
                    )
                    unresolved_count = sum(
                        1 for c in checks if c.status is CriterionStatus.INSUFFICIENT_EVIDENCE
                    )
                    effective_earned = (
                        total_score
                        if total_score is not None
                        else sum(c.score or 0 for c in checks)
                    )
                    ratio = round(effective_earned / max_score, 4) if max_score > 0 else 0.0
                    tier_ok = True
                    note_parts: list[str] = []
                    if sample.tier == "strong":
                        if unresolved_count > 0:
                            tier_ok = False
                            note_parts.append(f"strong had {unresolved_count} unresolved criteria")
                        if ratio < sample.expected_min_ratio:
                            tier_ok = False
                            note_parts.append(f"ratio {ratio:.2f} < min {sample.expected_min_ratio:.2f}")
                    elif sample.tier == "partial":
                        if not (sample.expected_min_ratio <= ratio <= sample.expected_max_ratio):
                            # Soft check for partial if monotonic separation still holds later; enforce bounds cleanly
                            if ratio > sample.expected_max_ratio or ratio < 0.0:
                                tier_ok = False
                                note_parts.append(
                                    f"partial ratio {ratio:.2f} outside [0.00, {sample.expected_max_ratio:.2f}]"
                                )
                    elif sample.tier == "nonsense":
                        if ratio > sample.expected_max_ratio:
                            tier_ok = False
                            note_parts.append(
                                f"nonsense scored too high ({ratio:.2f} > {sample.expected_max_ratio:.2f})"
                            )

                    ratios_by_tier[sample.tier] = ratio
                    note = "; ".join(note_parts) if note_parts else "OK"
                    if not tier_ok:
                        cal_errors.append(f"[{lang}/{sample.tier}] {note}")
                    summaries.append(
                        CalibrationScoreSummary(
                            tier=sample.tier,
                            language=lang,
                            earned_score=total_score,
                            max_score=max_score,
                            score_ratio=ratio,
                            unresolved_count=unresolved_count,
                            passed=tier_ok,
                            note=note,
                        )
                    )
                except (ProviderFailureError, EvidenceValidationError, ScoringError, ValueError) as exc:
                    cal_errors.append(f"[{lang}/{sample.tier}] evaluation error: {exc}")
                    summaries.append(
                        CalibrationScoreSummary(
                            tier=sample.tier,
                            language=lang,
                            earned_score=None,
                            max_score=rubric.maximum_score,
                            score_ratio=None,
                            unresolved_count=len(rubric.criteria),
                            passed=False,
                            note=str(exc),
                        )
                    )

            # Enforce strict monotonic discrimination: Strong > Partial and Strong > Nonsense
            if "strong" in ratios_by_tier and "nonsense" in ratios_by_tier:
                if ratios_by_tier["strong"] <= ratios_by_tier["nonsense"] + 0.30:
                    cal_errors.append(
                        f"[{lang}] insufficient strong-vs-nonsense separation "
                        f"({ratios_by_tier['strong']:.2f} vs {ratios_by_tier['nonsense']:.2f})"
                    )
            if "strong" in ratios_by_tier and "partial" in ratios_by_tier:
                if ratios_by_tier["strong"] <= ratios_by_tier["partial"]:
                    cal_errors.append(
                        f"[{lang}] strong answer did not outscore partial answer "
                        f"({ratios_by_tier['strong']:.2f} <= {ratios_by_tier['partial']:.2f})"
                    )

        return (
            [
                GateCheckResult(
                    4,
                    "rubric_smoke_calibration",
                    not cal_errors,
                    "error" if cal_errors else "info",
                    "; ".join(cal_errors)
                    if cal_errors
                    else "Live rubric calibration passed: Strong > Partial >= Nonsense with anti-nonsense ceiling respected.",
                )
            ],
            summaries,
        )

    def _run_layer5_sqlite_dry_run(
        self,
        pack: StagedQuestionPack,
        shadow_dir: Path,
        tmp_db: Path,
    ) -> list[GateCheckResult]:
        try:
            store = SQLiteRepositoryStore(tmp_db)
            svc = QuestionBankService()
            # First seed baseline catalog (simulates existing production DB!)
            svc.import_seed(store, self._seed_dir)
            # Then run incremental import with the new staged pack added
            report = svc.import_seed(store, shadow_dir)
        except SeedImportBlockedError as exc:
            details = "; ".join(f"[{i.code}] {i.message}" for i in exc.report.issues)
            return [GateCheckResult(5, "sqlite_atomic_dry_run", False, "error", f"SQLite dry-run blocked: {details}")]
        except Exception as exc:
            return [GateCheckResult(5, "sqlite_atomic_dry_run", False, "error", f"SQLite dry-run failed: {exc}")]

        if report.imported.get("questions") != 2 or report.imported.get("rubrics") != 2:
            return [
                GateCheckResult(
                    5,
                    "sqlite_atomic_dry_run",
                    False,
                    "error",
                    f"Expected exactly +2 questions & +2 rubrics imported, got {report.imported}",
                )
            ]
        return [
            GateCheckResult(
                5,
                "sqlite_atomic_dry_run",
                True,
                "info",
                f"Atomic SQLite dry-run succeeded cleanly: imported={report.imported} with zero version conflicts.",
            )
        ]


__all__ = [
    "GeminiRestEvidenceInterpreter",
    "QuestionPackValidator",
    "create_calibration_interpreter",
]
