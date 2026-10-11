"""Offline contract tests for NHL schedule-date selection and payload parsing."""
from datetime import datetime as RealDateTime
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import led_data


EASTERN = ZoneInfo("America/New_York")


class FixedDateTime:
    """Minimal datetime replacement for deterministic Eastern-time tests."""

    current = None

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls.current.replace(tzinfo=None)
        return cls.current.astimezone(tz)


def _response(payload):
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = payload
    return response


def test_nhl_status_fetch_uses_previous_schedule_date_during_midnight_hour():
    FixedDateTime.current = RealDateTime(2026, 10, 10, 0, 35, tzinfo=EASTERN)
    response = _response({"games": []})

    with (
        patch.object(led_data, "datetime", FixedDateTime),
        patch.object(led_data.session, "get", return_value=response) as get,
    ):
        games, success = led_data.get_nhl_games_with_status()

    assert success is True
    assert games == []
    assert get.call_args.args[0].endswith("/v1/score/2026-10-09")
    assert get.call_args.kwargs["timeout"] == 10


def test_nhl_status_fetch_uses_current_schedule_date_after_midnight_hour():
    FixedDateTime.current = RealDateTime(2026, 10, 10, 1, 0, tzinfo=EASTERN)
    response = _response({"games": []})

    with (
        patch.object(led_data, "datetime", FixedDateTime),
        patch.object(led_data.session, "get", return_value=response) as get,
    ):
        games, success = led_data.get_nhl_games_with_status()

    assert success is True
    assert games == []
    assert get.call_args.args[0].endswith("/v1/score/2026-10-10")


def test_nhl_status_fetch_parses_games_array_from_date_endpoint_payload():
    FixedDateTime.current = RealDateTime(2026, 10, 10, 19, 0, tzinfo=EASTERN)
    raw_game = {
        "id": 2026020001,
        "gameState": "FUT",
        "awayTeam": {
            "abbrev": "BOS",
        },
        "homeTeam": {
            "abbrev": "NYR",
        },
        "startTimeUTC": "2026-10-10T23:00:00Z",
    }
    response = _response({"games": [raw_game]})

    with (
        patch.object(led_data, "datetime", FixedDateTime),
        patch.object(led_data.session, "get", return_value=response),
        patch.object(led_data, "build_nhl_game", return_value={"game_id": "2026020001"}) as build,
    ):
        games, success = led_data.get_nhl_games_with_status()

    assert success is True
    assert games == [{"game_id": "2026020001"}]
    build.assert_called_once_with(raw_game)
