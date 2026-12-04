"""Acceptance checks for U01 / Figma V2 shared semantic shell, tokens, and responsive CSS."""

from __future__ import annotations

from pathlib import Path

import pytest

from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT_DIR = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = ROOT_DIR / "source" / "view" / "templates"
STATIC_CSS_DIR = ROOT_DIR / "source" / "view" / "static" / "css"


@pytest.mark.parametrize(("nav", "href"), [
    ("dashboard", "/dashboard"),
    ("setup", "/setup"),
    ("interview", "/interview"),
    ("question_bank", "/question-bank"),
    ("replays", "/replays"),
    ("learning_path", "/learning-path"),
    ("jd", "/jd"),
    ("profile", "/profile"),
    ("history", "/history"),
])
def test_sidebar_navigation_keeps_destinations_and_marks_current_page(nav: str, href: str) -> None:
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=True)
    rendered = env.get_template("base.html").render(account_authenticated=True, nav_active=nav)
    assert 'id="app-sidebar"' in rendered
    navigation = rendered.split('id="app-navigation"', 1)[1].split("</nav>", 1)[0]
    assert navigation.count("<a ") == 8
    assert navigation.count('aria-current="page"') == 1
    assert f'href="{href}" aria-current="page"' in navigation
    assert 'class="v2-mobile-tabbar"' in rendered


def test_public_navigation_and_focus_mode_keep_their_shell_boundaries() -> None:
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=True)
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


def test_sidebar_footer_exposes_notifications_theme_toggle_and_account_chip() -> None:
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=True)
    rendered = env.get_template("base.html").render(account_authenticated=True, nav_active="dashboard")
    assert 'href="/notifications"' in rendered
    assert 'data-theme-mode="light"' in rendered
    assert 'data-theme-mode="dark"' in rendered
    assert 'href="/auth/account"' in rendered


def test_u01_base_template_renders_semantic_vietnamese_landmarks_skip_link_and_demo_badge() -> None:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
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

    assert '<html lang="vi"' in rendered
    assert 'name="viewport" content="width=device-width, initial-scale=1.0"' in rendered
    assert 'href="#main-content"' in rendered
    assert '<main id="main-content"' in rendered
    assert "Dữ liệu minh họa" in rendered
    assert 'role="alert"' in rendered
    assert '<label class="form-label" for="ans">Câu trả lời của bạn</label>' in rendered


def test_u01_components_css_supports_360px_narrow_screen_200_zoom_and_focus_states() -> None:
    components_css = (STATIC_CSS_DIR / "components.css").read_text(encoding="utf-8")
    tokens_css = (STATIC_CSS_DIR / "tokens.css").read_text(encoding="utf-8")
    notebook_css = (STATIC_CSS_DIR / "notebook_v2.css").read_text(encoding="utf-8")

    assert ":focus-visible" in tokens_css
    assert "--bg-canvas: #F7F5F0;" in tokens_css
    assert "--primary-default: #213A8F;" in tokens_css
    assert "@media (max-width: 48rem)" in components_css
    assert "grid-template-columns: 1fr;" in components_css
    assert "overflow-wrap: break-word;" in components_css
    assert ".badge--unresolved" in notebook_css
    assert ".skip-link:focus-visible" in components_css
