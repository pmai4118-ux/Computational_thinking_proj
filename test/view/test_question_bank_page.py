"""Smoke test for /question-bank server-rendered page."""
import pytest
from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app
from test.fixtures.session_flow import ensure_authenticated_client


@pytest.fixture
def client(tmp_path):
    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "page_test.sqlite3"),
        }
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        yield test_client


def test_question_bank_page_renders_ok(client):
    public_res = client.get("/question-bank")
    assert public_res.status_code == 200
    assert "Kho câu hỏi kỹ thuật" in public_res.text
    assert "js-qb-practice" not in public_res.text

    ensure_authenticated_client(client)
    res = client.get("/question-bank")
    assert res.status_code == 200
    assert "Kho câu hỏi kỹ thuật" in res.text
    assert 'id="start-diagnostic-test-btn"' not in res.text
    assert "Kiến thức lập trình" in res.text
    assert "qb-card__actions" not in res.text
    assert res.text.count('class="js-qb-detail"') == res.text.count('class="qb-card"')
    assert res.text.count('id="qb-modal-practice-btn" disabled') == 1
    assert 'type="range" id="qb-difficulty"' in res.text
    assert 'id="qb-difficulty" min="0" max="4"' in res.text
    levels = ("all", "foundational", "applied", "intermediate", "advanced")
    positions = [res.text.index(f'data-level="{level}"') for level in levels]
    assert positions == sorted(positions)
    assert "qb-card" in res.text


def test_diagnostic_setup_page_renders_python_assessment_banner(client):
    ensure_authenticated_client(client)
    res = client.get("/setup?mode=diagnostic")
    assert res.status_code == 200
    assert "Kiểm tra năng lực đầu vào" in res.text
    assert "Python Backend" in res.text
