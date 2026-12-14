"""Verification tests for the expanded bilingual (VI + EN) Question Bank."""

from __future__ import annotations

from fastapi.testclient import TestClient

from source.config import load_settings
from source.Control.question_controller import QuestionController
from source.main import create_app
from source.Model.repositories.sqlite_repository import SQLiteRepositoryStore
from source.service.hint_service import HintService
from source.service.question_bank_service import QuestionBankService


def test_bilingual_question_bank_api_and_page(tmp_path) -> None:
    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "bilingual_qb.sqlite3"),
        }
    )
    catalog, issues = QuestionBankService().validate()
    assert not issues
    expected_total = len(catalog.questions)
    expected_vi = sum(1 for q in catalog.questions if q.language == "vi")
    expected_en = sum(1 for q in catalog.questions if q.language == "en")
    assert expected_total >= 106
    assert expected_vi == expected_en

    app = create_app(settings=settings)
    with TestClient(app) as client:
        res_all = client.get("/api/questions")
        assert res_all.status_code == 200
        data_all = res_all.json()
        assert data_all["total"] == expected_total
        assert len(data_all["questions"]) == expected_total

        res_vi = client.get("/api/questions?language=vi")
        assert res_vi.status_code == 200
        data_vi = res_vi.json()
        assert data_vi["total"] == expected_vi
        assert all(q["language"] == "vi" for q in data_vi["questions"])

        res_en = client.get("/api/questions?language=en")
        assert res_en.status_code == 200
        data_en = res_en.json()
        assert data_en["total"] == expected_en
        assert all(q["language"] == "en" for q in data_en["questions"])

        res_oop = client.get("/api/questions?search=Python%20Core")
        assert res_oop.status_code == 200
        data_oop = res_oop.json()
        assert data_oop["total"] >= 2
        assert any(q["company"] == "Python Core" and q["language"] == "vi" for q in data_oop["questions"])
        assert any(q["company"] == "Python Core" and q["language"] == "en" for q in data_oop["questions"])

        # Every single one of the 102 questions has 3 ordered hints
        assert all(q["hints_count"] == 3 for q in data_all["questions"])

        page = client.get("/question-bank")
        assert page.status_code == 200
        assert "qb-card" in page.text
        assert "prog.bt.is_vs_equals" in page.text


def test_bilingual_controller_detail_and_practice_session(tmp_path) -> None:
    store = SQLiteRepositoryStore(tmp_path / "controller_qb.sqlite3")
    report = QuestionBankService().import_seed(store)
    assert not report.blocked
    assert not report.issues

    controller = QuestionController(
        content_repo=store,
        session_repo=store,
        hint_service=HintService(),
    )

    detail_en = controller.get_question_detail("prog.bt.is_vs_equals.en.v1")
    assert detail_en["language"] == "en"
    assert detail_en["company"] == "Python Core"
    assert len(detail_en["hints"]) == 3
    assert len(detail_en["rubric"]["criteria"]) == 3

    session = controller.create_practice_session(
        "case.bt.sql_group_by_having.en.v1",
        owner_token="test-owner-token",
    )
    assert session.language == "en"
    assert str(session.question_refs[0].id) == "case.bt.sql_group_by_having.en.v1"
