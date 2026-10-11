"""Offline regression test for consecutive NHL goal spotlights."""

import led_hockey


def test_second_goal_restarts_active_spotlight(monkeypatch):
    frames = []
    clock = [100.0]
    fetch_count = [0]

    goal_1 = {
        "goal_id": 111,
        "scorer": "Player One",
        "team": "BOS",
        "x": 65,
        "y": 15,
    }

    goal_2 = {
        "goal_id": 222,
        "scorer": "Player Two",
        "team": "BOS",
        "x": -60,
        "y": -12,
    }

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            frames.append((clock[0], left, right))
            if len(frames) >= 14:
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

        # The second goal arrives while the first
        # goal's puck animation is still in progress.
        goal = goal_1 if fetch_count[0] <= 7 else goal_2

        game = {
            "league": "NHL",
            "game_id": 12345,
            "status": "LIVE",
            "away": "BOS",
            "home": "NYR",
            "away_score": 2,
            "home_score": 0,
            "latest_goal": goal,
        }

        return [game], [game]

    def fake_sleep(seconds):
        clock[0] += 0.5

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
        fake_sleep,
    )

    led_hockey.main()

    assert len(frames) == 14

    # Initial scorer card.
    assert frames[0][2] == ("card", 111)

    # First goal enters puck animation.
    assert frames[5][2][0] == "rink"

    # At t=103.5, the second goal interrupts it.
    assert frames[7][0] == 103.5
    assert frames[7][2] == ("card", 222)

    # Second goal remains on its initial card.
    assert frames[11][2] == ("card", 222)

    # At t=106.0, the second goal begins its animation.
    assert frames[12][0] == 106.0

    second_animation = frames[12][2]

    assert second_animation[0] == "rink"
    assert second_animation[1]["progress"] == 0.0
    assert second_animation[1]["goal_flash"] is False

    assert second_animation[1]["path"] == [
        (-60.0, -12.0),
        (-89, 0.0),
    ]
