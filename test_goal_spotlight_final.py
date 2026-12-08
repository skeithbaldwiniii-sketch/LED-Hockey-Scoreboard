"""Hardware-free inspection of LIVE to FINAL spotlight behavior."""

import led_hockey


def test_final_game_spotlight_behavior(monkeypatch):
    frames = []
    clock = [100.0]
    fetch_count = [0]

    goal = {
        "goal_id": 111,
        "scorer": "Test Player",
        "team": "BOS",
        "x": 65,
        "y": 15,
    }

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            frames.append((left, right))
            if len(frames) == 3:
                raise KeyboardInterrupt

        def clear(self):
            pass

        def close(self):
            pass

    class FakeOdds:
        def __init__(self):
            self.records = []
            self.last_error = None

        def refresh_if_due(self, games=None):
            return False

        def get_for_game(self, game):
            return None

    class FakeRink:
        def render(self, **kwargs):
            return ("rink", kwargs)

    def fake_fetch(cached_games, mode):
        assert mode == "LIVE"
        fetch_count[0] += 1

        if fetch_count[0] == 1:
            status = "LIVE"
            latest_goal = goal
        elif fetch_count[0] == 2:
            status = "FINAL"
            latest_goal = goal
        else:
            status = "FINAL"
            latest_goal = None

        game = {
            "league": "NHL",
            "game_id": 12345,
            "status": status,
            "away": "BOS",
            "home": "NYR",
            "away_score": 2,
            "home_score": 1,
            "latest_goal": latest_goal,
        }

        return [game], [game]

    monkeypatch.setattr(
        led_hockey, "PiLEDDisplay", FakeDisplay
    )
    monkeypatch.setattr(
        led_hockey, "OddsSnapshot", FakeOdds
    )
    monkeypatch.setattr(
        led_hockey, "LEDRinkRenderer", FakeRink
    )
    monkeypatch.setattr(
        led_hockey, "get_display_mode",
        lambda: "LIVE",
    )
    monkeypatch.setattr(
        led_hockey,
        "get_games_with_fetch_status",
        fake_fetch,
    )
    monkeypatch.setattr(
        led_hockey,
        "render_game",
        lambda game: ("game", game["status"]),
    )
    monkeypatch.setattr(
        led_hockey,
        "render_goal_spotlight",
        lambda game, goal: ("card", goal["goal_id"]),
    )
    monkeypatch.setattr(
        led_hockey, "DATA_REFRESH_SECONDS", 0
    )
    monkeypatch.setattr(
        led_hockey.time,
        "monotonic",
        lambda: clock[0],
    )
    monkeypatch.setattr(
        led_hockey.time,
        "sleep",
        lambda seconds: clock.__setitem__(
            0, clock[0] + 0.5
        ),
    )

    monkeypatch.setattr(
        led_hockey, "render_final", lambda game: ("game", game["status"])
    )
    monkeypatch.setattr(
        led_hockey.ThreeStarsTracker, "poll_due", lambda self: None
    )
    led_hockey.main()

    assert len(frames) == 3

    # Live goal spotlight.
    assert frames[0] == (
        ("game", "LIVE"),
        ("card", 111),
    )

    # New behavior: NHL FINAL enters pending Three Stars presentation.
    assert frames[1] == (
        ("game", "POSTGAME"),
        ("rink", {}),
    )

    # The pending postgame stays visible even when latest_goal disappears.
    assert frames[2] == (
        ("game", "POSTGAME"),
        ("rink", {}),
    )
