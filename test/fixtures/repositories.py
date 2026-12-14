"""In-memory repository fakes implementing F03 protocols without sqlite3."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import RLock
from uuid import uuid4

from source.Model.competency_profile import CompetencyProfileEntry
from source.Model.evaluation import AnswerRevisionRef, EvaluationResult, EvaluationStatus
from source.Model.exercise import Exercise
from source.Model.ids import (
    AnswerId,
    EvaluationId,
    ExerciseId,
    QuestionId,
    RubricId,
    SessionId,
    SkillId,
    SourceId,
    VersionedRef,
)
from source.Model.interview import Answer, Session, SessionState
from source.Model.question import (
    LicenseStatus,
    Question,
    ReviewStatus,
    Rubric,
    Skill,
    SourceMetadata,
)
from source.Model.repositories.interfaces import (
    AnswerLockedError,
    DuplicateRecordError,
    DuplicateSubmissionConflictError,
    EvaluationInProgressError,
    EvaluationRetryNotAllowedError,
    RecordNotFoundError,
    RETRYABLE_EVALUATION_FAILURES,
    SessionExpiredRepositoryError,
)


class InMemoryRepositoryStore:
    """Deterministic in-memory implementation of Content, Session, and Evaluation protocols."""

    def __init__(self) -> None:
        self._skills: dict[SkillId, Skill] = {}
        self._sources: dict[SourceId, SourceMetadata] = {}
        self._rubrics: dict[tuple[RubricId, int], Rubric] = {}
        self._questions: dict[tuple[QuestionId, int], Question] = {}
        self._exercises: dict[tuple[ExerciseId, int], Exercise] = {}
        self._sessions: dict[SessionId, Session] = {}
        self._answers: dict[tuple[AnswerId, int], Answer] = {}
        self._submissions: dict[tuple[SessionId, str], tuple[AnswerId, int]] = {}
        self._drafts: dict[tuple[SessionId, QuestionId, int], str] = {}
        self._history_saved: set[SessionId] = set()
        self._evaluations: dict[tuple[EvaluationId, int], EvaluationResult] = {}
        self._profiles: dict[str, tuple[CompetencyProfileEntry, ...]] = {}
        self._evaluation_lock = RLock()

    # ContentRepository
    def save_skill(self, skill: Skill) -> None:
        self._skills[skill.id] = skill

    def list_skills(self) -> tuple[Skill, ...]:
        return tuple(self._skills.values())

    def save_source(self, source: SourceMetadata) -> None:
        self._sources[source.id] = source

    def get_source(self, source_id: SourceId) -> SourceMetadata | None:
        return self._sources.get(source_id)

    def save_rubric(self, rubric: Rubric) -> None:
        key = (rubric.id, rubric.version)
        existing = self._rubrics.get(key)
        if existing is not None and existing != rubric:
            raise DuplicateRecordError(f"Rubric {key} already exists with different content.")
        self._rubrics[key] = rubric

    def get_rubric(self, ref: VersionedRef[RubricId]) -> Rubric | None:
        return self._rubrics.get((ref.id, ref.version))

    def save_question(self, question: Question) -> None:
        key = (question.id, question.version)
        existing = self._questions.get(key)
        if existing is not None and existing != question:
            raise DuplicateRecordError(f"Question {key} already exists with different content.")
        self._questions[key] = question

    def get_question(
        self, ref: VersionedRef[QuestionId], *, active_only: bool = False,
    ) -> Question | None:
        return self._questions.get((ref.id, ref.version))

    def list_approved_questions(
        self,
        *,
        role: str,
        level: str,
        language: str,
    ) -> tuple[Question, ...]:
        latest_by_id: dict[QuestionId, Question] = {}
        for question in self._questions.values():
            if (question.role, question.level, question.language) != (role, level, language):
                continue
            if question.review.status is not ReviewStatus.APPROVED:
                continue
            source = self._sources.get(question.source_id)
            if source is None or source.license_status is not LicenseStatus.VERIFIED:
                continue
            prev = latest_by_id.get(question.id)
            if prev is None or question.version > prev.version:
                latest_by_id[question.id] = question
        return tuple(latest_by_id.values())

    def save_exercise(self, exercise: Exercise) -> None:
        key = (exercise.id, exercise.version)
        existing = self._exercises.get(key)
        if existing is not None and existing != exercise:
            raise DuplicateRecordError(f"Exercise {key} already exists with different content.")
        self._exercises[key] = exercise

    def get_exercise(self, ref: VersionedRef[ExerciseId]) -> Exercise | None:
        return self._exercises.get((ref.id, ref.version))

    def list_approved_exercises(self) -> tuple[Exercise, ...]:
        latest_by_id: dict[ExerciseId, Exercise] = {}
        for exercise in self._exercises.values():
            if exercise.review.status is not ReviewStatus.APPROVED:
                continue
            source = self._sources.get(exercise.source_id)
            if source is None or source.license_status is not LicenseStatus.VERIFIED:
                continue
            prev = latest_by_id.get(exercise.id)
            if prev is None or exercise.version > prev.version:
                latest_by_id[exercise.id] = exercise
        return tuple(latest_by_id.values())

    # SessionRepository
    def create_session(self, session: Session) -> Session:
        if session.repractice:
            for opened in self.list_sessions_by_owner(session.owner_token_hash):
                if (opened.state is SessionState.IN_PROGRESS and opened.repractice == session.repractice
                        and opened.question_refs == session.question_refs):
                    return opened
        if session.id in self._sessions:
            raise DuplicateRecordError(f"Session {session.id} already exists.")
        self._sessions[session.id] = session
        return session

    def get_session(self, session_id: SessionId) -> Session | None:
        return self._sessions.get(session_id)

    def list_history_sessions_by_owner(self, owner_token_hash: str) -> tuple[Session, ...]:
        return tuple(
            session for session in self.list_sessions_by_owner(owner_token_hash)
            if session.answer_refs or session.id in self._history_saved
            or session.state in {SessionState.COMPLETED, SessionState.ENDED_EARLY}
        )

    def list_submission_times_by_owner(
        self, owner_token_hash: str
    ) -> tuple[tuple[SessionId, datetime], ...]:
        return tuple(
            (session.id, answer.submitted_at)
            for session in self.list_sessions_by_owner(owner_token_hash)
            for answer in self.list_answers_for_session(session.id)
        )

    def list_sessions_by_owner(self, owner_token_hash: str) -> tuple[Session, ...]:
        return tuple(
            session
            for session in self._sessions.values()
            if session.owner_token_hash == owner_token_hash
        )

    def update_session(self, session: Session) -> Session:
        if session.id not in self._sessions:
            raise RecordNotFoundError(f"Session {session.id} does not exist.")
        existing = self._sessions[session.id]
        merged = replace(
            session,
            elapsed_seconds=max(existing.elapsed_seconds, session.elapsed_seconds),
            custom_title=session.custom_title if session.custom_title is not None else existing.custom_title,
        )
        self._sessions[session.id] = merged
        return merged

    def record_session_elapsed(self, session_id: SessionId, elapsed_seconds: int) -> Session:
        session = self._sessions.get(session_id)
        if session is None:
            raise RecordNotFoundError(f"Session {session_id} does not exist.")
        if session.state is not SessionState.IN_PROGRESS:
            return session
        next_elapsed = max(session.elapsed_seconds, max(0, int(elapsed_seconds)))
        updated = replace(session, elapsed_seconds=next_elapsed)
        self._sessions[session_id] = updated
        return updated

    def update_session_title(self, session_id: SessionId, custom_title: str | None) -> Session:
        session = self._sessions.get(session_id)
        if session is None:
            raise RecordNotFoundError(f"Session {session_id} does not exist.")
        cleaned = " ".join(custom_title.strip().split()) if custom_title and custom_title.strip() else None
        if cleaned is not None and len(cleaned) > 120:
            raise ValueError("Session custom_title must not exceed 120 characters.")
        updated = replace(session, custom_title=cleaned)
        self._sessions[session_id] = updated
        return updated

    def advance_session(self, session_id: SessionId, from_question_index: int) -> Session:
        session = self._sessions[session_id]
        if session.state is SessionState.COMPLETED and from_question_index == len(session.question_refs) - 1:
            return session
        if session.state is not SessionState.IN_PROGRESS:
            raise AnswerLockedError("This session cannot advance.")
        if session.current_index > 0 and from_question_index == session.current_index - 1:
            return session
        if from_question_index != session.current_index:
            raise AnswerLockedError("The current question has changed.")
        if not any(a.question_ref == session.current_question_ref for a in self.list_answers_for_session(session_id)):
            raise AnswerLockedError("Submit an answer before advancing.")
        index = session.current_index + 1
        next_state = SessionState.COMPLETED if index == len(session.question_refs) else SessionState.IN_PROGRESS
        return self.update_session(replace(session, current_index=index, state=next_state, updated_at=datetime.now(UTC)))

    def resume_ended_session(self, session_id: SessionId) -> Session:
        session = self._sessions[session_id]
        if session.state is not SessionState.ENDED_EARLY:
            return session
        answered = {answer.question_ref for answer in self.list_answers_for_session(session_id)}
        index = next((i for i, question in enumerate(session.question_refs) if question not in answered), len(session.question_refs))
        state = SessionState.IN_PROGRESS if index < len(session.question_refs) else SessionState.COMPLETED
        return self.update_session(replace(session, current_index=index, state=state, updated_at=datetime.now(UTC)))

    def save_answer(self, answer: Answer) -> tuple[Answer, bool]:
        session = self._sessions.get(answer.session_id)
        if session is None:
            raise RecordNotFoundError(f"Session {answer.session_id} does not exist.")

        if answer.client_submission_id is not None:
            sub_key = (answer.session_id, answer.client_submission_id)
            existing_key = self._submissions.get(sub_key)
            if existing_key is not None:
                existing = self._answers[existing_key]
                if (
                    existing.question_ref == answer.question_ref
                    and existing.text == answer.text
                ):
                    return existing, True
                raise DuplicateSubmissionConflictError(
                    "client_submission_id already bound to different answer content.",
                    existing_answer=existing,
                )

        ans_key = (answer.id, answer.revision)
        if ans_key in self._answers:
            existing = self._answers[ans_key]
            if existing == answer:
                return existing, True
            raise DuplicateRecordError(f"Answer {ans_key} already exists with different content.")

        if session.state is not SessionState.IN_PROGRESS or session.current_question_ref != answer.question_ref:
            raise AnswerLockedError("This question is no longer active.")
        if any(item.question_ref == answer.question_ref for item in self.list_answers_for_session(answer.session_id)):
            raise AnswerLockedError("The submitted answer is locked.")

        self._answers[ans_key] = answer
        self._drafts.pop((answer.session_id, answer.question_ref.id, answer.question_ref.version), None)
        if answer.client_submission_id is not None:
            self._submissions[(answer.session_id, answer.client_submission_id)] = ans_key
        if answer.ref not in session.answer_refs:
            self._sessions[session.id] = replace(
                session,
                answer_refs=(*session.answer_refs, answer.ref),
                updated_at=answer.submitted_at,
            )
        return answer, False

    def get_answer(self, ref: AnswerRevisionRef) -> Answer | None:
        return self._answers.get((ref.id, ref.revision))

    def get_latest_answer(self, answer_id: AnswerId) -> Answer | None:
        candidates = [
            ans for (aid, _rev), ans in self._answers.items() if aid == answer_id
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda item: item.revision)

    def list_answers_for_session(self, session_id: SessionId) -> tuple[Answer, ...]:
        items = [ans for ans in self._answers.values() if ans.session_id == session_id]
        items.sort(key=lambda item: (item.submitted_at, item.id, item.revision))
        return tuple(items)

    def get_draft(self, session_id: SessionId, question_ref: VersionedRef[QuestionId]) -> str | None:
        return self._drafts.get((session_id, question_ref.id, question_ref.version))

    def save_draft(self, session_id: SessionId, question_ref: VersionedRef[QuestionId], text: str, *, keep_in_history: bool = False) -> None:
        session = self._sessions[session_id]
        if session.state is not SessionState.IN_PROGRESS or session.current_question_ref != question_ref:
            raise AnswerLockedError("This question is no longer active.")
        if any(a.question_ref == question_ref for a in self.list_answers_for_session(session_id)):
            raise AnswerLockedError("The submitted answer is locked.")
        self._drafts[(session_id, question_ref.id, question_ref.version)] = text
        if keep_in_history:
            self._history_saved.add(session_id)

    def discard_draft(self, session_id: SessionId, question_ref: VersionedRef[QuestionId]) -> None:
        session = self._sessions[session_id]
        if session.state is not SessionState.IN_PROGRESS or session.current_question_ref != question_ref:
            raise AnswerLockedError("This question is no longer active.")
        if any(a.question_ref == question_ref for a in self.list_answers_for_session(session_id)):
            raise AnswerLockedError("The submitted answer is locked.")
        self._drafts.pop((session_id, question_ref.id, question_ref.version), None)
        self._history_saved.discard(session_id)

    def discard_session(self, session_id: SessionId, question_ref: VersionedRef[QuestionId]) -> Session | None:
        session = self._sessions.get(session_id)
        if session is None:
            return None
        if session.state is SessionState.EXPIRED:
            raise SessionExpiredRepositoryError("The practice session has expired.")
        if session.state is not SessionState.IN_PROGRESS:
            return None
        if session.current_question_ref != question_ref:
            raise AnswerLockedError("The current question has changed.")
        answered = {a.question_ref for a in self.list_answers_for_session(session_id)}
        self._drafts = {key: text for key, text in self._drafts.items() if key[0] != session_id}
        self._history_saved.discard(session_id)
        if not answered:
            self._sessions.pop(session_id)
            return None
        all_answered = set(session.question_refs) <= answered
        updated = replace(session, state=SessionState.COMPLETED if all_answered else SessionState.ENDED_EARLY,
                          current_index=len(session.question_refs) if all_answered else session.current_index,
                          updated_at=datetime.now(UTC))
        self._sessions[session_id] = updated
        return updated

    # EvaluationRepository
    def claim_evaluation(
        self, answer_ref: AnswerRevisionRef,
        question_ref: VersionedRef[QuestionId], rubric_ref: VersionedRef[RubricId],
    ) -> EvaluationResult:
        with self._evaluation_lock:
            completed = self.get_completed_evaluation_for_answer(answer_ref)
            if completed is not None:
                return completed
            latest = self.get_latest_evaluation_for_answer(answer_ref)
            now = datetime.now(UTC)
            if latest is not None and latest.status is EvaluationStatus.PROCESSING:
                if latest.evaluated_at is not None and now - latest.evaluated_at < timedelta(minutes=15):
                    raise EvaluationInProgressError("Evaluation is already processing.")
                self._evaluations[(latest.id, latest.version)] = replace(
                    latest, status=EvaluationStatus.FAILED,
                    failure_code="EVALUATION_INTERRUPTED",
                    failure_message="The prior evaluation was interrupted.",
                )
            elif latest is not None and latest.status is EvaluationStatus.PENDING:
                claim = replace(latest, status=EvaluationStatus.PROCESSING, evaluated_at=now)
                self._evaluations[(claim.id, claim.version)] = claim
                return claim
            elif latest is not None and latest.status is EvaluationStatus.FAILED:
                if latest.failure_code not in RETRYABLE_EVALUATION_FAILURES:
                    raise EvaluationRetryNotAllowedError("This evaluation failure cannot be retried.")
            claim = EvaluationResult(
                id=latest.id if latest is not None else EvaluationId(f"evaluation.{uuid4().hex[:12]}"),
                version=latest.version + 1 if latest is not None else 1,
                status=EvaluationStatus.PROCESSING,
                answer_ref=answer_ref, question_ref=question_ref, rubric_ref=rubric_ref,
                evaluated_at=now,
            )
            self._evaluations[(claim.id, claim.version)] = claim
            return claim

    def prepare_evaluation(
        self, answer_ref: AnswerRevisionRef,
        question_ref: VersionedRef[QuestionId], rubric_ref: VersionedRef[RubricId],
        *, retry_failed: bool = False, recover_interrupted: bool = False,
    ) -> EvaluationResult:
        with self._evaluation_lock:
            latest = self.get_latest_evaluation_for_answer(answer_ref)
            if latest is not None:
                if latest.status in (EvaluationStatus.COMPLETED, EvaluationStatus.PENDING):
                    return latest
                if latest.status is EvaluationStatus.PROCESSING:
                    if latest.evaluated_at and datetime.now(UTC) - latest.evaluated_at < timedelta(minutes=15):
                        return latest
                    if not recover_interrupted and not retry_failed:
                        return latest
                    self._evaluations[(latest.id, latest.version)] = replace(
                        latest, status=EvaluationStatus.FAILED, failure_code="EVALUATION_INTERRUPTED",
                        failure_message="The prior evaluation was interrupted.",
                    )
                elif latest.status is EvaluationStatus.FAILED:
                    if not retry_failed and not (recover_interrupted and latest.failure_code == "EVALUATION_INTERRUPTED"):
                        return latest
                    if latest.failure_code not in RETRYABLE_EVALUATION_FAILURES:
                        raise EvaluationRetryNotAllowedError("This evaluation failure cannot be retried.")
            pending = EvaluationResult(
                id=latest.id if latest else EvaluationId(f"evaluation.{uuid4().hex[:12]}"),
                version=latest.version + 1 if latest else 1, status=EvaluationStatus.PENDING,
                answer_ref=answer_ref, question_ref=question_ref, rubric_ref=rubric_ref,
            )
            self._evaluations[(pending.id, pending.version)] = pending
            return pending

    def complete_evaluation(self, claim: EvaluationResult, result: EvaluationResult) -> EvaluationResult:
        with self._evaluation_lock:
            if self._evaluations.get((claim.id, claim.version)) != claim:
                raise EvaluationInProgressError("Evaluation claim is no longer active.")
            if result.status is not EvaluationStatus.COMPLETED or (
                result.id, result.version, result.answer_ref, result.question_ref, result.rubric_ref
            ) != (
                claim.id, claim.version, claim.answer_ref, claim.question_ref, claim.rubric_ref
            ):
                raise ValueError("Completed result must match the reserved attempt.")
            self._evaluations[(claim.id, claim.version)] = result
            return result

    def fail_evaluation(self, claim: EvaluationResult, code: str, message: str) -> EvaluationResult:
        with self._evaluation_lock:
            if self._evaluations.get((claim.id, claim.version)) != claim:
                raise EvaluationInProgressError("Evaluation claim is no longer active.")
            failed = replace(claim, status=EvaluationStatus.FAILED,
                             failure_code=code, failure_message=message,
                             evaluated_at=datetime.now(UTC))
            self._evaluations[(claim.id, claim.version)] = failed
            return failed

    def save_evaluation(self, result: EvaluationResult, *, reuse_completed: bool = False) -> EvaluationResult:
        if reuse_completed:
            existing = self.get_completed_evaluation_for_answer(result.answer_ref)
            if existing is not None:
                return existing
        key = (result.id, result.version)
        existing = self._evaluations.get(key)
        if existing is not None and existing != result:
            raise DuplicateRecordError(f"Evaluation {key} already exists with different content.")
        self._evaluations[key] = result
        return result

    def get_evaluation(
        self,
        evaluation_id: EvaluationId,
        version: int | None = None,
    ) -> EvaluationResult | None:
        if version is not None:
            return self._evaluations.get((evaluation_id, version))
        candidates = [
            ev for (eid, _ver), ev in self._evaluations.items() if eid == evaluation_id
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda item: item.version)

    def get_completed_evaluation_for_answer(
        self,
        answer_ref: AnswerRevisionRef,
    ) -> EvaluationResult | None:
        candidates = [
            ev
            for ev in self._evaluations.values()
            if ev.answer_ref == answer_ref and ev.status is EvaluationStatus.COMPLETED
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda item: item.version)

    def get_latest_evaluation_for_answer(
        self,
        answer_ref: AnswerRevisionRef,
    ) -> EvaluationResult | None:
        candidates = [
            ev for ev in self._evaluations.values() if ev.answer_ref == answer_ref
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda item: item.version)

    # CompetencyProfileRepository
    def replace_competency_profile(
        self, owner_token_hash: str, entries: tuple[CompetencyProfileEntry, ...]
    ) -> None:
        self._profiles[owner_token_hash] = tuple(entries)

    def list_competency_profile(
        self, owner_token_hash: str
    ) -> tuple[CompetencyProfileEntry, ...]:
        return self._profiles.get(owner_token_hash, ())


__all__ = ["InMemoryRepositoryStore"]
