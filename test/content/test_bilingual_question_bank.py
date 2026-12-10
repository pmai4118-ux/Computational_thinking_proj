"""Verification tests for the expanded 96-question bilingual (VI + EN) Question Bank."""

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
    app = create_app(settings=settings)
    with TestClient(app) as client:
        seed_catalog, seed_issues = QuestionBankService().validate()
        assert not seed_issues
        expected_total = len(seed_catalog.questions)
        expected_vi = sum(1 for q in seed_catalog.questions if q.language == "vi")
        expected_en = sum(1 for q in seed_catalog.questions if q.language == "en")
        assert expected_total >= 96
        assert expected_vi == expected_en >= 48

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

        res_stripe = client.get("/api/questions?search=Stripe")
        assert res_stripe.status_code == 200
        data_stripe = res_stripe.json()
        assert data_stripe["total"] >= 2
        assert any(q["company"] == "Stripe" and q["language"] == "vi" for q in data_stripe["questions"])
        assert any(q["company"] == "Stripe" and q["language"] == "en" for q in data_stripe["questions"])

        # Every approved question has 3 ordered hints
        assert all(q["hints_count"] == 3 for q in data_all["questions"])

        page = client.get("/question-bank")
        assert page.status_code == 200
        assert f"{expected_vi} câu hỏi" in page.text
        assert 'id="qb-language"' not in page.text
        assert "qb-lang-badge" not in page.text
        assert "qb-company-badge" not in page.text
        assert page.text.count('class="qb-card__excerpt"') == expected_vi
        assert '<p class="qb-card__excerpt">Tìm vị trí đầu tiên trong O(log n).</p>' in page.text
        assert "Stripe" in page.text.split('data-search-text="', 1)[1]

        page_en = client.get("/question-bank?lang=en")
        assert page_en.status_code == 200
        assert page_en.text.count('class="qb-card__excerpt"') == expected_en
        assert '<p class="qb-card__excerpt">Find the first occurrence in O(log n).</p>' in page_en.text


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

    detail_en = controller.get_question_detail("prog.bt.gil_multithreading.en.v1")
    assert detail_en["language"] == "en"
    assert detail_en["company"] == "Google / Meta"
    assert len(detail_en["hints"]) == 3
    assert len(detail_en["rubric"]["criteria"]) == 3

    session = controller.create_practice_session(
        "case.bt.idempotent_payment_webhook.en.v1",
        owner_token="test-owner-token",
    )
    assert session.language == "en"
    assert str(session.question_refs[0].id) == "case.bt.idempotent_payment_webhook.en.v1"

    legacy_en_ids = (
        "prog.c02.mutable_default_arg.en.v1",
        "prog.c02.closure_late_binding.en.v1",
        "case.c03.inventory_race.en.v1",
        "case.c03.transfer_deadlock.en.v1",
        "algo.c04.bisect_left_bounds.en.v1",
        "algo.c04.balanced_brackets_stack.en.v1",
        "review.c05.binary_search_precheck.en.v1",
        "review.c05.sql_query_parameterization.en.v1",
    )
    for qid in legacy_en_ids:
        detail = controller.get_question_detail(qid)
        assert detail["language"] == "en"
        assert len(detail["hints"]) == 3
        assert len(detail["rubric"]["criteria"]) == 3
