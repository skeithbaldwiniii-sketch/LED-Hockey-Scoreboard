from datetime import datetime
from unittest.mock import patch

import odds_provider


EASTERN = odds_provider.EASTERN


def _pregame():
    return {
        "league": "NHL",
        "status": "PREGAME",
        "away": "PHI",
        "home": "TBL",
        "start_time_utc": "2026-10-13T23:00:00Z",
    }


def test_weekday_checkpoint_schedule_is_bounded():
    snapshot = odds_provider.OddsSnapshot()
    before = datetime(2026, 10, 12, 15, 59, tzinfo=EASTERN)
    first = datetime(2026, 10, 12, 16, 0, tzinfo=EASTERN)
    second = datetime(2026, 10, 12, 18, 0, tzinfo=EASTERN)

    assert snapshot.should_refresh(before) is False
    assert snapshot.should_refresh(first) is True

    snapshot.refresh_date = first.date()
    snapshot.refresh_count = 1
    snapshot.last_refresh_hour = 16
    assert snapshot.should_refresh(first) is False
    assert snapshot.should_refresh(second) is True


def test_failed_refresh_preserves_snapshot_and_does_not_retry_checkpoint():
    snapshot = odds_provider.OddsSnapshot()
    existing = [{"away": "PHI", "home": "TBL", "start_utc": "2026-10-13T23:00:00Z"}]
    snapshot.records = existing.copy()
    now = datetime(2026, 10, 12, 16, 10, tzinfo=EASTERN)

    with patch.object(odds_provider, "fetch_nhl_odds", side_effect=RuntimeError("secret-token")) as fetch:
        assert snapshot.refresh_if_due(games=[_pregame()], now=now) is False
        assert snapshot.refresh_if_due(games=[_pregame()], now=now) is False

    assert fetch.call_count == 1
    assert snapshot.records == existing
    assert "secret-token" not in (snapshot.last_error or "")
    assert "suppressed" in (snapshot.last_error or "")


def test_no_pregame_nhl_games_does_not_spend_odds_request():
    snapshot = odds_provider.OddsSnapshot()
    now = datetime(2026, 10, 12, 16, 10, tzinfo=EASTERN)

    with patch.object(odds_provider, "fetch_nhl_odds") as fetch:
        assert snapshot.refresh_if_due(games=[], now=now) is False

    fetch.assert_not_called()
    assert snapshot.last_refresh_hour == 16


def test_odds_match_requires_exact_teams_and_close_start_time():
    game = _pregame()
    record = {
        "away": "PHI",
        "home": "TBL",
        "start_utc": "2026-10-13T23:08:00Z",
        "ml": {},
    }

    assert odds_provider.match_odds_to_game(game, [record]) is record
    wrong_home = dict(record, home="BOS")
    assert odds_provider.match_odds_to_game(game, [wrong_home]) is None
    too_late = dict(record, start_utc="2026-10-14T00:00:00Z")
    assert odds_provider.match_odds_to_game(game, [too_late]) is None


def test_odds_match_rejects_non_nhl_or_non_pregame_games():
    record = {"away": "PHI", "home": "TBL", "start_utc": "2026-10-13T23:00:00Z"}
    assert odds_provider.match_odds_to_game(dict(_pregame(), league="PWHL"), [record]) is None
    assert odds_provider.match_odds_to_game(dict(_pregame(), status="LIVE"), [record]) is None


def test_weekend_checkpoints_and_daily_limit():
    snapshot = odds_provider.OddsSnapshot()
    before = datetime(2026, 10, 10, 9, 59, tzinfo=EASTERN)
    first = datetime(2026, 10, 10, 10, 0, tzinfo=EASTERN)
    assert snapshot.should_refresh(before) is False
    assert snapshot.should_refresh(first) is True

    snapshot.refresh_date = first.date()
    snapshot.refresh_count = 4
    snapshot.last_refresh_hour = 18
    assert snapshot.should_refresh(datetime(2026, 10, 10, 20, 0, tzinfo=EASTERN)) is False
