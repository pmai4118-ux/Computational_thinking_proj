"""Acceptance checks for U01 / Figma V2 shared semantic shell, tokens, and responsive CSS."""

from __future__ import annotations

from pathlib import Path

import pytest

from source.view.pages import create_template_environment

ROOT_DIR = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = ROOT_DIR / "source" / "view" / "templates"
STATIC_CSS_DIR = ROOT_DIR / "source" / "view" / "static" / "css"


@pytest.mark.parametrize(("nav", "href"), [
    ("dashboard", "/dashboard"),
    ("setup", "/interview"),
    ("interview", "/interview"),
    ("question_bank", "/question-bank"),
    ("replays", "/replays"),
    ("jd", "/jd"),
    ("profile", "/profile"),
    ("history", "/history"),
    ("badges", "/badges"),
])
def test_sidebar_navigation_keeps_destinations_and_marks_current_page(nav: str, href: str) -> None:
    env = create_template_environment()
    rendered = env.get_template("base.html").render(account_authenticated=True, nav_active=nav)
    assert 'id="app-sidebar"' in rendered
    navigation = rendered.split('id="app-navigation"', 1)[1].split("</nav>", 1)[0]
    assert navigation.count("<a ") == 8
    assert 'href="/learning-path' not in rendered
    assert rendered.count('href="/jd"') == 2
    assert navigation.count('aria-current="page"') == 1
    assert f'href="{href}" aria-current="page"' in navigation
    assert 'class="v2-mobile-tabbar"' in rendered


def test_public_navigation_and_focus_mode_keep_their_shell_boundaries() -> None:
    env = create_template_environment()
    public = env.get_template("welcome.html").render(account_authenticated=False)
    assert 'id="app-sidebar"' not in public
    assert 'class="v2-mobile-tabbar"' not in public
    assert 'href="/question-bank"' in public

    auth = env.get_template("auth.html").render(account_authenticated=False, mode="login", next_url="/dashboard")
    assert 'id="app-sidebar"' not in auth
    assert 'id="app-navigation"' not in auth

    focus = env.get_template("base.html").render(account_authenticated=True, focus_mode=True)
    assert 'id="app-sidebar"' not in focus
    assert 'class="v2-mobile-tabbar"' not in focus


def test_sidebar_footer_exposes_notifications_language_theme_toggle_and_account_chip() -> None:
    env = create_template_environment()
    rendered = env.get_template("base.html").render(account_authenticated=True, nav_active="dashboard")
    assert 'href="/notifications"' in rendered
    assert 'data-lang-mode="vi"' in rendered
    assert 'data-lang-mode="en"' in rendered
    assert 'data-theme-mode="light"' in rendered
    assert 'data-theme-mode="dark"' in rendered
    assert 'href="/auth/account"' in rendered


def test_badge_navigation_is_included_in_in_place_language_switching() -> None:
    env = create_template_environment()
    rendered = env.get_template("base.html").render(account_authenticated=True, nav_active="profile")
    assert rendered.count('data-i18n="badges.nav"') == 2


def test_u01_base_template_renders_semantic_vietnamese_landmarks_skip_link_and_demo_badge() -> None:
    env = create_template_environment()
    child = env.from_string(
        '{% extends "base.html" %}'
        "{% block content %}"
        '<section class="card"><h1>Tiêu đề trang</h1>'
        '<div class="form-field"><label class="form-label" for="ans">Câu trả lời của bạn</label>'
        '<textarea id="ans" class="form-textarea"></textarea></div>'
        '<div class="action-row"><button type="button" class="btn btn--primary">Gửi câu trả lời</button></div>'
        "</section>{% endblock %}"
    )
    rendered = child.render(
        demo_mode_label="Dữ liệu minh họa",
        error_message="Chưa thể kết nối dịch vụ đánh giá.",
        recovery_action='Bài trả lời đã lưu. Bấm "Thử đánh giá lại".',
    )

    assert '<html lang="vi">' in rendered
    assert 'name="viewport" content="width=device-width, initial-scale=1.0"' in rendered
    assert 'href="#main-content"' in rendered
    assert '<main id="main-content"' in rendered
    assert "Dữ liệu minh họa" not in rendered
    assert "site-footer__note" not in rendered
    assert 'role="alert"' in rendered
    assert '<label class="form-label" for="ans">Câu trả lời của bạn</label>' in rendered


