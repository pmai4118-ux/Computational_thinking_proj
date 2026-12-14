"""Tests for VI/EN system-only i18n and redesigned Question Bank & Notifications pages."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from source.config import ProviderMode, Settings
from source.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        provider=ProviderMode.FIXTURE,
        database_path=tmp_path / "i18n_ui.sqlite3",
        gemini_timeout_seconds=5.0,
    )
    app = create_app(settings=settings, auto_seed=True)
    return TestClient(app)


def test_question_bank_valid_difficulty_options_and_system_only_i18n(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        vi_resp = client.get("/question-bank")
        assert vi_resp.status_code == 200
        assert '<html lang="vi">' in vi_resp.text
        assert 'type="range"' not in vi_resp.text
        assert 'class="qb-difficulty-checkbox" name="difficulty" value="foundational"' in vi_resp.text
        assert 'class="qb-difficulty-checkbox" name="difficulty" value="applied"' in vi_resp.text
        assert 'data-i18n="qb.diff.foundational">Nền tảng</span>' in vi_resp.text
        assert 'data-i18n="qb.diff.applied">Vận dụng</span>' in vi_resp.text
        assert '>Chưa có câu hỏi đã duyệt ở mức này</h2>' in vi_resp.text
        assert '>Xem mọi độ khó</button>' in vi_resp.text
        assert "Kho câu hỏi kỹ thuật" in vi_resp.text
        assert "Kiểm tra dấu ngoặc bằng ngăn xếp" in vi_resp.text

        en_resp = client.get("/question-bank?lang=en")
        assert en_resp.status_code == 200
        assert '<html lang="en">' in en_resp.text
        assert en_resp.cookies.get("interviewus.lang") == "en"
        assert "Technical Question Bank" in en_resp.text
        assert 'data-i18n="qb.diff.foundational">Foundational</span>' in en_resp.text
        assert 'data-i18n="qb.diff.applied">Applied</span>' in en_resp.text
        assert '>No approved questions at this difficulty yet</h2>' in en_resp.text
        assert '>Show all difficulties</button>' in en_resp.text
        assert 'aria-controls="qb-modal"' in en_resp.text
        assert 'data-i18n="qb.view_question"' not in en_resp.text
        # The display follows the system locale; immutable source data remains in
        # the raw API, while eight legacy questions use display adaptations.
        assert "Validate brackets using a stack" in en_resp.text
        assert 'data-language="en"' in en_resp.text
        from source.service.question_bank_service import QuestionBankService
        expected_en_cards = sum(1 for q in QuestionBankService().validate()[0].questions if q.language == "en")
        assert expected_en_cards >= 48
        assert en_resp.text.count('class="qb-card"') == expected_en_cards


def test_account_groups_preferences_and_translates_optional_details(tmp_path: Path) -> None:
    from test.fixtures.session_flow import ensure_authenticated_client

    with _make_client(tmp_path) as client:
        ensure_authenticated_client(client)
        for lang, label in (("vi", "Thông tin học tập và liên hệ"), ("en", "Education and contact details")):
            html = client.get(f"/auth/account?lang={lang}").text
            assert label in html.split('<details class="v2-account-more"', 1)[1].split("</details>", 1)[0]
            assert 'id="account-prefs-heading"' not in html
            panel = html.split('id="account-device-heading"', 1)[1].split("</section>", 1)[0]
            for key in ("theme", "lang", "sound"):
                assert panel.count(f"data-{key}-mode=") == 2
            import re
            security = html.split('id="account-security"', 1)[1].split("</section>", 1)[0]
            assert 'action="/auth/logout"' not in security
            menu_match = re.search(r'<div id="user-menu"[^>]*>.*?</form>\s*</div>', html, re.DOTALL)
            assert menu_match is not None
            assert 'action="/auth/logout"' in menu_match.group(0)
            assert 'action="/auth/account/password"' in security


def test_notifications_page_renders_in_vi_and_en_with_search_clear(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        password = "Test-User!2026-Strong"
        reg = client.post(
            "/auth/register",
            headers={"Origin": "http://testserver"},
            data={
                "display_name": "Tester",
                "email": "tester@example.test",
                "password": password,
                "password_confirm": password,
                "next": "/notifications",
            },
            follow_redirects=False,
        )
        assert reg.status_code in (200, 303)

        vi_notif = client.get("/notifications")
        assert vi_notif.status_code == 200
        assert '<html lang="vi">' in vi_notif.text
        assert "Thông báo" in vi_notif.text
        assert "Hoàn thiện hồ sơ cá nhân" in vi_notif.text

        client.cookies.set("interviewus.lang", "en")
        en_notif_all = client.get("/notifications")
        assert en_notif_all.status_code == 200
        assert '<html lang="en">' in en_notif_all.text
        assert "Complete your profile" in en_notif_all.text
        assert "Add your education and target role to personalize practice content." in en_notif_all.text

        en_notif = client.get("/notifications?q=account")
        assert en_notif.status_code == 200
        assert '<html lang="en">' in en_notif.text
        assert "Notifications" in en_notif.text
        assert 'class="notifications-search__clear"' in en_notif.text
        assert "Clear filters" in en_notif.text

        en_home = client.get("/")
        assert en_home.status_code == 200
        assert '<html lang="en">' in en_home.text
        assert "Articulate technical reasoning." in en_home.text
        assert "Backend Interview Preparation Toolkit" in en_home.text

        en_account = client.get("/auth/account")
        assert en_account.status_code == 200
        assert 'data-i18n="goal.settings">Settings &amp; goals</h1>' in en_account.text
        assert 'data-i18n="goal.save_profile">Save profile</span>' in en_account.text
        assert 'data-i18n="goal.setting">Set a goal</span>' in en_account.text

        en_interview = client.get("/interview")
        assert en_interview.status_code == 200
        assert 'data-i18n="interview.hero_title">Mock interview</h1>' in en_interview.text
        assert 'data-i18n="interview.cta_adaptive">Start practice</span>' in en_interview.text
        assert 'data-i18n="interview.spec_duration_label">' in en_interview.text
        assert 'data-i18n="interview.spec_rubric_value">' not in en_interview.text

        en_jd = client.get("/jd")
        assert en_jd.status_code == 200
        assert "Job Description (JD) Analysis" in en_jd.text
        assert "Paste JD content to match" in en_jd.text
        assert "Recent JD analyses" in en_jd.text

        en_dash = client.get("/dashboard")
        assert en_dash.status_code == 200
        assert "Practice Overview" in en_dash.text
        assert "Practice activity heatmap" in en_dash.text

        # The inline i18n catalog still contains strings for the dormant page.
        markup = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", en_dash.text, flags=re.I)
        assert 'href="/learning-path' not in markup
        assert "Personalized Roadmap" not in markup
        assert "No practice yet this week" in markup
        assert 'class="dash-week-bar"' not in markup

        en_replays = client.get("/replays")
        assert en_replays.status_code == 200
        assert "Decision Branching Lab From Your Answers" in en_replays.text

        en_profile = client.get("/profile")
        assert en_profile.status_code == 200
        assert "Competency Profile Across Sessions" in en_profile.text

        en_setup = client.get("/setup")
        assert en_setup.status_code == 200
        assert "Set up your interview" in en_setup.text
        assert 'data-i18n="setup.go">Start interview</span>' in en_setup.text
