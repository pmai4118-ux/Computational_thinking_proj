"""Daily and weekly streaks, historical targets, and permanent badge tiers."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from source.Model.account import Account
from source.Model.badge import BADGE_CATALOG, BADGE_TARGETS, BadgeAward
from source.Model.practice_goal import PracticeGoal
from source.Model.repositories.account_repository import MemoryAccountRepository, SQLiteAccountRepository
from source.Model.repositories.badge_repository import InMemoryBadgeRepository, SQLiteBadgeRepository
from source.Model.repositories.notification_repository import MemoryNotificationRepository
from source.service.notification_service import NotificationService
from source.service.badge_service import BadgeService, count_goal_weeks
from source.service.practice_goal_service import VIETNAM_TZ, PracticeGoalService, practice_progress, week_start
from test.fixtures.repositories import InMemoryRepositoryStore


def test_last_sunday_survives_until_monday_and_last_week_until_sunday() -> None:
    monday = date(2027, 1, 4)
    days = {monday - timedelta(days=n) for n in (1, 2, 3, 4, 5, 9, 17)}
    days.add(monday + timedelta(days=50))
    start = practice_progress(days, monday, None)
    assert (start.current_streak, start.current_week_streak) == (5, 3)
    assert start.days_to_next_level == 2 and start.daily_level == 1
    assert start.active_days == 0 and start.percent is None
    last_day = practice_progress(days, monday + timedelta(days=6), None)
    assert last_day.current_streak == 0 and last_day.streak_start is None
    assert last_day.current_week_streak == 3
    broken = practice_progress(days, monday + timedelta(days=7), None)
    assert broken.current_week_streak == 0 and broken.longest_week_streak == 3
    assert broken.longest_streak == 5 and broken.days_to_next_level == 7


def test_goal_frequency_does_not_change_week_streak() -> None:
    wednesday = date(2026, 12, 16)
    days = {wednesday - timedelta(days=n) for n in (0, 1, 2, 3, 4, 9, 16, 23, 30, 37)}
    for frequency, expected in [(None, None), (5, 60), (3, 100)]:
        goal = PracticeGoal("python_backend", "intern", frequency) if frequency else None
        progress = practice_progress(days, wednesday, goal)
        assert progress.percent == expected and progress.week_share_percent == 43
        assert (progress.current_streak, progress.current_week_streak) == (5, 6)
        assert progress.streak_start == date(2026, 12, 12)


@pytest.mark.parametrize("sqlite", [True, False])
def test_commitment_uses_only_effective_targets_and_keeps_past_weeks(sqlite: bool, tmp_path: Path) -> None:
    repo = SQLiteAccountRepository(tmp_path / "goals.db") if sqlite else MemoryAccountRepository()
    repo.create(Account("a", "test@example.test", None, datetime.now(UTC)))
    service = PracticeGoalService(repo, InMemoryRepositoryStore(), lambda _: "owner")
    start = date(2026, 12, 14)
    week = timedelta(days=7)
    counts = {start - week: 7, start: 3, start + week: 2, start + 2 * week: 1}
    assert count_goal_weeks(counts, repo.goal_history("owner")) == 0
    for n in [3, 5, 3]:
        service.save("a", "java_backend", "intern", n, today=start)
    assert repo.goal_history("owner") == {start: 3}
    service.save("a", "java_backend", "intern", 2, today=start + timedelta(days=6))
    service.save("a", "java_backend", "intern", 5, today=start + week)
    if sqlite:
        repo = SQLiteAccountRepository(tmp_path / "goals.db")
    assert repo.goal_history("owner") == {start: 3, start + week: 2, start + 2 * week: 5}
    assert count_goal_weeks(counts, repo.goal_history("owner")) == 2
    assert not repo.goal_history("other")


def test_existing_goal_starts_this_week_without_retroactive_credit(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    repo = SQLiteAccountRepository(path)
    repo.create(Account("a", "test@example.test", None, datetime.now(UTC)))
    with sqlite3.connect(path) as conn:
        conn.execute(
            "INSERT INTO practice_goals (account_id,track,level,weekly_days) "
            "VALUES ('a','java_backend','intern',3)"
        )
    service = PracticeGoalService(repo, InMemoryRepositoryStore(), lambda _: "owner")
    monday = week_start(datetime.now(VIETNAM_TZ).date())
    service.start_tracking_existing_goals()
    service.start_tracking_existing_goals()
    history = repo.goal_history("owner")
    assert history == {monday: 3}
    assert count_goal_weeks({monday - timedelta(weeks=1): 7}, history) == 0


@pytest.mark.parametrize("failure", ["record", "acknowledge"])
def test_tier_notification_recovers_after_restart(tmp_path: Path, monkeypatch, failure: str) -> None:
    path = tmp_path / "badges.db"
    notices = NotificationService(MemoryNotificationRepository())
    signals = dict.fromkeys(BADGE_TARGETS, 0)
    signals["daily-streak"] = 7

    def start(repo):
        service = BadgeService(
            badge_repository=repo, session_repository=Mock(), evaluation_repository=Mock(),
            learning_path_repository=Mock(), content_repository=Mock(),
            competency_profile_service=Mock(), notification_service=notices,
        )
        monkeypatch.setattr(service, "_collect_progress", lambda owner: signals)
        return service

    repo = SQLiteBadgeRepository(path)
    service = start(repo)
    with monkeypatch.context() as fault:
        if failure == "record":
            fault.setattr(notices, "record_badge_earned", Mock(side_effect=OSError("offline")))
        else:
            fault.setattr(repo, "mark_notified", Mock(side_effect=OSError("offline")))
        assert service.read("a").earned_count == 1
    service.close()
    assert [a.badge_id for a in repo.list_awards("a") if a.notification_pending] == ["daily-streak.tier-2"]
    assert notices.counts_for_owner("a")["badge"] == int(failure == "acknowledge")

    signals["daily-streak"] = 0
    repo = SQLiteBadgeRepository(path)
    service = start(repo)
    service.read("b")
    assert notices.counts_for_owner("b")["badge"] == 0
    assert service.read("a").earned_count == 1
    service.read("a")
    assert not any(a.notification_pending for a in repo.list_awards("a"))
    assert notices.counts_for_owner("a")["badge"] == 1
    service.close()


def test_award_upgrade_race_preserves_original_dates_and_counts_once(tmp_path: Path, monkeypatch) -> None:
    store = SQLiteBadgeRepository(tmp_path / "badges.db")
    notices = Mock()
    service = BadgeService(
        badge_repository=store, session_repository=Mock(), evaluation_repository=Mock(),
        learning_path_repository=Mock(), content_repository=Mock(),
        competency_profile_service=Mock(), notification_service=notices,
    )
    signals = dict.fromkeys(BADGE_TARGETS, 0)
    monkeypatch.setattr(service, "_collect_progress", lambda owner: signals)
    original = datetime(2026, 11, 23, tzinfo=UTC)
    store.award_once("a", BadgeAward("daily-streak", original))
    signals["daily-streak"] = 7
    with ThreadPoolExecutor(4) as pool:
        snapshots = list(pool.map(service.read, ["a"] * 4))
    assert all(snapshot.earned_count == 1 for snapshot in snapshots)
    assert notices.record_badge_earned.call_count == 1
    assert notices.record_badge_earned.call_args.kwargs == {"level": 2}
    signals["daily-streak"] = 31
    service.read("a")
    signals["daily-streak"] = 0
    kept = service.read("a")
    badge = next(item for item in kept.badges if item.definition.id == "daily-streak")
    assert badge.level == 4 and badge.earned_at == original
    assert len(store.list_awards("a")) == 4
    assert kept.earned_count == 1 and service.read("b").earned_count == 0
    service.close()


def test_active_catalog_has_four_increasing_targets() -> None:
    for badge in BADGE_CATALOG:
        if badge.id == "learning-milestone":
            continue
        assert len(badge.targets) == len(set(badge.targets)) == 4
        assert tuple(sorted(badge.targets)) == badge.targets
        assert badge.targets[0] == badge.progress_target


@pytest.mark.parametrize("sqlite", [False, True])
def test_pinned_title_upgrades_and_only_shown_tiers_are_acknowledged(tmp_path, monkeypatch, sqlite):
    path = tmp_path / "badges.db"
    store = SQLiteBadgeRepository(path) if sqlite else InMemoryBadgeRepository()
    service = BadgeService(
        badge_repository=store, session_repository=Mock(), evaluation_repository=Mock(),
        learning_path_repository=Mock(), content_repository=Mock(), competency_profile_service=Mock(),
    )
    signals = dict.fromkeys(BADGE_TARGETS, 0)
    monkeypatch.setattr(service, "_collect_progress", lambda owner: signals)
    for invalid in ("unknown", "daily-streak"):
        with pytest.raises(ValueError, match="earned"):
            service.set_pinned_badge("a", invalid)
    signals.update({"daily-streak": 7, "daily-streak-current": 7})
    service.read("a")
    pinned = service.set_pinned_badge("a", "daily-streak")
    assert pinned.level == 2 and service.get_pinned_badge("a") == pinned
    assert service.list_pending_celebrations("a") == (pinned,)
    assert service.get_pinned_badge("b") is None
    with pytest.raises(ValueError):
        service.set_pinned_badge("b", "daily-streak")
    if sqlite:
        assert SQLiteBadgeRepository(path).get_pinned_badge_id("a") == "daily-streak"
    signals.update({"daily-streak": 29, "daily-streak-current": 0, "question-explorer": 2})
    upgraded = service.read("a")
    assert upgraded.next_up.definition.id == "question-explorer"
    assert upgraded.pinned_badge.level == 3
    key = upgraded.pinned_badge.award_key
    service.acknowledge_celebrations("a", (pinned.award_key,))
    service.acknowledge_celebrations("b", (key,))
    assert service.list_pending_celebrations("a") == (upgraded.pinned_badge,)
    service.acknowledge_celebrations("a", (key,))
    service.acknowledge_celebrations("a", (key,))
    assert service.list_pending_celebrations("a") == ()
    assert service.set_pinned_badge("a", "") is None
    assert service.read("a").pinned_badge_id is None
    assert service.list_pending_celebrations("a") == ()
    service.close()


def test_existing_awards_are_silent_and_keep_notification_state(tmp_path):
    path = tmp_path / "existing.db"
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE badge_awards (
            owner_token_hash TEXT, badge_id TEXT, earned_at TEXT, notification_pending INTEGER,
            PRIMARY KEY (owner_token_hash, badge_id))""")
        db.execute("INSERT INTO badge_awards VALUES ('a', 'first-answer', '2026-01-01T00:00:00+00:00', 1)")
    repo = SQLiteBadgeRepository(path)
    assert repo.list_pending_celebrations("a") == ()
    assert repo.list_awards("a")[0].notification_pending
    assert repo.get_pinned_badge_id("a") is None
