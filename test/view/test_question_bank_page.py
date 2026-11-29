"""Smoke test for /question-bank server-rendered page."""
import pytest
from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app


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
    res = client.get("/question-bank")
    assert res.status_code == 200
    assert "Kho câu hỏi kỹ thuật" in res.text
    assert 'id="start-diagnostic-test-btn"' not in res.text
    assert "Kiến thức lập trình" in res.text
    assert "js-qb-practice" in res.text
    assert "qb-card" in res.text
    assert "/setup?mode=diagnostic" in res.text


def test_diagnostic_setup_page_renders_python_assessment_banner(client):
    res = client.get("/setup?mode=diagnostic")
    assert res.status_code == 200
    assert "Kiểm tra năng lực đầu vào (4 câu)" in res.text
    assert "Python Backend" in res.text
