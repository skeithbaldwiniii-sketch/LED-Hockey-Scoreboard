from types import SimpleNamespace
import led_hockey


def test_live_game_lifecycle_without_hardware(monkeypatch):
    frames = []
    lookups = []

    class FakeDisplay:
        def __init__(self, chain):
            assert chain == 2

        def draw_dual_frame(self, left, right):
            frames.append((left, right))
            if len(frames) == 4:
                raise KeyboardInterrupt

        def close(self):
            frames.append(("closed", None))

    class FakeOdds:
        def __init__(self):
            self.records = []
            self.last_error = None

        def refresh_if_due(self, games=None):
            return False

        def get_for_game(self, game):
            return {"ml": {}}

    def game(status, latest_goal=None):
        return {
            "league": "NHL",
            "game_id": 12345,
            "status": status,
            "away": "BOS",
            "home": "NYR",
            "away_score": 1,
            "home_score": 0,
            "latest_goal": latest_goal,
        }

    goal_1 = {
        "goal_id": 111,
        "scorer": "Player One",
        "x": 55,
        "y": 15,
    }
    goal_2 = {
        "goal_id": 222,
        "scorer": "Player Two",
        "x": 62,
        "y": 10,
    }

    updates = [
        ([game("PREGAME")], [game("PREGAME")]),
        ([game("LIVE", goal_1)], [game("LIVE", goal_1)]),
        ([game("LIVE", goal_2)], [game("LIVE", goal_2)]),
        ([], []),
    ]

    def fake_fetch(cached_games, mode):
        assert mode == "LIVE"
        return updates.pop(0)

    landing = {
        "gameState": "OFF",
        "awayTeam": {"abbrev": "BOS", "score": 2},
        "homeTeam": {"abbrev": "NYR", "score": 1},
        "summary": {
            "threeStars": [
                {"name": {"default": "Player Two"}},
                {"name": {"default": "Player One"}},
                {"name": {"default": "Player Three"}}
            ]
        },
    }

    def fake_get(url, timeout, **kwargs):
        lookups.append(url)
        return SimpleNamespace(
            status_code=200,
            json=lambda: landing,
        )

    monkeypatch.setattr(
        led_hockey, "PiLEDDisplay", FakeDisplay
    )
    monkeypatch.setattr(
        led_hockey,
        "LEDRinkRenderer",
        lambda: SimpleNamespace(
            render=lambda **kw: ("rink", kw)
        ),
    )
    monkeypatch.setattr(
        led_hockey, "OddsSnapshot", FakeOdds
    )
    monkeypatch.setattr(
        led_hockey, "get_display_mode", lambda: "LIVE"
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
        "render_final",
        lambda game: ("final", game["game_id"]),
    )
    monkeypatch.setattr(
        led_hockey,
        "render_odds",
        lambda game, odds: ("odds", game["game_id"]),
    )
    monkeypatch.setattr(
        led_hockey,
        "render_goal_spotlight",
        lambda game, goal: ("goal", goal["goal_id"]),
    )
    monkeypatch.setattr(
        led_hockey,
        "render_three_stars",
        lambda stars: ("stars", len(stars)),
    )
    monkeypatch.setattr(
        led_hockey, "DATA_REFRESH_SECONDS", 0
    )
    monkeypatch.setattr(
        led_hockey.time, "monotonic", lambda: 100.0
    )
    monkeypatch.setattr(
        led_hockey.time, "sleep", lambda seconds: None
    )
    monkeypatch.setattr(
        led_hockey.requests, "get", fake_get
    )

    led_hockey.main()

    assert frames[0] == (
        ("game", "PREGAME"), ("odds", 12345)
    )
    assert frames[1] == (
        ("game", "LIVE"), ("goal", 111)
    )
    assert frames[2] == (
        ("game", "LIVE"), ("goal", 222)
    )
    assert frames[3] == (
        ("final", 12345), ("stars", 3)
    )
    assert frames[4] == ("closed", None)
    assert len(lookups) == 1
    assert lookups[0].endswith(
        "/gamecenter/12345/landing"
    )
