import led_hockey


def test_morning_rotation_across_games_and_shutout(monkeypatch):
    frames = []
    clock = {"now": 100.0}
    time_jumps = [3.5, 3.5, 8.5, 0.0]
    fetch_modes = []

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            frames.append((left, right))
            clock["now"] += time_jumps[len(frames) - 1]
            if len(frames) == 4:
                raise KeyboardInterrupt

        def close(self):
            pass

    class FakeOdds:
        records = []
        last_error = None

        def refresh_if_due(self, games=None):
            return False

        def get_for_game(self, game):
            raise AssertionError("Morning mode requested odds")

    class FakeRink:
        def render(self, **kwargs):
            return ("rink", kwargs)

    games = [
        {
            "league": "NHL",
            "game_id": 1,
            "status": "FINAL",
            "goals": [
                {"goal_id": 11, "scorer": "Alpha", "x": 50, "y": 15},
                {"goal_id": 12, "scorer": "Beta", "x": 55, "y": 10},
            ],
        },
        {
            "league": "PWHL",
            "game_id": 2,
            "status": "FINAL",
            "goals": [],
        },
    ]

    def fetch(cached_games, mode):
        fetch_modes.append(mode)
        return games, games

    monkeypatch.setattr(led_hockey, "PiLEDDisplay", FakeDisplay)
    monkeypatch.setattr(led_hockey, "OddsSnapshot", FakeOdds)
    monkeypatch.setattr(led_hockey, "LEDRinkRenderer", FakeRink)
    monkeypatch.setattr(
        led_hockey, "get_display_mode",
        lambda: "MORNING_RESULTS"
    )
    monkeypatch.setattr(
        led_hockey, "get_games_with_fetch_status", fetch
    )
    monkeypatch.setattr(
        led_hockey,
        "render_final",
        lambda game, scorer=None: (
            "final",
            game["game_id"],
            None if scorer is None else scorer["scorer"],
        ),
    )
    monkeypatch.setattr(
        led_hockey.time, "monotonic",
        lambda: clock["now"]
    )
    monkeypatch.setattr(
        led_hockey.time, "sleep",
        lambda seconds: None
    )

    led_hockey.main()

    assert [frame[0] for frame in frames] == [
        ("final", 1, "Alpha"),
        ("final", 1, "Beta"),
        ("final", 2, None),
        ("final", 1, "Alpha"),
    ]

    assert fetch_modes == [
        "MORNING_RESULTS",
        "MORNING_RESULTS",
    ]

    assert frames[0][1][0] == "rink"
    assert frames[1][1][0] == "rink"
    assert frames[2][1] == ("rink", {})
