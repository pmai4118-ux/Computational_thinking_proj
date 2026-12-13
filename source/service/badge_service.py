"""Compute badge missions from saved practice, evaluation, and learning data."""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
import logging
from threading import Lock

from source.Model.badge import (
    BADGE_CATALOG,
    BadgeAward,
    BadgeCollection,
    BadgeDefinition,
    BadgeMilestoneProgress,
    BadgeProgress,
)
from source.Model.evaluation import AnswerRevisionRef, CriterionStatus, EvaluationResult, EvaluationStatus
from source.Model.interview import Answer, SessionState
from source.Model.repositories.badge_repository import BadgeStore
from source.Model.repositories.interfaces import (
    ContentRepository,
    EvaluationRepository,
    SessionRepository,
)
from source.Model.repositories.learning_path_repository import LearningPathRepository
from source.service.comparison_service import ComparisonService
from source.service.competency_profile_service import CompetencyProfileService
from source.service.notification_service import NotificationService
from source.service.practice_activity import PracticeActivity
from source.service.practice_goal_service import VIETNAM_TZ

logger = logging.getLogger(__name__)
_SKILL_STATUS_RANK = {"unmet": 1, "partial": 2, "met": 3}


class BadgeService:
    """Calculate mission progress and persist each badge award at most once."""

    def __init__(
        self,
        *,
        badge_repository: BadgeStore,
        content_repository: ContentRepository,
        session_repository: SessionRepository,
        evaluation_repository: EvaluationRepository,
        learning_path_repository: LearningPathRepository,
        competency_profile_service: CompetencyProfileService,
        notification_service: NotificationService | None = None,
    ) -> None:
        self._comparisons = ComparisonService(session_repository, content_repository, evaluation_repository)
        self._badge_repository = badge_repository
        self._content_repository = content_repository
        self._session_repository = session_repository
        self._evaluation_repository = evaluation_repository
        self._learning_path_repository = learning_path_repository
        self._competency_profile_service = competency_profile_service
        self._notification_service = notification_service
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="badge-progress")
        self._refresh_lock = Lock()
        self._pending_refreshes: set[str] = set()
        self._dirty_refreshes: set[str] = set()

    def refresh_after_activity(self, owner_token_hash: str) -> None:
        """Queue reconciliation after a learner action has been saved."""
        self._validate_owner(owner_token_hash)
        with self._refresh_lock:
            if owner_token_hash in self._pending_refreshes:
                self._dirty_refreshes.add(owner_token_hash)
                return
            self._pending_refreshes.add(owner_token_hash)
            try:
                self._executor.submit(self._reconcile_until_current, owner_token_hash)
            except RuntimeError:
                self._pending_refreshes.discard(owner_token_hash)
                logger.exception("Badge progress refresh could not be queued.")

    def _reconcile_until_current(self, owner_token_hash: str) -> None:
        while True:
            try:
                self.read(owner_token_hash)
            except Exception:
                logger.exception("Badge progress refresh failed after saved learner activity.")
            with self._refresh_lock:
                if owner_token_hash in self._dirty_refreshes:
                    self._dirty_refreshes.discard(owner_token_hash)
                    continue
                self._pending_refreshes.discard(owner_token_hash)
                return

    def close(self) -> None:
        """Wait for queued award reconciliation before application teardown."""
        self._executor.shutdown(wait=True, cancel_futures=False)

    @staticmethod
    def _validate_owner(owner_token_hash: str) -> None:
        if not isinstance(owner_token_hash, str) or not owner_token_hash.strip():
            raise ValueError("owner_token_hash must be a non-empty string.")

    def read(self, owner_token_hash: str) -> BadgeCollection:
        """Reconcile awards against authoritative records, then build the view model."""
        self._validate_owner(owner_token_hash)
        stored_awards = {
            award.badge_id: award
            for award in self._badge_repository.list_awards(owner_token_hash)
        }

        signals, source = self._collect_progress(owner_token_hash, "improved-revision" not in stored_awards)
        for definition in BADGE_CATALOG:
            if definition.id in stored_awards:
                continue
            progress_value = signals[definition.id]
            if progress_value < definition.progress_target:
                continue
            award = BadgeAward(
                badge_id=definition.id,
                earned_at=datetime.now(UTC),
                comparison=source if definition.id == "improved-revision" else None,
            )
            if self._badge_repository.award_once(owner_token_hash, award):
                self._notify_badge_earned(owner_token_hash, definition)

        stored_awards = {
            award.badge_id: award
            for award in self._badge_repository.list_awards(owner_token_hash)
        }
        progress_items: list[BadgeProgress] = []
        for definition in BADGE_CATALOG:
            award = stored_awards.get(definition.id)
            current = (
                definition.progress_target
                if award is not None
                else min(signals[definition.id], definition.progress_target)
            )
            milestones = tuple(
                BadgeMilestoneProgress(
                    label_key=label_key,
                    completed=current >= index,
                )
                for index, label_key in enumerate(definition.milestone_keys, start=1)
            )
            progress_items.append(
                BadgeProgress(
                    definition=definition,
                    progress=current,
                    target=definition.progress_target,
                    progress_unit_key=definition.progress_unit_key,
                    earned_at=award.earned_at if award else None,
                    milestones=milestones,
                    comparison_url=self._comparisons.award_url(owner_token_hash, award.comparison)
                    if award and award.comparison else None,
                )
            )

        return BadgeCollection(
            badges=tuple(progress_items),
            earned_count=len(stored_awards),
        )

    def award_completed_session(self, owner_token_hash: str) -> None:
        """Persist the first-session award from the completed session state alone."""
        self._validate_owner(owner_token_hash)
        if not any(
            session.state is SessionState.COMPLETED
            for session in self._session_repository.list_sessions_by_owner(owner_token_hash)
        ):
            return
        definition = next(item for item in BADGE_CATALOG if item.id == "first-session")
        award = BadgeAward(
            badge_id=definition.id,
            earned_at=datetime.now(UTC),
        )
        if self._badge_repository.award_once(owner_token_hash, award):
            self._notify_badge_earned(owner_token_hash, definition)

    def _notify_badge_earned(
        self, owner_token_hash: str, definition: BadgeDefinition
    ) -> None:
        if self._notification_service is None:
            return
        try:
            self._notification_service.record_badge_earned(owner_token_hash, definition)
        except Exception:
            logger.exception("Could not record notification for badge %s", definition.id)

    def _collect_progress(self, owner_token_hash: str, check_improvement: bool = True) -> tuple[dict[str, int], dict | None]:
        activity = PracticeActivity.read(self._session_repository, owner_token_hash)
        active_dates = activity.days
        finished_answers: list[Answer] = []
        latest_answer_rows: list[Answer] = []
        completed_session = False

        for session in activity.sessions:
            completed_session = completed_session or session.state is SessionState.COMPLETED

            answers = activity.answers[session.id]
            # Per-question grading can finish before the learner can see results.
            if session.state in {SessionState.COMPLETED, SessionState.ENDED_EARLY}:
                finished_answers.extend(answers)
            latest_by_question = {}
            for answer in answers:
                current = latest_by_question.get(answer.question_ref)
                if current is None or answer.revision > current.revision:
                    latest_by_question[answer.question_ref] = answer
            latest_answer_rows.extend(latest_by_question.values())

        evaluations = {
            answer.ref: evaluation
            for answer in finished_answers
            if (
                evaluation := self._evaluation_repository.get_completed_evaluation_for_answer(
                    answer.ref
                )
            ) is not None
            and evaluation.status is EvaluationStatus.COMPLETED
        }

        valid_citation = any(
            self._has_valid_citation(answer, evaluation)
            for answer in finished_answers
            if (evaluation := evaluations.get(answer.ref)) is not None
        )
        source = self._comparisons.first_improvement(owner_token_hash) if check_improvement and self._comparisons.links else None
        improved_revision = bool(source) if self._comparisons.links else self._has_improved_revision(finished_answers, evaluations)

        categories: set[str] = set()
        question_cache = {}
        for answer in latest_answer_rows:
            question = question_cache.get(answer.question_ref)
            if answer.question_ref not in question_cache:
                question = self._content_repository.get_question(answer.question_ref)
                question_cache[answer.question_ref] = question
            if question is not None:
                category = str(question.category).strip()
                if category:
                    categories.add(category)

        days_by_week: dict[tuple[int, int], set[date]] = defaultdict(set)
        for active_day in active_dates:
            iso_week = active_day.isocalendar()
            days_by_week[(iso_week.year, iso_week.week)].add(active_day)
        best_week_days = max((len(days) for days in days_by_week.values()), default=0)

        active_plan = self._learning_path_repository.get_active_plan(owner_token_hash)
        stages = active_plan.plan_payload.get("stages", ()) if active_plan else ()
        completed_stages = sum(
            1
            for stage in stages
            if isinstance(stage, dict) and stage.get("status") == "completed"
        )

        skill_progress = self._skill_progress(activity, evaluations)
        return {
            "first-answer": int(bool(active_dates)),
            "first-evaluation": int(bool(evaluations)),
            "first-session": int(completed_session),
            "weekly-rhythm": best_week_days,
            "persistent-practice": len(active_dates),
            "evidence-answer": int(valid_citation),
            "improved-revision": int(improved_revision),
            "topic-explorer": min(len(categories), 3),
            "rising-skill": skill_progress,
            "learning-milestone": min(completed_stages, 1),
        }, source

    @staticmethod
    def _has_valid_citation(answer: Answer, evaluation: EvaluationResult) -> bool:
        for check in evaluation.criterion_checks:
            for evidence in check.evidence:
                if (
                    evidence.answer_ref == answer.ref
                    and evidence.quote is not None
                    and evidence.start_offset is not None
                    and evidence.end_offset is not None
                    and 0 <= evidence.start_offset < evidence.end_offset <= len(answer.text)
                    and answer.text[evidence.start_offset:evidence.end_offset] == evidence.quote
                ):
                    return True
        return False

    @staticmethod
    def _has_improved_revision(
        answers: list[Answer],
        evaluations: dict[AnswerRevisionRef, EvaluationResult],
    ) -> bool:
        revisions_by_answer_id: dict[str, list] = defaultdict(list)
        for answer in answers:
            revisions_by_answer_id[str(answer.id)].append(answer)

        for revisions in revisions_by_answer_id.values():
            revisions.sort(key=lambda answer: answer.revision)
            for previous, current in zip(revisions, revisions[1:]):
                if (previous.rubric_ref != current.rubric_ref or previous.session_id != current.session_id
                        or previous.question_ref != current.question_ref or current.revision != previous.revision + 1):
                    continue
                previous_result = evaluations.get(previous.ref)
                current_result = evaluations.get(current.ref)
                if (
                    previous_result is None
                    or current_result is None
                    or previous_result.status is not EvaluationStatus.COMPLETED
                    or current_result.status is not EvaluationStatus.COMPLETED
                    or previous_result.rubric_ref != current_result.rubric_ref
                ):
                    continue
                previous_scores = {
                    check.criterion_id: check.score
                    for check in previous_result.criterion_checks
                    if check.status is not CriterionStatus.INSUFFICIENT_EVIDENCE
                    and check.score is not None
                }
                if any(
                    check.score is not None
                    and check.status is not CriterionStatus.INSUFFICIENT_EVIDENCE
                    and check.criterion_id in previous_scores
                    and check.score > previous_scores[check.criterion_id]
                    for check in current_result.criterion_checks
                ):
                    return True
        return False

    def _skill_progress(
        self, activity: PracticeActivity, evaluations: dict[AnswerRevisionRef, EvaluationResult],
    ) -> int:
        report = self._competency_profile_service.build_progression_from_activity(activity, evaluations)
        best_progress = 0
        for skill in report.skills:
            observations = [
                item
                for item in skill.session_history
                if item.display_status in _SKILL_STATUS_RANK
            ]
            if len(observations) < 2:
                continue
            progress = 1
            if any(
                _SKILL_STATUS_RANK[current.display_status]
                > _SKILL_STATUS_RANK[previous.display_status]
                for previous, current in zip(observations, observations[1:])
            ):
                progress = 2
            best_progress = max(best_progress, progress)
        return best_progress


__all__ = ["BadgeService", "VIETNAM_TZ"]
