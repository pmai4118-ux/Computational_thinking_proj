"""Unit and integration tests for Question Bank API and AI Hint Generator."""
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
            "DATABASE_PATH": str(tmp_path / "test_qb.sqlite3"),
        }
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        ensure_authenticated_client(test_client)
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


def test_every_seed_question_has_three_ordered_hints(client):
    questions = client.get("/api/questions").json()["questions"]
    assert len(questions) >= 8
    for q in questions:
        assert q["hints_count"] == 3, f"{q['id']} missing 3 hints"
        hints = client.get(f"/api/questions/{q['id']}/hints").json()
        assert [h["level"] for h in hints] == [1, 2, 3]
        assert [h["kind"] for h in hints] == ["concept", "approach", "syntax_edge_case"]
        assert all(h["title"].strip() and h["content"].strip() for h in hints)


def test_post_hints_invokes_live_hint_generator_when_draft_provided(tmp_path):
    from source.service.providers.fixture_provider import FixtureProvider
    from source.service.providers.interfaces import GeneratedHint, HintGenerationBatch

    calls = []

    class FakeLiveHintProvider(FixtureProvider):
        def generate_hint(self, *, question, rubric, level=None, current_answer=None):
            calls.append((str(question.id), str(rubric.id), level, current_answer))
            return HintGenerationBatch(
                hints=(
                    GeneratedHint(
                        level=level or 2,
                        title="Gợi ý Cấp 2: Bổ sung kiểm tra transaction",
                        content="Bản nháp của bạn đã nhắc tới lock, hãy thêm điều kiện kiểm tra atomic trong transaction.",
                        kind="approach",
                    ),
                ),
                model_id="gemini-test-model",
                prompt_version="generate_hint/v1",
            )

    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "live_hint_test.sqlite3"),
        }
    )
    app = create_app(settings=settings, interpreter=FakeLiveHintProvider())
    with TestClient(app) as live_client:
        ensure_authenticated_client(live_client)
        res = live_client.post(
            "/api/questions/case.c03.inventory_race.v1/hints",
            json={"level": 2, "current_answer": "Em dùng lock để chặn 2 request."},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["source"] == "ai_live"
        assert body["model_id"] == "gemini-test-model"
        assert body["level"] == 2
        assert "transaction" in body["content"]
        assert len(calls) == 1
        assert calls[0][0] == "case.c03.inventory_race.v1"
        assert calls[0][1] == "rubric.c03.inventory_race.v1"
        assert calls[0][3] == "Em dùng lock để chặn 2 request."


def test_versioned_hints_separate_v1_and_v2_and_never_mix_versions(client):
    qid = "prog.bt.generators_yield.vi.v1"

    detail = client.get(f"/api/questions/{qid}").json()
    assert detail["version"] == 2
    assert detail["rubric"]["version"] == 2
    assert len(detail["hints"]) == 3

    res_v1 = client.get(f"/api/questions/{qid}/hints?level=1&question_version=1")
    assert res_v1.status_code == 200
    v1_hints = res_v1.json()
    assert len(v1_hints) == 1
    assert "Lazy Evaluation" in v1_hints[0]["title"]

    res_v2 = client.get(f"/api/questions/{qid}/hints?level=1&question_version=2")
    assert res_v2.status_code == 200
    v2_hints = res_v2.json()
    assert len(v2_hints) == 1
    assert "10 triệu dòng" in v2_hints[0]["title"]
    assert v1_hints[0]["content"] != v2_hints[0]["content"]

    res_latest = client.get(f"/api/questions/{qid}/hints?level=1")
    assert res_latest.status_code == 200
    assert res_latest.json()[0]["title"] == v2_hints[0]["title"]

    # Unknown version must not silently return v2 hints.
    res_unknown = client.get(f"/api/questions/{qid}/hints?level=1&question_version=99")
    assert res_unknown.status_code == 200
    assert res_unknown.json() == []

    # POST endpoint also honors question_version for curated hints.
    res_post_v1 = client.post(
        f"/api/questions/{qid}/hints",
        json={"level": 1, "question_version": 1},
    )
    assert res_post_v1.status_code == 200
    assert res_post_v1.json()["title"] == v1_hints[0]["title"]



def test_practiced_status_counts_submissions_not_drafts_and_is_owner_scoped(client):
    qid = "prog.c02.mutable_default_arg.v1"
    def practiced():
        return next(q["practiced"] for q in client.get("/api/questions").json()["questions"] if q["id"] == qid)
    assert practiced() is False
    created = client.post(f"/api/questions/{qid}/practice").json()
    sid = created["session_id"]
    session = client.get(f"/api/sessions/{sid}").json()
    q = session["current_question"]
    payload = {"question_id": q["id"], "question_version": q["version"], "text": "Synthetic submitted answer."}
    draft = client.put(f"/api/sessions/{sid}/draft", json=payload)
    assert draft.status_code == 200
    assert practiced() is False
    submitted = client.post(f"/api/sessions/{sid}/answers", json={**payload, "client_submission_id": "practiced-check"})
    assert submitted.status_code == 201
    assert practiced() is True
    with TestClient(client.app) as other:
        ensure_authenticated_client(other)
        bank = other.get("/api/questions").json()["questions"]
        assert all(not q["practiced"] for q in bank)