def test_u01_components_css_supports_360px_narrow_screen_200_zoom_and_focus_states() -> None:
    components_css = (STATIC_CSS_DIR / "components.css").read_text(encoding="utf-8")
    tokens_css = (STATIC_CSS_DIR / "tokens.css").read_text(encoding="utf-8")
    notebook_css = (STATIC_CSS_DIR / "notebook_v2.css").read_text(encoding="utf-8")
    theme_css = (STATIC_CSS_DIR / "theme.css").read_text(encoding="utf-8")
    global_ui_css = (STATIC_CSS_DIR / "global_ui.css").read_text(encoding="utf-8")

    assert ":focus-visible" in tokens_css
    assert "--brand-main-rgb: 33 58 143;" in tokens_css
    assert "--color-canvas: #F7F5F0;" in tokens_css
    assert "--color-canvas: #141519;" in theme_css
    assert "--bg-canvas: var(--color-canvas);" in global_ui_css
    assert "@media (max-width: 48rem)" in components_css
    assert "grid-template-columns: 1fr;" in components_css
    assert "overflow-wrap: break-word;" in components_css
    assert ".badge--unresolved" in notebook_css
    assert ".skip-link:focus-visible" in components_css


def test_sidebar_controls_dark_tokens_no_gradients_and_qb_modal_contracts() -> None:
    global_ui_css = (STATIC_CSS_DIR / "global_ui.css").read_text(encoding="utf-8")
    theme_css = (STATIC_CSS_DIR / "theme.css").read_text(encoding="utf-8")
    compat_css = (STATIC_CSS_DIR / "language_system" / "compat.css").read_text(encoding="utf-8")
    qb_lang_css = (STATIC_CSS_DIR / "language_system" / "question_bank.css").read_text(encoding="utf-8")
    qb_template = (TEMPLATES_DIR / "question_bank.html").read_text(encoding="utf-8")

    # Side-by-side equal-dimension sidebar theme + language controls
    assert "grid-template-columns: repeat(2, minmax(0, 1fr));" in global_ui_css
    assert "height: 40px;" in global_ui_css

    # Complete dark status overrides (met, partial, unmet, unresolved) & dynamic aliases
    assert "--color-status-partial-bg: #2E1A14;" in theme_css
    assert "--color-status-unmet-bg: #2E1517;" in theme_css
    assert "--color-status-unresolved-bg: #1E2028;" in theme_css
    assert "--status-partial-bg: var(--color-status-partial-bg);" in global_ui_css
    assert "--status-unmet-border: var(--color-status-unmet-border);" in global_ui_css

    # Zero gradients in updated non-utility CSS files
    for css_rel in (
        "activity.css",
        "features.css",
        "jd_analysis.css",
        "learning_effects.css",
        "learning_path.css",
        "summary.css",
        "language_system/learning_path.css",
        "language_system/learning_effects.css",
    ):
        css_text = (STATIC_CSS_DIR / css_rel).read_text(encoding="utf-8")
        assert "linear-gradient(" not in css_text, css_rel
        assert "radial-gradient(" not in css_text, css_rel

    # Question Bank modal: non-sticky separate tab bar, single chevron disclosure, full-width prompt
    assert 'id="qb-drawer-tabs-slot"' in qb_template
    assert "position: static;" in compat_css
    assert "position: sticky;" not in compat_css
    assert ".qb-disclosure > summary::-webkit-details-marker { display: none; }" in compat_css
    assert ".qb-modal .v2-summary-dl > div" in compat_css
    assert "max-width: none;" in qb_lang_css

    # Ensure no CSS custom property reference cycles exist across core token/theme layers
    import re
    light_defs = {}
    for css_name in ("tokens.css", "theme.css", "global_ui.css", "language_system/compat.css"):
        css_body = (STATIC_CSS_DIR / css_name).read_text(encoding="utf-8")
        for match in re.finditer(r":root\s*\{([^}]*)\}", css_body):
            for key, val in re.findall(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+);", match.group(1)):
                light_defs[key] = val.strip()

    def _has_cycle(var_name: str, seen: set[str]) -> bool:
        if var_name in seen:
            return True
        nxt = seen | {var_name}
        return any(_has_cycle(ref, nxt) for ref in re.findall(r"var\((--[a-zA-Z0-9_-]+)", light_defs.get(var_name, "")))

    assert not [k for k in light_defs if _has_cycle(k, set())]


