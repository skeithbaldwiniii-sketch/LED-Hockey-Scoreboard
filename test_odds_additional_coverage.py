from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
import odds_provider


EASTERN = odds_provider.EASTERN


def pregame():
    return {
        "league": "NHL",
        "status": "PREGAME",
        "away": "PHI",
        "home": "TBL",
        "start_time_utc": "2026-10-13T23:00:00Z",
    }


@pytest.mark.parametrize(
    "day,hours",
    [
        (5, (16, 18)),
        (10, (10, 13, 16, 18)),
    ],
)
def test_all_scheduled_refreshes_succeed_once(day, hours):
    snapshot = odds_provider.OddsSnapshot()

    with patch.object(
        odds_provider,
        "fetch_nhl_odds",
        return_value=([], {"used": "1"}),
    ) as fetch:
        for count, hour in enumerate(hours, start=1):
            now = datetime(
                2026, 10, day, hour, 5, tzinfo=EASTERN
            )

            assert snapshot.refresh_if_due(
                games=[pregame()], now=now
            ) is True

            assert snapshot.refresh_if_due(
                games=[pregame()], now=now
            ) is False

            assert snapshot.refresh_count == count
            assert snapshot.last_refresh_hour == hour

        assert fetch.call_count == len(hours)


def test_skipped_checkpoint_allows_next_checkpoint():
    snapshot = odds_provider.OddsSnapshot()
    now = datetime(
        2026, 10, 5, 16, 5, tzinfo=EASTERN
    )

    with patch.object(odds_provider, "fetch_nhl_odds") as fetch:
        assert snapshot.refresh_if_due(
            games=[dict(pregame(), league="PWHL")],
            now=now,
        ) is False
        fetch.assert_not_called()

    assert snapshot.should_refresh(
        datetime(2026, 10, 5, 16, 30, tzinfo=EASTERN)
    ) is False

    assert snapshot.should_refresh(
        datetime(2026, 10, 5, 18, 0, tzinfo=EASTERN)
    ) is True


def test_clear_resets_snapshot_state():
    snapshot = odds_provider.OddsSnapshot()
    snapshot.records = [{"id": "old"}]
    snapshot.refresh_date = datetime(
        2026, 10, 10, tzinfo=EASTERN
    ).date()
    snapshot.refresh_count = 4
    snapshot.last_refresh_hour = 18
    snapshot.last_error = "old error"
    snapshot.last_metadata = {"used": "1"}

    snapshot.clear()

    assert snapshot.records == []
    assert snapshot.refresh_date is None
    assert snapshot.refresh_count == 0
    assert snapshot.last_refresh_hour is None
    assert snapshot.last_error is None
    assert snapshot.last_metadata == {}


def test_legacy_positional_datetime_refresh():
    snapshot = odds_provider.OddsSnapshot()
    now = datetime(
        2026, 10, 5, 16, 5, tzinfo=EASTERN
    )

    with patch.object(
        odds_provider,
        "fetch_nhl_odds",
        return_value=([], {"used": "1"}),
    ) as fetch:
        assert snapshot.refresh_if_due(now) is True
        fetch.assert_called_once_with()


def test_start_time_boundary_and_identity_safety():
    game = pregame()
    start = datetime(
        2026, 10, 13, 23, tzinfo=timezone.utc
    )
    tolerance = odds_provider.ODDS_START_TIME_TOLERANCE_SECONDS

    record = {
        "away": "PHI",
        "home": "TBL",
        "start_utc": game["start_time_utc"],
    }

    def shifted(seconds):
        return (
            start + timedelta(seconds=seconds)
        ).isoformat().replace("+00:00", "Z")

    match = odds_provider.match_odds_to_game

    assert match(game, [record]) is record
    assert match(
        game, [dict(record, start_utc=shifted(tolerance))]
    ) is not None
    assert match(
        game, [dict(record, start_utc=shifted(-tolerance))]
    ) is not None
    assert match(
        game, [dict(record, start_utc=shifted(tolerance + 1))]
    ) is None
    assert match(
        game, [dict(record, start_utc=shifted(86400))]
    ) is None
    assert match(
        game, [dict(record, away="TBL", home="PHI")]
    ) is None
    assert match(
        dict(game, start_time_utc=None), [record]
    ) is None
    assert match(
        game, [dict(record, start_utc=None)]
    ) is None
