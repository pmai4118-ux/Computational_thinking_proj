"""Acceptance checks for U04 criterion results and exact evidence navigation."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_u04_review_page_is_bound_to_the_owned_session_and_answer(
    ui_client: TestClient,
    complete_ui_session: dict[str, object],
) -> None:
    session_id = complete_ui_session["session_id"]
    answer = complete_ui_session["answers"][0]
    answer_id = answer["answer_id"]
    revision = answer["revision"]
    review_path = f"/sessions/{session_id}/review?answer_id={answer_id}&revision={revision}"

    response = ui_client.get(review_path + "&lang=vi")
    assert response.status_code == 200
    assert 'data-answer-review' in response.text
    assert f'data-answer-id="{answer_id}"' in response.text
    assert f'data-answer-revision="{revision}"' in response.text
    assert "Đang tải căn cứ" in response.text or "Tổng điểm" in response.text
    assert "/static/js/evidence.js" in response.text
    assert 'Trong mục “Theo tiêu chí”' in response.text

    response_en = ui_client.get(review_path + "&lang=en")
    assert response_en.status_code == 200
    assert 'In “By criterion”' in response_en.text
    for page in (response, response_en):
        assert 'id="answer-source"' in page.text
        assert 'id="copy-answer-btn"' in page.text
        assert 'v2-locked-pill' not in page.text
        assert 'detail-answer-meta' not in page.text


def test_u04_keeps_null_scores_unresolved_reasons_and_codepoint_offsets() -> None:
    evidence_js = (ROOT_DIR / "source" / "view" / "static" / "js" / "evidence.js").read_text(encoding="utf-8")
    results_css = (ROOT_DIR / "source" / "view" / "static" / "css" / "results.css").read_text(encoding="utf-8")

    assert "Array.from(text)" in evidence_js
    assert 'check.score === null || check.score === undefined' in evidence_js
    assert 'data.total_score === null || data.total_score === undefined' in evidence_js
    assert "check.unresolved_reason" in evidence_js
    assert "Quan sát trên toàn bài trả lời" in evidence_js
    assert '.criterion-button[aria-pressed="true"]' in results_css
    assert ".answer-source mark" in results_css