def test_learning_settings_modal_sliders_and_checklist_contracts() -> None:
    lp_template = (TEMPLATES_DIR / "learning_path.html").read_text(encoding="utf-8")
    lp_css = (STATIC_CSS_DIR / "learning_path.css").read_text(encoding="utf-8")

    for dom_id in (
        'id="learning-weeks-range"',
        'id="learning-hours-range"',
        'id="completed-lessons-count"',
        'id="target-lessons-count"',
    ):
        assert dom_id in lp_template

    for selector in (
        ".v2-settings-modal",
        ".v2-checklist-item",
        ".v2-range-slider",
        ".v2-slider-control",
        ".v2-today-modal",
        ".v2-today-tabs",
        ".v2-today-task-card",
        ".v2-today-week-card",
    ):
        assert selector in lp_css

    assert "v2-today-modal" in lp_template
    assert "v2-today-tabs" in lp_template

    # Active buttons across pages use the cobalt primary-solid token instead of light fills
    qb_lang_css = (STATIC_CSS_DIR / "language_system" / "question_bank.css").read_text(encoding="utf-8")
    history_css = (STATIC_CSS_DIR / "session_history.css").read_text(encoding="utf-8")
    features_css = (STATIC_CSS_DIR / "features.css").read_text(encoding="utf-8")
    theme_css = (STATIC_CSS_DIR / "theme.css").read_text(encoding="utf-8")

    assert "background: var(--color-primary-solid, #213A8F);" in lp_css
    assert "background-color: var(--color-primary-solid);" in features_css
    assert "background: var(--color-primary-solid);" in theme_css
    for legacy_css in (lp_css, qb_lang_css, history_css, features_css):
        assert "#0b4e4a" not in legacy_css.lower()


def test_ui_cleanup_and_jd_grounded_tiers(tmp_path) -> None:
    from fastapi.testclient import TestClient

    from source.config import load_settings
    from source.main import create_app
    from test.fixtures.session_flow import ensure_authenticated_client

    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "ui_cleanup.sqlite3"),
        }
    )
    app = create_app(settings=settings, auto_seed=True)
    with TestClient(app) as client:
        ensure_authenticated_client(client)

        import re

        for path in ("/dashboard", "/interview", "/setup", "/question-bank", "/jd", "/history", "/profile", "/badges", "/notifications", "/replays"):
            resp = client.get(path)
            assert resp.status_code == 200, f"{path} failed with {resp.status_code}"
            visible_html = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", resp.text, flags=re.I)
            assert 'href="/learning-path' not in visible_html
            assert "Dữ liệu minh họa" not in visible_html, f"Demo label leaked on {path}"
            assert "v2-demo-chip" not in visible_html, f"Demo chip leaked on {path}"
            assert "site-footer__note" not in visible_html, f"Footer note leaked on {path}"
            assert "data-dash-sync-text" not in visible_html, f"Sync clock leaked on {path}"

        assert "badge-title-learning-milestone" not in client.get("/badges").text
        jd_form = client.get("/jd")
        assert "v2-jd-source-disclosure" not in jd_form.text
        assert 'id="jd-company"' not in jd_form.text
        assert 'id="jd-url"' not in jd_form.text
        assert 'id="jd-published"' not in jd_form.text
        assert "v2-jd-lead" not in jd_form.text

        # Structured JD (explicit Requirements + Nice-to-have headings) hides tier dividers, tier pills, and redundant scope summary.
        structured = client.post(
            "/api/jd-analyses",
            json={
                "raw_text": (
                    "Python Backend Developer\n"
                    "Yêu cầu:\n- Thành thạo Python, SQL, PostgreSQL, REST API.\n"
                    "Điểm cộng:\n- Có kinh nghiệm với Redis và Docker.\n"
                ),
                "ai_mode": "deterministic_only",
            },
        )
        assert structured.status_code == 201
        structured_html = client.get(f"/jd/{structured.json()['analysis_id']}").text
        structured_visible = re.sub(r"<script\b[^>]*>.*?</script>", "", structured_html, flags=re.S)
        assert 'href="/learning-path' not in structured_html
        assert 'href="/setup?' in structured_html
        assert "Nguồn: dán thủ công" not in structured_html
        assert "Dữ liệu minh họa" not in structured_html
        assert "v2-jd-tier-badge--core" not in structured_visible
        assert "v2-jd-tier-badge--nice" not in structured_visible
        assert "data-jd-core-count" not in structured_visible
        assert "data-jd-nice-count" not in structured_visible
        assert "Yêu cầu chính" not in structured_visible
        assert "yêu cầu chính" not in structured_visible
        assert "chủ đề kỹ thuật trong phạm vi" not in structured_visible
        assert "Mức độ khớp với JD" not in structured_visible
        assert "(≠ 0 điểm)" not in structured_visible

        # Verify removed boilerplate notes across /replays, /interview, and /auth/account.
        replays_visible = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", client.get("/replays").text, flags=re.I)
        assert "Gắn trực tiếp với bài làm đã nộp và căn cứ chấm điểm gốc của phiên" not in replays_visible
        interview_visible = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", client.get("/interview").text, flags=re.I)
        assert "Không tính điểm" not in interview_visible
        account_visible = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", client.get("/auth/account").text, flags=re.I)
        assert "Tuần mới bắt đầu vào thứ Hai theo giờ Việt Nam" not in account_visible
        assert "Nộp ít nhất một câu trong ngày để ghi nhận." in account_visible

        # Unstructured JD (no requirement/bonus section headings) also hides tier badges and scope summary.
        unstructured = client.post(
            "/api/jd-analyses",
            json={
                "raw_text": "Tìm lập trình viên Python biết SQL, PostgreSQL, FastAPI và Redis.",
                "ai_mode": "deterministic_only",
            },
        )
        assert unstructured.status_code == 201
        unstructured_html = client.get(f"/jd/{unstructured.json()['analysis_id']}").text
        assert "Nguồn: dán thủ công" not in unstructured_html
        assert "v2-jd-tier-badge--core" not in unstructured_html
        assert "v2-jd-tier-badge--nice" not in unstructured_html
        assert "chủ đề kỹ thuật trong phạm vi" not in unstructured_html


