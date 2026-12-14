"""End-to-end source selection, persisted comparisons and badge eligibility."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from source.config import ProviderMode, Settings
from source.main import create_app
from source.Model.evaluation import CriterionCheck, CriterionStatus, EvaluationResult, EvaluationStatus, Evidence
from source.Model.ids import AnswerId, EvaluationId, SessionId
from source.Model.interview import Answer
from source.service.repractice import compare_repractice
from test.Control.test_practice_goals import CHOICES, ORIGIN, _register


def _finish(repo, session, points=(0, 0), *, evidence=True):
    question = repo.get_question(session.question_refs[0])
    rubric = repo.get_rubric(question.rubric_ref)
    answer = Answer(
        AnswerId("answer." + session.id), 1, session.id, question.ref, question.rubric_ref,
        "Em dùng tìm kiếm nhị phân trên mảng đã sắp xếp.", datetime.now(UTC),
    )
    repo.save_answer(answer)
    checks = tuple(
        CriterionCheck(
            criterion.id, CriterionStatus.MET if score == criterion.max_score else CriterionStatus.UNMET,
            score, (Evidence(answer.ref, observation="Nhận xét mẫu từ bài nộp."),) if evidence else (),
            "Đối chiếu điều kiện dừng và khoảng tìm kiếm.",
        )
        for criterion, score in zip(rubric.criteria, points)
    )
    evaluation = EvaluationResult(
        EvaluationId("eval." + session.id), 1, EvaluationStatus.COMPLETED,
        answer.ref, question.ref, question.rubric_ref, checks, sum(points), rubric.maximum_score,
        evaluated_at=datetime.now(UTC),
    )
    repo.save_evaluation(evaluation)
    repo.advance_session(session.id, 0)
    return answer, evaluation


@pytest.fixture
def retries(tmp_path: Path):
    app = create_app(settings=Settings(
        provider=ProviderMode.FIXTURE, database_path=tmp_path / "retry.sqlite3",
    ), auto_seed=True)
    with TestClient(app) as client:
        _register(client)
        client.post("/goals", headers=ORIGIN, data=CHOICES)
        qid = client.get("/api/dashboard").json()["suggestion"]["question_id"]
        response = client.post("/goals/practice", headers=ORIGIN, data={"question_id": qid})
        repo = app.state.container.session_repo
        original = repo.get_session(SessionId(response.url.path.split("/")[-1]))
        _finish(repo, original)
        yield client, app.state.container, original, qid


def _source(client, session):
    summary = client.get(f"/api/sessions/{session.id}/summary").json()
    finding = summary["report"]["details"][0]["findings"][0]
    return dict(
        session_id=session.id, answer_id=finding["answer_ref"]["id"],
        revision=finding["answer_ref"]["revision"], evaluation_id=finding["evaluation_id"],
        evaluation_version=finding["evaluation_version"], criterion_id=finding["criterion_id"],
    )


def _progress(container, session):
    badges = container.badge_service.read(session.owner_token_hash).badges
    return next(b for b in badges if b.definition.id == "improved-revision").level_progress


def test_retry_links_and_counts_each_selected_source_once(retries):
    client, container, original, qid = retries
    repo = container.session_repo
    source = _source(client, original)
    endpoint = f"/api/questions/{qid}/repractice"

    def start(data):
        response = client.post(endpoint, json=data)
        assert response.status_code == 200, response.text
        return repo.get_session(SessionId(response.json()["session_id"]))

    with ThreadPoolExecutor(2) as pool:
        first, duplicate = pool.map(start, [source, source])
    assert first.id == duplicate.id
    assert first.track == original.track == "java_backend"
    assert first.level == original.level and first.question_refs == original.question_refs
    assert first.repractice.answer_id == source["answer_id"]
    assert _progress(container, original) == 0
    _finish(repo, first, (0, 1))
    assert _progress(container, original) == 0  # A different criterion improved.
    second = start(source)
    _finish(repo, second, (1, 0))
    result = client.get(f"/api/sessions/{second.id}/summary").json()["repractice"]
    assert result["source"] == source
    assert (result["before"], result["after"], result["improved"]) == (0, 1, True)
    assert _progress(container, original) == 1
    _finish(repo, start(source), (1, 0))
    assert _progress(container, original) == 1
    third = start(_source(client, first))
    _finish(repo, third, (1, 1))
    assert third.repractice.session_id == first.id
    assert _progress(container, original) == 2
    assert len([b for b in container.badge_repo.list_awards(original.owner_token_hash)
                if b.badge_id == "improved-revision"]) == 1


def test_retry_rejects_foreign_or_stale_sources_without_creating_sessions(retries):
    client, container, original, qid = retries
    repo = container.session_repo
    source = _source(client, original)
    endpoint = f"/api/questions/{qid}/repractice"
    for changes, expected in [
        ({"revision": 0}, 422), ({"revision": True}, 422), ({"owner": "someone"}, 422),
        ({"revision": 3}, 409), ({"criterion_id": "other"}, 409),
        ({"evaluation_version": 7}, 409), ({"answer_id": "gone"}, 409),
    ]:
        assert client.post(endpoint, json=source | changes).status_code == expected
    assert client.post("/api/questions/wrong/repractice", json=source).status_code == 409
    client.cookies.clear()
    _register(client, name="other")
    assert client.post(endpoint, json=source).status_code == 403
    assert len(repo.list_sessions_by_owner(original.owner_token_hash)) == 1


def test_dashboard_retry_and_missing_or_changed_evidence(retries):
    client, container, original, qid = retries
    repo = container.session_repo
    retry = client.get("/api/dashboard").json()["suggestion"]["repractice"]
    assert retry == _source(client, original)
    form = dict(question_id=qid, source_answer=retry["answer_id"], source_revision=retry["revision"],
                source_criterion=retry["criterion_id"])
    stale = client.post("/goals/practice", headers=ORIGIN, data=form | {"source_criterion": "wrong"},
                        follow_redirects=False)
    assert stale.headers["location"] == "/dashboard?practice_error=1"
    response = client.post("/goals/practice", headers=ORIGIN, data=form)
    session = repo.get_session(SessionId(response.url.path.split("/")[-1]))
    assert session.repractice.session_id == original.id
    answer, result = _finish(repo, session, (1, 0), evidence=False)
    assert _progress(container, original) == 0
    completed = repo.get_session(session.id)

    def compare(target, evaluation):
        return compare_repractice(completed, target, evaluation, repo, repo, repo)

    assert compare(answer, result).status == "missing"
    assert compare(answer, None).status == "pending"
    valid = replace(result, criterion_checks=(replace(
        result.criterion_checks[0], evidence=(Evidence(answer.ref, observation="Đã giải thích."),),
    ),), total_score=1)
    assert compare(answer, valid).improved
    for field in ("question_ref", "rubric_ref"):
        changed = {field: replace(getattr(answer, field), version=99)}
        assert compare(replace(answer, **changed), replace(valid, **changed)).status == "changed"
    unknown = replace(valid.criterion_checks[0], status=CriterionStatus.INSUFFICIENT_EVIDENCE,
                      score=None, unresolved_reason="Thiếu dữ liệu.")
    assert compare(answer, replace(valid, criterion_checks=(unknown,), total_score=None)).after is None
    assert not compare(answer, replace(valid, status=EvaluationStatus.PROCESSING,
                                       criterion_checks=(), total_score=None)).improved


def test_updated_question_is_saved_but_cannot_earn_badge(retries):
    client, container, original, qid = retries
    repo = container.session_repo
    question = repo.get_question(original.question_refs[0])
    rubric = repo.get_rubric(question.rubric_ref)
    repo.save_rubric(replace(rubric, version=100))
    newer = replace(question, version=100, rubric_ref=replace(question.rubric_ref, version=100))
    repo.save_question(newer)
    payload = _source(client, original)
    endpoint = f"/api/questions/{qid}/repractice"
    pinned = repo.get_session(SessionId(client.post(endpoint, json=payload).json()["session_id"]))
    assert pinned.question_refs == original.question_refs
    with sqlite3.connect(repo.database_path) as connection:
        connection.execute(
            "UPDATE questions SET is_active=0 WHERE id=? AND version=?", (qid, question.version),
        )
    attempt = repo.get_session(SessionId(client.post(endpoint, json=payload).json()["session_id"]))
    assert attempt.question_refs == (newer.ref,)
    _finish(repo, attempt, (1, 0))
    summary = client.get(f"/api/sessions/{attempt.id}/summary").json()
    assert summary["repractice"]["status"] == "changed"
    assert summary["outcomes"][0]["answer_text"]
    assert _progress(container, original) == 0
