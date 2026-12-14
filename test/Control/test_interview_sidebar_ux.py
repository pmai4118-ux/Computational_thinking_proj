"""Integration checks on real SQLite, synthetic owners and fixture evaluation."""
import pytest
from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app
from source.Control.interview_controller import hash_owner_token
from test.fixtures.session_flow import ensure_authenticated_client


@pytest.fixture
def client(tmp_path):
    app = create_app(settings=load_settings({
        "EVALUATION_PROVIDER": "fixture", "DATABASE_PATH": str(tmp_path / "ux.sqlite3"),
    }))
    with TestClient(app) as client:
        ensure_authenticated_client(client)
        yield client


def start(client):
    session = client.post("/api/sessions", json={}).json()
    question = session["current_question"]
    return session["session_id"], {"question_id": question["id"], "question_version": question["version"]}


def test_discard_removes_saved_draft_and_history_marker_but_not_other_sessions(client):
    token = ensure_authenticated_client(client)
    sid, ref = start(client)
    kept, other_ref = start(client)
    for current, question in ((sid, ref), (kept, other_ref)):
        assert client.put(f"/api/sessions/{current}/draft", json={**question, "text": "**Saved draft**", "keep_in_history": True}).status_code == 200
    assert client.post(f"/api/sessions/{sid}/draft/discard", json=ref).status_code == 204
    assert client.post(f"/api/sessions/{sid}/draft/discard", json=ref).status_code == 204
    assert client.get(f"/api/sessions/{sid}").json()["current_draft"] is None
    history = client.app.state.container.session_repo.list_history_sessions_by_owner(hash_owner_token(token))
    assert {str(s.id) for s in history} == {kept}


def test_discard_rejects_other_owner_stale_question_and_submitted_answer(client):
    sid, ref = start(client)
    assert client.put(f"/api/sessions/{sid}/draft", json={**ref, "text": "Keep this draft"}).status_code == 200
    with TestClient(client.app) as other:
        ensure_authenticated_client(other)
        assert other.post(f"/api/sessions/{sid}/draft/discard", json=ref).status_code == 403
    stale = {**ref, "question_id": "not-the-active-question"}
    assert client.post(f"/api/sessions/{sid}/draft/discard", json=stale).status_code == 409
    assert client.get(f"/api/sessions/{sid}").json()["current_draft"] == "Keep this draft"
    submitted = client.post(f"/api/sessions/{sid}/answers", json={**ref, "text": "**Submitted evidence**", "client_submission_id": "ux-submit"})
    assert submitted.status_code == 201
    assert client.post(f"/api/sessions/{sid}/draft/discard", json=ref).status_code == 409
    assert client.get(f"/api/sessions/{sid}").json()["current_answer"]["text"] == "**Submitted evidence**"


def test_exit_without_saving_removes_empty_session_and_next_interview_is_fresh(client):
    sid, ref = start(client)
    client.put(f"/api/sessions/{sid}/draft", json={**ref, "text": "Do not resume me", "keep_in_history": True})
    with TestClient(client.app) as other:
        ensure_authenticated_client(other)
        assert other.post(f"/api/sessions/{sid}/discard", json=ref).status_code == 403
    assert client.post(f"/api/sessions/{sid}/discard", json=ref).status_code == 204
    assert client.post(f"/api/sessions/{sid}/discard", json=ref).status_code == 204
    assert client.get(f"/api/sessions/{sid}").status_code == 404
    assert client.put(f"/api/sessions/{sid}/draft", json={**ref, "text": "Late autosave"}).status_code == 404
    assert f'data-resume-session="{sid}"' not in client.get("/interview").text
    next_id, _ = start(client)
    fresh = client.get(f"/api/sessions/{next_id}").json()
    assert next_id != sid
    assert fresh["progress"]["answered_count"] == fresh["progress"]["current_index"] == 0
    assert fresh["current_draft"] is None


