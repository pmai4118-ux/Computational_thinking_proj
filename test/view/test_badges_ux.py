"""Owner-scoped title selection, celebrations and practice-day presentation."""

from base64 import b64decode
from datetime import UTC, datetime, timedelta
import re

from fastapi.testclient import TestClient
import pytest

from source.config import ProviderMode, Settings
from source.main import create_app
from source.Model.badge import BadgeAward
from source.Model.identity import hash_owner_token
from source.Model.ids import AnswerId, SessionId
from source.Model.interview import Answer, Session, SessionState
from source.service.practice_goal_service import VIETNAM_TZ
from source.view.i18n import load_catalogs
from test.fixtures.repositories import InMemoryRepositoryStore
from test.fixtures.session_flow import ensure_authenticated_client

ORIGIN = {"Origin": "http://testserver"}
JSON = {**ORIGIN, "Accept": "application/json"}


@pytest.fixture
def client(tmp_path):
    store = InMemoryRepositoryStore()
    app = create_app(
        settings=Settings(provider=ProviderMode.FIXTURE, database_path=tmp_path / "test.db"),
        content_repo=store, session_repo=store, evaluation_repo=store, auto_seed=True,
    )
    with TestClient(app) as web:
        yield web


def submit_on(client, owner, when, name):
    repo = client.app.state.container.session_repo
    question = repo.list_approved_questions(
        role="backend_developer", level="intern_fresher", language="vi",
    )[0]
    sid = SessionId(f"session.{name}")
    repo.create_session(Session(
        id=sid, owner_token_hash=owner, role=question.role, level=question.level, language="vi",
        state=SessionState.IN_PROGRESS, question_refs=(question.ref,), created_at=when,
    ))
    repo.save_answer(Answer(
        id=AnswerId(f"answer.{name}"), revision=1, session_id=sid,
        question_ref=question.ref, rubric_ref=question.rubric_ref, text="Synthetic answer", submitted_at=when,
    ))
    repo.advance_session(sid, 0)
    return f"/sessions/{sid}/summary"


@pytest.mark.parametrize("path", ["/badges/pin", "/badges/celebrations/ack"])
def test_badge_write_guards(client, path):
    assert client.post(path, headers=ORIGIN, json={}, follow_redirects=False).status_code == 401
    ensure_authenticated_client(client)
    for origin in ({}, {"Origin": "https://outside.test"}):
        assert client.post(path, headers=origin, json={}).status_code == 403
    assert client.post(path, headers=JSON, json={}).status_code == 400
    assert client.post(path, headers=JSON, json={"badge_id": [], "award_keys": "x"}).status_code == 400


def test_title_pin_unpin_and_celebration_delivery(client):
    owner = hash_owner_token(ensure_authenticated_client(client))
    assert 'data-i18n="badges.choose"' not in client.get("/auth/account").text
    assert client.post("/badges/pin", headers=JSON, data={"badge_id": "daily-streak"}).status_code == 400
    repo = client.app.state.container.badge_repo
    repo.award_once(owner, BadgeAward("daily-streak", datetime(2026, 12, 8, 18, tzinfo=UTC),
                                     notification_pending=True, celebration_pending=True))
    assert 'data-i18n="badges.choose"' in client.get("/auth/account").text
    response = client.post("/badges/pin", headers=JSON, data={"badge_id": "daily-streak"})
    pinned = response.json()["pinned_badge"]
    assert pinned["tier_en"] == "Bronze" and pinned["name_vi"] == "Ngọn lửa bền bỉ"
    assert client.get("/auth/me").json()["pinned_badge"] == pinned
    prefix, encoded = pinned["image_url"].split(",", 1)
    assert prefix == "data:image/svg+xml;base64"
    medal = b64decode(encoded, validate=True).decode()
    assert 'xmlns="http://www.w3.org/2000/svg"' in medal
    for path in ("/profile", "/auth/account"):
        html = client.get(path).text
        assert 'class="featured-badge"' in html and medal in html
        assert html.count("data-pinned-medal") == 1
        assert html.count('viewBox="0 0 100 116"') == 1
    pending = client.get("/notifications/unread-count").json()["celebrations"]
    labels = {k: v for k, v in pinned.items() if k != "image_url"}
    assert pending == [dict(labels, award_key="daily-streak")]
    ack = "/badges/celebrations/ack"
    assert client.post(ack, headers=JSON, json={"award_keys": ["daily-streak"]}).status_code == 204
    assert client.get("/notifications/unread-count").json()["celebrations"] == []
    assert repo.list_awards(owner)[0].notification_pending
    page = client.get("/badges").text
    assert "09/12/2026" in page and "Kỷ lục 3/7 ngày · Hiện tại 0" in page
    assert 'class="tier-item is-locked"' in page and "Đang ghim" in page
    assert client.post("/badges/pin", headers=JSON, json={}).status_code == 400
    assert client.get("/auth/me").json()["pinned_badge"] == pinned
    redirect = client.post("/badges/pin", headers=ORIGIN, data={"badge_id": ""}, follow_redirects=False)
    assert redirect.status_code == 303 and redirect.headers["location"] == "/badges"
    assert client.get("/auth/me").json()["pinned_badge"] is None


def test_streak_feedback_belongs_to_this_session_and_day(client):
    owner = hash_owner_token(ensure_authenticated_client(client))
    now = datetime.now(VIETNAM_TZ)
    old = submit_on(client, owner, now - timedelta(days=1), "previous")
    home = client.get("/dashboard").text
    assert home.index('class="dash-hm4w"') < home.index('class="dash-award is-at-risk"') < home.index('class="dash-recent-panel"')
    assert 'class="dash-day-streak is-at-risk"' in home
    assert 'href="/setup">Luyện 1 câu để giữ chuỗi' in home
    assert home.count("btn btn--primary") == 1
    assert 'class="dash-week-bar"' not in home
    today = submit_on(client, owner, now, "today")
    assert 'class="summary-streak"' not in client.get(old).text
    assert "Đã ghi nhận ngày luyện hôm nay · Chuỗi 2 ngày" in client.get(today).text
    home = client.get("/dashboard").text
    assert "is-at-risk" not in home and "Đã luyện " in home
    page = client.get("/badges").text
    assert page.count("data-show-tiers") == 14 and page.count("data-badge-filter=") == 3
    assert page.count('viewBox="0 0 100 116"') == 14 * 5
    assert page.count('class="badges-next-up"') == 1
    assert page.count("data-notification-sr-status") == 1
    counts = re.findall(r'<span [^>]*data-notification-count[^>]*>', page)
    assert len(counts) == 2 and all("aria-live" not in tag for tag in counts)
    assert "data-badge-toast-host" not in page and "data-badge-toast-host" in home
    catalogs = load_catalogs()
    assert catalogs["vi"].keys() == catalogs["en"].keys()
    assert "Next up" in client.get("/badges?lang=en").text
