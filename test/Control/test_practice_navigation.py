"""Exercise the authenticated navigation with a synthetic owner."""
from test.Control.test_repractice import practice


def test_retired_badge_keeps_original_award_out_of_active_counts(practice):
    from source.Model.badge import BadgeAward
    from test.Control.test_repractice import NOW
    client, repo, source, url, query = practice
    container = client.app.state.container
    owner = source.owner_token_hash
    before = container.badge_service.read(owner)
    assert not before.legacy
    assert len(before.badges) == 9
    assert not any(a.badge_id == "evidence-answer" for a in container.badge_repo.list_awards(owner))
    container.badge_repo.award_once(owner,BadgeAward("evidence-answer",NOW))
    after = container.badge_service.read(owner)
    assert after.earned_count == before.earned_count
    assert after.legacy[0].earned_at == NOW
    page = client.get("/badges").text
    assert page.count('id="badge-title-evidence-answer"') == 1
    assert 'href="/profile" aria-current="page"' in page
    assert page.count('href="/badges"') == 1


def test_dashboard_can_still_start_practice_if_timeline_fails(practice, monkeypatch):
    from source.Model.repositories.interfaces import RepositoryError
    client, repo, source, url, query = practice
    def offline(*args):
        raise RepositoryError("comparison read unavailable")
    monkeypatch.setattr(repo, "comparison_keys", offline)
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Chưa tải được tiến độ" in dashboard.text
    assert 'href="/question-bank"' in dashboard.text
    assert 'class="practice-week"' in dashboard.text
