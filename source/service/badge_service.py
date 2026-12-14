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
    FeaturedBadge,
)
from source.Model.ids import SessionId
from source.Model.evaluation import AnswerRevisionRef, CriterionStatus, EvaluationResult, EvaluationStatus
from source.Model.interview import Answer, SessionState
from source.Model.repositories.account_repository import AccountRepository
from source.Model.repositories.badge_repository import BadgeStore
from source.Model.repositories.interfaces import (
    ContentRepository,
    DecisionReplayRepository,
    EvaluationRepository,
    SessionRepository,
)
from source.Model.repositories.learning_path_repository import LearningPathRepository
from source.service.competency_profile_service import CompetencyProfileService
from source.service.notification_service import NotificationService
from source.service.practice_activity import PracticeActivity, utc
from source.service.repractice import compare_repractice
from source.service.practice_goal_service import VIETNAM_TZ, practice_progress, week_start
from source.service.question_metadata_service import canonical_catalog_slug

logger = logging.getLogger(__name__)
_SKILL_STATUS_RANK = {"unmet": 1, "partial": 2, "met": 3}


def _highest_tiers(keys: set[str]) -> dict[str, FeaturedBadge]:
    titles = {}
    for definition in BADGE_CATALOG:
        for level in range(len(definition.targets), 0, -1):
            key = definition.award_key(level)
            if key in keys:
                titles[definition.id] = FeaturedBadge(
                    definition.id, key, level, definition.name_key, f"badges.tier.{level}"
                )
                break
    return titles


