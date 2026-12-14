"""Regression checks for Q05 usability improvements from real participant observations."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from source.Model.ids import SessionId
from source.Model.interview import SessionState

ROOT_DIR = Path(__file__).resolve().parents[2]
STATIC_CSS_DIR = ROOT_DIR / "source" / "view" / "static" / "css"
STATIC_JS_DIR = ROOT_DIR / "source" / "view" / "static" / "js"


def test_q05_welcome_history_localizes_ended_early_and_links_directly_to_summary(
    ui_client: TestClient,
    ui_session: dict[str, object],
) -> None:
    session_id = ui_session["session_id"]
    stored = ui_client.app.state.container.session_repo.get_session(SessionId(session_id))
    assert stored is not None
    ui_client.app.state.container.session_repo.update_session(
        replace(stored, state=SessionState.ENDED_EARLY)
    )
    resumed = ui_client.get(f"/api/sessions/{session_id}")
    assert resumed.status_code == 200
    assert resumed.json()["state"] == "ended_early"

    welcome = ui_client.get("/interview")
    assert welcome.status_code == 200
    assert "Kết thúc sớm" in welcome.text
    assert "ended_early" not in welcome.text
    assert f'href="/sessions/{session_id}/summary"' in welcome.text


def test_q05_workspace_compacts_header_separates_secondary_actions_and_styles_code_block(
    ui_client: TestClient,
    ui_session: dict[str, object],
) -> None:
    session_id = ui_session["session_id"]
    response = ui_client.get(f"/sessions/{session_id}")
    assert response.status_code == 200
    assert "workspace-progress__row" in response.text
    assert "workspace-primary-actions" in response.text
    assert "workspace-secondary-actions" in response.text
    assert "btn--ghost" in response.text

    tokens_css = (STATIC_CSS_DIR / "tokens.css").read_text(encoding="utf-8")
    notebook_css = (STATIC_CSS_DIR / "notebook_v2.css").read_text(encoding="utf-8")
    workspace_css = (STATIC_CSS_DIR / "workspace.css").read_text(encoding="utf-8")
    assert "--code-bg: #1B1D26;" in tokens_css
    assert ".btn--ghost" in notebook_css
    assert ".workspace-secondary-actions" in workspace_css
    assert 'id="app-sidebar"' not in response.text


def test_q05_workspace_guards_unsaved_navigation_and_uses_a_single_save_toast() -> None:
    workspace_js = (STATIC_JS_DIR / "workspace.js").read_text(encoding="utf-8")
    workspace_template = (ROOT_DIR / "source" / "view" / "templates" / "workspace.html").read_text(encoding="utf-8")
    assert "beforeunload" in workspace_js
    assert "api.saveDraft(sessionId" in workspace_js
    assert workspace_template.count('id="server-save-toast"') == 1
    assert 'id="draft-label" data-draft-label role="status"' in workspace_template
    assert 'id="server-save-notice"' not in workspace_template
    assert 'id="save-exit"' not in workspace_template
    assert 'window.location.assign("/interview")' in workspace_js


def test_workspace_renders_draft_and_submission_states_in_both_languages(
    ui_client: TestClient, ui_session: dict[str, object]
) -> None:
    session_id = ui_session["session_id"]
    question = ui_session["current_question"]
    payload = {
        "question_id": question["id"],
        "question_version": question["version"],
        "text": "Synthetic draft",
    }

    def check_labels(vi: str, en: str) -> None:
        for locale, label in (("vi", vi), ("en", en)):
            page = ui_client.get(f"/sessions/{session_id}?lang={locale}")
            assert page.status_code == 200
            assert f'id="draft-label" data-draft-label role="status" aria-live="polite">{label}</span>' in page.text
            retry = "Thử lưu lại" if locale == "vi" else "Retry save"
            assert f'data-i18n="workspace.retry_draft">{retry}</span>' in page.text

    check_labels("Tự lưu khi nhập", "Autosaves as you type")
    assert ui_client.put(f"/api/sessions/{session_id}/draft", json=payload).status_code == 200
    check_labels("Đã khôi phục bản nháp", "Draft restored")
    response = ui_client.post(
        f"/api/sessions/{session_id}/answers",
        json={**payload, "client_submission_id": "workspace-status-test"},
    )
    assert response.status_code == 201
    check_labels("Đã nộp bài", "Answer submitted")


def test_q05_review_page_has_single_primary_cta_summary_link_and_vietnamese_wording(
    ui_client: TestClient,
    complete_ui_session: dict[str, object],
) -> None:
    session_id = complete_ui_session["session_id"]
    answer = complete_ui_session["answers"][0]

    review = ui_client.get(
        f"/sessions/{session_id}/review?answer_id={answer['answer_id']}&revision={answer['revision']}"
    )
    assert review.status_code == 200
    assert 'id="next-question"' not in review.text
    assert "Câu tiếp theo" not in review.text
    assert f'class="btn btn--secondary" href="/sessions/{session_id}/exercises"' in review.text
    assert f'href="/sessions/{session_id}/summary"' in review.text

    evidence_js = (STATIC_JS_DIR / "evidence.js").read_text(encoding="utf-8")
    assert "quay lại trang câu hỏi" in evidence_js
    assert "workspace" not in evidence_js.lower()


def test_q05_summary_and_exercise_scripts_show_readable_labels_and_filter_recovery() -> None:
    summary_js = (STATIC_JS_DIR / "summary.js").read_text(encoding="utf-8")
    exercise_js = (STATIC_JS_DIR / "exercise.js").read_text(encoding="utf-8")

    assert "buildCriterionLabelMap" in summary_js
    assert "criterionLabels.get(criterionId)" in summary_js
    assert "ensureFilterResetLink" in exercise_js
    assert "Xem toàn bộ bài tập của phiên" in exercise_js
    assert "formatSkillLabel" in exercise_js
    assert "Nhất quán dữ liệu & giao dịch Backend" in exercise_js


def test_q05_observation_and_usability_docs_exist_without_pii() -> None:
    observations = (ROOT_DIR / "docs" / "user_observations.md").read_text(encoding="utf-8")
    usability = (ROOT_DIR / "docs" / "usability_check.md").read_text(encoding="utf-8")

    assert "P1" in observations
    assert "P2" in observations
    assert "Hoàn thành có vướng mắc" in observations
    assert "UI-01" in observations
    assert "UI-07" in observations
    assert "Q05-01" in observations
    assert "Q05-05" in usability
    assert "Q05-11" in usability
    assert "Q05-17" in usability
    assert "Phần B — Biên bản kiểm tra Q04" in usability


def test_q05_review_page_links_to_summary_instead_of_empty_workspace_when_session_ended(
    ui_client: TestClient,
    ui_session: dict[str, object],
) -> None:
    session_id = ui_session["session_id"]
    question = ui_session["current_question"]
    submitted = ui_client.post(
        f"/api/sessions/{session_id}/answers",
        json={
            "question_id": question["id"],
            "question_version": question["version"],
            "client_submission_id": "q05-ui02-submit-1",
            "text": "Câu trả lời tổng hợp trước khi kết thúc phiên sớm.",
        },
    )
    assert submitted.status_code == 201
    answer = submitted.json()["answer"]

    review = ui_client.get(
        f"/sessions/{session_id}/review?answer_id={answer['answer_id']}&revision={answer['revision']}",
        follow_redirects=False,
    )
    assert review.status_code == 303
    assert review.headers["location"] == f"/sessions/{session_id}"
    summary = ui_client.get(f"/sessions/{session_id}/summary", follow_redirects=False)
    assert summary.status_code == 303
    assert summary.headers["location"] == f"/sessions/{session_id}"


def test_q05_welcome_and_summary_use_readable_session_labels_instead_of_raw_id_headings(
    ui_client: TestClient,
    ui_session: dict[str, object],
    complete_ui_session: dict[str, object],
) -> None:
    session_id = ui_session["session_id"]

    welcome = ui_client.get("/interview")
    assert welcome.status_code == 200
    assert f"<strong>Phiên {session_id}</strong>" not in welcome.text
    assert '<h2 id="history-heading">Phiên đã hoàn thành</h2>' in welcome.text
    assert "Kiểm tra đầu vào #" in welcome.text
    assert f'data-session-id="{session_id}"' in welcome.text
    assert f"<code>{session_id}</code>" not in welcome.text

    completed_id = complete_ui_session["session_id"]
    summary = ui_client.get(f"/sessions/{completed_id}/summary")
    assert summary.status_code == 200
    assert f'<p class="eyebrow">Phiên {completed_id}</p>' not in summary.text
    assert ui_session["session_kind"] == "diagnostic"
    assert "Kết quả kiểm tra đầu vào" in summary.text
    assert '<time datetime="' in summary.text
    assert f"<code>{completed_id}</code>" not in summary.text
    assert f'data-session-id="{completed_id}"' in summary.text


def test_q05_workspace_clarifies_saved_exit_and_scripts_remove_api_jargon(
    ui_client: TestClient,
    ui_session: dict[str, object],
) -> None:
    session_id = ui_session["session_id"]
    workspace = ui_client.get(f"/sessions/{session_id}")
    assert workspace.status_code == 200
    assert 'name="action" value="save_exit"' in workspace.text
    assert 'id="workspace-leave-dialog"' in workspace.text
    assert "Lưu để tiếp tục phiên sau, hoặc thoát không lưu để bắt đầu phiên mới. Những câu đã nộp vẫn được giữ." in workspace.text

    exercise_js = (STATIC_JS_DIR / "exercise.js").read_text(encoding="utf-8")
    summary_js = (STATIC_JS_DIR / "summary.js").read_text(encoding="utf-8")
    evidence_js = (STATIC_JS_DIR / "evidence.js").read_text(encoding="utf-8")

    assert "groupRecommendations" in exercise_js
    assert "phản hồi API" not in exercise_js
    assert "API chưa cung cấp" not in exercise_js
    assert "API chưa cung cấp" not in summary_js
    assert "scrollToHighlight: false" in evidence_js
    assert "scrollToHighlight: true" in evidence_js
