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


def test_failed_nhl_batch_restores_internal_caches(monkeypatch):
    """A malformed later game must not commit earlier cache updates."""

    from copy import deepcopy

    game_id = 999201

    previous_goal = {
        "goal_id": 100,
        "scorer": "Previous Scorer",
    }

    incoming_goal = {
        "goal_id": 200,
        "scorer": "New Scorer",
    }

    original_scores = {game_id: (1, 1)}
    original_goals = {game_id: previous_goal}

    monkeypatch.setattr(
        led_data,
        "_score_cache",
        deepcopy(original_scores),
    )

    monkeypatch.setattr(
        led_data,
        "_goal_cache",
        deepcopy(original_goals),
    )

    payload = {
        "games": [
            {
                "id": game_id,
                "awayTeam": {"abbrev": "BOS", "score": 2},
                "homeTeam": {"abbrev": "NYR", "score": 1},
                "gameState": "LIVE",
                "periodDescriptor": {"number": 2},
                "clock": {"timeRemaining": "10:00"},
            },
            {
                "id": 999202,
                "awayTeam": {"score": 0},
                "homeTeam": {"abbrev": "TBL", "score": 0},
                "gameState": "FUT",
            },
        ]
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    monkeypatch.setattr(
        led_data,
        "get_latest_nhl_goal",
        lambda *args, **kwargs: incoming_goal,
    )

    games, success = led_data.get_nhl_games_with_status()

    assert success is False
    assert games == []

    # The failed refresh must not change either internal cache.
    assert led_data._score_cache == original_scores
    assert led_data._goal_cache == original_goals


def test_failed_pwhl_batch_restores_internal_caches(monkeypatch):
    """A malformed later PWHL game must not commit earlier cache updates."""

    from copy import deepcopy

    today = datetime.now(
        led_data.EST
    ).strftime("%Y-%m-%d")

    game_id = 999301

    previous_goal = {
        "goal_id": 100,
        "scorer": "Previous Scorer",
    }

    incoming_goal = {
        "goal_id": 200,
        "scorer": "New Scorer",
    }

    original_scores = {game_id: (1, 1)}
    original_goals = {game_id: previous_goal}

    monkeypatch.setattr(
        led_data, "_score_cache", deepcopy(original_scores)
    )

    monkeypatch.setattr(
        led_data, "_goal_cache", deepcopy(original_goals)
    )

    payload = {
        "SiteKit": {
            "Schedule": [
                {
                    "game_id": game_id,
                    "date_played": today,
                    "visiting_team_code": "BOS",
                    "home_team_code": "NY",
                    "visiting_goal_count": "2",
                    "home_goal_count": "1",
                    "game_status": "In Progress",
                    "started": "1",
                },
                {
                    "game_id": 999302,
                    "date_played": today,
                    "home_team_code": "MTL",
                    "visiting_goal_count": "0",
                    "home_goal_count": "0",
                    "game_status": "Scheduled",
                    "started": "0",
                    # Missing visiting_team_code
                },
            ]
        }
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    monkeypatch.setattr(
        led_data,
        "get_latest_pwhl_goal",
        lambda *args, **kwargs: incoming_goal,
    )

    games, success = led_data.get_pwhl_games_with_status()

    assert success is False
    assert games == []

    assert led_data._score_cache == original_scores
    assert led_data._goal_cache == original_goals


def test_failed_morning_nhl_batch_preserves_caches(monkeypatch):
    """A failed morning NHL batch must not retain partial results or cache changes."""

    from copy import deepcopy

    game_id = 999401

    previous_goal = {"goal_id": 100}
    incoming_goal = {"goal_id": 200}

    original_scores = {game_id: (1, 1)}
    original_goals = {game_id: previous_goal}

    monkeypatch.setattr(
        led_data, "_score_cache", deepcopy(original_scores)
    )
    monkeypatch.setattr(
        led_data, "_goal_cache", deepcopy(original_goals)
    )

    nhl_payload = {
        "games": [
            {
                "id": game_id,
                "awayTeam": {"abbrev": "BOS", "score": 2},
                "homeTeam": {"abbrev": "NYR", "score": 1},
                "gameState": "FINAL",
                "periodDescriptor": {"number": 3},
                "clock": {"timeRemaining": "00:00"},
            },
            {
                "id": 999402,
                "awayTeam": {"score": 0},
                "homeTeam": {"abbrev": "TBL", "score": 0},
                "gameState": "OFF",
            },
        ]
    }

    pwhl_payload = {
        "SiteKit": {
            "Schedule": []
        }
    }

    def fake_get(url, **kwargs):
        if "api-web.nhle.com" in url:
            return fake_response(nhl_payload)

        return fake_response(pwhl_payload)

    monkeypatch.setattr(
        led_data.session, "get", fake_get
    )

    def fake_goal_lookup(*args, **kwargs):
        if kwargs.get("return_all"):
            return [incoming_goal]
        return incoming_goal

    monkeypatch.setattr(
        led_data, "get_latest_nhl_goal", fake_goal_lookup
    )

    results, nhl_ok, pwhl_ok = (
        led_data.get_previous_day_final_games(
            return_status=True
        )
    )

    assert nhl_ok is False
    assert pwhl_ok is True

    # A rejected league batch must not return partial results.
    assert results == []

    # Neither internal cache may retain failed-batch changes.
    assert led_data._score_cache == original_scores
    assert led_data._goal_cache == original_goals


def test_failed_morning_pwhl_batch_preserves_caches(monkeypatch):
    """Failed morning PWHL batch must discard partial results and changes."""

    from copy import deepcopy
    from datetime import timedelta

    yesterday = (
        datetime.now(led_data.EST).date() - timedelta(days=1)
    ).strftime("%Y-%m-%d")

    live_game_id = 999502

    previous_goal = {"goal_id": 100}
    incoming_goal = {"goal_id": 200}

    original_scores = {live_game_id: (1, 1)}
    original_goals = {live_game_id: previous_goal}

    monkeypatch.setattr(
        led_data, "_score_cache", deepcopy(original_scores)
    )
    monkeypatch.setattr(
        led_data, "_goal_cache", deepcopy(original_goals)
    )

    nhl_payload = {"games": []}

    pwhl_payload = {
        "SiteKit": {
            "Schedule": [
                {
                    "game_id": 999501,
                    "date_played": yesterday,
                    "visiting_team_code": "BOS",
                    "home_team_code": "NY",
                    "visiting_goal_count": "3",
                    "home_goal_count": "2",
                    "game_status": "Final",
                    "started": "1",
                },
                {
                    "game_id": live_game_id,
                    "date_played": yesterday,
                    "visiting_team_code": "MTL",
                    "home_team_code": "TOR",
                    "visiting_goal_count": "2",
                    "home_goal_count": "1",
                    "game_status": "In Progress",
                    "started": "1",
                },
                {
                    "game_id": 999503,
                    "date_played": yesterday,
                    "home_team_code": "OTT",
                    "visiting_goal_count": "0",
                    "home_goal_count": "0",
                    "game_status": "Final",
                    "started": "1",
                    # Missing visiting_team_code
                },
            ]
        }
    }

    def fake_get(url, **kwargs):
        if "api-web.nhle.com" in url:
            return fake_response(nhl_payload)
        return fake_response(pwhl_payload)

    monkeypatch.setattr(led_data.session, "get", fake_get)

    def fake_goal_lookup(*args, **kwargs):
        if kwargs.get("return_all"):
            return [incoming_goal]
        return incoming_goal

    monkeypatch.setattr(
        led_data, "get_latest_pwhl_goal", fake_goal_lookup
    )

    results, nhl_ok, pwhl_ok = (
        led_data.get_previous_day_final_games(return_status=True)
    )

    assert nhl_ok is True
    assert pwhl_ok is False

    # No results from the failed PWHL batch should be returned.
    assert results == []

    # Internal caches must remain at their pre-fetch values.
    assert led_data._score_cache == original_scores
    assert led_data._goal_cache == original_goals


def test_nhl_final_state_skips_live_goal_processing(monkeypatch):
    """FINAL games must not be processed as active live games."""

    from unittest.mock import Mock

    game_id = 999601

    existing_goal = {
        "goal_id": 100,
        "scorer": "Previous Scorer",
    }

    original_scores = {game_id: (1, 1)}
    original_goals = {game_id: existing_goal}

    monkeypatch.setattr(
        led_data, "_score_cache", original_scores.copy()
    )

    monkeypatch.setattr(
        led_data, "_goal_cache", original_goals.copy()
    )

    goal_lookup = Mock(return_value=None)

    monkeypatch.setattr(
        led_data, "get_latest_nhl_goal", goal_lookup
    )

    game = {
        "id": game_id,
        "awayTeam": {
            "abbrev": "BOS",
            "score": 2,
        },
        "homeTeam": {
            "abbrev": "NYR",
            "score": 1,
        },
        "gameState": "FINAL",
    }

    result = led_data.build_nhl_game(game)

    # FINAL is a completed game, not LIVE.
    assert result["status"] == "FINAL"

    # Preserve the actual final score.
    assert result["away_score"] == 2
    assert result["home_score"] == 1

    # Completed games must not trigger live goal lookups.
    goal_lookup.assert_not_called()

    # Completed games must not modify live score/goal caches.
    assert led_data._score_cache == original_scores
    assert led_data._goal_cache == original_goals


def test_nhl_pre_is_pregame(monkeypatch):
    """PRE must be pregame, not live, even without scores."""
    from unittest.mock import Mock

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock()
    monkeypatch.setattr(
        led_data, "get_latest_nhl_goal", goal_lookup
    )

    game = {
        "id": 999701,
        "awayTeam": {"abbrev": "BOS"},
        "homeTeam": {"abbrev": "NYR"},
        "gameState": "PRE",
        "startTimeUTC": "2026-10-11T23:00:00Z",
    }

    result = led_data.build_nhl_game(game)

    assert result["status"] == "PREGAME"
    assert result["away_score"] == 0
    assert result["home_score"] == 0
    assert led_data._score_cache == {}
    goal_lookup.assert_not_called()


def test_nhl_unknown_state_is_rejected(monkeypatch):
    """Unknown states must not enter live processing."""
    import pytest
    from unittest.mock import Mock

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock()
    monkeypatch.setattr(
        led_data, "get_latest_nhl_goal", goal_lookup
    )

    game = {
        "id": 999702,
        "awayTeam": {"abbrev": "BOS", "score": 1},
        "homeTeam": {"abbrev": "NYR", "score": 0},
        "gameState": "UNKNOWN",
    }

    with pytest.raises(ValueError):
        led_data.build_nhl_game(game)

    assert led_data._score_cache == {}
    goal_lookup.assert_not_called()


def test_pwhl_numeric_started_one_is_live(monkeypatch):
    """Integer 1 should have the same meaning as string '1'."""
    from unittest.mock import Mock

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock(return_value=None)
    monkeypatch.setattr(
        led_data, "get_latest_pwhl_goal", goal_lookup
    )

    game = {
        "game_id": 999703,
        "visiting_team_code": "BOS",
        "home_team_code": "NY",
        "visiting_goal_count": "1",
        "home_goal_count": "0",
        "game_status": "In Progress",
        "started": 1,
    }

    result = led_data.build_pwhl_game(game)

    assert result["status"] == "LIVE"
    assert result["away_score"] == 1
    assert result["home_score"] == 0
    assert led_data._score_cache[999703] == (1, 0)
    goal_lookup.assert_called_once()


import pytest


@pytest.mark.parametrize(
    "game_status, started",
    [
        (None, "0"),
        ("UNKNOWN", "1"),
        ("Postponed", "1"),
        ("Delayed", "1"),
    ],
)
def test_pwhl_unsupported_status_is_rejected(
    monkeypatch, game_status, started
):
    """Unsupported PWHL statuses must not trigger live processing."""

    from unittest.mock import Mock

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock()
    monkeypatch.setattr(
        led_data, "get_latest_pwhl_goal", goal_lookup
    )

    game = {
        "game_id": 999901,
        "visiting_team_code": "BOS",
        "home_team_code": "NY",
        "visiting_goal_count": "1",
        "home_goal_count": "0",
        "game_status": game_status,
        "started": started,
    }

    with pytest.raises(ValueError):
        led_data.build_pwhl_game(game)

    assert led_data._score_cache == {}
    assert led_data._goal_cache == {}
    goal_lookup.assert_not_called()


@pytest.mark.parametrize(
    "period_descriptor, clock_payload, expected_period, expected_clock",
    [
        ({"number": 2}, None, 2, None),
        (None, {"timeRemaining": "08:35"}, None, "08:35"),
        (None, None, None, None),
    ],
)
def test_nhl_live_nullable_clock_and_period(
    monkeypatch,
    period_descriptor,
    clock_payload,
    expected_period,
    expected_clock,
):
    """Missing clock/period data must not invalidate a live score."""

    from unittest.mock import Mock

    game_id = 999910

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock(return_value=None)

    monkeypatch.setattr(
        led_data, "get_latest_nhl_goal", goal_lookup
    )

    game = {
        "id": game_id,
        "awayTeam": {"abbrev": "BOS", "score": 2},
        "homeTeam": {"abbrev": "NYR", "score": 1},
        "gameState": "LIVE",
        "periodDescriptor": period_descriptor,
        "clock": clock_payload,
    }

    result = led_data.build_nhl_game(game)

    assert result["status"] == "LIVE"
    assert result["away_score"] == 2
    assert result["home_score"] == 1

    assert result["period"] == expected_period
    assert result["clock"] == expected_clock

    assert led_data._score_cache[game_id] == (2, 1)
    goal_lookup.assert_called_once()


def test_invalid_nhl_batch_skips_goal_lookup(monkeypatch):
    """Reject malformed schedules before requesting goal details."""

    from unittest.mock import Mock

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    payload = {
        "games": [
            {
                "id": 999951,
                "awayTeam": {"abbrev": "BOS", "score": 2},
                "homeTeam": {"abbrev": "NYR", "score": 1},
                "gameState": "LIVE",
                "periodDescriptor": {"number": 2},
                "clock": {"timeRemaining": "08:35"},
            },
            {
                "id": 999952,
                "awayTeam": {"score": 0},
                "homeTeam": {"abbrev": "TBL", "score": 0},
                "gameState": "FUT",
            },
        ]
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    goal_lookup = Mock(return_value=None)

    monkeypatch.setattr(
        led_data,
        "get_latest_nhl_goal",
        goal_lookup,
    )

    games, success = led_data.get_nhl_games_with_status()

    assert success is False
    assert games == []

    # No API goal request should occur for a rejected batch.
    goal_lookup.assert_not_called()

    assert led_data._score_cache == {}
    assert led_data._goal_cache == {}


def test_invalid_pwhl_batch_skips_goal_lookup(monkeypatch):
    """Reject malformed PWHL batches before retrieving goal details."""

    from unittest.mock import Mock

    today = datetime.now(
        led_data.EST
    ).strftime("%Y-%m-%d")

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    payload = {
        "SiteKit": {
            "Schedule": [
                {
                    "game_id": 999961,
                    "date_played": today,
                    "visiting_team_code": "BOS",
                    "home_team_code": "NY",
                    "visiting_goal_count": "2",
                    "home_goal_count": "1",
                    "game_status": "In Progress",
                    "started": "1",
                },
                {
                    "game_id": 999962,
                    "date_played": today,
                    "home_team_code": "MTL",
                    "visiting_goal_count": "0",
                    "home_goal_count": "0",
                    "game_status": "Scheduled",
                    "started": "0",
                    # Missing visiting_team_code.
                },
            ]
        }
    }

    monkeypatch.setattr(
        led_data.session,
        "get",
        lambda *args, **kwargs: fake_response(payload),
    )

    goal_lookup = Mock(return_value=None)

    monkeypatch.setattr(
        led_data,
        "get_latest_pwhl_goal",
        goal_lookup,
    )

    games, success = led_data.get_pwhl_games_with_status()

    assert success is False
    assert games == []

    # Failed batches should make no goal-detail requests.
    goal_lookup.assert_not_called()

    # Previous cache state must remain unchanged.
    assert led_data._score_cache == {}
    assert led_data._goal_cache == {}


def test_invalid_morning_nhl_batch_skips_goal_lookup(monkeypatch):
    """A malformed morning NHL batch must not request goal details."""

    from unittest.mock import Mock

    nhl_payload = {
        "games": [
            {
                "id": 999971,
                "awayTeam": {"abbrev": "BOS", "score": 3},
                "homeTeam": {"abbrev": "NYR", "score": 2},
                "gameState": "FINAL",
                "periodDescriptor": {"number": 3},
                "clock": {"timeRemaining": "00:00"},
            },
            {
                "id": 999972,
                "awayTeam": {"score": 1},
                "homeTeam": {"abbrev": "TBL", "score": 2},
                "gameState": "OFF",
            },
        ]
    }

    pwhl_payload = {
        "SiteKit": {
            "Schedule": []
        }
    }

    def fake_get(url, **kwargs):
        if "api-web.nhle.com" in url:
            return fake_response(nhl_payload)

        return fake_response(pwhl_payload)

    monkeypatch.setattr(led_data.session, "get", fake_get)

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock(return_value=[])

    monkeypatch.setattr(
        led_data,
        "get_latest_nhl_goal",
        goal_lookup,
    )

    results, nhl_ok, pwhl_ok = (
        led_data.get_previous_day_final_games(
            return_status=True
        )
    )

    assert nhl_ok is False
    assert pwhl_ok is True
    assert results == []

    goal_lookup.assert_not_called()

    assert led_data._score_cache == {}
    assert led_data._goal_cache == {}


def test_invalid_morning_pwhl_batch_skips_goal_lookup(monkeypatch):
    """Malformed morning PWHL batches must not request goal details."""

    from datetime import timedelta
    from unittest.mock import Mock

    yesterday = (
        datetime.now(led_data.EST).date()
        - timedelta(days=1)
    ).strftime("%Y-%m-%d")

    nhl_payload = {"games": []}

    pwhl_payload = {
        "SiteKit": {
            "Schedule": [
                {
                    "game_id": 999991,
                    "date_played": yesterday,
                    "visiting_team_code": "BOS",
                    "home_team_code": "NY",
                    "visiting_goal_count": "3",
                    "home_goal_count": "2",
                    "game_status": "Final",
                    "started": "1",
                },
                {
                    "game_id": 999992,
                    "date_played": yesterday,
                    "home_team_code": "MTL",
                    "visiting_goal_count": "1",
                    "home_goal_count": "2",
                    "game_status": "Final",
                    "started": "1",
                    # Missing visiting_team_code.
                },
            ]
        }
    }

    def fake_get(url, **kwargs):
        if "api-web.nhle.com" in url:
            return fake_response(nhl_payload)

        return fake_response(pwhl_payload)

    monkeypatch.setattr(led_data.session, "get", fake_get)

    monkeypatch.setattr(led_data, "_score_cache", {})
    monkeypatch.setattr(led_data, "_goal_cache", {})

    goal_lookup = Mock(return_value=[])

    monkeypatch.setattr(
        led_data,
        "get_latest_pwhl_goal",
        goal_lookup,
    )

    results, nhl_ok, pwhl_ok = (
        led_data.get_previous_day_final_games(
            return_status=True
        )
    )

    assert nhl_ok is True
    assert pwhl_ok is False
    assert results == []

    goal_lookup.assert_not_called()

    assert led_data._score_cache == {}
    assert led_data._goal_cache == {}
