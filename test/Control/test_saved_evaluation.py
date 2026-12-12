"""Saved-answer evaluation API checks using local SQLite and a mock provider."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

from fastapi.testclient import TestClient

from source.config import ProviderMode, Settings
from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.Control.schemas import EvaluationResponseDTO
from source.Model.evaluation import AnswerRevisionRef
from source.Model.ids import AnswerId
from source.main import create_app
from source.service.providers.fixture_provider import FixtureProvider
from source.service.providers.interfaces import ProviderErrorKind, ProviderFailureError
from test.fixtures.session_flow import (
    complete_session,
    ensure_authenticated_client,
    wait_for_evaluation_queue,
)


def _app(tmp_path: Path, interpreter: object):
    settings = Settings(
        provider=ProviderMode.FIXTURE,
        database_path=tmp_path / "evaluation.sqlite3",
        gemini_timeout_seconds=30.0,
    )
    return create_app(settings=settings, interpreter=interpreter)


def _submit(client: TestClient, answer_text: str) -> tuple[str, str]:
    session_id, answers = complete_session(
        client, first_answer_text=answer_text, submission_prefix="evaluation-flow"
    )
    return session_id, answers[0]["answer_id"]


def test_saved_answer_api_validates_scores_persists_and_replays(tmp_path: Path) -> None:
    provider = Mock(wraps=FixtureProvider())
    app = _app(tmp_path, provider)
    answer_text = (
        "`list` phải duyệt tuần tự từng phần tử từ đầu đến cuối mất `O(n)`, còn `set` và `dict` dùng bảng băm (hash table) "
        "để tính vị trí trực tiếp, tra cứu trung bình chỉ mất `O(1)`. "
        "Phần tử trong `set` hoặc key của `dict` phải là kiểu hashable (bất biến như `int`, `str`, `tuple`), "
        "và kiểm chứng bằng cách so sánh thời gian tìm kiếm trên 1 triệu phần tử giữa `list` và `set`."
    )

    with TestClient(app) as owner, TestClient(app) as stranger:
        ensure_authenticated_client(stranger)
        session_id, answer_id = _submit(owner, answer_text)
        wait_for_evaluation_queue(app)
        base = f"/api/sessions/{session_id}/answers/{answer_id}"
        read_url = f"{base}/evaluations/1"
        assert owner.get(read_url).status_code == 200
        assert stranger.post(f"{base}/evaluate", json={}).status_code == 403

        first_response = owner.post(f"{base}/evaluate", json={})
        assert first_response.status_code == 200
        first = EvaluationResponseDTO.model_validate(first_response.json())
        assert first.result.answer_text == answer_text
        assert first.result.total_score == first.result.maximum_score
        assert first.result.criterion_checks
        assert len(first.feedback_items) == len(first.result.criterion_checks)
        for check in first.result.criterion_checks:
            for item in check.evidence:
                if item.quote is not None:
                    assert answer_text[item.start_offset:item.end_offset] == item.quote
        wait_for_evaluation_queue(app)
        first_response = owner.get(read_url)
        first = EvaluationResponseDTO.model_validate(first_response.json())
        assert first.result.status.value == "completed"
        assert owner.post(f"{base}/evaluate", json={}).json()["result"]["status"] == "completed"
        assert stranger.get(read_url).status_code == 403
        assert provider.interpret.call_count == 6
        owner_cookie = owner.cookies.get(OWNER_COOKIE_NAME)

    reopened_provider = Mock(wraps=FixtureProvider())
    reopened = _app(tmp_path, reopened_provider)
    with TestClient(reopened) as client:
        assert client.get(read_url).status_code == 401
        ensure_authenticated_client(client)
        assert client.get(read_url).status_code == 403
        client.cookies.clear()
        client.cookies.set(OWNER_COOKIE_NAME, owner_cookie, domain="testserver.local", path="/")
        assert client.get(read_url).json() == first_response.json()
        reopened_provider.interpret.assert_not_called()


def test_saved_answer_api_keeps_unresolved_total_null(tmp_path: Path) -> None:
    app = _app(tmp_path, FixtureProvider())
    with TestClient(app) as client:
        session_id, answer_id = _submit(client, "xem file dinh kem")
        wait_for_evaluation_queue(app)
        response = client.post(
            f"/api/sessions/{session_id}/answers/{answer_id}/evaluate", json={}
        )
        assert response.status_code == 200
        result = EvaluationResponseDTO.model_validate(response.json())
        assert result.result.total_score is None
        assert all(check.score is None for check in result.result.criterion_checks)
        assert all(item.message for item in result.feedback_items)


def test_provider_failure_does_not_delete_saved_answer(tmp_path: Path) -> None:
    provider = Mock()
    provider.interpret.side_effect = ProviderFailureError(
        ProviderErrorKind.TIMEOUT, "Synthetic timeout", retryable=True
    )
    app = _app(tmp_path, provider)
    with TestClient(app) as client:
        session_id, answer_id = _submit(client, "A saved answer stays intact after timeout.")
        wait_for_evaluation_queue(app)
        base = f"/api/sessions/{session_id}/answers/{answer_id}"
        wait_for_evaluation_queue(app)
        failed = client.get(f"{base}/evaluations/1")
        assert failed.status_code == 200
        assert failed.json()["result"]["status"] == "failed"
        assert failed.json()["result"]["failure_code"] == "PROVIDER_TIMEOUT"
        assert failed.json()["result"]["answer_text"] == "A saved answer stays intact after timeout."
    saved = app.state.container.session_repo.get_answer(
        AnswerRevisionRef(AnswerId(answer_id), 1)
    )
    assert saved is not None
    assert saved.text == "A saved answer stays intact after timeout."


def test_saved_answer_api_scores_long_off_topic_or_nonsense_answer_zero(tmp_path: Path) -> None:
    app = _app(tmp_path, FixtureProvider())
    off_topic_answer = (
        "An atomic database transaction checks the current warehouse stock before decrementing it "
        "so two concurrent buyers cannot purchase the last item twice."
    )
    with TestClient(app) as client:
        session_id, answer_id = _submit(client, off_topic_answer)
        wait_for_evaluation_queue(app)
        response = client.post(
            f"/api/sessions/{session_id}/answers/{answer_id}/evaluate", json={}
        )
        assert response.status_code == 200
        result = EvaluationResponseDTO.model_validate(response.json())
        assert result.result.total_score == 0
        assert all(check.score == 0 for check in result.result.criterion_checks)
