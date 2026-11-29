"""Unit and integration tests for Question Bank API and AI Hint Generator."""
import pytest
from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "test_qb.sqlite3"),
        }
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        yield test_client


def test_list_questions_all(client):
    res = client.get("/api/questions")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 8
    assert len(data["questions"]) == data["total"]
    assert any(q["category"] == "programming_knowledge" for q in data["questions"])
    assert any(q["category"] == "technical_case" for q in data["questions"])
    assert any(q["category"] == "algorithm_explanation" for q in data["questions"])
    assert any(q["category"] == "ai_code_review" for q in data["questions"])


def test_list_questions_filtered_by_category(client):
    res = client.get("/api/questions?category=programming_knowledge")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 2
    assert all(q["category"] == "programming_knowledge" for q in data["questions"])


def test_list_questions_search(client):
    res = client.get("/api/questions?search=mutable")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert any("prog.c02.mutable_default_arg" in q["id"] for q in data["questions"])


def test_get_question_detail(client):
    res = client.get("/api/questions/prog.c02.mutable_default_arg.v1")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "prog.c02.mutable_default_arg.v1"
    assert "rubric" in data
    assert len(data["rubric"]["criteria"]) == 3
    assert data["rubric"]["maximum_score"] == 6
    assert len(data["hints"]) == 3
    source = data["source"]
    assert source["id"] == "source.cpython.faq.mutable_defaults"
    assert source["url"].startswith("https://github.com/python/cpython/")
    assert source["revision"] in source["url"]
    assert source["license_identifier"] == "PSF-2.0"
    listing = client.get("/api/questions").json()["questions"]
    listed = next(q for q in listing if q["id"] == data["id"])
    assert listed["source"] == source


def test_get_hints_all_and_by_level(client):
    # All hints for question
    res = client.get("/api/questions/prog.c02.mutable_default_arg.v1/hints")
    assert res.status_code == 200
    hints = res.json()
    assert len(hints) == 3
    assert [h["level"] for h in hints] == [1, 2, 3]

    # Specific level
    res_l2 = client.get("/api/questions/prog.c02.mutable_default_arg.v1/hints?level=2")
    assert res_l2.status_code == 200
    hints_l2 = res_l2.json()
    assert len(hints_l2) == 1
    assert hints_l2[0]["level"] == 2
    assert "Sentinel" in hints_l2[0]["title"] or "canh" in hints_l2[0]["content"]


def test_generate_hint_post(client):
    payload = {"level": 1, "current_answer": "Em nghĩ là dùng list rỗng"}
    res = client.post("/api/questions/prog.c02.mutable_default_arg.v1/hints", json=payload)
    assert res.status_code == 200
    hint = res.json()
    assert hint["level"] == 1
    assert "khởi tạo" in hint["title"].lower() or "thời điểm" in hint["content"].lower()


def test_create_practice_session(client):
    res = client.post("/api/questions/prog.c02.mutable_default_arg.v1/practice")
    assert res.status_code == 200
    data = res.json()
    assert "session_id" in data
    assert "redirect_url" in data
    assert str(data["session_id"]).startswith("session.practice.")

    # Verify session is accessible
    session_res = client.get(f"/sessions/{data['session_id']}")
    assert session_res.status_code == 200
