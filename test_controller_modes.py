import led_hockey


def test_mode_transitions_reset_games_and_blank_off(monkeypatch):
    events = []
    fetches = []
    modes = iter(["LIVE", "OFF", "MORNING_RESULTS", "LIVE"])

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            events.append(("draw", left, right))

        def clear(self):
            events.append(("clear",))

        def close(self):
            events.append(("close",))

    class FakeOdds:
        records = []
        last_error = None

        def refresh_if_due(self, games=None):
            return False

        def get_for_game(self, game):
            raise AssertionError("PWHL must not request NHL odds")

    def next_mode():
        try:
            return next(modes)
        except StopIteration:
            raise KeyboardInterrupt

    def fetch(cached_games, mode):
        fetches.append((mode, list(cached_games)))
        game = {
            "league": "PWHL",
            "game_id": len(fetches),
            "status": (
                "FINAL" if mode == "MORNING_RESULTS"
                else "PREGAME"
            ),
            "away": "BOS",
            "home": "NYR",
            "goals": [],
        }
        return [game], [game]

    class FakeRink:
        def render(self, **kwargs):
            return "rink"

    monkeypatch.setattr(led_hockey, "PiLEDDisplay", FakeDisplay)
    monkeypatch.setattr(led_hockey, "OddsSnapshot", FakeOdds)
    monkeypatch.setattr(led_hockey, "LEDRinkRenderer", FakeRink)
    monkeypatch.setattr(led_hockey, "get_display_mode", next_mode)
    monkeypatch.setattr(
        led_hockey, "get_games_with_fetch_status", fetch
    )
    monkeypatch.setattr(
        led_hockey, "render_game",
        lambda game: ("live", game["game_id"]),
    )
    monkeypatch.setattr(
        led_hockey, "render_final",
        lambda game, *args: ("morning", game["game_id"]),
    )
    monkeypatch.setattr(
        led_hockey.time, "monotonic", lambda: 100.0
    )
    monkeypatch.setattr(
        led_hockey.time, "sleep", lambda seconds: None
    )

    monkeypatch.setattr(
        led_hockey.PWHLStandingsSnapshot, "refresh_if_due", lambda self: False
    )
    monkeypatch.setattr(
        led_hockey, "render_pwhl_standings", lambda game, standings: "standings"
    )

    led_hockey.main()

    assert fetches == [
        ("LIVE", []),
        ("MORNING_RESULTS", []),
        ("LIVE", []),
    ]

    assert [event[0] for event in events] == [
        "draw", "clear", "draw", "draw", "close"
    ]

    assert events[0][1:] == (("live", 1), "standings")
    assert events[2][1:] == (("morning", 2), "rink")
    assert events[3][1:] == (("live", 3), "standings")