def test_exit_without_saving_closes_partial_session_but_preserves_submissions(client):
    from source.Model.ids import SessionId
    sid, first_ref = start(client)
    response = client.post(f"/api/sessions/{sid}/answers", json={**first_ref, "text": "**Already submitted**", "client_submission_id": "saved-before-exit"})
    assert response.status_code == 201
    advanced = client.post(f"/api/sessions/{sid}/next", json={"from_question_index": 0}).json()
    question = advanced["current_question"]
    current_ref = {"question_id": question["id"], "question_version": question["version"]}
    client.put(f"/api/sessions/{sid}/draft", json={**current_ref, "text": "Discard this unfinished answer"})
    assert client.post(f"/api/sessions/{sid}/discard", json=first_ref).status_code == 409
    assert client.post(f"/api/sessions/{sid}/discard", json=current_ref).status_code == 204
    assert client.post(f"/api/sessions/{sid}/discard", json=current_ref).status_code == 204
    ended = client.get(f"/api/sessions/{sid}").json()
    assert ended["state"] == "ended_early"
    assert ended["current_draft"] is None
    answers = client.app.state.container.session_repo.list_answers_for_session(SessionId(sid))
    assert len(answers) == 1 and answers[0].text == "**Already submitted**"
    assert client.put(f"/api/sessions/{sid}/draft", json={**current_ref, "text": "Late autosave"}).status_code == 409
    assert f'data-resume-session="{sid}"' not in client.get("/interview").text
    next_id, _ = start(client)
    assert next_id != sid
    assert client.get(f"/api/sessions/{next_id}").json()["progress"]["answered_count"] == 0


def test_question_completion_is_submission_based_owner_scoped_and_bilingual(client):
    from source.service.content_localization_service import families
    family = next(f for f in families() if "vi" in f["variants"] and "en" in f["variants"])
    ids = {ref["id"] for ref in family["variants"].values()}
    qid = family["variants"]["vi"]["id"]
    session = client.post(f"/api/questions/{qid}/practice").json()
    sid = session["session_id"]
    question = client.get(f"/api/sessions/{sid}").json()["current_question"]
    ref = {"question_id": question["id"], "question_version": question["version"]}
    def statuses(current):
        return {q["id"]: q["practiced"] for q in current.get("/api/questions").json()["questions"] if q["id"] in ids}
    assert set(statuses(client).values()) == {False}
    client.put(f"/api/sessions/{sid}/draft", json={**ref, "text": "Not submitted", "keep_in_history": True})
    assert set(statuses(client).values()) == {False}
    assert client.get(f"/api/questions/{qid}/attempts").json()["total"] == 0
    response = client.post(f"/api/sessions/{sid}/answers", json={**ref, "text": "Submitted answer", "client_submission_id": "done"})
    assert response.status_code == 201
    assert len(statuses(client)) == 2
    assert set(statuses(client).values()) == {True}
    for variant in ids:
        history = client.get(f"/api/questions/{variant}/attempts").json()
        assert history["total"] == 1
        assert history["attempts"][0]["text"] == "Submitted answer"
        assert history["attempts"][0]["session_id"] == sid
    assert client.get(f"/api/questions/{qid}/attempts?offset=1&limit=1").json()["attempts"] == []
    assert client.get(f"/api/questions/{qid}/attempts?offset=-1").status_code == 422
    second = client.post(f"/api/questions/{qid}/practice").json()["session_id"]
    original = "**Kiến thức lập trình** <script>alert(1)</script>"
    assert client.post(f"/api/sessions/{second}/answers", json={**ref, "text": original, "client_submission_id": "second"}).status_code == 201
    first_page = client.get(f"/api/questions/{qid}/attempts?limit=1", headers={"x-display-locale": "en"}).json()
    next_page = client.get(f"/api/questions/{qid}/attempts?offset=1&limit=1").json()
    assert first_page["total"] == next_page["total"] == 2
    assert first_page["attempts"][0]["text"] == original
    assert next_page["attempts"][0]["text"] == "Submitted answer"
    page = client.get("/question-bank?lang=en").text
    assert 'data-practiced="true"' in page
    with TestClient(client.app) as other:
        ensure_authenticated_client(other)
        assert set(statuses(other).values()) == {False}
        assert other.get(f"/api/questions/{qid}/attempts").json()["attempts"] == []


def test_user_menu_logout_is_last_and_uses_existing_post_flow(client):
    html = client.get("/auth/account").text
    security = html.split('id="account-security"', 1)[1].split('id="account-device"', 1)[0]
    assert '/auth/logout' not in security
    menu = html.split('id="user-menu"', 1)[1].split('<!-- Shared Quick', 1)[0]
    assert menu.index('href="/auth/account"') < menu.index('action="/auth/logout"')
    assert 'method="post"' in menu
    assert client.post("/auth/logout", headers={"Origin": "http://testserver"}, follow_redirects=False).status_code == 303
    assert client.get("/auth/me").json()["authenticated"] is False
