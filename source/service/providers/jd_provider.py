"""Prompt-injection-safe JD Preparation Advisor (`AntigravityJDPrepAdvisor` & `FixtureJDPrepAdvisor`)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Callable, Protocol, runtime_checkable
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from source.Model.job_posting import (
    JDAIEnrichment,
    JDAITopicGuidance,
    JDSectionKind,
    JDTopicEvidenceSpan,
    JDTopicExtraction,
    JDWorkflowItem,
    JobPosting,
    RequirementTier,
)
from source.Model.repositories.interfaces import RepositoryError, RequestBudgetRepository
from source.Model.repositories.request_budget import RequestBudget
from source.config import GeminiLimits
from source.service.jd_preprocessor import PreprocessedJD
from source.service.jd_taxonomy import ALLOWED_TOPIC_IDS, MAX_SPANS_PER_TOPIC, TOPIC_SPECS_BY_ID
from source.service.prompts.jd_prompt import JD_PREP_PROMPT_VERSION, JDPrepPromptBuilder
from source.service.providers.antigravity_provider import (
    AntigravityProvider,
    AntigravityProviderError,
    DEFAULT_ANTIGRAVITY_EXECUTABLE,
    DEFAULT_ANTIGRAVITY_MODEL,
    DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
)
from source.service.providers.interfaces import ProviderErrorKind

FIXTURE_DEMO_MODE_LABEL = "Dữ liệu minh họa"
_MODEL_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
_ARROW_REPLACE_RE = re.compile(r"\s*(?:\u2192|->|=>)\s*")


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class JDWorkflowItemResponseDTO(_StrictModel):
    task_title: str = Field(min_length=1)
    evidence_quote: str = Field(min_length=1)
    start_offset: int | None = Field(default=None, ge=0)
    end_offset: int | None = Field(default=None, ge=0)
    related_topic_ids: list[str] = Field(default_factory=list)
    interview_angle: str = Field(default="")


class JDSemanticTopicMatchDTO(_StrictModel):
    topic_id: str = Field(min_length=1)
    requirement_tier: str = Field(default="must_have")
    evidence_quote: str = Field(min_length=1)
    start_offset: int | None = Field(default=None, ge=0)
    end_offset: int | None = Field(default=None, ge=0)


class JDAITopicGuidanceResponseDTO(_StrictModel):
    topic_id: str = Field(min_length=1)
    role_usage_in_jd: str = Field(min_length=1)
    evidence_quote: str | None = None
    start_offset: int | None = Field(default=None, ge=0)
    end_offset: int | None = Field(default=None, ge=0)
    subtopics_to_review: list[str] = Field(default_factory=list)
    likely_interview_angles: list[str] = Field(default_factory=list)
    practical_mini_task: str | None = None


class AntigravityJDPrepResponseDTO(_StrictModel):
    """Structured JSON schema passed via `--json-schema` to `agy` (no prefixItems/const)."""

    role_summary: str = Field(min_length=1)
    seniority_note: str | None = None
    workflows: list[JDWorkflowItemResponseDTO] = Field(default_factory=list)
    semantic_topics: list[JDSemanticTopicMatchDTO] = Field(default_factory=list)
    topic_guidance: list[JDAITopicGuidanceResponseDTO] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class JDAdvisorResult:
    """Verified AI enrichment paired with topic extractions (including verified semantic matches)."""

    enrichment: JDAIEnrichment
    topic_extractions: tuple[JDTopicExtraction, ...]


@runtime_checkable
class JDPrepAdvisor(Protocol):
    """Protocol implemented by `AntigravityJDPrepAdvisor` and `FixtureJDPrepAdvisor`."""

    def advise(
        self,
        *,
        posting: JobPosting,
        preprocessed: PreprocessedJD,
        topic_extractions: tuple[JDTopicExtraction, ...],
        preferred_language: str = "vi",
    ) -> JDAdvisorResult: ...


def sanitize_vietnamese_prose(text: str | None, *, language: str = "vi") -> str:
    """Remove forbidden arrow glyphs (U+2192, `->`) and normalize whitespace."""
    if not text:
        return ""
    replacement = " leading to " if language == "en" else " dẫn tới "
    cleaned = _ARROW_REPLACE_RE.sub(replacement, text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def resolve_verbatim_jd_quote(
    quote: str | None,
    start_offset: int | None,
    end_offset: int | None,
    raw_text: str,
) -> tuple[str, int, int] | None:
    """Verify `quote` is an exact verbatim substring of `raw_text`, returning `(quote, start, end)` or `None`."""
    if not quote or not isinstance(quote, str):
        return None
    if (
        start_offset is not None
        and end_offset is not None
        and 0 <= start_offset < end_offset <= len(raw_text)
        and raw_text[start_offset:end_offset] == quote
    ):
        return (quote, start_offset, end_offset)

    candidates: list[tuple[int, int]] = []
    pos = raw_text.find(quote)
    while pos != -1:
        candidates.append((pos, pos + len(quote)))
        pos = raw_text.find(quote, pos + 1)

    if not candidates:
        trimmed = quote.strip()
        if not trimmed:
            return None
        pos = raw_text.find(trimmed)
        while pos != -1:
            candidates.append((pos, pos + len(trimmed)))
            pos = raw_text.find(trimmed, pos + 1)
        if not candidates:
            return None
        quote = trimmed

    if len(candidates) == 1:
        s, e = candidates[0]
        return (raw_text[s:e], s, e)

    if start_offset is not None:
        closest = min(candidates, key=lambda pair: abs(pair[0] - start_offset))
        return (raw_text[closest[0] : closest[1]], closest[0], closest[1])

    first_s, first_e = candidates[0]
    return (raw_text[first_s:first_e], first_s, first_e)


def verify_and_anchor_jd_advice(
    raw_dto: AntigravityJDPrepResponseDTO,
    *,
    posting: JobPosting,
    preprocessed: PreprocessedJD,
    topic_extractions: tuple[JDTopicExtraction, ...],
    model_id: str,
    prompt_version: str,
    demo_mode_label: str | None = None,
    language: str = "vi",
) -> JDAdvisorResult:
    """Post-verify LLM output: drop invalid quotes, boilerplate quotes, and unknown `topic_id`s."""
    is_en = language == "en"
    raw_text = posting.raw_text
    extractions_by_id: dict[str, JDTopicExtraction] = {
        ext.topic_id: ext for ext in topic_extractions if ext.topic_id in ALLOWED_TOPIC_IDS
    }

    # 1. Verify semantic topic additions (must be in ALLOWED_TOPIC_IDS, in_scope, and verbatim in non-boilerplate JD).
    for sem in raw_dto.semantic_topics:
        tid = sem.topic_id.strip()
        if tid not in ALLOWED_TOPIC_IDS:
            continue
        spec = TOPIC_SPECS_BY_ID[tid]
        if spec.highlight_kind != "in_scope":
            continue
        resolved = resolve_verbatim_jd_quote(
            sem.evidence_quote,
            sem.start_offset,
            sem.end_offset,
            raw_text,
        )
        if resolved is None:
            continue
        q_str, s_off, e_off = resolved
        sec_kind = preprocessed.section_for_offset(s_off)
        if sec_kind is JDSectionKind.BOILERPLATE_OR_BENEFITS:
            continue
        new_span = JDTopicEvidenceSpan(
            quote=q_str,
            start_offset=s_off,
            end_offset=e_off,
            matched_term=spec.label_vi,
            section_kind=sec_kind,
            source_kind="llm_verified_quote",
        )
        existing = extractions_by_id.get(tid)
        if existing is None:
            tier_val = sem.requirement_tier.strip().lower()
            tier = (
                RequirementTier.NICE_TO_HAVE
                if (tier_val == "nice_to_have" or sec_kind is JDSectionKind.NICE_TO_HAVE)
                else RequirementTier.MUST_HAVE
            )
            extractions_by_id[tid] = JDTopicExtraction(
                topic_id=tid,
                requirement_tier=tier,
                evidence_spans=(new_span,),
            )
        elif len(existing.evidence_spans) < MAX_SPANS_PER_TOPIC and all(
            e_off <= sp.start_offset or s_off >= sp.end_offset
            for sp in existing.evidence_spans
        ):
            merged_spans = tuple(
                sorted((*existing.evidence_spans, new_span), key=lambda sp: (sp.start_offset, sp.end_offset))
            )
            extractions_by_id[tid] = JDTopicExtraction(
                topic_id=existing.topic_id,
                requirement_tier=existing.requirement_tier,
                evidence_spans=merged_spans,
            )

    valid_in_scope_ids: set[str] = {
        tid
        for tid in extractions_by_id
        if TOPIC_SPECS_BY_ID[tid].highlight_kind == "in_scope"
    }

    # 2. Verify engineering workflows: every workflow requires an exact verbatim quote in `raw_text`.
    verified_workflows: list[JDWorkflowItem] = []
    seen_wf_spans: set[tuple[int, int]] = set()
    for wf in raw_dto.workflows[:5]:
        resolved = resolve_verbatim_jd_quote(
            wf.evidence_quote,
            wf.start_offset,
            wf.end_offset,
            raw_text,
        )
        if resolved is None:
            continue
        q_str, s_off, e_off = resolved
        if (s_off, e_off) in seen_wf_spans:
            continue
        if preprocessed.section_for_offset(s_off) is JDSectionKind.BOILERPLATE_OR_BENEFITS:
            continue
        title_clean = sanitize_vietnamese_prose(wf.task_title, language=language)
        if not title_clean:
            continue
        seen_wf_spans.add((s_off, e_off))
        rel_ids = tuple(
            dict.fromkeys(
                tid.strip()
                for tid in wf.related_topic_ids
                if tid.strip() in ALLOWED_TOPIC_IDS
                and TOPIC_SPECS_BY_ID[tid.strip()].highlight_kind == "in_scope"
            )
        )
        verified_workflows.append(
            JDWorkflowItem(
                task_title=title_clean,
                evidence_quote=q_str,
                start_offset=s_off,
                end_offset=e_off,
                related_topic_ids=rel_ids,
                interview_angle=sanitize_vietnamese_prose(wf.interview_angle, language=language),
            )
        )

    # 3. Verify per-topic guidance: drop unknown topic_ids, topics absent from this JD, and invalid quotes!
    verified_guidance: list[JDAITopicGuidance] = []
    seen_guidance_topics: set[str] = set()
    for tg in raw_dto.topic_guidance:
        tid = tg.topic_id.strip()
        if tid not in valid_in_scope_ids or tid in seen_guidance_topics:
            continue
        q_val: str | None = None
        s_val: int | None = None
        e_val: int | None = None
        if tg.evidence_quote is not None and tg.evidence_quote.strip():
            resolved_tg = resolve_verbatim_jd_quote(
                tg.evidence_quote,
                tg.start_offset,
                tg.end_offset,
                raw_text,
            )
            if resolved_tg is None:
                # Explicitly drop items whose claimed evidence_quote does not exist verbatim in raw_text!
                continue
            q_val, s_val, e_val = resolved_tg
            if preprocessed.section_for_offset(s_val) is JDSectionKind.BOILERPLATE_OR_BENEFITS:
                continue

        role_usage = sanitize_vietnamese_prose(tg.role_usage_in_jd, language=language)
        if not role_usage:
            continue
        subtopics = tuple(
            cleaned
            for item in tg.subtopics_to_review[:4]
            if (cleaned := sanitize_vietnamese_prose(item, language=language))
        )
        angles = tuple(
            cleaned
            for item in tg.likely_interview_angles[:3]
            if (cleaned := sanitize_vietnamese_prose(item, language=language))
        )
        mini_task = sanitize_vietnamese_prose(tg.practical_mini_task, language=language) or None
        seen_guidance_topics.add(tid)
        verified_guidance.append(
            JDAITopicGuidance(
                topic_id=tid,
                role_usage_in_jd=role_usage,
                subtopics_to_review=subtopics,
                likely_interview_angles=angles,
                practical_mini_task=mini_task,
                evidence_quote=q_val,
                start_offset=s_val,
                end_offset=e_val,
            )
        )

    role_summary = sanitize_vietnamese_prose(raw_dto.role_summary, language=language)
    if not role_summary:
        role_summary = (
            "Backend engineering role aligned with the technical requirements extracted from this job description."
            if is_en
            else "Vị trí phát triển hệ thống Backend theo các yêu cầu kỹ thuật được trích xuất từ mô tả công việc."
        )
    seniority_note = sanitize_vietnamese_prose(raw_dto.seniority_note, language=language) or None

    enrichment = JDAIEnrichment(
        role_summary=role_summary,
        seniority_note=seniority_note,
        workflows=tuple(verified_workflows),
        topic_guidance=tuple(verified_guidance),
        prompt_version=prompt_version,
        model_id=model_id,
        demo_mode_label=demo_mode_label,
        generated_at=datetime.now(UTC),
    )
    ordered_extractions = tuple(extractions_by_id.values())
    return JDAdvisorResult(enrichment=enrichment, topic_extractions=ordered_extractions)


class AntigravityJDPrepAdvisor:
    """Runs 1 isolated `agy` CLI call per JD sharing `RequestBudget` with post-LLM quote verification."""

    provider_name = "antigravity"

    def __init__(
        self,
        *,
        limits: GeminiLimits = GeminiLimits(response_bytes=MAX_RESPONSE_BYTES),
        budget_path: Path | None = None,
        budget: RequestBudgetRepository | None = None,
        model_id: str = DEFAULT_ANTIGRAVITY_MODEL,
        timeout_seconds: float = DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS,
        executable: str = DEFAULT_ANTIGRAVITY_EXECUTABLE,
        prompt_builder: JDPrepPromptBuilder | None = None,
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    ) -> None:
        cleaned_model = model_id.strip()
        cleaned_exec = executable.strip()
        if not _MODEL_NAME_PATTERN.fullmatch(cleaned_model):
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "ANTIGRAVITY_MODEL must be a valid model slug from 'agy models'.",
                retryable=False,
            )
        if isinstance(timeout_seconds, bool) or not (1.0 <= float(timeout_seconds) <= 300.0):
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "ANTIGRAVITY_TIMEOUT_SECONDS must be between 1 and 300 seconds.",
                retryable=False,
            )
        if not cleaned_exec or "\0" in cleaned_exec:
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "ANTIGRAVITY_EXECUTABLE must be a valid executable name or path.",
                retryable=False,
            )
        self.limits = limits
        self._budget: RequestBudgetRepository = (
            budget if budget is not None else RequestBudget(limits.request_budget, budget_path)
        )
        self.model_id = cleaned_model
        self.timeout_seconds = float(timeout_seconds)
        self.executable = cleaned_exec
        self._prompt_builder = prompt_builder or JDPrepPromptBuilder()
        self.prompt_version = f"{self._prompt_builder.version}+antigravity/1"
        self._runner = runner or self._bounded_runner

    @classmethod
    def from_settings(
        cls,
        settings: Any,
        *,
        runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    ) -> AntigravityJDPrepAdvisor:
        if str(settings.provider) != "antigravity":
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "AntigravityJDPrepAdvisor requires EVALUATION_PROVIDER=antigravity in Settings.",
                retryable=False,
            )
        return cls(
            limits=settings.gemini_limits,
            budget_path=settings.database_path,
            model_id=settings.antigravity_model or DEFAULT_ANTIGRAVITY_MODEL,
            timeout_seconds=settings.antigravity_timeout_seconds,
            executable=settings.antigravity_executable or DEFAULT_ANTIGRAVITY_EXECUTABLE,
            runner=runner,
        )

    def executable_path(self) -> str | None:
        resolved = shutil.which(self.executable)
        if resolved is not None and os.name == "nt" and not resolved.lower().endswith(".exe"):
            return None
        return resolved

    @classmethod
    def response_schema(cls) -> dict[str, Any]:
        return AntigravityJDPrepResponseDTO.model_json_schema()

    def build_prompt(
        self,
        *,
        posting: JobPosting,
        preprocessed: PreprocessedJD,
        topic_extractions: tuple[JDTopicExtraction, ...],
    ) -> str:
        user_json = self._prompt_builder.build_user_data_json(
            posting=posting,
            metadata=preprocessed.metadata,
            topic_extractions=topic_extractions,
        )
        prompt = (
            f"{self._prompt_builder.system_instruction()}\n"
            "Submit the JD preparation guidance using the finish structured-output tool only. "
            "Do not use command, file, workspace, web, or MCP tools.\n"
            f"{user_json}"
        )
        if len(prompt.encode("utf-8")) > MAX_REQUEST_BYTES:
            raise AntigravityProviderError(
                ProviderErrorKind.INPUT_LIMIT,
                "Antigravity JD request payload exceeds the 250 KB safety limit.",
                retryable=False,
            )
        return prompt

    def build_command(self, executable: str) -> list[str]:
        timeout_arg = (
            int(self.timeout_seconds) if self.timeout_seconds.is_integer() else self.timeout_seconds
        )
        return [
            executable,
            "--settings",
            json.dumps(AntigravityProvider.session_settings()),
            "--model",
            self.model_id,
            "--disable-slash-commands",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--json-schema",
            json.dumps(self.response_schema(), ensure_ascii=False),
            "--print-timeout",
            f"{timeout_arg}s",
        ]

    @classmethod
    def parse_response(
        cls,
        *,
        returncode: int,
        stdout: str,
        stderr: str,
    ) -> AntigravityJDPrepResponseDTO:
        if len(stdout.encode("utf-8")) > MAX_RESPONSE_BYTES:
            raise AntigravityProviderError(
                ProviderErrorKind.INVALID_OUTPUT,
                "Antigravity JD response exceeded the 2 MB safety limit.",
                retryable=False,
            )
        events: list[dict[str, Any]] = []
        malformed = False
        for line in stdout.splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                malformed = True
                continue
            if not isinstance(event, dict):
                malformed = True
                continue
            events.append(event)

        results: list[dict[str, Any]] = []
        for event in events:
            if event.get("event") == "result":
                raw_res = event.get("result")
                if isinstance(raw_res, dict):
                    results.append(raw_res)
                else:
                    malformed = True

        for event in events:
            step = event.get("step_update", {})
            if not isinstance(step, dict):
                malformed = True
                continue
            if step.get("step_type") == "tool" and step.get("tool_name") != "finish":
                raise AntigravityProviderError(
                    ProviderErrorKind.INVALID_OUTPUT,
                    "Antigravity attempted a non-finish tool call during JD analysis.",
                    retryable=True,
                )

        has_runtime_error = any(line.startswith("AGY_ERROR:") for line in stderr.splitlines())
        if (
            has_runtime_error
            or returncode != 0
            or len(results) != 1
            or results[0].get("status") != "SUCCESS"
        ):
            AntigravityProvider._raise_provider_failure(stderr, results)
        if malformed:
            raise AntigravityProviderError(
                ProviderErrorKind.INVALID_OUTPUT,
                "Antigravity CLI emitted malformed NDJSON lines alongside JD result.",
                retryable=True,
            )

        try:
            res_payload = results[0]
            content = res_payload.get("structured_output")
            if content is None:
                content = res_payload["response"]
            if isinstance(content, str):
                content = json.loads(content)
            return AntigravityJDPrepResponseDTO.model_validate(content)
        except (ValueError, KeyError, TypeError, ValidationError) as error:
            detail = "invalid JD JSON envelope"
            if isinstance(error, ValidationError):
                first = error.errors(include_input=False)[0]
                loc = ".".join(str(p) for p in first["loc"])
                detail = f"{loc or 'root'} ({first['type']})"
            raise AntigravityProviderError(
                ProviderErrorKind.INVALID_OUTPUT,
                f"Invalid JD preparation JSON: {detail}; deterministic JD record is preserved.",
                retryable=True,
            ) from None

    def _bounded_runner(
        self,
        command: list[str],
        *,
        input: str,
        timeout: float,
        cwd: str,
        env: dict[str, str],
        creationflags: int,
        encoding: str,
        **options: Any,
    ) -> subprocess.CompletedProcess[str]:
        from threading import Event, Thread

        exceeded = Event()
        buffers = [bytearray(), bytearray()]
        with tempfile.TemporaryFile() as source:
            source.write(input.encode(encoding))
            source.seek(0)
            with subprocess.Popen(
                command,
                stdin=source,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env,
                creationflags=creationflags,
                bufsize=0,
            ) as process:
                def drain(pipe: Any, buffer: bytearray) -> None:
                    with pipe:
                        while True:
                            remaining = self.limits.response_bytes - len(buffer)
                            chunk = pipe.read(min(65536, remaining + 1))
                            if len(chunk) > remaining:
                                exceeded.set()
                                process.kill()
                                return
                            if not chunk:
                                return
                            buffer.extend(chunk)

                readers = [
                    Thread(target=drain, args=(pipe, buffer), daemon=True)
                    for pipe, buffer in zip((process.stdout, process.stderr), buffers)
                ]
                for reader in readers:
                    reader.start()
                deadline = time.monotonic() + timeout
                try:
                    process.wait(timeout=timeout)
                    for reader in readers:
                        reader.join(max(0, deadline - time.monotonic()))
                        if reader.is_alive():
                            raise subprocess.TimeoutExpired(command, timeout)
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                if exceeded.is_set():
                    raise AntigravityProviderError(
                        ProviderErrorKind.INVALID_OUTPUT,
                        "Antigravity JD output exceeds byte limit.",
                    )
                return subprocess.CompletedProcess(
                    command,
                    process.returncode,
                    buffers[0].decode(encoding),
                    buffers[1].decode(encoding),
                )

    def advise(
        self,
        *,
        posting: JobPosting,
        preprocessed: PreprocessedJD,
        topic_extractions: tuple[JDTopicExtraction, ...],
        preferred_language: str = "vi",
    ) -> JDAdvisorResult:
        """Execute 1 isolated `agy` CLI call per JD and post-verify every quote and topic_id."""
        executable = self.executable_path()
        if executable is None:
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "Antigravity CLI (`agy`) is unavailable; install it and sign in.",
                retryable=False,
            )
        prompt = self.build_prompt(
            posting=posting,
            preprocessed=preprocessed,
            topic_extractions=topic_extractions,
        )
        stdin_ndjson = (
            json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"
        )
        if len(stdin_ndjson.encode("utf-8")) > self.limits.input_bytes:
            raise AntigravityProviderError(
                ProviderErrorKind.INPUT_LIMIT,
                "JD request exceeds byte limit.",
                retryable=False,
            )

        try:
            reserved = self._budget.reserve()
        except RepositoryError:
            raise AntigravityProviderError(
                ProviderErrorKind.CONFIG,
                "Cannot reserve shared request budget for JD analysis.",
                retryable=False,
            ) from None
        if not reserved:
            raise AntigravityProviderError(
                ProviderErrorKind.QUOTA,
                "Configured request budget exhausted; deterministic JD extraction is preserved.",
                retryable=True,
            )

        command = self.build_command(executable)
        request_id = uuid4().hex
        tick = time.perf_counter()
        outcome = "OK"
        try:
            try:
                with tempfile.TemporaryDirectory(prefix="interview-jd-antigravity-") as workdir:
                    proc = self._runner(
                        command,
                        input=stdin_ndjson,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        timeout=self.timeout_seconds + 10.0,
                        cwd=workdir,
                        env=AntigravityProvider.subscription_environment(),
                        shell=False,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
            except subprocess.TimeoutExpired:
                raise AntigravityProviderError(
                    ProviderErrorKind.TIMEOUT,
                    "Antigravity CLI timed out during JD enrichment; saved JD record is preserved.",
                    retryable=True,
                ) from None
            except (OSError, UnicodeError):
                raise AntigravityProviderError(
                    ProviderErrorKind.CONFIG,
                    "Failed to launch Antigravity CLI (`agy`) for JD enrichment.",
                    retryable=False,
                ) from None

            parsed = self.parse_response(
                returncode=proc.returncode,
                stdout=proc.stdout,
                stderr=proc.stderr,
            )
            return verify_and_anchor_jd_advice(
                parsed,
                posting=posting,
                preprocessed=preprocessed,
                topic_extractions=topic_extractions,
                model_id=self.model_id,
                prompt_version=self.prompt_version,
                demo_mode_label=None,
                language="en" if preferred_language == "en" else "vi",
            )
        except AntigravityProviderError as error:
            outcome = error.code
            raise
        finally:
            logging.getLogger(__name__).info(
                "agy_jd request_id=%s elapsed_ms=%d outcome=%s",
                request_id,
                (time.perf_counter() - tick) * 1000,
                outcome,
            )


class FixtureJDPrepAdvisor:
    """Offline deterministic JD preparation advisor used ONLY when `ProviderMode.FIXTURE`."""

    provider_name = "fixture"
    model_id = "fixture-jd-advisor/v1"
    prompt_version = f"{JD_PREP_PROMPT_VERSION}+fixture/1"
    demo_mode_label = FIXTURE_DEMO_MODE_LABEL

    def advise(
        self,
        *,
        posting: JobPosting,
        preprocessed: PreprocessedJD,
        topic_extractions: tuple[JDTopicExtraction, ...],
        preferred_language: str = "vi",
    ) -> JDAdvisorResult:
        is_en = preferred_language == "en"
        meta = preprocessed.metadata
        role_title = posting.title or meta.inferred_title or "Backend Developer"
        stack_label = "Java Backend" if meta.primary_stack == "java" else "Python Backend"

        in_scope_extractions = [
            ext
            for ext in topic_extractions
            if ext.topic_id in TOPIC_SPECS_BY_ID
            and TOPIC_SPECS_BY_ID[ext.topic_id].highlight_kind == "in_scope"
        ]
        top_labels = [
            (
                TOPIC_SPECS_BY_ID[ext.topic_id].label_en
                if is_en
                else TOPIC_SPECS_BY_ID[ext.topic_id].label_vi
            )
            for ext in in_scope_extractions[:3]
        ]
        if is_en:
            if top_labels:
                role_summary = (
                    f"{role_title} ({stack_label}) role focusing on {', '.join(top_labels)} "
                    f"to build reliable services and preserve data integrity."
                )
            else:
                role_summary = (
                    f"{role_title} ({stack_label}) role requiring solid server-side programming and data handling fundamentals."
                )
            seniority_map = {
                "intern": "Intern level: focuses on core language semantics, accurate SQL queries, and boundary-case testing.",
                "fresher": "Fresher level: expects end-to-end API implementation, database transaction control, and clear trade-off reasoning.",
                "intern_fresher": "Intern / Fresher level: evaluates foundational problem solving, data invariant protection, and independent code review.",
                "junior": "Junior level: expects solid concurrency handling, N+1 query optimization, and proactive automated testing.",
                "mid_senior": "This JD targets experience above entry level; prepare thoroughly for high-concurrency locking, query plans, and incident recovery.",
            }
        else:
            if top_labels:
                role_summary = (
                    f"Vị trí {role_title} ({stack_label}) tập trung vào {', '.join(top_labels)} "
                    f"để xây dựng dịch vụ ổn định và đảm bảo tính đúng đắn dữ liệu."
                )
            else:
                role_summary = (
                    f"Vị trí {role_title} ({stack_label}) yêu cầu nền tảng lập trình và xử lý dữ liệu phía máy chủ."
                )
            seniority_map = {
                "intern": "Cấp độ Thực tập sinh (Intern): ưu tiên nắm chắc cơ chế ngôn ngữ, truy vấn SQL đúng đắn và kiểm thử ca biên.",
                "fresher": "Cấp độ Fresher: kỳ vọng tự triển khai được API hoàn chỉnh, kiểm soát giao dịch CSDL và giải thích rõ đánh đổi kỹ thuật.",
                "intern_fresher": "Cấp độ Intern / Fresher: đánh giá trọng tâm vào tư duy nền tảng, bảo vệ bất biến dữ liệu và kiểm chứng mã độc lập.",
                "junior": "Cấp độ Junior: kỳ vọng xử lý tốt tranh chấp đồng thời, tối ưu truy vấn N+1 và chủ động viết kiểm thử tự động.",
                "mid_senior": "JD yêu cầu kinh nghiệm thực chiến cao hơn mức đầu vào; nên chuẩn bị kỹ các tình huống chịu tải, khóa dòng và xử lý sự cố.",
            }
        seniority_note = seniority_map.get(meta.detected_seniority)

        # Build workflows grounded in actual verbatim lines from responsibilities / must_have sections.
        workflows: list[JDWorkflowItemResponseDTO] = []
        for line_match in re.finditer(r"[^\r\n]+", posting.raw_text):
            l_start, l_end = line_match.span()
            sec_kind = preprocessed.section_for_offset(l_start)
            if sec_kind not in {JDSectionKind.RESPONSIBILITIES, JDSectionKind.MUST_HAVE}:
                continue
            line_quote = posting.raw_text[l_start:l_end].strip()
            if len(line_quote) < 18 or line_quote.endswith(":"):
                continue
            exact_pos = posting.raw_text.find(line_quote, l_start, l_end + 1)
            if exact_pos == -1:
                continue
            related_ids = [
                ext.topic_id
                for ext in in_scope_extractions
                if any(
                    not (sp.end_offset <= exact_pos or sp.start_offset >= exact_pos + len(line_quote))
                    for sp in ext.evidence_spans
                )
            ]
            if not related_ids:
                continue
            primary_spec = TOPIC_SPECS_BY_ID[related_ids[0]]
            if is_en:
                angle_pool = primary_spec.default_interview_angles_en or primary_spec.default_interview_angles
                angle = (
                    angle_pool[0]
                    if angle_pool
                    else "Explain how you handle boundary conditions and verify correctness for this requirement."
                )
                wf_title = f"Deliver {primary_spec.label_en} requirements"
            else:
                angle = (
                    primary_spec.default_interview_angles[0]
                    if primary_spec.default_interview_angles
                    else "Giải thích cách xử lý trường hợp biên và kiểm chứng tính đúng đắn cho yêu cầu này."
                )
                wf_title = f"Thực hiện yêu cầu {primary_spec.label_vi}"
            workflows.append(
                JDWorkflowItemResponseDTO(
                    task_title=wf_title,
                    evidence_quote=line_quote,
                    start_offset=exact_pos,
                    end_offset=exact_pos + len(line_quote),
                    related_topic_ids=related_ids[:3],
                    interview_angle=angle,
                )
            )
            if len(workflows) >= 3:
                break

        guidance_dtos: list[JDAITopicGuidanceResponseDTO] = []
        for ext in in_scope_extractions:
            spec = TOPIC_SPECS_BY_ID[ext.topic_id]
            lead_span = ext.evidence_spans[0]
            if is_en:
                tier_text = (
                    "a core requirement"
                    if ext.requirement_tier is RequirementTier.MUST_HAVE
                    else "a nice-to-have bonus"
                )
                role_desc = spec.default_role_usage_en or spec.default_role_usage
                role_usage_str = f"JD cites '{lead_span.quote}' as {tier_text}: {role_desc}"
                subtopics_list = list(spec.default_subtopics_to_review_en or spec.default_subtopics_to_review)
                angles_list = list(spec.default_interview_angles_en or spec.default_interview_angles)
                mini_task_val = spec.default_mini_task_en or spec.default_mini_task
            else:
                tier_text = "yêu cầu bắt buộc" if ext.requirement_tier is RequirementTier.MUST_HAVE else "điểm cộng ưu tiên"
                role_usage_str = f"JD nêu '{lead_span.quote}' như {tier_text}: {spec.default_role_usage}"
                subtopics_list = list(spec.default_subtopics_to_review)
                angles_list = list(spec.default_interview_angles)
                mini_task_val = spec.default_mini_task
            guidance_dtos.append(
                JDAITopicGuidanceResponseDTO(
                    topic_id=ext.topic_id,
                    role_usage_in_jd=role_usage_str,
                    evidence_quote=lead_span.quote,
                    start_offset=lead_span.start_offset,
                    end_offset=lead_span.end_offset,
                    subtopics_to_review=subtopics_list,
                    likely_interview_angles=angles_list,
                    practical_mini_task=mini_task_val,
                )
            )

        raw_dto = AntigravityJDPrepResponseDTO(
            role_summary=role_summary,
            seniority_note=seniority_note,
            workflows=workflows,
            semantic_topics=[],
            topic_guidance=guidance_dtos,
        )
        return verify_and_anchor_jd_advice(
            raw_dto,
            posting=posting,
            preprocessed=preprocessed,
            topic_extractions=topic_extractions,
            model_id=self.model_id,
            prompt_version=self.prompt_version,
            demo_mode_label=self.demo_mode_label,
            language="en" if is_en else "vi",
        )


__all__ = [
    "AntigravityJDPrepAdvisor",
    "AntigravityJDPrepResponseDTO",
    "FIXTURE_DEMO_MODE_LABEL",
    "FixtureJDPrepAdvisor",
    "JDAITopicGuidanceResponseDTO",
    "JDAdvisorResult",
    "JDPrepAdvisor",
    "JDSemanticTopicMatchDTO",
    "JDWorkflowItemResponseDTO",
    "resolve_verbatim_jd_quote",
    "sanitize_vietnamese_prose",
    "verify_and_anchor_jd_advice",
]