def test_auth_pages_use_cobalt_brand_panel_without_password_hint_or_showcase(tmp_path) -> None:
    """Login and register pages use the Cobalt 2-column brand panel with no password hint or demo showcase."""
    from fastapi.testclient import TestClient

    from source.config import load_settings
    from source.main import create_app

    settings = load_settings(
        {
            "EVALUATION_PROVIDER": "fixture",
            "DATABASE_PATH": str(tmp_path / "auth_ui_cleanup.sqlite3"),
        }
    )
    app = create_app(settings=settings, auto_seed=False)
    with TestClient(app) as client:
        for path in ("/auth/login", "/auth/register"):
            resp = client.get(path)
            assert resp.status_code == 200
            html = resp.text
            assert 'class="v2-auth-form-col"' in html
            assert 'class="v2-auth-brand-col"' in html
            assert 'v2-auth-watermark' in html
            assert "Luyện phỏng vấn kỹ thuật Backend" in html
            assert "Phỏng vấn thích ứng theo năng lực hoặc JD thực tế" in html
            assert "Chấm điểm minh bạch theo tiêu chí Rubric" in html
            assert "Mô phỏng tình huống và theo dõi tiến bộ từng phiên" in html
            assert 'name="email"' in html
            assert 'name="password"' in html
            assert "auth-password-help" not in html
            assert "Tối thiểu 8 ký tự · Hỗ trợ trình quản lý mật khẩu trình duyệt." not in html
            assert "v2-auth-specimen-col" not in html
            assert "Mỗi nhận xét đều chỉ thẳng về câu chữ bạn viết." not in html
            assert "Ví dụ minh họa · Bài làm mẫu cho câu tình huống kỹ thuật" not in html

        en_resp = client.get("/auth/login?lang=en")
        assert en_resp.status_code == 200
        assert "Practice Backend technical interviews" in en_resp.text
        assert "Transparent scoring grounded in Rubric criteria" in en_resp.text

    css_text = (STATIC_CSS_DIR / "auth.css").read_text(encoding="utf-8")
    assert "v2-auth-brand-col" in css_text
    assert "#213a8f" in css_text
    assert "v2-auth-specimen-col" not in css_text


