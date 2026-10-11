"""Offline tests of the production goal-spotlight timing."""

import led_hockey


def test_goal_spotlight_advances_through_all_phases(monkeypatch):
    frames = []
    clock = [100.0]

    goal = {
        "goal_id": 111,
        "scorer": "Test Player",
        "team": "BOS",
        "x": 65,
        "y": 15,
    }

    game = {
        "league": "NHL",
        "game_id": 12345,
        "status": "LIVE",
        "away": "BOS",
        "home": "NYR",
        "away_score": 1,
        "home_score": 0,
        "latest_goal": goal,
        "goals": [goal],
    }

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            frames.append((clock[0], left, right))

            if len(frames) >= 11:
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
        return [game], [game]

    def fake_sleep(seconds):
        # Advance time without actually waiting.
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

    assert len(frames) == 11

    # Initial goal card remains visible before 2.5 seconds.
    for index in range(5):
        assert frames[index][2] == ("card", 111)

    # Animation starts at 2.5 seconds.
    assert frames[5][0] == 102.5

    animation = frames[5][2]
    assert animation[0] == "rink"
    assert animation[1]["progress"] == 0.0
    assert animation[1]["goal_flash"] is False

    # The puck advances across intermediate frames.
    middle = frames[6][2]
    assert middle[0] == "rink"
    assert 0.0 < middle[1]["progress"] < 1.0

    # After the 1.4-second travel interval,
    # the controller returns to its final scorer card.
    assert frames[8][0] == 104.0
    assert frames[8][2] == ("card", 111)

    # The final card persists without a new goal.
    assert frames[9][2] == ("card", 111)
    assert frames[10][2] == ("card", 111)
