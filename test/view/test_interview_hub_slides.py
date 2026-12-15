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
        assert "Luyện thử một câu" in html_vi
        html_vi_visible = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", html_vi, flags=re.I)
        assert "Không tính điểm" not in html_vi_visible
        assert 'id="warmup-draft"' in html_vi
        assert 'id="show-reasons"' not in html_vi
        assert 'data-resume-session=' not in html_vi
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
        assert "Try a question" in html_en
        assert "Why might binary search still take O(n)?" in html_en
        for page, lang in [(html_vi, "vi"), (html_en, "en")]:
            ids = re.findall(r'data-question="([^"]+)"', page)
            assert len(set(ids)) == 4
            for question_id in ids:
                preview = client.get(f"/api/questions/{question_id}/preview").json()
                assert preview["language"] == lang
                assert preview["prompt"]
                assert "rubric" not in preview
                hints = client.get(f"/api/questions/{question_id}/hints?level=1")
                assert hints.status_code == 200
                assert hints.json()[0]["content"]
        assert "data-empty-history" in client.get("/history").text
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
        assert "Phiên của bạn" in vi.text
        assert 'id="ticket"' in vi.text
        assert 'name="evaluation_timing"' in vi.text
        assert 'id="show-reasons"' not in vi.text
        assert 'id="preview-caption"' in vi.text
        assert 'aria-label="2. Tình huống kỹ thuật"' in vi.text
        assert 'value="fresher" selected' in vi.text
        assert '<dd id="summary-count-text">7</dd>' in vi.text
        assert "Các dạng câu hỏi" in vi.text
        assert "Bắt đầu phỏng vấn" in vi.text
        assert 'id="language-select"' in vi.text

        en = client.get("/setup?lang=en")
        assert en.status_code == 200
        assert "Mock Interview Room" in en.text
        assert "Set up your interview" in en.text
        assert "Your session" in en.text
        assert "Start interview" in en.text

        diag = client.get("/setup?mode=diagnostic&lang=vi")
        assert diag.status_code == 200
        assert "Kiểm tra năng lực đầu vào" in diag.text
        assert "Bắt đầu kiểm tra" in diag.text
        assert 'id="summary-count-text">6<' in diag.text
        assert 'aria-label="2. Giải thích thuật toán"' in diag.text
        assert "Python Backend" in diag.text


