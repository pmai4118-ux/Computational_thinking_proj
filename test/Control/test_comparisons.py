from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from source.Model.evaluation import CriterionStatus
from source.service.comparison_service import classify
from test.Control.test_repractice import practice, grade, request_body


@pytest.mark.parametrize("a,b,label", [
    (None,2,"insufficient_evidence"), (0,2,"resolved"), (0,1,"partly_improved"),
    (1,1,"needs_practice"), (2,2,"maintained"), (2,1,"needs_review"), (1,0,"needs_review"),
])
def test_rules(a, b, label):
    def check(value):
        return SimpleNamespace(score=value, status=CriterionStatus.MET if value == 2 else CriterionStatus.UNMET)
    assert classify(check(a), check(b), (0,1,2)) == (label, None if a is None else b-a)


def start(practice):
    client, repo, source, url, query = practice
    sid = client.post(url, json=request_body(client,url,query)).json()["session_id"]
    return repo.get_session(sid), f"/sessions/{sid}/comparison"


@pytest.mark.parametrize("scores,earned", [([0,2,2],False), ([None,2,2],False), ([2,0,2],True)])
def test_only_target_counts_and_source_is_pinned(practice, scores, earned):
    client, repo, source, url, query = practice
    target, path = start(practice)
    api = "/api" + path
    assert client.get(api).json()["state"] == "awaiting_submission"
    grade(repo,target,scores,finish=False)
    assert client.get(api).json()["criteria"] == []
    repo.advance_session(target.id,0)
    pair = client.get(api).json()
    assert pair["state"] == "ready", pair
    row = pair["criteria"][0]
    assert row["criterion_id"] == query["criterion_id"]
    assert row["before"]["evidence"][0]["quote"] == "🧩 mã"
    assert pair["criteria"][1]["result"] == ("needs_review" if earned else "resolved")
    grade(repo,target,[2,2,2],version=2)
    assert client.get(api).json() == pair
    service = client.app.state.container.badge_service
    with ThreadPoolExecutor(2) as pool:
        lists = list(pool.map(service.read,[source.owner_token_hash]*2))
    for collection in lists:
        badge = next(x for x in collection.badges if x.definition.id == "improved-revision")
        assert badge.is_earned == earned
        if earned:
            assert badge.comparison_url == path + "?criterion_id=" + query["criterion_id"]
    assert client.get(path).status_code == 200
    assert path in client.get("/profile?tab=progress").text
    assert client.get("/api/profile/comparisons").json()["items"][0]["url"] == path
    client.cookies.clear()
    assert "🧩" not in client.get(api).text
    assert "🧩" not in client.get(path).text
    assert path not in client.get("/api/profile/comparisons").text


def test_branch_and_pending_migration(practice):
    client, repo, source, url, query = practice
    b, path = start(practice)
    from source.Model.interview import Answer
    from test.Control.test_repractice import NOW
    q = repo.get_question(b.question_refs[0])
    repo.save_answer(Answer("answer."+b.id,1,b.id,q.ref,q.rubric_ref,"Đoạn 🧩 mã",NOW))
    repo.advance_session(b.id,0)
    assert client.get("/api"+path).json()["state"] == "assessing"
    answer, result = grade(repo,b,[1,1,2],finish=False,version=2)
    assert client.get("/api"+path).json()["before"]["session_id"] == source.id
    child = f"/api/sessions/{b.id}/answers/{answer.id}/revisions/1/repractice"
    for parent, route, eid in [(b.id,child,result.id),(source.id,url,query["evaluation_id"])]:
        body = request_body(client,route,dict(query,evaluation_id=eid),key=parent)
        sid = client.post(route,json=body).json()["session_id"]
        grade(repo,repo.get_session(sid),[2,1,2])
        assert client.get(f"/api/sessions/{sid}/comparison").json()["before"]["session_id"] == parent
    assert client.get(f"/api/sessions/{source.id}/comparison").status_code == 404
    with repo._connect() as db:
        db.execute("DELETE FROM practice_results")
        db.commit()
    for _ in range(2):
        repo.initialize_schema()
        assert client.get("/api"+path).json()["state"] == "ready"


def test_explicit_revision_pair(practice):
    from dataclasses import replace
    client, repo, source, url, query = practice
    first = repo.list_answers_for_session(source.id)[0]
    result = repo.get_completed_evaluation_for_answer(first.ref)
    second = replace(first, revision=2, text="Thay đổi")
    # Imported legacy data only. The current application locks submitted answers.
    with repo._connect() as db:
        db.execute("""INSERT INTO answers SELECT id,2,session_id,question_id,question_version,
                    rubric_id,rubric_version,?,submitted_at,NULL FROM answers WHERE id=?""",
                   (second.text,first.id))
        db.commit()
    checks = tuple(replace(c, evidence=tuple(replace(e, answer_ref=second.ref) for e in c.evidence))
                   for c in result.criterion_checks)
    repo.save_evaluation(replace(result, id="revision.two", answer_ref=second.ref, criterion_checks=checks))
    route = f"/api/sessions/{source.id}/comparison"
    params = dict(answer_id=first.id,from_revision=1,to_revision=2)
    assert client.get(route,params=dict(params,to_revision=3)).status_code == 422
    pair = client.get(route,params=params).json()
    assert pair["kind"] == "revision" and pair["state"] == "ready"
    assert pair["criteria"][0]["after"]["evidence"] == []
    assert "revision=2" in pair["after"]["url"]


def test_claim_transfers_both_sides_and_mismatched_track_disables_comparison(practice):
    from source.Model.repositories.account_repository import SQLiteAccountRepository
    from source.service.comparison_service import ComparisonService
    client, repo, source, url, query = practice
    target, route = start(practice)
    grade(repo,target,[2,1,2])
    pairs = ComparisonService(repo,repo,repo)
    new = "synthetic.new"
    SQLiteAccountRepository(repo.database_path).claim_anonymous_history(source.owner_token_hash,new)
    assert not pairs.page(source.owner_token_hash)["items"]
    assert client.get("/api"+route).status_code == 404
    assert pairs.page(new)["items"][0]["state"] == "ready"
    with repo._connect() as db, db:
        db.execute("UPDATE sessions SET track='python_backend' WHERE id=?", (target.id,))
    assert pairs.detail(new,target.id)["criteria"] == []
    assert not pairs.first_improvement(new)


def test_failed_assessment_can_be_retried_without_a_false_pair(practice):
    from source.Model.evaluation import EvaluationResult, EvaluationStatus
    from source.Model.interview import Answer
    from test.Control.test_repractice import NOW
    client, repo, source, url, query = practice
    target, route = start(practice)
    q = repo.get_question(target.question_refs[0])
    answer = Answer("answer."+target.id,1,target.id,q.ref,q.rubric_ref,"Đoạn 🧩 mã",NOW)
    repo.save_answer(answer)
    repo.advance_session(target.id,0)
    repo.save_evaluation(EvaluationResult("eval."+target.id,1,EvaluationStatus.FAILED,
        answer.ref,q.ref,q.rubric_ref,failure_code="PROVIDER_TIMEOUT",failure_message="synthetic timeout"))
    result = client.get("/api"+route).json()
    assert result["state"] == "failed" and result["retryable"] and not result["criteria"]
    grade(repo,target,[1,2,2],version=2)
    assert client.get("/api"+route).json()["after"]["evaluation_ref"]["version"] == 2
    assert repo.get_answer(answer.ref).text == answer.text
