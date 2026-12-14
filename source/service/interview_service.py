"""Session question selection, blueprint coverage, and lifecycle transitions (I01/I03)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
import json
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

from source.Model.competency_profile import CompetencyState
from source.Model.evaluation import CriterionStatus, EvaluationResult, EvaluationStatus
from source.Model.ids import (
    AnswerId,
    QuestionId,
    SessionId,
    SkillId,
    VersionedRef,
)
from source.Model.interview import Answer, EvaluationTiming, RepracticeSource, Session, SessionKind, SessionState
from source.Model.question import LicenseStatus, Question, ReviewStatus, SourceMetadata
from source.Model.repositories.interfaces import (
    AnswerLockedError,
    CompetencyProfileRepository,
    ContentRepository,
    EvaluationRepository,
    JobPostingRepository,
    SessionExpiredRepositoryError,
    SessionRepository,
)
from source.service.badge_service import BadgeService
from source.service.competency_profile_service import CompetencyProfileService
from source.service.coverage import missing_coverage, missing_slot_coverage
from source.service.diagnostic_selection_service import (
    CATEGORY_TO_SKILL,
    DiagnosticSelectionService,
    JDSeedResolver,
    SUPPORTED_SESSION_LEVELS,
    SUPPORTED_TRACKS,
    apply_jd_topic_exclusions,
    coerce_jd_session_seed,
    resolve_target_question_count,
)
from source.service.java_track_adapter import adapt_question_for_track
from source.service.notification_service import NotificationService
from source.service.repractice import scored_criterion, source_criterion

DEFAULT_BLUEPRINTS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "seed" / "session_blueprints.json"
)
logger = logging.getLogger(__name__)


class InterviewServiceError(RuntimeError):
    """Base domain error for interview session coordination."""


class UnsupportedBlueprintError(InterviewServiceError):
    """Raised when requested (role, level, language, track) has no configured session blueprint."""


class InsufficientQuestionBankError(InterviewServiceError):
    """Raised when approved, verified questions cannot cover every blueprint slot."""

    def __init__(
        self,
        missing_by_category: dict[str, SkillId],
        *,
        uncovered_slots: Sequence[Any] = (),
    ) -> None:
        self.missing_by_category = dict(missing_by_category)
        self.uncovered_slots = tuple(uncovered_slots)
        details = ", ".join(
            f"{category} ({skill_id})"
            for category, skill_id in self.missing_by_category.items()
        )
        super().__init__(
            f"Approved question bank is missing required blueprint coverage for: {details}."
        )


class SessionNotFoundError(InterviewServiceError):
    """Raised when a session ID does not exist."""


class QuestionNotFoundError(InterviewServiceError):
    """Raised when a requested standalone practice question is not available."""


class SessionForbiddenError(InterviewServiceError):
    """Raised when the caller's anonymous owner hash does not match the session owner."""


class SessionExpiredError(InterviewServiceError):
    """Raised when attempting an active mutation on an expired session."""


class InvalidSessionStateError(InterviewServiceError):
    """Raised when an action violates session state or question ordering invariants."""


@dataclass(frozen=True, slots=True)
class BlueprintSlot:
    category: str
    skill_id: SkillId
    eligible_criterion_types: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SessionBlueprint:
    id: str
    version: int
    role: str
    level: str
    language: str
    allowed_difficulties: frozenset[str]
    on_missing_coverage: str
    slots: tuple[BlueprintSlot, ...]


@dataclass(frozen=True, slots=True)
class SessionSnapshot:
    """Resolved view-ready domain state for a single session."""

    session: Session
    current_question: Question | None
    current_source: SourceMetadata | None
    current_answer: Answer | None
    latest_evaluation: EvaluationResult | None
    answered_count: int
    evaluated_count: int
    current_draft: str | None = None
    slot_categories: tuple[str, ...] = ()


MAX_SESSION_ELAPSED_SECONDS = 24 * 3600


@dataclass(frozen=True, slots=True)
class SessionTiming:
    """Start timestamp and cumulative active duration for a session."""

    started_at: datetime | None
    elapsed: timedelta | None
    elapsed_seconds: int = 0

    @classmethod
    def from_session(cls, session: Session) -> SessionTiming:
        started_at = session.created_at
        if started_at is not None and started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=UTC)
        if session.elapsed_seconds > 0:
            return cls(
                started_at=started_at,
                elapsed=timedelta(seconds=session.elapsed_seconds),
                elapsed_seconds=session.elapsed_seconds,
            )
        ended_at = session.updated_at
        if started_at is None or ended_at is None or session.state not in {
            SessionState.COMPLETED,
            SessionState.ENDED_EARLY,
        }:
            return cls(started_at, None, 0)

        # Fallback for legacy finished sessions without persisted active elapsed_seconds.
        if ended_at.tzinfo is None:
            ended_at = ended_at.replace(tzinfo=UTC)
        elapsed = ended_at - started_at
        if elapsed >= timedelta(0):
            return cls(started_at, elapsed, int(elapsed.total_seconds()))
        return cls(started_at, None, 0)


@dataclass(frozen=True, slots=True)
class SubmittedAnswerOutcome:
    """Result of saving an immutable answer revision for the active session question."""

    answer: Answer
    idempotent_replay: bool
    evaluation_status: EvaluationStatus