def test_jd_setup_hides_track_level_and_note_showing_only_language_selector(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        # Normal /setup keeps full Interview Details controls and helper note.
        normal = client.get("/setup?lang=vi")
        assert normal.status_code == 200
        assert '<h2 id="configuration-heading" data-i18n="setup.details">Thông tin phỏng vấn</h2>' in normal.text
        assert '<select id="track-select" name="track">' in normal.text
        assert '<select id="level-select" name="level">' in normal.text
        assert 'id="session-language-help"' in normal.text

        # Create a JD analysis whose title says Fresher even when body mentions intern.
        created = client.post(
            "/api/jd-analyses",
            json={
                "raw_text": (
                    "Python Developer Fresher\n"
                    "Yêu cầu: Python, FastAPI, PostgreSQL, REST API, JWT authentication, pytest, Git.\n"
                    "Ưu tiên ứng viên đã từng thực tập sinh (intern) tại công ty phần mềm."
                ),
                "title": "Python Developer Fresher",
                "ai_mode": "deterministic_only",
            },
        )
        assert created.status_code == 201, created.text
        analysis_id = created.json()["analysis_id"]

        # Even if ?level=intern is passed in query string, JD-extracted Fresher level wins in Phiên của bạn.
        jd_vi = client.get(f"/setup?jd_analysis_id={analysis_id}&level=intern&lang=vi")
        assert jd_vi.status_code == 200
        visible_vi = re.sub(r"<script\b[^>]*>.*?</script>", "", jd_vi.text, flags=re.S)
        assert '<h2 id="configuration-heading" data-i18n="setup.language_heading">Ngôn ngữ</h2>' in visible_vi
        assert "Thông tin phỏng vấn" not in visible_vi
        assert "Dùng cho đề bài và câu trả lời" not in visible_vi
        assert "Phiên 7 câu ưu tiên theo JD" not in visible_vi
        assert "Bộ câu hỏi sẽ ưu tiên các kỹ năng cần luyện thêm được trích xuất từ JD của bạn." not in visible_vi
        assert 'id="session-language-help"' not in visible_vi
        assert '<select id="track-select"' not in visible_vi
        assert '<select id="level-select"' not in visible_vi
        assert '<input type="hidden" id="track-select" name="track" value="python_backend">' in visible_vi
        assert '<input type="hidden" id="level-select" name="level" value="fresher">' in visible_vi
        assert '<span id="summary-level-text" data-jd-level-label="Fresher">Fresher</span>' in visible_vi
        assert '<select id="language-select" name="language">' in visible_vi
        assert "Tiếng Việt" in visible_vi
        assert "Tiếng Anh" in visible_vi

        jd_en = client.get(f"/setup?jd_analysis_id={analysis_id}&lang=en")
        assert jd_en.status_code == 200
        visible_en = re.sub(r"<script\b[^>]*>.*?</script>", "", jd_en.text, flags=re.S)
        assert '<h2 id="configuration-heading" data-i18n="setup.language_heading">Language</h2>' in visible_en
        assert "Interview details" not in visible_en
        assert "7-question JD-focused session" not in visible_en
        assert 'id="session-language-help"' not in visible_en
        assert '<select id="track-select"' not in visible_en
        assert '<select id="level-select"' not in visible_en
        assert '<span id="summary-level-text" data-jd-level-label="Fresher">Fresher</span>' in visible_en

        # A JD explicitly for Intern shows Intern in Phiên của bạn.
        created_intern = client.post(
            "/api/jd-analyses",
            json={
                "raw_text": "Backend Intern (Java Spring Boot, PostgreSQL, REST API, JUnit).",
                "title": "Java Backend Intern",
                "ai_mode": "deterministic_only",
            },
        )
        assert created_intern.status_code == 201, created_intern.text
        intern_page = client.get(f"/setup?jd_analysis_id={created_intern.json()['analysis_id']}&lang=vi")
        assert intern_page.status_code == 200
        visible_intern = re.sub(r"<script\b[^>]*>.*?</script>", "", intern_page.text, flags=re.S)
        assert '<h3 id="summary-track-text">Java Backend</h3>' in visible_intern
        assert '<span id="summary-level-text" data-jd-level-label="Intern">Intern</span>' in visible_intern


def test_jd_setup_interactive_skill_chips_and_strict_topic_exclusion_inclusion(tmp_path: Path) -> None:
    from source.service.diagnostic_selection_service import _topic_question_ids_and_stems, _question_stem_key

    with _make_client(tmp_path) as client:
        created = client.post(
            "/api/jd-analyses",
            json={
                "raw_text": (
                    "Python Developer Fresher\n"
                    "Yêu cầu:\n"
                    "- Python cốt lõi, OOP, Type Hints\n"
                    "- Asyncio, Concurrency & Python GIL\n"
                    "- Bảo mật API, JWT, OAuth2, OWASP SQL injection\n"
                    "- Cơ sở dữ liệu PostgreSQL, Schema & Indexing\n"
                    "- Kiểm thử tự động Pytest & Code Review\n"
                    "- Điểm cộng: C#, Golang, Node.js, Java Core, Spring Boot, Logging & Monitoring (Prometheus/Grafana), Docker, Kubernetes\n"
                ),
                "title": "Python Developer Fresher",
                "ai_mode": "deterministic_only",
            },
        )
        assert created.status_code == 201, created.text
        analysis_id = created.json()["analysis_id"]

        # 1. Setup page renders interactive chips with leading "×" and hidden excluded tray.
        page = client.get(f"/setup?jd_analysis_id={analysis_id}&lang=vi")
        assert page.status_code == 200
        visible = re.sub(r"<script\b[^>]*>.*?</script>", "", page.text, flags=re.S)
        assert "data-jd-included-list" in visible
        assert "data-jd-excluded-box" in visible
        assert 'id="jd-excluded-topics-input"' in visible
        assert 'data-jd-topic-id="topic.python.core_oop_typing"' in visible
        assert 'data-jd-topic-id="topic.python.async_concurrency_gil"' in visible
        assert 'data-jd-topic-id="topic.security.auth_jwt_owasp"' in visible
        assert 'data-jd-topic-id="topic.db.sql_schema_indexing"' in visible
        assert 'data-jd-topic-id="topic.testing.pytest_verification"' in visible
        # Topics without direct bank questions (C#/Go/Node, Java/JVM, Spring, Logging/Monitoring, Docker, K8s)
        # MUST NOT appear as interview priority skill chips.
        assert 'data-jd-topic-id="topic.backend.polyglot_runtime"' not in visible
        assert 'data-jd-topic-id="topic.java.jvm_oop_collections"' not in visible
        assert 'data-jd-topic-id="topic.java.spring_boot_jpa"' not in visible
        assert 'data-jd-topic-id="topic.observability.logging_monitoring"' not in visible
        assert "C#, Golang, Node.js" not in visible
        assert "Logging tập trung" not in visible
        assert "Java Core" not in visible
        assert "Spring Boot" not in visible
        assert '<span class="v2-setup-jd-strip__chip-icon" aria-hidden="true">×</span>' in visible
        assert "Kỹ năng đã bỏ:" in visible

        # Helper to inspect all question IDs in a created session via repo.
        def session_qids(session_id: str) -> list[str]:
            sess = client.app.state.container.session_repo.get_session(session_id)
            assert sess is not None
            return [str(ref.id) for ref in sess.question_refs]

        def topic_matches(qids: list[str], topic_id: str) -> list[str]:
            t_qids, t_stems = _topic_question_ids_and_stems(topic_id)
            return [
                qid for qid in qids
                if qid in t_qids or _question_stem_key(qid) in t_stems
            ]

        # 2. Default (no excluded topics): 7 questions covering every JD priority topic.
        default_res = client.post(
            "/api/sessions",
            json={
                "role": "backend_developer",
                "level": "fresher",
                "language": "vi",
                "track": "python_backend",
                "evaluation_timing": "after_session",
                "jd_analysis_id": analysis_id,
            },
        )
        assert default_res.status_code == 201, default_res.text
        default_qids = session_qids(default_res.json()["session_id"])
        assert len(default_qids) == 7
        for tid in (
            "topic.python.core_oop_typing",
            "topic.python.async_concurrency_gil",
            "topic.security.auth_jwt_owasp",
            "topic.db.sql_schema_indexing",
            "topic.testing.pytest_verification",
        ):
            assert topic_matches(default_qids, tid), f"Default JD session missing included topic {tid}: {default_qids}"

        # 3. Exclude Asyncio + Security via API -> ZERO questions from excluded topics, ALL kept topics present.
        excluded = ["topic.python.async_concurrency_gil", "topic.security.auth_jwt_owasp"]
        kept = [
            "topic.python.core_oop_typing",
            "topic.db.sql_schema_indexing",
            "topic.testing.pytest_verification",
        ]
        filtered_res = client.post(
            "/api/sessions",
            json={
                "role": "backend_developer",
                "level": "fresher",
                "language": "vi",
                "track": "python_backend",
                "evaluation_timing": "after_session",
                "jd_analysis_id": analysis_id,
                "excluded_jd_topic_ids": excluded,
            },
        )
        assert filtered_res.status_code == 201, filtered_res.text
        filtered_qids = session_qids(filtered_res.json()["session_id"])
        assert len(filtered_qids) == 7
        for tid in excluded:
            assert not topic_matches(filtered_qids, tid), (
                f"Excluded topic {tid} leaked into session: {topic_matches(filtered_qids, tid)}"
            )
        for tid in kept:
            assert topic_matches(filtered_qids, tid), (
                f"Kept topic {tid} missing from filtered session: {filtered_qids}"
            )

        # 4. Exclude Python Core + Asyncio via HTML POST /setup (English) -> strictly excluded in EN too.
        form_excluded = ["topic.python.core_oop_typing", "topic.python.async_concurrency_gil"]
        form_res = client.post(
            "/setup",
            data={
                "session_kind": "standard",
                "role": "backend_developer",
                "jd_analysis_id": analysis_id,
                "track": "python_backend",
                "level": "fresher",
                "language": "en",
                "evaluation_timing": "after_session",
                "excluded_jd_topic_ids": ",".join(form_excluded),
            },
            follow_redirects=False,
        )
        assert form_res.status_code == 303
        en_sid = form_res.headers["location"].rsplit("/", 1)[-1]
        en_qids = session_qids(en_sid)
        assert len(en_qids) == 7
        for tid in form_excluded:
            assert not topic_matches(en_qids, tid), (
                f"Excluded topic {tid} leaked into EN form session: {topic_matches(en_qids, tid)}"
            )
        for tid in ("topic.security.auth_jwt_owasp", "topic.db.sql_schema_indexing", "topic.testing.pytest_verification"):
            assert topic_matches(en_qids, tid), (
                f"Kept topic {tid} missing from EN form session: {en_qids}"
            )

        # Submitting JD setup form with English selected creates a 7-question English JD session.
        started = client.post(
            "/setup",
            data={
                "session_kind": "standard",
                "role": "backend_developer",
                "jd_analysis_id": analysis_id,
                "track": "python_backend",
                "level": "fresher",
                "language": "en",
                "evaluation_timing": "after_session",
            },
            follow_redirects=False,
        )
        assert started.status_code == 303
        session_id = started.headers["location"].rsplit("/", 1)[-1]
        snap = client.get(f"/api/sessions/{session_id}").json()
        assert snap["language"] == "en"
        assert snap["progress"]["total_questions"] == 7
