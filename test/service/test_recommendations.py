"""I06 acceptance checks for reviewed exercise selection and targeted practice."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
import json
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient

from source.config import ProviderMode, Settings
from source.Model.evaluation import (
    AnswerRevisionRef,
    CriterionCheck,
    CriterionStatus,
    EvaluationResult,
    EvaluationStatus,
)
from source.Model.ids import AnswerId, CriterionId, EvaluationId, ExerciseId
from source.Model.interview import Answer, SessionState
from source.Model.question import ReviewMetadata
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.main import create_app
from source.service.recommendation_service import RecommendationService
from source.service.providers.antigravity_provider import AntigravityProvider
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError
from test.fixtures.repositories import InMemoryRepositoryStore
from test.fixtures.session_flow import ensure_authenticated_client


class EmptyExerciseStore(InMemoryRepositoryStore):
    def list_approved_exercises(self):  # type: ignore[override]
        return ()


class SingleVariantStore(InMemoryRepositoryStore):
    only_question_id: str | None = None

    def list_approved_questions(self, *, role: str, level: str, language: str):  # type: ignore[override]
        questions = super().list_approved_questions(role=role, level=level, language=language)
        if self.only_question_id is None:
            return questions
        return tuple(
            question for question in questions
            if question.category != "technical_case" or question.id == self.only_question_id
        )


class BrokenPrerequisiteStore(InMemoryRepositoryStore):
    def list_approved_exercises(self):  # type: ignore[override]
        return tuple(
            replace(item, prerequisite_ids=(ExerciseId("exercise.missing"),))
            if item.id == "exercise.backend.rollback_invariant_test" else item
            for item in super().list_approved_exercises()
        )


def _app(tmp_path: Path, store: InMemoryRepositoryStore):
    return create_app(
        settings=Settings(
            provider=ProviderMode.FIXTURE,
            database_path=tmp_path / "unused.sqlite3",
            gemini_timeout_seconds=10.0,
        ),
        content_repo=store,
        session_repo=store,
        evaluation_repo=store,
    )


def _store_complete_session(
    store: InMemoryRepositoryStore,
    session,
    target_question,
    *,
    target_answer_id: str,
    target_answer_text: str,
) -> Answer:
    target_answer = None
    for index, question_ref in enumerate(session.question_refs):
        question = store.get_question(question_ref)
        assert question is not None
        active = store.get_session(session.id)
        assert active is not None
        store.update_session(replace(
            active, current_index=index, state=SessionState.IN_PROGRESS
        ))
        is_target = question.ref == target_question.ref
        answer = Answer(
            id=AnswerId(target_answer_id if is_target else f"answer.coverage.{session.id}.{index}"),
            revision=1,
            session_id=session.id,
            question_ref=question.ref,
            rubric_ref=question.rubric_ref,
            text=target_answer_text if is_target else f"Coverage answer {index}.",
            submitted_at=datetime.now(UTC),
        )
        store.save_answer(answer)
        if is_target:
            target_answer = answer
    assert target_answer is not None
    store.update_session(replace(
        session,
        current_index=len(session.question_refs),
        state=SessionState.COMPLETED,
    ))
    return target_answer


def _evaluated_answer(
    client: TestClient,
    store: InMemoryRepositoryStore,
    *,
    target_status: CriterionStatus = CriterionStatus.UNMET,
    additional_unmet_types: tuple[str, ...] = (),
) -> tuple[str, AnswerRevisionRef, CriterionId]:
    ensure_authenticated_client(client)
    response = client.post("/api/sessions", json={})
    assert response.status_code == 201
    session_id = response.json()["session_id"]
    session = store.get_session(session_id)
    assert session is not None
    question = next(
        store.get_question(ref) for ref in session.question_refs
        if store.get_question(ref).category == "technical_case"  # type: ignore[union-attr]
    )
    assert question is not None
    rubric = store.get_rubric(question.rubric_ref)
    assert rubric is not None
    target = next(item for item in rubric.criteria if item.criterion_type == "test_design")
    answer = Answer(
        id=AnswerId("answer.i06.synthetic"),
        revision=1,
        session_id=session.id,
        question_ref=question.ref,
        rubric_ref=question.rubric_ref,
        text="A synthetic response that omits the rollback test.",
        submitted_at=datetime.now(UTC),
    )
    for index, question_ref in enumerate(session.question_refs):
        active = store.get_session(session.id)
        assert active is not None
        store.update_session(replace(
            active, current_index=index, state=SessionState.IN_PROGRESS
        ))
        if question_ref == question.ref:
            store.save_answer(answer)
            continue
        other_question = store.get_question(question_ref)
        assert other_question is not None
        store.save_answer(Answer(
            id=AnswerId(f"answer.i06.coverage.{index}"),
            revision=1,
            session_id=session.id,
            question_ref=other_question.ref,
            rubric_ref=other_question.rubric_ref,
            text=f"Coverage answer for question {index}.",
            submitted_at=datetime.now(UTC),
        ))
    store.update_session(replace(
        store.get_session(session.id),
        current_index=len(session.question_refs),
        state=SessionState.COMPLETED,
    ))
    checks = tuple(
        CriterionCheck(
            criterion_id=item.id,
            status=(
                target_status
                if item.id == target.id
                else (
                    CriterionStatus.UNMET
                    if item.criterion_type in additional_unmet_types
                    else CriterionStatus.MET
                )
            ),
            score=(
                (None if target_status is CriterionStatus.INSUFFICIENT_EVIDENCE else 1)
                if item.id == target.id
                else (1 if item.criterion_type in additional_unmet_types else item.max_score)
            ),
            evidence=(),
            explanation=(
                "Rollback test is missing."
                if item.id == target.id
                else (
                    "Atomicity invariant is missing."
                    if item.criterion_type in additional_unmet_types
                    else "Met."
                )
            ),
            unresolved_reason=(
                "The answer refers to unavailable material."
                if item.id == target.id and target_status is CriterionStatus.INSUFFICIENT_EVIDENCE
                else None
            ),
        )
        for item in rubric.criteria
    )
    result = EvaluationResult(
        id=EvaluationId("evaluation.i06.synthetic"),
        version=1,
        status=EvaluationStatus.COMPLETED,
        answer_ref=answer.ref,
        question_ref=question.ref,
        rubric_ref=question.rubric_ref,
        criterion_checks=checks,
        total_score=(
            None if target_status is CriterionStatus.INSUFFICIENT_EVIDENCE
            else sum(check.score for check in checks if check.score is not None)
        ),
        maximum_score=rubric.maximum_score,
    )
    store.save_evaluation(result)
    return session_id, answer.ref, target.id


def test_i06_orders_prerequisites_and_keeps_guidance_after_practice_retirement(tmp_path: Path) -> None:
    store = InMemoryRepositoryStore()
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, answer_ref, criterion_id = _evaluated_answer(client, store)
        response = client.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        suggestions = response.json()["recommendations"]
        ids = [item["exercise_id"] for item in suggestions]
        prerequisite_id = "exercise.backend.atomic_transaction_locking"
        target_id = "exercise.backend.rollback_invariant_test"
        assert ids.index(prerequisite_id) < ids.index(target_id)
        target = next(item for item in suggestions if item["exercise_id"] == target_id)
        assert target["matched_gap"]["criterion_id"] == criterion_id
        assert target["matched_gap"]["answer_ref"] == {
            "id": answer_ref.id,
            "revision": answer_ref.revision,
        }
        assert target["recommendation_reason"]
        assert target["eligible_alternate_question_available"] is False

        detail = client.get(f"/api/exercises/{target_id}?version=1")
        assert detail.status_code == 200
        assert detail.json()["instructions"]
        assert detail.json()["prerequisite_ids"] == [prerequisite_id]
        assert detail.json()["source"]["source_id"]

        practice = client.post(
            f"/api/sessions/{session_id}/answers/{answer_ref.id}/practice",
            json={
                "answer_revision": answer_ref.revision,
                "criterion_id": criterion_id,
                "exercise_id": target_id,
            },
        )
        assert practice.status_code == 410
        assert practice.json()["error_code"] == "FEATURE_RETIRED"
        assert store.get_answer(answer_ref) is not None
        original_session = store.get_session(session_id)
        assert len(store.list_sessions_by_owner(original_session.owner_token_hash)) == 1


def test_i06_unresolved_evidence_never_creates_a_gap(tmp_path: Path) -> None:
    store = InMemoryRepositoryStore()
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, _, _ = _evaluated_answer(
            client, store, target_status=CriterionStatus.INSUFFICIENT_EVIDENCE
        )
        response = client.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        assert response.json()["recommendations"] == []
        assert response.json()["unmatched_skill_ids"] == []
        assert "Chưa ghi nhận điểm thiếu" in response.json()["message"]


def test_i06_completed_answer_cannot_be_revised_after_submission(tmp_path: Path) -> None:
    store = InMemoryRepositoryStore()
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, answer_ref, _ = _evaluated_answer(client, store)
        original = store.get_answer(answer_ref)
        assert original is not None
        question = store.get_question(original.question_ref)
        assert question is not None
        revised = client.post(
            f"/api/sessions/{session_id}/answers",
            json={
                "question_id": question.id,
                "question_version": question.version,
                "client_submission_id": "i06-revision-attempt",
                "text": "A revised answer awaiting evaluation.",
            },
        )
        assert revised.status_code == 409
        assert revised.json()["error_code"] == "INVALID_STATE_TRANSITION"
        response = client.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        assert response.json()["recommendations"]


def test_i06_no_reviewed_match_is_explicit_and_foreign_session_is_forbidden(tmp_path: Path) -> None:
    store = EmptyExerciseStore()
    app = _app(tmp_path, store)
    with TestClient(app) as owner, TestClient(app) as stranger:
        ensure_authenticated_client(stranger)
        session_id, _, _ = _evaluated_answer(owner, store)
        response = owner.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        assert response.json()["recommendations"] == []
        assert response.json()["unmatched_skill_ids"] == ["skill.backend.data_consistency"]
        assert stranger.get(f"/api/sessions/{session_id}/exercises").status_code == 403
        assert owner.get("/api/exercises/exercise.unknown").status_code == 404


def test_retired_practice_still_checks_session_ownership(tmp_path: Path) -> None:
    store = SingleVariantStore()
    app = _app(tmp_path, store)
    with TestClient(app) as owner, TestClient(app) as stranger:
        ensure_authenticated_client(stranger)
        session_id, answer_ref, criterion_id = _evaluated_answer(owner, store)
        original = store.get_answer(answer_ref)
        assert original is not None
        store.only_question_id = original.question_ref.id
        url = f"/api/sessions/{session_id}/answers/{answer_ref.id}/practice"
        payload = {
            "answer_revision": answer_ref.revision,
            "criterion_id": criterion_id,
            "exercise_id": "exercise.backend.rollback_invariant_test",
        }
        assert stranger.post(url, json=payload).status_code == 403
        assert owner.post(url, json={**payload, "answer_revision": 2}).status_code == 410
        assert owner.post(url, json=payload).status_code == 410
        suggestions = owner.get(f"/api/sessions/{session_id}/exercises").json()["recommendations"]
        assert all(not item["eligible_alternate_question_available"] for item in suggestions)


def test_i06_draft_rubric_variant_cannot_be_used_for_practice(
    tmp_path: Path, monkeypatch,
) -> None:
    store = InMemoryRepositoryStore()
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, answer_ref, criterion_id = _evaluated_answer(client, store)
        answer = store.get_answer(answer_ref)
        assert answer is not None
        original = store.get_question(answer.question_ref)
        assert original is not None
        candidate_refs = {
            question.rubric_ref
            for question in store.list_approved_questions(
                role=original.role, level=original.level, language=original.language,
            )
            if question.id != original.id and question.category == original.category
        }
        assert candidate_refs
        original_get_rubric = store.get_rubric

        def get_rubric_with_draft_variants(ref):
            rubric = original_get_rubric(ref)
            return replace(rubric, review=ReviewMetadata()) if ref in candidate_refs else rubric

        monkeypatch.setattr(store, "get_rubric", get_rubric_with_draft_variants)
        listed = client.get(f"/api/sessions/{session_id}/exercises")
        assert listed.status_code == 200
        assert listed.json()["recommendations"]
        assert all(
            not item["eligible_alternate_question_available"]
            for item in listed.json()["recommendations"]
        )
        practice = client.post(
            f"/api/sessions/{session_id}/answers/{answer_ref.id}/practice",
            json={
                "answer_revision": answer_ref.revision,
                "criterion_id": criterion_id,
                "exercise_id": "exercise.backend.rollback_invariant_test",
            },
        )
        assert practice.status_code == 410


def test_i06_invalid_prerequisite_chain_is_not_recommended(tmp_path: Path) -> None:
    store = BrokenPrerequisiteStore()
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, _, _ = _evaluated_answer(client, store)
        service: RecommendationService = app.state.container.recommendation_service
        original = next(
            item for item in store.list_approved_exercises()
            if item.id == "exercise.backend.rollback_invariant_test"
        )
        catalog = {original.id: original}
        assert service._ordered_chain(original, catalog) is None
        other = next(
            item for item in store.list_approved_exercises()
            if item.id == "exercise.backend.atomic_transaction_locking"
        )
        cyclic = replace(other, prerequisite_ids=(original.id,))
        assert service._ordered_chain(original, {original.id: original, cyclic.id: cyclic}) is None
        response = client.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        assert response.json()["recommendations"] == []
        assert response.json()["unmatched_skill_ids"] == ["skill.backend.data_consistency"]


def test_i06_sqlite_repository_serves_seeded_reviewed_exercises(tmp_path: Path) -> None:
    store = SQLiteRepositoryStore(tmp_path / "i06.sqlite3")
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, _, _ = _evaluated_answer(client, store)
        response = client.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        assert any(
            item["exercise_id"] == "exercise.backend.rollback_invariant_test"
            for item in response.json()["recommendations"]
        )


def test_shared_exercise_keeps_gap_guidance_but_cannot_create_practice(tmp_path: Path) -> None:
    store = InMemoryRepositoryStore()
    app = _app(tmp_path, store)
    with TestClient(app) as client:
        session_id, answer_ref, _ = _evaluated_answer(
            client, store, additional_unmet_types=("invariant_preservation",)
        )
        response = client.get(f"/api/sessions/{session_id}/exercises")
        assert response.status_code == 200
        shared = [
            item for item in response.json()["recommendations"]
            if item["exercise_id"] == "exercise.backend.rollback_invariant_test"
        ]
        saved_answer = store.get_answer(answer_ref)
        assert saved_answer is not None
        active_rubric = store.get_rubric(saved_answer.rubric_ref)
        assert active_rubric is not None
        expected_criteria = {
            str(c.id)
            for c in active_rubric.criteria
            if c.criterion_type in {"invariant_preservation", "test_design"}
        }
        assert len(expected_criteria) == 2
        assert {item["matched_gap"]["criterion_id"] for item in shared} == expected_criteria
        for item in shared:
            practice = client.post(
                f"/api/sessions/{session_id}/answers/{answer_ref.id}/practice",
                json={
                    "answer_revision": answer_ref.revision,
                    "criterion_id": item["matched_gap"]["criterion_id"],
                    "exercise_id": item["exercise_id"],
                },
            )
            assert practice.status_code == 410
            assert practice.json()["error_code"] == "FEATURE_RETIRED"


def test_i06_detail_uses_requested_reviewed_version(tmp_path: Path) -> None:
    store = InMemoryRepositoryStore()
    app = _app(tmp_path, store)
    exercise_ref = next(
        item.ref for item in store.list_approved_exercises()
        if item.id == "exercise.backend.rollback_invariant_test"
    )
    exercise = store.get_exercise(exercise_ref)
    assert exercise is not None
    store.save_exercise(replace(exercise, version=2, title="Revised rollback exercise"))
    store.save_exercise(replace(exercise, version=3, review=ReviewMetadata()))
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        old = client.get(f"/api/exercises/{exercise.id}?version=1")
        current = client.get(f"/api/exercises/{exercise.id}")
        draft = client.get(f"/api/exercises/{exercise.id}?version=3")
        assert old.status_code == current.status_code == 200
        assert old.json()["version"] == 1
        assert current.json()["version"] == 2
        assert current.json()["title"] == "Revised rollback exercise"
        assert draft.status_code == 404


def test_i06_antigravity_evaluation_flows_into_recommendations_without_another_call(
    tmp_path: Path, monkeypatch,
) -> None:
    """Exercise the merged E09 scoring/API path and I06 with a simulated agy result."""
    store = SQLiteRepositoryStore(tmp_path / "integrated.sqlite3")
    settings = Settings(
        provider=ProviderMode.ANTIGRAVITY,
        database_path=tmp_path / "integrated.sqlite3",
        gemini_timeout_seconds=10.0,
        antigravity_model="gemini-4-hydrogen-medium",
        antigravity_executable="agy.exe",
    )
    calls: list[str] = []
    rubric = None

    def fake_runner(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        assert rubric is not None
        calls.append(str(options["input"]))
        checks = {
            criterion.id: {
                "status": "unmet",
                "observation": "The synthetic answer omits this requirement.",
                "explanation": "The requirement is absent from the saved answer.",
                "satisfied_expected_indexes": [],
            }
            for criterion in rubric.criteria
        }
        output = json.dumps({
            "event": "result",
            "result": {
                "status": "SUCCESS",
                "structured_output": {"criterion_checks": checks},
            },
        })
        return subprocess.CompletedProcess(command, 0, output, "")

    provider = AntigravityProvider.from_settings(settings, runner=fake_runner)
    monkeypatch.setattr(provider, "executable_path", lambda: "agy.exe")
    app = create_app(
        settings=settings, interpreter=provider,
        content_repo=store, session_repo=store, evaluation_repo=store,
    )
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        opened = client.post("/api/sessions", json={})
        assert opened.status_code == 201
        session_id = opened.json()["session_id"]
        session = store.get_session(session_id)
        assert session is not None
        question = next(
            candidate for candidate in (
                store.get_question(ref) for ref in session.question_refs
            )
            if candidate is not None and candidate.category == "technical_case"
        )
        rubric = store.get_rubric(question.rubric_ref)
        assert rubric is not None
        answer = _store_complete_session(
            store,
            session,
            question,
            target_answer_id="answer.i06.antigravity",
            target_answer_text="Synthetic answer with no rubric requirements.",
        )
        evaluated = client.post(
            f"/api/sessions/{session_id}/answers/{answer.id}/evaluate",
            json={"answer_revision": answer.revision},
        )
        assert evaluated.status_code == 200
        client.app.state.container.evaluation_queue._executor.submit(lambda: None).result(timeout=5)
        result = client.get(
            f"/api/sessions/{session_id}/answers/{answer.id}/evaluations/{answer.revision}"
        )
        assert result.status_code == 200
        assert result.json()["result"]["model_id"] == settings.antigravity_model
        assert result.json()["result"]["total_score"] == 0

        recommendations = client.get(f"/api/sessions/{session_id}/exercises")
        assert recommendations.status_code == 200
        assert recommendations.json()["demo_mode_label"] is None
        assert recommendations.json()["recommendations"]
        assert all(item["recommendation_reason"] for item in recommendations.json()["recommendations"])
        first = recommendations.json()["recommendations"][0]
        assert first["eligible_alternate_question_available"] is False
        practice = client.post(
            f"/api/sessions/{session_id}/answers/{answer.id}/practice",
            json={
                "answer_revision": 1,
                "criterion_id": first["matched_gap"]["criterion_id"],
                "exercise_id": first["exercise_id"],
            },
        )
        assert practice.status_code == 410
        assert practice.json()["error_code"] == "FEATURE_RETIRED"
        assert len(calls) == 1


def test_i06_provider_failure_does_not_create_recommendations(tmp_path: Path) -> None:
    store = SQLiteRepositoryStore(tmp_path / "failed.sqlite3")

    class FailingInterpreter:
        def interpret(self, **_kwargs):
            raise ProviderFailureError(ProviderErrorKind.TIMEOUT, "Synthetic timeout")

    app = create_app(
        settings=Settings(
            provider=ProviderMode.FIXTURE,
            database_path=tmp_path / "failed.sqlite3",
            gemini_timeout_seconds=10.0,
        ),
        interpreter=FailingInterpreter(),
        content_repo=store, session_repo=store, evaluation_repo=store,
    )
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        opened = client.post("/api/sessions", json={})
        assert opened.status_code == 201
        session_id = opened.json()["session_id"]
        session = store.get_session(session_id)
        assert session is not None
        question = next(
            candidate for candidate in (
                store.get_question(ref) for ref in session.question_refs
            )
            if candidate is not None and candidate.category == "technical_case"
        )
        answer = _store_complete_session(
            store,
            session,
            question,
            target_answer_id="answer.i06.failure",
            target_answer_text="Synthetic answer saved before provider failure.",
        )
        evaluated = client.post(
            f"/api/sessions/{session_id}/answers/{answer.id}/evaluate",
            json={"answer_revision": answer.revision},
        )
        assert evaluated.status_code == 200
        client.app.state.container.evaluation_queue._executor.submit(lambda: None).result(timeout=5)
        recommendations = client.get(f"/api/sessions/{session_id}/exercises")
        assert recommendations.status_code == 200
        assert recommendations.json()["recommendations"] == []
        assert recommendations.json()["unmatched_skill_ids"] == []