def load_session_blueprints(
    path: Path = DEFAULT_BLUEPRINTS_PATH,
) -> tuple[SessionBlueprint, ...]:
    """Load session blueprints from `data/seed/session_blueprints.json`."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("session_blueprints.json must contain a JSON array.")
    blueprints: list[SessionBlueprint] = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("slots"), list):
            raise ValueError("Each session blueprint must be an object with a slots array.")
        slots = tuple(
            BlueprintSlot(
                category=slot["category"],
                skill_id=SkillId(slot["skill_id"]),
                eligible_criterion_types=tuple(slot["eligible_criterion_types"]),
            )
            if isinstance(slot, dict)
            else (_ for _ in ()).throw(ValueError("Each blueprint slot must be an object."))
            for slot in item["slots"]
        )
        blueprints.append(
            SessionBlueprint(
                id=item["id"],
                version=int(item["version"]),
                role=item["role"],
                level=item["level"],
                language=item["language"],
                allowed_difficulties=frozenset(item["allowed_difficulties"]),
                on_missing_coverage=item.get("on_missing_coverage", "error"),
                slots=slots,
            )
        )
    return tuple(blueprints)


class InterviewService:
    """Selects blueprint-compliant questions and enforces server-side session state transitions."""

    def __init__(
        self,
        *,
        content_repo: ContentRepository,
        session_repo: SessionRepository,
        evaluation_repo: EvaluationRepository | None = None,
        profile_service: CompetencyProfileService | None = None,
        notification_service: NotificationService | None = None,
        badge_service: BadgeService | None = None,
        diagnostic_service: DiagnosticSelectionService | None = None,
        job_repo: JobPostingRepository | None = None,
        jd_seed_resolver: JDSeedResolver | None = None,
        blueprints: tuple[SessionBlueprint, ...] | None = None,
    ) -> None:
        self._content_repo = content_repo
        self._session_repo = session_repo
        self._evaluation_repo = evaluation_repo
        self._profile_service = profile_service
        self._notification_service = notification_service
        self._badge_service = badge_service
        if self._notification_service is not None:
            self._notification_service.bind_assessment_repos(
                session_repo=session_repo,
                evaluation_repo=evaluation_repo,
            )
        if self._profile_service is None and evaluation_repo is not None and isinstance(
            session_repo, CompetencyProfileRepository
        ):
            self._profile_service = CompetencyProfileService(
                content_repo=content_repo,
                session_repo=session_repo,
                evaluation_repo=evaluation_repo,
                profile_repo=session_repo,
            )
        self._diagnostic_service = diagnostic_service or DiagnosticSelectionService(
            content_repo=content_repo
        )
        self._job_repo = (
            job_repo
            if job_repo is not None
            else (session_repo if isinstance(session_repo, JobPostingRepository) else None)
        )
        self._jd_seed_resolver = jd_seed_resolver
        self._custom_blueprints_injected = blueprints is not None
        self._blueprints = (
            blueprints if blueprints is not None else load_session_blueprints()
        )

    @staticmethod
    def _normalize_catalog_level(level: str) -> str:
        return "intern_fresher" if level in SUPPORTED_SESSION_LEVELS else level

    def find_blueprint(
        self,
        *,
        role: str,
        level: str,
        language: str,
        blueprint_id: str | None = None,
        session_kind: SessionKind = SessionKind.STANDARD,
        target_count: int | None = None,
    ) -> SessionBlueprint:
        catalog_level = self._normalize_catalog_level(level)
        if blueprint_id is not None:
            for bp in self._blueprints:
                if (
                    bp.id == blueprint_id
                    and bp.role == role
                    and bp.level == catalog_level
                    and bp.language == language
                ):
                    return bp
            raise UnsupportedBlueprintError(
                f"No session blueprint '{blueprint_id}' for role='{role}', level='{level}', language='{language}'."
            )

        matching = [
            bp
            for bp in self._blueprints
            if bp.role == role and bp.level == catalog_level and bp.language == language
        ]
        if not matching:
            raise UnsupportedBlueprintError(
                f"No session blueprint configured for role='{role}', level='{level}', language='{language}'."
            )

        if self._custom_blueprints_injected:
            return matching[0]

        preferred_prefix = "blueprint.backend_intern_fresher.standard_six"
        if session_kind is SessionKind.DIAGNOSTIC:
            preferred_prefix = "blueprint.backend_intern_fresher.diagnostic_v1"
        elif target_count is not None and target_count >= 7:
            preferred_prefix = "blueprint.backend_intern_fresher.deep_seven"
        elif target_count == 4:
            preferred_prefix = "blueprint.backend_intern_fresher.fixed_four"

        for bp in matching:
            if bp.id == preferred_prefix or bp.id == f"{preferred_prefix}.{language}":
                return bp
        return matching[0]

    def _active_eligible_questions(self, blueprint: SessionBlueprint) -> list[Question]:
        approved = self._content_repo.list_approved_questions(
            role=blueprint.role,
            level=blueprint.level,
            language=blueprint.language,
        )
        latest_by_id: dict[QuestionId, Question] = {}
        for question in approved:
            if question.difficulty not in blueprint.allowed_difficulties:
                continue
            source = self._content_repo.get_source(question.source_id)
            if source is None or source.license_status is not LicenseStatus.VERIFIED:
                continue
            rubric = self._content_repo.get_rubric(question.rubric_ref)
            if rubric is None or rubric.review.status is not ReviewStatus.APPROVED:
                continue
            prev = latest_by_id.get(question.id)
            if prev is None or question.version > prev.version:
                latest_by_id[question.id] = question
        return [latest_by_id[qid] for qid in sorted(latest_by_id)]

    def _owner_usage_and_gaps(
        self, owner_token_hash: str
    ) -> tuple[list[Session], dict[QuestionId, int], dict[SkillId, dict[str, float]]]:
        usage_counts: dict[QuestionId, int] = {}
        past_sessions = sorted(
            self._session_repo.list_sessions_by_owner(owner_token_hash),
            key=lambda item: item.created_at.timestamp() if item.created_at else float("-inf"),
            reverse=True,
        )
        for past_session in past_sessions:
            for q_ref in past_session.question_refs:
                usage_counts[q_ref.id] = usage_counts.get(q_ref.id, 0) + 1

        gap_priority: dict[SkillId, dict[str, float]] = {}
        if self._profile_service is not None:
            for entry in self._profile_service.refresh(owner_token_hash):
                if entry.state is CompetencyState.NEEDS_PRACTICE:
                    gap_priority.setdefault(entry.skill_id, {})[entry.criterion_type] = (
                        entry.selection_priority
                    )
        elif self._evaluation_repo is not None:
            latest_observations: dict[tuple[SkillId, str], bool] = {}
            for past_session in past_sessions:
                if past_session.state not in (SessionState.COMPLETED, SessionState.ENDED_EARLY):
                    continue
                latest_answers: dict[VersionedRef[QuestionId], Answer] = {}
                for answer in self._session_repo.list_answers_for_session(past_session.id):
                    previous = latest_answers.get(answer.question_ref)
                    if previous is None or answer.revision > previous.revision:
                        latest_answers[answer.question_ref] = answer
                for answer in latest_answers.values():
                    evaluation = self._evaluation_repo.get_completed_evaluation_for_answer(
                        answer.ref
                    )
                    question = self._content_repo.get_question(answer.question_ref)
                    rubric = self._content_repo.get_rubric(answer.rubric_ref)
                    if evaluation is None or question is None or rubric is None:
                        continue
                    criteria = {criterion.id: criterion for criterion in rubric.criteria}
                    for check in evaluation.criterion_checks:
                        criterion = criteria.get(check.criterion_id)
                        if criterion is None or not criterion.criterion_type:
                            continue
                        for skill_id in question.skill_ids:
                            latest_observations.setdefault(
                                (skill_id, criterion.criterion_type),
                                check.status is CriterionStatus.UNMET
                                and check.score is not None
                                and check.score < criterion.max_score,
                            )
            for (skill_id, criterion_type), still_gap in latest_observations.items():
                if still_gap:
                    gap_priority.setdefault(skill_id, {})[criterion_type] = 1.0

        return past_sessions, usage_counts, gap_priority

    def _select_exact_blueprint_slots(
        self,
        *,
        blueprint: SessionBlueprint,
        eligible: list[Question],
        usage_counts: dict[QuestionId, int],
        gap_priority: dict[SkillId, dict[str, float]],
    ) -> tuple[VersionedRef[QuestionId], ...]:
        uncovered_slots = missing_slot_coverage(blueprint.slots, eligible)
        if uncovered_slots:
            missing_map = {slot.category: slot.skill_id for slot in uncovered_slots}
            raise InsufficientQuestionBankError(missing_map, uncovered_slots=uncovered_slots)

        chosen: list[VersionedRef[QuestionId]] = []
        chosen_ids: set[QuestionId] = set()

        for idx, slot in enumerate(blueprint.slots):
            remaining_slots = blueprint.slots[idx + 1 :]
            slot_candidates = [
                q
                for q in eligible
                if q.id not in chosen_ids
                and q.category == slot.category
                and slot.skill_id in q.skill_ids
                and any(
                    criterion.criterion_type in slot.eligible_criterion_types
                    for criterion in self._content_repo.get_rubric(q.rubric_ref).criteria
                )
            ]

            def selection_key(question: Question) -> tuple[int, float, str]:
                rubric = self._content_repo.get_rubric(question.rubric_ref)
                matched_types = (
                    0.0
                    if rubric is None
                    else sum(
                        gap_priority.get(slot.skill_id, {}).get(criterion_type, 0.0)
                        for criterion_type in {
                            criterion.criterion_type for criterion in rubric.criteria
                        }
                    )
                )
                return (usage_counts.get(question.id, 0), -matched_types, str(question.id))

            slot_candidates.sort(key=selection_key)

            picked: Question | None = None
            for candidate in slot_candidates:
                remaining_pool = [
                    q for q in eligible if q.id not in chosen_ids and q.id != candidate.id
                ]
                if not missing_slot_coverage(remaining_slots, remaining_pool):
                    picked = candidate
                    break

            if picked is None:
                still_uncovered = missing_slot_coverage(
                    blueprint.slots[idx:],
                    [q for q in eligible if q.id not in chosen_ids],
                )
                missing_map = (
                    {s.category: s.skill_id for s in still_uncovered}
                    if still_uncovered
                    else {slot.category: slot.skill_id}
                )
                raise InsufficientQuestionBankError(
                    missing_map, uncovered_slots=still_uncovered
                )

            chosen.append(picked.ref)
            chosen_ids.add(picked.id)

        return tuple(chosen)

    def open_session(
        self,
        *,
        owner_token_hash: str,
        role: str = "backend_developer",
        level: str = "intern_fresher",
        language: str = "vi",
        track: str | None = None,
        session_kind: SessionKind | str | None = None,
        target_question_count: int | None = None,
        jd_analysis_id: str | None = None,
        jd_seed: Any = None,
        excluded_jd_topic_ids: Sequence[str] | None = None,
        blueprint_id: str | None = None,
        session_id: SessionId | None = None,
        evaluation_timing: EvaluationTiming = EvaluationTiming.PER_QUESTION,
    ) -> SessionSnapshot:
        resolved_track = track or "python_backend"
        if resolved_track not in SUPPORTED_TRACKS:
            raise UnsupportedBlueprintError(
                f"Track '{resolved_track}' is not supported; choose python_backend or java_backend."
            )

        past_sessions, usage_counts, gap_priority = self._owner_usage_and_gaps(owner_token_hash)

        finished_multi_sessions = [
            s
            for s in past_sessions
            if s.state in (SessionState.COMPLETED, SessionState.ENDED_EARLY)
            and len(s.question_refs) > 1
            and s.session_kind is not SessionKind.PRACTICE_SINGLE
        ]

        requested_kind: SessionKind | None = (
            SessionKind(session_kind) if session_kind is not None else None
        )
        if requested_kind is SessionKind.PRACTICE_SINGLE:
            resolved_kind = SessionKind.PRACTICE_SINGLE
        elif requested_kind is SessionKind.DIAGNOSTIC or (
            requested_kind is None and not finished_multi_sessions
        ):
            resolved_kind = SessionKind.DIAGNOSTIC
        else:
            resolved_kind = SessionKind.STANDARD

        resolved_jd_id = jd_analysis_id.strip() if jd_analysis_id and jd_analysis_id.strip() else None
        resolved_jd_seed = None
        if resolved_jd_id is not None or jd_seed is not None:
            resolved_jd_seed = coerce_jd_session_seed(
                jd_analysis_id=resolved_jd_id or "jd.inline",
                owner_token_hash=owner_token_hash,
                raw_seed=jd_seed,
                jd_seed_resolver=self._jd_seed_resolver,
                job_repo=self._job_repo,
            )
            if resolved_jd_seed is not None:
                resolved_jd_seed = apply_jd_topic_exclusions(
                    resolved_jd_seed,
                    excluded_jd_topic_ids,
                    language=language,
                )
            if track is None and resolved_jd_seed is not None and resolved_jd_seed.recommended_track in SUPPORTED_TRACKS:
                resolved_track = str(resolved_jd_seed.recommended_track)

        target_count = resolve_target_question_count(
            level=level,
            jd_analysis_id=resolved_jd_id if resolved_jd_id is not None else (
                resolved_jd_seed.analysis_id if resolved_jd_seed is not None else None
            ),
            target_question_count=target_question_count,
        )

        blueprint = self.find_blueprint(
            role=role,
            level=level,
            language=language,
            blueprint_id=blueprint_id,
            session_kind=resolved_kind,
            target_count=target_count,
        )
        eligible = self._active_eligible_questions(blueprint)

        # Explicit blueprint_id (such as `fixed_four` regression tests) or custom injected
        # blueprints run exact slot matching against that blueprint.
        if blueprint_id is not None or self._custom_blueprints_injected:
            selected_refs = self._select_exact_blueprint_slots(
                blueprint=blueprint,
                eligible=eligible,
                usage_counts=usage_counts,
                gap_priority=gap_priority,
            )
            chosen_blueprint_id = blueprint.id
            selection_notice = None
            if blueprint_id is not None and requested_kind is None:
                resolved_kind = SessionKind.STANDARD
        else:
            core_uncovered = missing_coverage(CATEGORY_TO_SKILL, eligible)
            if core_uncovered:
                raise InsufficientQuestionBankError(core_uncovered)

            if 4 <= len(eligible) < target_count and target_question_count is None:
                fallback_bp = self.find_blueprint(
                    role=role,
                    level=level,
                    language=language,
                    target_count=4,
                )
                selected_refs = self._select_exact_blueprint_slots(
                    blueprint=fallback_bp,
                    eligible=eligible,
                    usage_counts=usage_counts,
                    gap_priority=gap_priority,
                )
                chosen_blueprint_id = fallback_bp.id
                selection_notice = (
                    f"Kho câu hỏi hiện có {len(selected_refs)} câu đã duyệt phủ đủ 4 nhóm cốt lõi."
                    if language == "vi"
                    else f"Question bank currently provides {len(selected_refs)} approved questions across all 4 core categories."
                )
            else:
                target_slots = (
                    self._diagnostic_service.build_diagnostic_slots(
                        target_count=target_count, jd_seed=resolved_jd_seed
                    )
                    if resolved_kind is SessionKind.DIAGNOSTIC
                    else self._diagnostic_service.build_standard_slots(
                        target_count=target_count,
                        level=level,
                        jd_seed=resolved_jd_seed,
                    )
                )
                uncovered_slots = missing_slot_coverage(target_slots, eligible)
                if uncovered_slots:
                    missing_map = {s.category: s.skill_id for s in uncovered_slots}
                    raise InsufficientQuestionBankError(
                        missing_map, uncovered_slots=uncovered_slots
                    )
                plan = self._diagnostic_service.select_questions(
                    eligible_questions=eligible,
                    session_kind=resolved_kind,
                    language=blueprint.language,
                    level=level,
                    track=resolved_track,
                    target_count=target_count,
                    usage_counts=usage_counts,
                    gap_priority=gap_priority,
                    jd_seed=resolved_jd_seed,
                )
                selected_refs = plan.question_refs
                chosen_blueprint_id = plan.blueprint_id
                selection_notice = plan.selection_notice

        now = datetime.now(UTC)
        resolved_id = session_id or SessionId(f"session.{uuid4().hex[:12]}")
        session = Session(
            id=resolved_id,
            owner_token_hash=owner_token_hash,
            role=blueprint.role,
            level=level,
            language=blueprint.language,
            state=SessionState.IN_PROGRESS,
            question_refs=selected_refs,
            current_index=0,
            answer_refs=(),
            created_at=now,
            updated_at=now,
            evaluation_timing=evaluation_timing,
            session_kind=resolved_kind,
            track=resolved_track,
            blueprint_id=chosen_blueprint_id,
            jd_analysis_id=resolved_jd_id,
            selection_notice=selection_notice,
        )
        stored = self._session_repo.create_session(session)
        return self._build_snapshot(stored)

    def open_repractice(
        self, *, owner_token_hash: str, question_id: str, source: RepracticeSource,
    ) -> Session:
        original = self._require_owned_session(
            session_id=source.session_id, owner_token_hash=owner_token_hash,
        )
        answer = self._session_repo.get_answer(source.answer_ref)
        if answer is None or answer.question_ref.id != question_id or not self._evaluation_repo:
            raise InvalidSessionStateError("Không tìm thấy bài gốc để luyện lại.")
        criterion = source_criterion(source, original, answer, self._content_repo)
        result = self._evaluation_repo.get_completed_evaluation_for_answer(answer.ref)
        if (
            criterion is None or result is None or result.id != source.evaluation_id
            or result.version != source.evaluation_version
        ):
            raise InvalidSessionStateError("Kết quả gốc đã thay đổi. Hãy mở lại tổng kết.")
        score = scored_criterion(answer, result, criterion)
        if score is None or score >= criterion.max_score:
            raise InvalidSessionStateError("Tiêu chí này chưa có điểm để cải thiện hoặc đã đạt tối đa.")
        if original.track not in SUPPORTED_TRACKS:
            raise InvalidSessionStateError("Hướng luyện tập gốc không còn khả dụng.")
        return self._start_single(
            owner_token_hash=owner_token_hash, question_id=question_id, role=original.role,
            level=original.level, track=original.track, repractice=source,
            original_answer=answer, focus=criterion.label, language=original.language,
        )

    def open_practice_session(
        self,
        *,
        question_id: str,
        owner_token_hash: str,
        role: str = "backend_developer",
        level: str = "intern_fresher",
        track: str = "python_backend",
        evaluation_timing: EvaluationTiming = EvaluationTiming.AFTER_SESSION,
    ) -> Session:
        return self._start_single(
            owner_token_hash=owner_token_hash, question_id=question_id, role=role,
            level=level, track=track, evaluation_timing=evaluation_timing,
        )

    def _start_single(
        self, *, question_id: str, owner_token_hash: str, role: str, level: str, track: str,
        evaluation_timing: EvaluationTiming = EvaluationTiming.AFTER_SESSION,
        repractice: RepracticeSource | None = None,
        original_answer: Answer | None = None,
        language: str | None = None,
        focus: str | None = None,
    ) -> Session:
        """Create a 1-question practice session for a verified, approved question."""
        catalog_level = self._normalize_catalog_level(level)
        candidates = (
            *self._content_repo.list_approved_questions(
                role=role, level=catalog_level, language="vi"
            ),
            *self._content_repo.list_approved_questions(
                role=role, level=catalog_level, language="en"
            ),
        )
        # The catalogue lists only the latest revision. Older active revisions
        # may still be used when retrying an explicitly selected answer.
        if original_answer:
            exact = self._content_repo.get_question(original_answer.question_ref, active_only=True)
            if exact and exact.review.status is ReviewStatus.APPROVED:
                candidates = (exact, *candidates)
        target: Question | None = None
        for question in candidates:
            if str(question.id) != question_id or (language and question.language != language):
                continue
            source = self._content_repo.get_source(question.source_id)
            if source is None or source.license_status is not LicenseStatus.VERIFIED:
                continue
            rubric = self._content_repo.get_rubric(question.rubric_ref)
            if rubric is None or rubric.review.status is not ReviewStatus.APPROVED:
                continue
            if original_answer and question.ref == original_answer.question_ref:
                target = question
                break
            if target is None or question.version > target.version:
                target = question

        if target is None:
            raise QuestionNotFoundError(f"Question '{question_id}' not found.")

        if original_answer:
            if target.ref != original_answer.question_ref or target.rubric_ref != original_answer.rubric_ref:
                focus = (
                    "Updated content. This attempt will be graded separately."
                    if language == "en" else "Nội dung đã cập nhật. Lượt này được chấm riêng và không tính vào huy hiệu Sửa bài tiến bộ."
                )
            else:
                focus = f"Practice focus · {focus}" if language == "en" else f"Tiêu chí cần cải thiện · {focus}"

        now = datetime.now(UTC)
        session = Session(
            id=SessionId(f"session.practice.{uuid4().hex[:8]}"),
            owner_token_hash=owner_token_hash,
            role=target.role,
            level=level if level in SUPPORTED_SESSION_LEVELS else target.level,
            language=target.language,
            state=SessionState.IN_PROGRESS,
            question_refs=(VersionedRef(target.id, target.version),),
            current_index=0,
            answer_refs=(),
            created_at=now,
            updated_at=now,
            evaluation_timing=evaluation_timing,
            session_kind=SessionKind.PRACTICE_SINGLE,
            repractice=repractice,
            selection_notice=focus,
            track=track if track in SUPPORTED_TRACKS else "python_backend",
        )
        return self._session_repo.create_session(session)

    def _require_owned_session(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
    ) -> Session:
        session = self._session_repo.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(f"Session '{session_id}' was not found.")
        if session.owner_token_hash != owner_token_hash:
            raise SessionForbiddenError(
                f"Session '{session_id}' does not belong to the current caller."
            )
        return session

    def get_owned_session(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
    ) -> SessionSnapshot:
        session = self._require_owned_session(
            session_id=session_id,
            owner_token_hash=owner_token_hash,
        )
        # Figma V2 S6: ENDED_EARLY is a durable finished state and is NOT reverted on read.
        if (
            session.state is SessionState.IN_PROGRESS
            and session.current_index == len(session.question_refs) - 1
        ):
            answered = {
                answer.question_ref
                for answer in self._session_repo.list_answers_for_session(session.id)
            }
            if all(ref in answered for ref in session.question_refs):
                session = self._session_repo.advance_session(session.id, session.current_index)
                if session.state is SessionState.COMPLETED:
                    self._after_session_finished(session)
        return self._build_snapshot(session)

    def list_owner_sessions(self, *, owner_token_hash: str) -> tuple[Session, ...]:
        """Present newest sessions first, consistently across repository adapters."""
        sessions = self._session_repo.list_history_sessions_by_owner(owner_token_hash)

        def history_order(session: Session) -> tuple[datetime, str]:
            created_at = session.created_at or datetime.min.replace(tzinfo=UTC)
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=UTC)
            return created_at, session.id

        return tuple(sorted(sessions, key=history_order, reverse=True))

    def _persist_elapsed(self, session: Session, elapsed_seconds: int | None) -> Session:
        if elapsed_seconds is None or session.state is not SessionState.IN_PROGRESS:
            return session
        if elapsed_seconds < 0:
            raise ValueError("elapsed_seconds must be non-negative.")
        clamped = min(int(elapsed_seconds), MAX_SESSION_ELAPSED_SECONDS)
        if clamped <= session.elapsed_seconds:
            return session
        if hasattr(self._session_repo, "record_session_elapsed"):
            return self._session_repo.record_session_elapsed(session.id, clamped)
        return self._session_repo.update_session(replace(session, elapsed_seconds=clamped))

    def record_elapsed_seconds(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
        elapsed_seconds: int,
    ) -> Session:
        """Persist cumulative active time (in seconds) for an owned active session."""
        session = self._require_owned_session(
            session_id=session_id, owner_token_hash=owner_token_hash
        )
        if session.state is SessionState.EXPIRED:
            raise SessionExpiredError(f"Session '{session_id}' has expired.")
        return self._persist_elapsed(session, elapsed_seconds)

    def rename_session(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
        title: str | None,
    ) -> Session:
        """Persist a learner-chosen custom title (or clear to restore default) for an owned session."""
        session = self._require_owned_session(
            session_id=session_id,
            owner_token_hash=owner_token_hash,
        )
        cleaned = " ".join(title.strip().split()) if title and title.strip() else None
        if cleaned is not None and len(cleaned) > 120:
            raise ValueError("Tên phiên phỏng vấn không được vượt quá 120 ký tự.")
        if hasattr(self._session_repo, "update_session_title"):
            return self._session_repo.update_session_title(session_id, cleaned)
        updated = replace(session, custom_title=cleaned)
        return self._session_repo.update_session(updated)

    def save_draft(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
        question_ref: VersionedRef[QuestionId],
        text: str,
        keep_in_history: bool = False,
        elapsed_seconds: int | None = None,
    ) -> None:
        session = self._require_owned_session(
            session_id=session_id, owner_token_hash=owner_token_hash
        )
        if session.state is not SessionState.IN_PROGRESS or session.current_question_ref != question_ref:
            raise InvalidSessionStateError("Bản nháp chỉ được lưu cho câu hỏi hiện tại.")
        if len(text) > 20_000:
            raise ValueError("Bản nháp tối đa 20.000 ký tự.")
        if elapsed_seconds is not None:
            self._persist_elapsed(session, elapsed_seconds)
        try:
            self._session_repo.save_draft(session_id, question_ref, text, keep_in_history=keep_in_history)
        except AnswerLockedError as error:
            raise InvalidSessionStateError(str(error)) from error

    def discard_draft(
        self, *, session_id: SessionId, owner_token_hash: str,
        question_ref: VersionedRef[QuestionId],
    ) -> None:
        session = self._require_owned_session(session_id=session_id, owner_token_hash=owner_token_hash)
        if session.state is not SessionState.IN_PROGRESS or session.current_question_ref != question_ref:
            raise InvalidSessionStateError("Chỉ có thể bỏ bản nháp của câu hỏi hiện tại.")
        try:
            self._session_repo.discard_draft(session_id, question_ref)
        except AnswerLockedError as error:
            raise InvalidSessionStateError(str(error)) from error

    def discard_session(
        self, *, session_id: SessionId, owner_token_hash: str,
        question_ref: VersionedRef[QuestionId],
    ) -> Session | None:
        try:
            session = self._require_owned_session(session_id=session_id, owner_token_hash=owner_token_hash)
        except SessionNotFoundError:
            # A successful discard may have removed an empty session before a retry.
            return None
        if session.state is SessionState.EXPIRED:
            raise SessionExpiredError("Phiên luyện tập đã hết hạn.")
        if session.state is not SessionState.IN_PROGRESS:
            return None
        if session.current_question_ref != question_ref:
            raise InvalidSessionStateError("Câu hỏi hiện tại đã thay đổi; hãy tải lại trước khi thoát.")
        try:
            stored = self._session_repo.discard_session(session_id, question_ref)
        except SessionExpiredRepositoryError as error:
            raise SessionExpiredError("Phiên luyện tập đã hết hạn.") from error
        except AnswerLockedError as error:
            raise InvalidSessionStateError(str(error)) from error
        if stored is not None:
            self._after_session_finished(stored)
        return stored

    def submit_answer(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
        question_ref: VersionedRef[QuestionId],
        text: str,
        client_submission_id: str,
        answer_id: AnswerId | None = None,
        elapsed_seconds: int | None = None,
    ) -> SubmittedAnswerOutcome:
        """Validate active question ownership, persist verbatim Answer before evaluation, and enforce idempotency."""
        session = self._require_owned_session(
            session_id=session_id,
            owner_token_hash=owner_token_hash,
        )
        if session.state is SessionState.EXPIRED:
            raise SessionExpiredError(f"Session '{session_id}' has expired.")
        if elapsed_seconds is not None:
            session = self._persist_elapsed(session, elapsed_seconds)

        existing_answers = self._session_repo.list_answers_for_session(session_id)
        for existing in existing_answers:
            if existing.client_submission_id == client_submission_id:
                candidate = Answer(
                    id=existing.id,
                    revision=existing.revision,
                    session_id=session.id,
                    question_ref=question_ref,
                    rubric_ref=existing.rubric_ref,
                    text=text,
                    submitted_at=datetime.now(UTC),
                    client_submission_id=client_submission_id,
                )
                stored_answer, replay = self._session_repo.save_answer(candidate)
                eval_status = EvaluationStatus.PENDING
                if self._evaluation_repo is not None:
                    latest_eval = self._evaluation_repo.get_latest_evaluation_for_answer(
                        stored_answer.ref
                    )
                    if latest_eval is not None:
                        eval_status = latest_eval.status
                return SubmittedAnswerOutcome(
                    answer=stored_answer,
                    idempotent_replay=replay,
                    evaluation_status=eval_status,
                )

        if session.state is not SessionState.IN_PROGRESS:
            raise InvalidSessionStateError(
                f"Cannot submit answers when session '{session_id}' is in state '{session.state.value}'."
            )

        active_q_ref = session.current_question_ref
        if active_q_ref is None or active_q_ref != question_ref:
            raise InvalidSessionStateError(
                f"Question ({question_ref.id}, v{question_ref.version}) does not match "
                f"the active session slot."
            )

        question = self._content_repo.get_question(question_ref)
        if question is None:
            raise InvalidSessionStateError(
                f"Question ({question_ref.id}, v{question_ref.version}) is missing from content store."
            )

        prior_for_question = [
            ans for ans in existing_answers if ans.question_ref == question_ref
        ]
        if prior_for_question:
            raise InvalidSessionStateError("The submitted answer is locked.")
        resolved_answer_id = answer_id or AnswerId(f"answer.{uuid4().hex[:12]}")
        next_revision = 1

        new_answer = Answer(
            id=resolved_answer_id,
            revision=next_revision,
            session_id=session.id,
            question_ref=question.ref,
            rubric_ref=question.rubric_ref,
            text=text,
            submitted_at=datetime.now(UTC),
            client_submission_id=client_submission_id,
        )
        try:
            stored_answer, replay = self._session_repo.save_answer(new_answer)
        except AnswerLockedError as error:
            raise InvalidSessionStateError(str(error)) from error
        return SubmittedAnswerOutcome(
            answer=stored_answer,
            idempotent_replay=replay,
            evaluation_status=EvaluationStatus.PENDING,
        )

    def advance_question(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
        from_question_index: int,
        elapsed_seconds: int | None = None,
    ) -> SessionSnapshot:
        session = self._require_owned_session(
            session_id=session_id,
            owner_token_hash=owner_token_hash,
        )
        if session.state is SessionState.EXPIRED:
            raise SessionExpiredError(f"Session '{session_id}' has expired.")
        if elapsed_seconds is not None:
            session = self._persist_elapsed(session, elapsed_seconds)
        if hasattr(self._session_repo, "advance_session"):
            try:
                advanced = self._session_repo.advance_session(session_id, from_question_index)
            except AnswerLockedError as error:
                raise InvalidSessionStateError(str(error)) from error
            if advanced.state is SessionState.COMPLETED:
                self._after_session_finished(advanced)
            return self._build_snapshot(advanced)
        if session.state is SessionState.COMPLETED and from_question_index == len(session.question_refs) - 1:
            return self._build_snapshot(session)
        if session.state is not SessionState.IN_PROGRESS:
            raise InvalidSessionStateError(
                f"Session '{session_id}' is in state '{session.state.value}' and cannot advance."
            )
        if session.current_index > 0 and from_question_index == session.current_index - 1:
            return self._build_snapshot(session)
        if from_question_index != session.current_index:
            raise InvalidSessionStateError(
                f"Expected from_question_index={session.current_index}, got {from_question_index}."
            )

        current_q_ref = session.question_refs[session.current_index]
        answers = [
            ans
            for ans in self._session_repo.list_answers_for_session(session.id)
            if ans.question_ref == current_q_ref
        ]
        if not answers:
            raise InvalidSessionStateError(
                "Cannot advance before submitting an answer for the current question."
            )
        next_index = session.current_index + 1
        next_state = (
            SessionState.COMPLETED
            if next_index >= len(session.question_refs)
            else SessionState.IN_PROGRESS
        )
        updated = replace(
            session,
            current_index=next_index,
            state=next_state,
            updated_at=datetime.now(UTC),
        )
        stored = self._session_repo.update_session(updated)
        if next_state is SessionState.COMPLETED:
            self._after_session_finished(stored)
        return self._build_snapshot(stored)

    def end_session(
        self,
        *,
        session_id: SessionId,
        owner_token_hash: str,
        elapsed_seconds: int | None = None,
    ) -> Session:
        """Transition an active session to ENDED_EARLY (or COMPLETED if all answered) for S6."""
        session = self._require_owned_session(
            session_id=session_id,
            owner_token_hash=owner_token_hash,
        )
        if session.state is SessionState.EXPIRED:
            raise InvalidSessionStateError("Phiên luyện tập đã hết hạn, không thể kết thúc sớm.")
        if session.state in (SessionState.COMPLETED, SessionState.ENDED_EARLY):
            return session
        if elapsed_seconds is not None:
            session = self._persist_elapsed(session, elapsed_seconds)

        answered_refs = {
            a.question_ref for a in self._session_repo.list_answers_for_session(session.id)
        } & set(session.question_refs)
        all_answered = len(answered_refs) >= len(session.question_refs)
        next_state = SessionState.COMPLETED if all_answered else SessionState.ENDED_EARLY
        next_index = len(session.question_refs) if all_answered else session.current_index

        updated = replace(
            session,
            current_index=next_index,
            state=next_state,
            updated_at=datetime.now(UTC),
        )
        stored = self._session_repo.update_session(updated)
        self._after_session_finished(stored)
        return stored

    def _after_session_finished(self, session: Session) -> None:
        if self._notification_service is not None:
            try:
                self._notification_service.record_session_finished(session)
                if self._evaluation_repo is not None and session.state in {
                    SessionState.COMPLETED,
                    SessionState.ENDED_EARLY,
                }:
                    latest_by_q: dict[VersionedRef[QuestionId], Answer] = {}
                    for ans in self._session_repo.list_answers_for_session(session.id):
                        if ans.question_ref not in session.question_refs:
                            continue
                        prev = latest_by_q.get(ans.question_ref)
                        if prev is None or ans.revision > prev.revision:
                            latest_by_q[ans.question_ref] = ans
                    for ans in latest_by_q.values():
                        latest_eval = self._evaluation_repo.get_latest_evaluation_for_answer(ans.ref)
                        if latest_eval is not None and latest_eval.status in {
                            EvaluationStatus.COMPLETED,
                            EvaluationStatus.FAILED,
                        }:
                            self._notification_service.record_evaluation(session, ans, latest_eval)
            except Exception:
                logger.exception("Could not record notification for finished session %s", session.id)
        if self._profile_service is not None:
            try:
                self._profile_service.refresh(session.owner_token_hash)
            except Exception:
                logger.exception("Could not refresh profile for finished session %s", session.id)
        if self._badge_service is None:
            return
        if session.state is SessionState.COMPLETED:
            try:
                self._badge_service.award_completed_session(session.owner_token_hash)
            except Exception:
                logger.exception("Could not award the first-session badge for %s", session.id)
        try:
            self._badge_service.refresh_after_activity(session.owner_token_hash)
        except Exception:
            logger.exception("Could not refresh badges for finished session %s", session.id)

    def _build_snapshot(self, session: Session) -> SessionSnapshot:
        all_answers = self._session_repo.list_answers_for_session(session.id)
        latest_by_q: dict[VersionedRef[QuestionId], Answer] = {}
        for ans in all_answers:
            if ans.question_ref not in session.question_refs:
                continue
            prev = latest_by_q.get(ans.question_ref)
            if prev is None or ans.revision > prev.revision:
                latest_by_q[ans.question_ref] = ans

        evaluated_count = 0
        if self._evaluation_repo is not None:
            for ans in latest_by_q.values():
                if self._evaluation_repo.get_completed_evaluation_for_answer(ans.ref) is not None:
                    evaluated_count += 1

        slot_categories: list[str] = []
        for q_ref in session.question_refs:
            q_obj = self._content_repo.get_question(q_ref)
            slot_categories.append(q_obj.category if q_obj is not None else "unknown")

        current_q_ref = session.current_question_ref
        current_question: Question | None = None
        current_source: SourceMetadata | None = None
        current_answer: Answer | None = None
        latest_eval: EvaluationResult | None = None

        if current_q_ref is not None:
            current_question = self._content_repo.get_question(current_q_ref)
            if current_question is not None:
                current_question = adapt_question_for_track(current_question, session.track)
                current_source = self._content_repo.get_source(current_question.source_id)
            current_answer = latest_by_q.get(current_q_ref)
            if current_answer is not None and self._evaluation_repo is not None:
                latest_eval = self._evaluation_repo.get_latest_evaluation_for_answer(
                    current_answer.ref
                )

        return SessionSnapshot(
            session=session,
            current_question=current_question,
            current_source=current_source,
            current_answer=current_answer,
            latest_evaluation=latest_eval,
            answered_count=len(latest_by_q),
            evaluated_count=evaluated_count,
            current_draft=(
                self._session_repo.get_draft(session.id, current_q_ref)
                if current_q_ref is not None and current_answer is None
                else None
            ),
            slot_categories=tuple(slot_categories),
        )


__all__ = [
    "BlueprintSlot",
    "DEFAULT_BLUEPRINTS_PATH",
    "InsufficientQuestionBankError",
    "InterviewService",
    "InterviewServiceError",
    "InvalidSessionStateError",
    "QuestionNotFoundError",
    "SessionBlueprint",
    "SessionExpiredError",
    "SessionForbiddenError",
    "SessionNotFoundError",
    "SessionSnapshot",
    "SubmittedAnswerOutcome",
    "UnsupportedBlueprintError",
    "load_session_blueprints",
]
