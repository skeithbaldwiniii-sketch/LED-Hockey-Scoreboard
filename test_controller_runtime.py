from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import led_hockey


@pytest.mark.parametrize(
    "league,should_show_odds",
    [("NHL", True), ("PWHL", False)],
)
def test_live_pregame_right_panel_respects_league(
    monkeypatch, league, should_show_odds
):
    left_frame = object()
    rink_frame = object()
    odds_frame = object()
    calls = []
    odds_instances = []

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            calls.append((left, right))
            raise KeyboardInterrupt

        def close(self):
            calls.append("closed")

    class FakeOdds:
        records = []
        last_error = None

        def __init__(self):
            self.get_for_game = Mock(
                return_value={"test": True}
            )
            odds_instances.append(self)

        def refresh_if_due(self, games):
            return False

    game = {
        "game_id": 123,
        "league": league,
        "status": "PREGAME",
        "away": "BOS",
        "home": "NYR",
    }

    monkeypatch.setattr(
        led_hockey, "PiLEDDisplay", FakeDisplay
    )
    monkeypatch.setattr(
        led_hockey,
        "LEDRinkRenderer",
        lambda: SimpleNamespace(
            render=lambda **kw: rink_frame
        ),
    )
    monkeypatch.setattr(
        led_hockey, "OddsSnapshot", FakeOdds
    )
    monkeypatch.setattr(
        led_hockey,
        "get_display_mode",
        lambda: "LIVE",
    )
    monkeypatch.setattr(
        led_hockey,
        "get_games_with_fetch_status",
        lambda cached_games, mode: ([game], [game]),
    )
    monkeypatch.setattr(
        led_hockey,
        "render_game",
        lambda game: left_frame,
    )
    monkeypatch.setattr(
        led_hockey,
        "render_odds",
        lambda game, odds: odds_frame,
    )
    monkeypatch.setattr(
        led_hockey,
        "render_odds_unavailable",
        lambda: odds_frame,
    )
    monkeypatch.setattr(
        led_hockey.time,
        "monotonic",
        lambda: 100.0,
    )
    monkeypatch.setattr(
        led_hockey.time,
        "sleep",
        lambda seconds: None,
    )

    monkeypatch.setattr(
        led_hockey.PWHLStandingsSnapshot, "refresh_if_due", lambda self: False
    )
    monkeypatch.setattr(
        led_hockey, "render_pwhl_standings", lambda game, standings: "standings"
    )

    led_hockey.main()

    assert calls[0][0] is left_frame
    if should_show_odds:
        assert calls[0][1] is odds_frame
    else:
        assert calls[0][1] == "standings"
    assert calls[1] == "closed"
    assert odds_instances[0].get_for_game.call_count == int(
        should_show_odds
    )
