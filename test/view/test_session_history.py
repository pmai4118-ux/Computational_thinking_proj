"""Recent session previews and the owner-scoped full history page."""
from html.parser import HTMLParser
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def history_clock(monkeypatch):
    # Windows wall clocks can return identical timestamps for rapid API calls.
    start = datetime.now(UTC)
    ticks = count()

    class Clock:
        min = datetime.min

        @staticmethod
        def now(tz=UTC):
            return (start + timedelta(seconds=next(ticks))).astimezone(tz)

    monkeypatch.setattr("source.service.interview_service.datetime", Clock)


class HistoryRows(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.ids: list[str] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "li" and "data-session-id" in values:
            self.ids.append(values["data-session-id"])


def create_sessions(client: TestClient, count: int) -> list[str]:
    ids = []
    for _ in range(count):
        response = client.post(
            "/api/sessions", json={"evaluation_timing": "after_session", "session_kind": "standard"}
        )
        assert response.status_code == 201
        session = response.json()
        ids.append(session["session_id"])
        question = session["current_question"]
        saved = client.put(f"/api/sessions/{session['session_id']}/draft", json={
            "question_id": question["id"], "question_version": question["version"],
            "text": "Saved draft", "keep_in_history": True,
        })
        assert saved.status_code == 200
    return ids


def complete_existing_session(client: TestClient, session_id: str) -> None:
    session = client.get(f"/api/sessions/{session_id}").json()
    for index in range(session["progress"]["total_questions"]):
        question = session["current_question"]
        assert question is not None
        submitted = client.post(
            f"/api/sessions/{session_id}/answers",
            json={
                "question_id": question["id"],
                "question_version": question["version"],
                "client_submission_id": f"history-complete-{session_id}-{index}",
                "text": f"Câu trả lời hoàn chỉnh cho câu {index + 1}.",
            },
        )
        assert submitted.status_code == 201
        advanced = client.post(
            f"/api/sessions/{session_id}/next",
            json={"from_question_index": index},
        )
        assert advanced.status_code == 200
        session = advanced.json()


@pytest.mark.parametrize("url", ["/interview"])
def test_recent_preview_shows_latest_three_and_preserves_session_actions(ui_client, url):
    ids = create_sessions(ui_client, 5)
    complete_existing_session(ui_client, ids[-1])
    summary = ui_client.get(f"/sessions/{ids[-1]}/summary")
    assert "Tổng kết phiên luyện tập" in summary.text
    assert 'data-i18n="goal.results"' not in summary.text
    page = ui_client.get(url)
    assert page.status_code == 200
    # The latest open session has moved from the three-row preview into the banner.
    assert HistoryRows(page.text).ids == [ids[-1], ids[-3]]
    assert f'data-resume-session="{ids[-2]}"' in page.text
    assert page.text.count(f'href="/sessions/{ids[-2]}"') == 1
    progress = ui_client.get(f"/api/sessions/{ids[-2]}").json()["progress"]
    assert f"0/{progress['total_questions']} câu đã trả lời" in page.text
    assert page.text.index("data-resume-session") < page.text.index('id="interview-examples-heading"')
    assert page.text.index('id="interview-examples-heading"') < page.text.index("data-session-history")
    assert 'href="/history" data-history-all' in page.text
    assert "Xem tất cả" in page.text
    assert f'href="/sessions/{ids[-1]}/summary"' in page.text
    assert f'href="/sessions/{ids[-2]}"' in page.text
    assert "Đã hoàn thành" in page.text
    # Ordinals are based on the full history, not reset to #1 for the preview.
    assert "Phiên luyện phỏng vấn #5" in page.text


def test_setup_reasons_and_resume_are_owner_scoped(ui_client):
    from test.fixtures.session_flow import ensure_authenticated_client

    closed, active = create_sessions(ui_client, 2)
    complete_existing_session(ui_client, closed)
    setup = ui_client.get("/setup").text
    assert 'id="show-reasons"' in setup
    assert f'/sessions/{closed}/review?answer_id=' in setup
    assert 'id="show-reasons"' not in ui_client.get("/setup?mode=diagnostic").text
    with TestClient(ui_client.app) as other:
        ensure_authenticated_client(other)
        stranger_setup = other.get("/setup").text
        assert 'id="show-reasons"' not in stranger_setup
        assert closed not in stranger_setup
        assert active not in other.get("/interview").text


def test_full_history_is_newest_first_and_does_not_leak_another_owners_sessions(ui_client):
    ids = create_sessions(ui_client, 5)
    page = ui_client.get("/history")
    assert page.status_code == 200
    assert HistoryRows(page.text).ids == list(reversed(ids))
    assert "Lịch sử phiên phỏng vấn" in page.text
    assert 'href="/history" aria-current="page"' in page.text
    assert 'data-history-filter="all"' in page.text
    assert 'data-history-filter="active"' in page.text
    assert 'data-history-filter="completed"' in page.text
    assert 'data-history-filter="early"' not in page.text
    assert "data-history-all" not in page.text
    assert '<progress aria-hidden="true"' not in page.text
    with TestClient(ui_client.app) as stranger:
        from test.fixtures.session_flow import ensure_authenticated_client

        ensure_authenticated_client(stranger)
        private = stranger.get(f"/history?session_id={ids[0]}")
        assert private.status_code == 200
        assert HistoryRows(private.text).ids == []
        assert all(session_id not in private.text for session_id in ids)


def test_history_shows_interview_duration_column_and_accumulates_across_leave_and_resume(ui_client):
    active_id, finished_id = create_sessions(ui_client, 2)

    # Active session: user works 45s and leaves mid-session -> duration is recorded as 45 giây.
    active_sess = ui_client.get(f"/api/sessions/{active_id}").json()
    q1 = active_sess["current_question"]
    saved_leave = ui_client.put(
        f"/api/sessions/{active_id}/draft",
        json={
            "question_id": q1["id"],
            "question_version": q1["version"],
            "text": "Draft before leaving",
            "keep_in_history": True,
            "elapsed_seconds": 45,
        },
    )
    assert saved_leave.status_code == 200

    # User resumes active session -> workspace HTML seeds timer from 45s, NOT 00:00.
    resumed_page = ui_client.get(f"/sessions/{active_id}")
    assert resumed_page.status_code == 200
    assert 'data-elapsed-seconds="45"' in resumed_page.text
    assert ">00:45</time>" in resumed_page.text

    # User works 32s more (77s cumulative) -> recorded via /elapsed; stale lower value cannot shrink it.
    rec1 = ui_client.post(f"/api/sessions/{active_id}/elapsed", json={"elapsed_seconds": 77})
    assert rec1.status_code == 200
    assert rec1.json()["elapsed_seconds"] == 77
    rec_stale = ui_client.post(f"/api/sessions/{active_id}/elapsed", json={"elapsed_seconds": 12})
    assert rec_stale.status_code == 200
    assert rec_stale.json()["elapsed_seconds"] == 77

    # Second session ends early with 125s accumulated.
    response = ui_client.post(
        f"/api/sessions/{finished_id}/end",
        json={"reason": "student_requested", "elapsed_seconds": 125},
    )
    assert response.status_code == 200

    history = ui_client.get("/history")
    assert history.status_code == 200
    assert "Ngày tạo" not in history.text
    assert "Thời lượng phỏng vấn" in history.text
    assert history.text.count('class="v2-history-col v2-history-col--duration"') == 2
    assert "1 phút 17 giây" in history.text
    assert "2 phút 5 giây" in history.text
    assert history.text.count('data-i18n="history.started"') == 2

    summary = ui_client.get(f"/sessions/{finished_id}/summary")
    assert summary.status_code == 200
    assert 'data-i18n="history.started"' in summary.text
    assert "2 phút 5 giây" in summary.text


@pytest.mark.parametrize("count", [0, 1, 2])
def test_short_histories_do_not_add_placeholder_sessions(ui_client, count):
    ids = create_sessions(ui_client, count)
    for url in ("/interview", "/history"):
        response = ui_client.get(url)
        assert response.status_code == 200
        if count and url == "/interview":
            assert f'data-resume-session="{ids[-1]}"' in response.text
            assert HistoryRows(response.text).ids == list(reversed(ids[:-1]))
        else:
            assert HistoryRows(response.text).ids == list(reversed(ids))
        if count == 0:
            assert "Chưa có phiên luyện tập nào" in response.text

    setup_page = ui_client.get("/setup")
    assert setup_page.status_code == 200
    assert HistoryRows(setup_page.text).ids == []

def test_unsaved_and_autosaved_sessions_stay_out_of_history_until_explicit_save(ui_client):
    session = ui_client.post("/api/sessions", json={"evaluation_timing": "after_session"}).json()
    session_id = session["session_id"]
    question = session["current_question"]
    assert session_id not in HistoryRows(ui_client.get("/history").text).ids
    assert session_id not in {row["session_id"] for row in ui_client.get("/api/dashboard").json()["recent_sessions"]}
    payload = {"question_id": question["id"], "question_version": question["version"], "text": "**Important** answer"}
    assert ui_client.put(f"/api/sessions/{session_id}/draft", json=payload).status_code == 200
    assert session_id not in HistoryRows(ui_client.get("/history").text).ids
    assert ui_client.get(f"/api/sessions/{session_id}").json()["current_draft"] == payload["text"]
    assert ui_client.put(f"/api/sessions/{session_id}/draft", json={**payload, "keep_in_history": True}).status_code == 200
    assert session_id in HistoryRows(ui_client.get("/history").text).ids
    assert session_id in {row["session_id"] for row in ui_client.get("/api/dashboard").json()["recent_sessions"]}
    # A later automatic save must preserve the explicit decision to keep this session.
    assert ui_client.put(f"/api/sessions/{session_id}/draft", json=payload).status_code == 200
    assert session_id in HistoryRows(ui_client.get("/history").text).ids


def test_submitted_answer_keeps_session_in_history_without_explicit_draft_save(ui_client):
    session = ui_client.post("/api/sessions", json={"evaluation_timing": "after_session"}).json()
    question = session["current_question"]
    submitted = ui_client.post(f"/api/sessions/{session['session_id']}/answers", json={
        "question_id": question["id"], "question_version": question["version"],
        "client_submission_id": "history-submitted-answer", "text": "**Important** answer",
    })
    assert submitted.status_code == 201
    assert session["session_id"] in HistoryRows(ui_client.get("/history").text).ids


def test_history_allows_renaming_session_and_renders_search_controls(ui_client):
    from test.fixtures.session_flow import ensure_authenticated_client

    session_id = create_sessions(ui_client, 1)[0]

    # /history renders search input and inline rename controls.
    initial_page = ui_client.get("/history")
    assert initial_page.status_code == 200
    assert 'id="history-search-input"' in initial_page.text
    assert "data-session-rename-btn" in initial_page.text
    assert "data-session-rename-form" in initial_page.text

    # Owner renames session -> persisted in API, /history, and /interview preview.
    renamed = ui_client.patch(
        f"/api/sessions/{session_id}/title",
        json={"title": "  Phỏng vấn Python Backend vòng 1  "},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json() == {
        "session_id": session_id,
        "custom_title": "Phỏng vấn Python Backend vòng 1",
    }

    snap = ui_client.get(f"/api/sessions/{session_id}").json()
    assert snap["custom_title"] == "Phỏng vấn Python Backend vòng 1"

    history_after = ui_client.get("/history")
    assert history_after.status_code == 200
    assert "Phỏng vấn Python Backend vòng 1" in history_after.text
    assert 'data-custom-title="Phỏng vấn Python Backend vòng 1"' in history_after.text

    # Rejects > 120 chars with 422.
    too_long = ui_client.patch(
        f"/api/sessions/{session_id}/title",
        json={"title": "A" * 121},
    )
    assert too_long.status_code == 422

    # Another owner cannot rename this session (403).
    with TestClient(ui_client.app) as stranger:
        ensure_authenticated_client(stranger)
        forbidden = stranger.patch(
            f"/api/sessions/{session_id}/title",
            json={"title": "Hijacked"},
        )
        assert forbidden.status_code == 403

    # Clearing title restores default chronological label.
    cleared = ui_client.patch(
        f"/api/sessions/{session_id}/title",
        json={"title": "   "},
    )
    assert cleared.status_code == 200
    assert cleared.json()["custom_title"] is None
    history_reset = ui_client.get("/history")
    assert "Phỏng vấn Python Backend vòng 1" not in history_reset.text
    assert "Phiên luyện phỏng vấn #1" in history_reset.text


def test_history_renders_sort_controls_and_row_sort_attributes(ui_client):
    first_id, second_id = create_sessions(ui_client, 2)
    assert ui_client.post(f"/api/sessions/{first_id}/elapsed", json={"elapsed_seconds": 95}).status_code == 200
    assert ui_client.post(f"/api/sessions/{second_id}/elapsed", json={"elapsed_seconds": 30}).status_code == 200

    page = ui_client.get("/history")
    assert page.status_code == 200
    html = page.text

    # Sort buttons exist on the 3 requested columns (Phiên luyện tập, Thời gian, Thời lượng phỏng vấn).
    assert 'data-history-sort="title"' in html
    assert 'data-history-sort="started"' in html
    assert 'data-history-sort="duration"' in html
    assert 'data-history-sort="started"\n                  data-sort-dir="desc"' in html
    assert 'data-history-mobile-sort' in html
    for opt in ("started:desc", "started:asc", "title:asc", "title:desc", "duration:desc", "duration:asc"):
        assert f'value="{opt}"' in html

    # Rows expose numeric timestamp and duration attributes for accurate client-side sorting.
    assert 'data-duration-seconds="95"' in html
    assert 'data-duration-seconds="30"' in html
    assert 'data-started-ts="' in html
    assert 'data-initial-order="0"' in html
    assert 'data-initial-order="1"' in html
