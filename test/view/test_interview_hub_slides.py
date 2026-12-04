"""Verification tests for /interview adaptive CTA, 4 Mock Interview slides, and Markdown wiring."""
from __future__ import annotations

from pathlib import Path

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


def test_interview_page_renders_adaptive_cta_and_four_slides_above_history(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        vi = client.get("/interview?lang=vi")
        assert vi.status_code == 200
        html_vi = vi.text
        assert "Phỏng vấn thích ứng theo điểm mạnh &amp; yếu" in html_vi or "Phỏng vấn thích ứng theo điểm mạnh & yếu" in html_vi
        assert "Bắt đầu luyện tập · Theo điểm mạnh &amp; yếu" in html_vi or "Bắt đầu luyện tập · Theo điểm mạnh & yếu" in html_vi
        for n in range(1, 5):
            assert f'data-mock-slide="{n}"' in html_vi
            assert f"Mock Interview {n}:" in html_vi
            assert f"/static/images/mock-interview-{n}.jpg" in html_vi
        assert "4 câu" in html_vi
        assert "Làm bài" in html_vi
        assert "Xem thêm" in html_vi
        assert 'id="mock-slides-prev"' in html_vi
        assert 'id="mock-slides-next"' in html_vi
        assert "/static/js/interview_hub.js" in html_vi
        assert "/static/js/markdown.js" in html_vi

        slides_pos = html_vi.index("data-mock-slides")
        history_pos = html_vi.index("data-session-history")
        assert slides_pos < history_pos

        en = client.get("/interview?lang=en")
        assert en.status_code == 200
        html_en = en.text
        assert "Adaptive interviews for your strengths" in html_en
        assert "Start adaptive practice" in html_en
        assert "Mock Interview 1:" in html_en
        assert "4 questions" in html_en
        assert "Practice" in html_en
        assert "View more" in html_en
        assert html_en.index("data-mock-slides") < html_en.index("data-session-history")


def test_workspace_marks_prompt_and_constraints_for_markdown_hydration(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        created = client.post("/api/sessions", json={"language": "vi"})
        assert created.status_code == 201
        sid = created.json()["session_id"]

        ws = client.get(f"/sessions/{sid}")
        assert ws.status_code == 200
        assert 'class="workspace-question__prompt" data-markdown' in ws.text
        assert "<li data-md-inline>" in ws.text
        assert "/static/js/markdown.js" in ws.text


def test_setup_page_renders_two_column_layout_with_preserved_mode_cards(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        vi = client.get("/setup?lang=vi")
        assert vi.status_code == 200
        assert "Thiết lập phiên luyện phỏng vấn mới" in vi.text
        assert 'id="mode-selector-group"' in vi.text
        assert 'id="mode-card-realistic"' in vi.text
        assert 'id="mode-card-guided"' in vi.text
        assert "Mô phỏng thực tế" in vi.text
        assert "Luyện có hướng dẫn" in vi.text
        assert "Tóm tắt phiên của bạn" in vi.text
        assert "Cấu trúc cố định: 4 câu · mỗi dạng 1 câu" in vi.text
        assert "Xác nhận bắt đầu" in vi.text
        assert 'id="language-select"' in vi.text

        en = client.get("/setup?lang=en")
        assert en.status_code == 200
        assert "Mock Interview Room" in en.text
        assert "Set up a new mock interview" in en.text
        assert "Your session summary" in en.text
        assert "Start interview session" in en.text

        diag = client.get("/setup?mode=diagnostic&lang=vi")
        assert diag.status_code == 200
        assert "Kiểm tra năng lực đầu vào (4 câu)" in diag.text
        assert "Python Backend" in diag.text