def count_goal_weeks(week_counts: dict[date, int], history: dict[date, int]) -> int:
    """Compare each active Monday with the target effective in that week."""
    changes = iter(sorted(history.items()))
    change = next(changes, None)
    target = None
    result = 0
    for monday, count in sorted(week_counts.items()):
        while change and change[0] <= monday:
            target = change[1]
            change = next(changes, None)
        if target is not None and count >= target:
            result += 1
    return result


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
        account_repository: AccountRepository | None = None,
        replay_repository: DecisionReplayRepository | None = None,
    ) -> None:
        self._account_repository = account_repository
        self._replay_repository = replay_repository
        self._badge_repository = badge_repository
        self._content_repository = content_repository
        self._session_repository = session_repository
        self._evaluation_repository = evaluation_repository
        self._learning_path_repository = learning_path_repository
        self._competency_profile_service = competency_profile_service
        self._notification_service = notification_service
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="badge-progress")
        self._refresh_lock = Lock()
        self._notification_lock = Lock()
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

    def today_streak_for_session(self, owner_token_hash: str, session_id: SessionId) -> int | None:
        """Only confirm a practice day on the summary that contributed to it."""
        self._validate_owner(owner_token_hash)
        today = datetime.now(VIETNAM_TZ).date()
        days = set()
        practiced_here = False
        for sid, stamp in self._session_repository.list_submission_times_by_owner(owner_token_hash):
            day = utc(stamp).astimezone(VIETNAM_TZ).date()
            days.add(day)
            if sid == session_id and day == today:
                practiced_here = True
        return practice_progress(days, today, None).current_streak if practiced_here else None

    def get_pinned_badge(self, owner_token_hash: str) -> FeaturedBadge | None:
        self._validate_owner(owner_token_hash)
        badge_id = self._badge_repository.get_pinned_badge_id(owner_token_hash)
        if not badge_id:
            return None
        return self._earned_titles(owner_token_hash).get(badge_id)

    def _earned_titles(self, owner_token_hash: str) -> dict[str, FeaturedBadge]:
        awards = self._badge_repository.list_awards(owner_token_hash)
        return _highest_tiers({a.badge_id for a in awards})

    def earned_count(self, owner_token_hash: str) -> int:
        return len(self._earned_titles(owner_token_hash))

    def set_pinned_badge(self, owner_token_hash: str, badge_id: str | None) -> FeaturedBadge | None:
        self._validate_owner(owner_token_hash)
        pinned = None
        if badge_id:
            pinned = self._earned_titles(owner_token_hash).get(badge_id)
            if pinned is None:
                raise ValueError("Only earned badges can be pinned.")
        self._badge_repository.set_pinned_badge_id(owner_token_hash, badge_id or None, datetime.now(UTC))
        return pinned

    def list_pending_celebrations(self, owner_token_hash: str) -> tuple[FeaturedBadge, ...]:
        pending = self._badge_repository.list_pending_celebrations(owner_token_hash)
        return tuple(_highest_tiers({award.badge_id for award in pending}).values())

    def acknowledge_celebrations(self, owner_token_hash: str, award_keys: tuple[str, ...]) -> None:
        self._badge_repository.mark_celebrated(owner_token_hash, award_keys)

    def read(self, owner_token_hash: str) -> BadgeCollection:
        """Reconcile awards against authoritative records, then build the view model."""
        self._validate_owner(owner_token_hash)
        signals = self._collect_progress(owner_token_hash)
        stored_awards = {
            award.badge_id: award
            for award in self._badge_repository.list_awards(owner_token_hash)
        }

        for definition in BADGE_CATALOG:
            # Reconcile every crossed threshold, notifying only the highest new tier.
            for level, threshold in enumerate(definition.targets, 1):
                key = definition.award_key(level)
                if key in stored_awards or signals[definition.id] < threshold:
                    continue
                highest = level == len(definition.targets) or signals[definition.id] < definition.targets[level]
                # Supersede queued lower tiers atomically with the new award.
                # An acknowledgement from another tab clears only the exact key it saw.
                self._badge_repository.award_once(
                    owner_token_hash,
                    BadgeAward(
                        badge_id=key, earned_at=datetime.now(UTC),
                        notification_pending=highest and self._notification_service is not None,
                        celebration_pending=highest,
                    ),
                    supersedes=tuple(definition.award_key(i) for i in range(1, level)) if highest else (),
                )

        stored_awards = self._awards_with_notifications(owner_token_hash)
        progress_items: list[BadgeProgress] = []
        for definition in BADGE_CATALOG:
            award = stored_awards.get(definition.id)
            dates = tuple(
                item.earned_at if (item := stored_awards.get(definition.award_key(index))) else None
                for index in range(1, len(definition.targets) + 1)
            )
            level = sum(value is not None for value in dates)
            floor = definition.targets[level - 1] if level else 0
            target = definition.targets[min(level, len(dates) - 1)]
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
                    level=level,
                    level_dates=dates,
                    level_progress=max(floor, signals[definition.id]),
                    level_target=target,
                    active_run=signals.get(definition.id + "-current"),
                )
            )

        pinned_id = self._badge_repository.get_pinned_badge_id(owner_token_hash)
        candidates = (
            item for item in progress_items
            if item.level < len(item.definition.targets) and 0 < item.current_progress < item.level_target
        )
        return BadgeCollection(
            badges=tuple(progress_items),
            earned_count=sum(item.is_earned for item in progress_items),
            pinned_badge=_highest_tiers(set(stored_awards)).get(pinned_id) if pinned_id else None,
            next_up=max(candidates, key=lambda b: b.current_progress / b.level_target, default=None),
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
            notification_pending=self._notification_service is not None,
            celebration_pending=True,
        )
        self._badge_repository.award_once(owner_token_hash, award)
        self._awards_with_notifications(owner_token_hash)

    def _awards_with_notifications(self, owner_token_hash: str) -> dict[str, BadgeAward]:
        # Serialize competing refreshes here. The event key also deduplicates
        # across processes and after a crash between recording and acknowledging.
        with self._notification_lock:
            awards = {a.badge_id: a for a in self._badge_repository.list_awards(owner_token_hash)}
            if any(a.notification_pending for a in awards.values()):
                for definition in BADGE_CATALOG:
                    for level in range(1, len(definition.targets) + 1):
                        award = awards.get(definition.award_key(level))
                        if award and award.notification_pending:
                            self._notify_badge_earned(owner_token_hash, definition, level)
            return awards

    def _notify_badge_earned(
        self, owner_token_hash: str, definition: BadgeDefinition, level: int = 1
    ) -> None:
        if self._notification_service is None:
            return
        try:
            if level == 1:
                self._notification_service.record_badge_earned(owner_token_hash, definition)
            else:
                self._notification_service.record_badge_earned(owner_token_hash, definition, level=level)
            # A duplicate event also means the notification was already stored.
            self._badge_repository.mark_notified(owner_token_hash, definition.award_key(level))
        except Exception:
            logger.exception("Could not record notification for badge %s", definition.id)

    def _collect_progress(self, owner_token_hash: str) -> dict[str, int]:
        activity = PracticeActivity.read(self._session_repository, owner_token_hash)
        today = datetime.now(VIETNAM_TZ).date()
        active_dates = {d for d in activity.days if d <= today}
        progress = practice_progress(active_dates, today, None)
        finished_answers: list[Answer] = []
        latest_answer_rows: list[Answer] = []
        completed_sessions = 0

        for session in activity.sessions:
            completed_sessions += int(session.state is SessionState.COMPLETED)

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

        valid_citation = sum(
            self._has_valid_citation(answer, evaluation)
            for answer in finished_answers
            if (evaluation := evaluations.get(answer.ref)) is not None
        )
        # Legacy edits and explicit retries can refer to the very same source.
        improved_sources = self._improved_revision_sources(finished_answers, evaluations)
        for session in activity.sessions:
            if not session.repractice or session.state is not SessionState.COMPLETED:
                continue
            target = max(activity.answers[session.id], key=lambda a: a.revision, default=None)
            if target is None or session.repractice.answer_ref in improved_sources:
                continue
            comparison = compare_repractice(
                session, target, evaluations.get(target.ref), self._session_repository,
                self._evaluation_repository, self._content_repository,
            )
            if comparison and comparison.improved:
                improved_sources.add(comparison.source.answer_ref)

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

        counts: dict[date, int] = defaultdict(int)
        for day in active_dates:
            counts[week_start(day)] += 1
        targets = self._account_repository.goal_history(owner_token_hash) if self._account_repository else {}
        runs = self._replay_repository.list_replay_runs_by_owner(owner_token_hash) if self._replay_repository else ()

        active_plan = self._learning_path_repository.get_active_plan(owner_token_hash)
        stages = active_plan.plan_payload.get("stages", ()) if active_plan else ()
        completed_stages = sum(
            1
            for stage in stages
            if isinstance(stage, dict) and stage.get("status") == "completed"
        )

        skill_progress = self._skill_progress(activity, evaluations)
        return {
            "daily-streak": progress.longest_streak,
            "daily-streak-current": progress.current_streak,
            "weekly-streak": progress.longest_week_streak,
            "weekly-streak-current": progress.current_week_streak,
            "goal-weeks": count_goal_weeks(counts, targets),
            "question-explorer": len({canonical_catalog_slug(a.question_ref.id) for a in latest_answer_rows}),
            "replay-explorer": sum(bool(set(run.visited_node_ids) - {run.root_node_id}) for run in runs),
            "first-answer": len(latest_answer_rows),
            "first-evaluation": len(evaluations),
            "first-session": completed_sessions,
            "weekly-rhythm": max(counts.values(), default=0),
            "persistent-practice": len(active_dates),
            "evidence-answer": valid_citation,
            "improved-revision": len(improved_sources),
            "topic-explorer": len(categories),
            "rising-skill": skill_progress,
            "learning-milestone": min(completed_stages, 1),
        }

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
    def _improved_revision_sources(
        answers: list[Answer],
        evaluations: dict[AnswerRevisionRef, EvaluationResult],
    ) -> set[AnswerRevisionRef]:
        improved: set[AnswerRevisionRef] = set()
        revisions_by_answer_id: dict[str, list[Answer]] = defaultdict(list)
        for answer in answers:
            revisions_by_answer_id[str(answer.id)].append(answer)

        for revisions in revisions_by_answer_id.values():
            revisions.sort(key=lambda answer: answer.revision)
            for previous, current in zip(revisions, revisions[1:]):
                if (
                    previous.session_id != current.session_id
                    or previous.question_ref != current.question_ref
                    or previous.rubric_ref != current.rubric_ref
                ):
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
                    improved.add(previous.ref)
                    break  # Legacy edits count once per answer ID.
        return improved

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
            if any(
                _SKILL_STATUS_RANK[current.display_status]
                > _SKILL_STATUS_RANK[previous.display_status]
                for previous, current in zip(observations, observations[1:])
            ):
                best_progress += 1
        return best_progress


__all__ = ["BadgeService", "VIETNAM_TZ"]
