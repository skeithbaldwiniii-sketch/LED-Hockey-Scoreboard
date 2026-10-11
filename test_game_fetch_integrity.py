"""Regression tests for malformed game records in successful API responses."""

from datetime import datetime
from types import SimpleNamespace

import led_data


def fake_response(payload):
    return SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: payload,
    )


def test_nhl_malformed_game_returns_failed_fetch(monkeypatch):
    payload = {
        "games": [
            {
                "id": 999001,
                "awayTeam": {
                    "score": 2,
                    # Missing required abbreviation
                },
                "homeTeam": {
                    "abbrev": "NYR",
                    "score": 1,
                },
                "gameState": "FUT",
            }
        ]
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    games, success = led_data.get_nhl_games_with_status()

    assert success is False
    assert games == []


def test_pwhl_malformed_game_returns_failed_fetch(monkeypatch):
    today = datetime.now(
        led_data.EST
    ).strftime("%Y-%m-%d")

    payload = {
        "SiteKit": {
            "Schedule": [
                {
                    "game_id": 999002,
                    "date_played": today,
                    "visiting_team_code": "BOS",
                    "home_team_code": "NY",
                    "visiting_goal_count": "2",
                    "home_goal_count": "1",
                    "game_status": None,
                    "started": "1",
                }
            ]
        }
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    games, success = led_data.get_pwhl_games_with_status()

    assert success is False
    assert games == []


def test_malformed_nhl_fetch_preserves_cached_game(monkeypatch):
    """A malformed NHL update must not replace valid cached results."""

    cached_game = {
        "league": "NHL",
        "game_id": 999001,
        "away": "BOS",
        "home": "NYR",
        "away_score": 2,
        "home_score": 1,
        "status": "LIVE",
        "latest_goal": None,
    }

    malformed_payload = {
        "games": [
            {
                "id": 999001,
                "awayTeam": {"score": 3},
                "homeTeam": {"abbrev": "NYR", "score": 1},
                "gameState": "LIVE",
            }
        ]
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(malformed_payload),
    )

    # Simulate a successful PWHL request without any games.
    monkeypatch.setattr(
        led_data,
        "get_pwhl_games_with_status",
        lambda: ([], True),
    )

    merged_games, fresh_games = led_data.get_games_with_fetch_status(
        cached_games=[cached_game],
        mode="LIVE",
    )

    # The display should retain the last valid game.
    assert merged_games == [cached_game]

    # No malformed NHL data should trigger fresh-goal detection.
    assert fresh_games == []

    assert merged_games[0]["away_score"] == 2
    assert merged_games[0]["home_score"] == 1


def test_nhl_null_live_score_fails_fetch(monkeypatch):
    """A null live score must not enter the display or score cache."""

    payload = {
        "games": [{
            "id": 999101,
            "awayTeam": {"abbrev": "BOS", "score": None},
            "homeTeam": {"abbrev": "NYR", "score": 1},
            "gameState": "LIVE",
            "periodDescriptor": {"number": 2},
            "clock": {"timeRemaining": "10:00"},
        }]
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(
        led_data, "get_latest_nhl_goal", lambda *args, **kwargs: None
    )

    games, success = led_data.get_nhl_games_with_status()

    assert success is False
    assert games == []
    assert 999101 not in led_data._score_cache


def test_pwhl_invalid_live_score_fails_fetch(monkeypatch):
    """Invalid live score text must not become a fabricated zero."""

    today = datetime.now(
        led_data.EST
    ).strftime("%Y-%m-%d")

    payload = {
        "SiteKit": {
            "Schedule": [{
                "game_id": 999102,
                "date_played": today,
                "visiting_team_code": "BOS",
                "home_team_code": "NY",
                "visiting_goal_count": "invalid",
                "home_goal_count": "1",
                "game_status": "In Progress",
                "started": "1",
            }]
        }
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(
        led_data, "get_latest_pwhl_goal", lambda *args, **kwargs: None
    )

    games, success = led_data.get_pwhl_games_with_status()

    assert success is False
    assert games == []
    assert 999102 not in led_data._score_cache
