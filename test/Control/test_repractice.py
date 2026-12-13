"""Synthetic sessions for practice, comparison and migration checks."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import sqlite3

from fastapi.testclient import TestClient
import pytest

from source.config import ProviderMode, Settings
from source.main import create_app
from source.Model.evaluation import CriterionCheck, CriterionStatus, EvaluationResult, EvaluationStatus, Evidence
from source.Model.identity import hash_owner_token
from source.Model.interview import Answer
from test.fixtures.session_flow import ensure_authenticated_client

NOW = datetime(2026, 12, 10, 3, tzinfo=UTC)


def grade(repo, session, scores, *, finish=True, suffix="", version=1):
    q = repo.get_question(session.question_refs[0])
    rubric = repo.get_rubric(q.rubric_ref)
    answer = Answer("answer." + session.id, 1, session.id, q.ref, q.rubric_ref,
                    "Đoạn 🧩 mã\nreturn 42" + suffix, NOW + timedelta(minutes=version))
    if version == 1:
        repo.save_answer(answer)
    checks = []
    for criterion, score in zip(rubric.criteria, scores, strict=True):
        status = (CriterionStatus.INSUFFICIENT_EVIDENCE if score is None else
                  CriterionStatus.MET if score == criterion.max_score else CriterionStatus.UNMET)
        checks.append(CriterionCheck(
            criterion_id=criterion.id, status=status, score=score, explanation="Synthetic explanation",
            unresolved_reason="Missing details" if score is None else None,
            evidence=(Evidence(answer_ref=answer.ref, quote="🧩 mã", start_offset=5, end_offset=9),) if score is not None else (),
        ))
    evaluation = EvaluationResult(
        id="eval." + session.id, version=version, status=EvaluationStatus.COMPLETED,
        answer_ref=answer.ref, question_ref=q.ref, rubric_ref=q.rubric_ref,
        criterion_checks=tuple(checks), total_score=None if None in scores else sum(scores),
        maximum_score=rubric.maximum_score, evaluated_at=NOW + timedelta(minutes=version+1),
    )
    repo.save_evaluation(evaluation)
    if finish and version == 1:
        repo.advance_session(session.id, 0)
    return answer, evaluation


def seed(container, owner, track="python_backend"):
    repo = container.session_repo
    q = next(q for q in repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    ) if len(repo.get_rubric(q.rubric_ref).criteria) == 3 and q.category == "programming_knowledge")
    session = container.interview_service.practice_session(q, owner, "intern", track)
    session = repo.create_session(replace(session, created_at=NOW, updated_at=NOW))
    answer, evaluation = grade(repo, session, [0, 1, 2])
    return session, answer, evaluation


@pytest.fixture
def practice(tmp_path):
    app = create_app(settings=Settings(provider=ProviderMode.FIXTURE, database_path=tmp_path / "p.db"))
    with TestClient(app) as client:
        owner = hash_owner_token(ensure_authenticated_client(client))
        container = app.state.container
        session, answer, result = seed(container, owner, "java_backend")
        url = f"/api/sessions/{session.id}/answers/{answer.id}/revisions/1/repractice"
        query = dict(criterion_id=result.criterion_checks[0].criterion_id, evaluation_id=result.id)
        yield client, container.session_repo, session, url, query


def request_body(client, url, query, key="demo"):
    result = client.get(url + "-options", params=query)
    assert result.status_code == 200, result.text
    data = result.json()
    return dict(request_id=key, criterion_id=query["criterion_id"],
                mode="same_version" if data["comparison_eligible"] else "updated_independent",
                **{k: data[k] for k in ("source_evaluation_ref", "exercise_ref",
                                        "expected_question_ref", "expected_rubric_ref")})


def test_version_and_concurrent_creation(practice):
    client, repo, source, url, query = practice
    q = repo.get_question(source.question_refs[0])
    repo.save_question(replace(q, version=q.version+1))
    body = request_body(client, url, query)
    assert body["expected_question_ref"]["version"] == q.version
    with ThreadPoolExecutor(3) as pool:
        responses = list(pool.map(lambda k: client.post(url, json=dict(body, request_id=k)), ("a","b","a")))
    assert sorted(r.status_code for r in responses) == [200,200,201], [r.text for r in responses]
    assert len({r.json()["session_id"] for r in responses}) == 1
    target = repo.get_session(responses[0].json()["session_id"])
    assert (target.track, target.level, target.language, target.question_refs) == (
        "java_backend", "intern", "vi", source.question_refs)
    assert client.get(url + "-options", params=query).json()["state"] == "resume"
    assert client.post(url, json=dict(body, request_id="b", criterion_id="other")).status_code == 409
    assert "retry.title" not in client.get(f"/sessions/{target.id}?lang=en").text.split("<h1")[-1].split("</h1>")[0]
    grade(repo, target, [2, 1, 0])
    assert client.post(url, json=dict(body, request_id="a")).json()["session_id"] == target.id
    assert len(repo.list_sessions_by_owner(source.owner_token_hash)) == 2
    assert client.get(f"/api/sessions/{source.id}/summary").json()["report"]["focus"]["unmet"] == 2


def test_changed_version_denial_and_rollback(practice):
    client, repo, source, url, query = practice
    body = request_body(client, url, query)
    q = repo.get_question(source.question_refs[0])
    with repo._connect() as db, db:
        db.execute("UPDATE questions SET is_active=0 WHERE id=?", (q.id,))
    assert client.post(url, json=body).status_code == 409
    assert client.get(url + "-options", params=query).json()["state"] == "unavailable"
    repo.save_question(replace(q, version=q.version+1))
    assert client.get(url + "-options", params=query).json()["state"] == "updated_available"
    assert client.post(url, json=body).status_code == 409
    new = request_body(client, url, query)
    with repo._connect() as db, db:
        db.execute("""CREATE TRIGGER stop_link BEFORE INSERT ON practice_attempt_links
                    BEGIN SELECT RAISE(ABORT,'test rollback'); END;""")
    with pytest.raises(sqlite3.IntegrityError):
        client.post(url, json=new)
    assert len(repo.list_sessions_by_owner(source.owner_token_hash)) == 1
    with repo._connect() as db, db:
        db.execute("DROP TRIGGER stop_link")
    response = client.post(url, json=new)
    assert response.status_code == 201 and not response.json()["comparison_eligible"]
    repo.initialize_schema()
    with repo._connect() as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_owner_and_source_validation(practice):
    client, repo, source, url, query = practice
    body = request_body(client, url, query)
    assert client.get(url+"-options", params=dict(query, criterion_id="bad")).status_code == 422
    assert client.get(url+"-options", params=dict(query, exercise_id="bad", exercise_version=1)).status_code == 422
    assert client.post(url.replace("revisions/1", "revisions/2"), json=body).status_code == 404
    client.cookies.clear()
    ensure_authenticated_client(client)
    assert client.get(url+"-options", params=query).status_code == 403
    assert client.post(url, json=body).status_code == 403
    assert len(repo.list_sessions_by_owner(source.owner_token_hash)) == 1

def test_focus_keeps_priority_without_exercise_and_counts_criteria():
    from source.service.repractice_service import practice_focus
    from types import SimpleNamespace as Row
    from dataclasses import dataclass

    @dataclass
    class Finding:
        answer_ref: str
        status: CriterionStatus

    gap = Finding("A", CriterionStatus.UNMET)
    unknown = Finding("B", CriterionStatus.INSUFFICIENT_EVIDENCE)
    report = Row(status="complete", details=[Row(answer_ref="B", findings=[unknown,unknown],
                 evaluation_status=EvaluationStatus.COMPLETED)], strengths=[1]*14, gaps=[gap]*5,
                 proposals=[Row(priority=2, finding=unknown, exercise_ids=["second"]),
                            Row(priority=1, finding=gap, exercise_ids=[])])
    focus = practice_focus(report, False)
    assert (focus["met"],focus["unmet"],focus["unresolved"]) == (14,5,2)
    assert focus["exercise_id"] is None and focus["finding"]["answer_ref"] == "A"
    assert practice_focus(report, True)["kind"] == "none"
    report.proposals = report.gaps = []
    assert practice_focus(report, False)["kind"] == "retry"
    report.details = []
    assert practice_focus(report, False)["kind"] == "choose"
