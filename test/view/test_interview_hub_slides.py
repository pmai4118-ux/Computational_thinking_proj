"""Verification tests for the interview entry, question examples, and Markdown wiring."""
from __future__ import annotations

from pathlib import Path
import re

from fastapi.testclient import TestClient

from source.config import load_settings
from source.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app(
        settings=load_settings(
            {
                "EVALUATION_PROVIDER": "fixture",
                "DATABASE_PATH": str(tmp_path / "interview_slides.sqlite3"),
            }
        )
    )
    client = TestClient(app)
    reg = client.post(
        "/auth/register",
        headers={"Origin": "http://testserver"},
        data={
            "display_name": "Slide Tester",
            "email": "slides@example.test",
            "password": "Test-User!2026-Strong",
            "password_confirm": "Test-User!2026-Strong",
            "next": "/interview",
        },
    )
    assert reg.status_code == 200
    return client


def test_interview_page_renders_adaptive_cta_and_examples_above_history(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        vi = client.get("/interview?lang=vi")
        assert vi.status_code == 200
        html_vi = vi.text
        assert 'data-i18n="interview.hero_title">Phỏng vấn thử' in html_vi
        assert 'data-i18n="interview.cta_adaptive">Bắt đầu luyện tập' in html_vi
        assert 'data-i18n="interview.spec_duration_value">khoảng 25–35 phút' in html_vi
        assert "Không khóa đếm ngược" not in html_vi
        assert 'data-i18n="interview.spec_privacy_label"' not in html_vi
        assert 'data-i18n="interview.signal_gap"' not in html_vi
        assert 'data-i18n="interview.signal_strength"' not in html_vi
        assert "Cấu trúc phiên phỏng vấn" in html_vi
        assert "Kiến thức lập trình" in html_vi
        assert "Tình huống kỹ thuật" in html_vi
        assert "Giải thích thuật toán" in html_vi
        assert "Phản biện code AI" in html_vi
        assert "Câu hỏi mẫu" in html_vi
        assert "Mở kho câu hỏi" in html_vi
        assert html_vi.count('class="interview-examples__link"') == 4
        assert '/question-bank?category=programming_knowledge&amp;q=Tham%20s%E1%BB%91%20m%E1%BA%B7c%20%C4%91%E1%BB%8Bnh%20c%C3%B3%20th%E1%BB%83%20thay%20%C4%91%E1%BB%95i' in html_vi
        assert '/question-bank?category=ai_code_review&amp;q=%C4%90i%E1%BB%81u%20ki%E1%BB%87n%20tr%C6%B0%E1%BB%9Bc%20khi%20t%C3%ACm%20ki%E1%BA%BFm%20nh%E1%BB%8B%20ph%C3%A2n' in html_vi
        assert "/static/js/markdown.js" in html_vi
        assert html_vi.index("intro-hero") < html_vi.index('class="card interview-examples"') < html_vi.index("data-session-history")

        en = client.get("/interview?lang=en")
        assert en.status_code == 200
        html_en = en.text
        assert 'data-i18n="interview.hero_title">Mock interview' in html_en
        assert 'data-i18n="interview.cta_adaptive">Start practice' in html_en
        assert "Interview session structure" in html_en
        assert "AI Code Review" in html_en
        assert "Sample questions" in html_en
        assert "Binary search preconditions" in html_en
        assert '/question-bank?category=ai_code_review&amp;q=Binary%20search%20preconditions' in html_en
        assert html_en.index("intro-hero") < html_en.index('class="card interview-examples"') < html_en.index("data-session-history")


def test_workspace_marks_prompt_and_constraints_for_markdown_hydration(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        created = client.post("/api/sessions", json={"language": "vi"})
        assert created.status_code == 201
        sid = created.json()["session_id"]

        ws = client.get(f"/sessions/{sid}")
        assert ws.status_code == 200
        assert re.search(r'<p\b[^>]*class="workspace-question__prompt"[^>]*\bdata-markdown\b', ws.text)
        assert "<li data-md-inline>" in ws.text
        assert "/static/js/markdown.js" in ws.text


def test_setup_page_renders_two_column_layout_with_preserved_mode_cards(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        vi = client.get("/setup?lang=vi")
        assert vi.status_code == 200
        assert "Thiết lập phiên phỏng vấn" in vi.text
        assert 'id="mode-selector-group"' in vi.text
        assert 'id="mode-card-realistic"' in vi.text
        assert 'id="mode-card-guided"' in vi.text
        assert "Mô phỏng thực tế" in vi.text
        assert "Luyện có hướng dẫn" in vi.text
        assert "Trước khi bắt đầu" in vi.text
        assert "Các dạng câu hỏi" in vi.text
        assert "Xác nhận bắt đầu" in vi.text
        assert 'id="language-select"' in vi.text

        en = client.get("/setup?lang=en")
        assert en.status_code == 200
        assert "Mock Interview Room" in en.text
        assert "Set up your interview" in en.text
        assert "Before you start" in en.text
        assert "Start interview session" in en.text

        diag = client.get("/setup?mode=diagnostic&lang=vi")
        assert diag.status_code == 200
        assert "Kiểm tra năng lực đầu vào" in diag.text
        assert "Python Backend" in diag.text
