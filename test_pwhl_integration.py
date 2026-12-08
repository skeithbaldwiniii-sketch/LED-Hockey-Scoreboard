"""Offline tests for the November features integrated with Release 2E.

The controller's real main loop, real caches and real Three Stars tracker run
against deterministic simulated HTTP/provider data and an LED/clock substitute.
"""
import copy
from concurrent.futures import Future
from types import SimpleNamespace

import pytest
import led_hockey as controller
import pwhl_game_coordinate_cache as coordinate_module
import pwhl_final_goal_cache as final_module
import pwhl_goal_coordinates as coordinate_feed
import pwhl_postgame_goals as postgame_feed
import pwhl_standings as standings_feed
from pwhl_standings_cache import PWHLStandingsSnapshot
from pwhl_standings_renderer import render_pwhl_standings
from three_stars_tracker import ThreeStarsTracker, full_three_stars
import scoreboard_renderer as renderer


def goal(goal_id, team, period, clock, x=None, y=None):
    g = dict(goal_id=goal_id, team=team, period=period, time=clock,
             scorer=f"Test Player {goal_id}", assists=[])
    if x is not None:
        g.update(x=x, y=y)
    return g


G1 = goal(1676, "MIN", "1st", "10:35")
G2 = goal(1677, "VEG", "2nd", "6:35")
G3 = goal(1678, "MIN", "3rd", "11:06", 26.12, -9.99)
LOCATIONS = {
    "1676": dict(G1, x=24.24, y=-17.43),
    "1677": dict(G2, team="VGS", x=-82.12, y=-16.36),
    "1678": dict(G3),
}
FINAL_REPORT = dict(goals=[dict(LOCATIONS[str(g["goal_id"])])
                          for g in (G1, G2, G3)], shootout_events=0)
STARS = [{"name": {"default": f"Player {i}"}, "teamAbbrev": "PHI",
          "position": "C", "goals": 1} for i in range(3)]


def game(league="PWHL", status="LIVE", latest=None, goals=None):
    return dict(game_id=353 if league == "PWHL" else 2026999001,
                league=league, status=status, latest_goal=copy.deepcopy(latest),
                away="MIN" if league == "PWHL" else "PHI",
                home="VGS" if league == "PWHL" else "TBL",
                away_score=2, home_score=1, goals=copy.deepcopy(goals or []))


class ManualExecutor:
    """Execute queued workers at a controlled time, without wall-clock sleeps."""
    def __init__(self, clock, delay=4):
        self.clock, self.delay = clock, delay
        self.jobs = []
        self.closed = False
        self.calls = []
        clock.executors.append(self)

    def submit(self, function, *args, **kwargs):
        future = Future()
        self.calls.append(args)
        self.jobs.append((self.clock.now + self.delay, future, function, args, kwargs))
        return future

    def run_due(self):
        for job in self.jobs[:]:
            due, future, function, args, kwargs = job
            if self.clock.now < due:
                continue
            self.jobs.remove(job)
            try:
                future.set_result(function(*args, **kwargs))
            except Exception as exc:
                future.set_exception(exc)

    def shutdown(self, **kwargs):
        self.closed = True
        for _, future, *_ in self.jobs:
            future.cancel()
        self.jobs.clear()


class Clock:
    def __init__(self):
        self.now = 1000.0
        self.executors = []
        self.cycles = 0

    def monotonic(self):
        return self.now

    def sleep(self, _seconds):
        self.now += 0.25
        for ex in self.executors:
            ex.run_due()
        self.cycles += 1
        if self.cycles >= 300:
            raise KeyboardInterrupt


def set_up_controller(monkeypatch, tmp_path, scenario, mode="LIVE"):
    clock = Clock()
    frames, fetches, odds_lookups, final_calls, coordinate_calls, standby_calls = [], [], [], [], [], []
    state = {"closed": False, "star_calls": 0}

    def fetch(cached_games, mode):
        fetches.append(copy.deepcopy(cached_games))
        games = scenario(clock.now)
        return copy.deepcopy(games), copy.deepcopy(games)

    class Display:
        def __init__(self, chain):
            assert chain == 2
        def draw_dual_frame(self, left, right):
            frames.append((clock.now, left, right))
        def clear(self):
            pass
        def close(self):
            state["closed"] = True

    class Rink:
        def render(self, path=None, progress=0, goal_flash=False):
            return ("animation", tuple(path[0]), progress, goal_flash) if path else "rink"

    class Odds:
        records = []
        last_error = None
        def refresh_if_due(self, games):
            return False
        def get_for_game(self, g):
            assert g["league"] == "NHL" and g["status"] == "PREGAME"
            odds_lookups.append(g["game_id"])
            return {"ml": {}}

    def fetch_coordinates(game_id):
        coordinate_calls.append(game_id)
        # Simulated feed publishes shot coordinates after the goal card.
        return copy.deepcopy(LOCATIONS if clock.now >= 1020 else {"1676": LOCATIONS["1676"]})

    def fetch_final(game_id):
        final_calls.append(game_id)
        return copy.deepcopy(FINAL_REPORT)

    def fetch_standings():
        standby_calls.append(clock.now)
        return {"MIN": {"games_played": 1, "rank": 1, "regulation_wins": 1,
                        "non_reg_wins": 0, "losses": 0, "non_reg_losses": 0}}

    def landing_get(url, **kwargs):
        state["star_calls"] += 1
        return SimpleNamespace(raise_for_status=lambda: None, status_code=200,
            json=lambda: {"gameState": "FINAL", "summary": {"threeStars": STARS if clock.now >= 1010 else STARS[:1]}})

    for mod in (coordinate_module, final_module, controller):
        monkeypatch.setattr(mod, "ThreadPoolExecutor", lambda **kw: ManualExecutor(clock))
    coordinate_cache = coordinate_module.PWHLMorningCoordinateCache(fetcher=fetch_coordinates, clock=clock.monotonic)
    final_cache = final_module.PWHLFinalGoalCache(fetcher=fetch_final, clock=clock.monotonic)
    standings = PWHLStandingsSnapshot(fetcher=fetch_standings, clock=clock.monotonic)
    tracker = ThreeStarsTracker(tmp_path / "three_stars.csv", poll_seconds=10,
                                http_get=landing_get, monotonic=clock.monotonic)
    for name, value in {
        "time": clock, "PiLEDDisplay": Display, "LEDRinkRenderer": Rink,
        "OddsSnapshot": Odds, "get_display_mode": lambda: mode,
        "get_games_with_fetch_status": fetch,
        "PWHLMorningCoordinateCache": lambda: coordinate_cache,
        "PWHLFinalGoalCache": lambda: final_cache,
        "PWHLStandingsSnapshot": lambda: standings,
        "ThreeStarsTracker": lambda **kw: tracker,
        "render_game": lambda g: ("game", g["status"]),
        "render_final": lambda g, scorer=None: ("final", g["status"], scorer.get("goal_id") if scorer else None),
        "render_goal_spotlight": lambda g, scorer: ("card", scorer["goal_id"]),
        "render_odds": lambda *a: "odds", "render_odds_unavailable": lambda: "odds unavailable",
        "render_pwhl_standings": lambda g, teams: ("standings", len(teams)),
        "render_three_stars": lambda data: ("stars", len(data)),
        "render_no_games": lambda: "no games",
    }.items():
        monkeypatch.setattr(controller, name, value)
    return SimpleNamespace(clock=clock, frames=frames, fetches=fetches, tracker=tracker,
                           odds=odds_lookups, finals=final_calls, coords=coordinate_calls,
                           standings=standby_calls, state=state)


def run_controller(h, capsys):
    controller.main()
    output = capsys.readouterr().out
    assert "Data refresh error:" not in output, output
    assert "Odds refresh error:" not in output, output
    assert h.state["closed"]
    assert all(ex.closed for ex in h.clock.executors)
    assert len(h.frames) == 300


def animated(h, x, minimum_time=0, left=None):
    return any(t >= minimum_time and isinstance(r, tuple) and r[0] == "animation"
               and abs(r[1][0] - x) < .01 and 0 < r[2] < 1
               and (left is None or l == left) for t, l, r in h.frames)


def test_pwhl_live_to_final(monkeypatch, tmp_path, capsys):
    def scenario(t):
        return [game(latest=G1)] if t < 1020 else ([game(latest=G2)] if t < 1040 else [game(status="FINAL")])
    h = set_up_controller(monkeypatch, tmp_path, scenario)
    run_controller(h, capsys)
    assert any(t < 1004 and r == ("card", 1676) for t, l, r in h.frames)
    assert animated(h, 24.24, 1004)
    assert animated(h, -82.12, 1024)
    assert animated(h, 26.12, 1044, ("game", "FINAL"))
    assert len(h.coords) >= 2 and len(h.finals) == 1 and not h.odds


def test_pwhl_cold_final(monkeypatch, tmp_path, capsys):
    h = set_up_controller(monkeypatch, tmp_path, lambda t: [game(status="FINAL")])
    run_controller(h, capsys)
    assert any(t < 1004 and r == "rink" for t, l, r in h.frames)
    assert animated(h, 26.12, 1004, ("game", "FINAL"))
    assert len(h.finals) == 1 and not h.coords


def test_pwhl_morning(monkeypatch, tmp_path, capsys):
    h = set_up_controller(monkeypatch, tmp_path,
                          lambda t: [game(status="FINAL", goals=[G1, G2, G3])],
                          mode="MORNING_RESULTS")
    # For a completed morning game the feed already contains all goals.
    # Use the real cache with a complete historical feed instead of the
    # simulated live feed that withholds the second goal until 1020.
    cache = coordinate_module.PWHLMorningCoordinateCache(
        fetcher=lambda _: copy.deepcopy(LOCATIONS), clock=h.clock.monotonic)
    old_factory = controller.PWHLMorningCoordinateCache
    old_factory().close()
    monkeypatch.setattr(controller, "PWHLMorningCoordinateCache", lambda: cache)
    run_controller(h, capsys)
    for g, x in ((G1, 24.24), (G2, -82.12), (G3, 26.12)):
        assert animated(h, x, left=("final", "FINAL", g["goal_id"]))
    assert not h.finals and not h.odds and not h.standings


def test_nhl_pregame_live_and_final(monkeypatch, tmp_path, capsys):
    g1, g2 = dict(LOCATIONS["1676"], team="PHI"), dict(LOCATIONS["1677"], team="TBL")
    def scenario(t):
        if t < 1010: return [game("NHL", "PREGAME")]
        if t < 1030: return [game("NHL", "LIVE", g1)]
        if t < 1050: return [game("NHL", "LIVE", g2)]
        return [game("NHL", "FINAL")]
    h = set_up_controller(monkeypatch, tmp_path, scenario)
    run_controller(h, capsys)
    assert any(l == ("game", "PREGAME") and r == "odds" for t, l, r in h.frames)
    assert animated(h, 24.24) and animated(h, -82.12)
    assert any(l == ("final", "POSTGAME", None) and r == ("stars", 3) for t,l,r in h.frames)
    assert h.odds and not h.finals and not h.coords
    assert h.tracker.records[2026999001]["displayed"]


def test_nhl_three_stars_polling_and_display_ack(monkeypatch, tmp_path, capsys):
    h = set_up_controller(monkeypatch, tmp_path, lambda t: [game("NHL", "FINAL")])
    run_controller(h, capsys)
    assert any(t < 1010 and l == ("final", "POSTGAME", None) and r == "rink" for t,l,r in h.frames)
    assert any(t >= 1010 and r == ("stars", 3) for t,l,r in h.frames)
    record = h.tracker.records[2026999001]
    assert record["ready"] and record["displayed"]
    assert h.state["star_calls"] == 2 and not h.finals
    log = (tmp_path / "three_stars.csv").read_text()
    assert log.index("final_observed") < log.index("stars_available") < log.index("first_frame_sent")
    # The raw schedule cache must never be contaminated by POSTGAME projections.
    assert all(g["status"] == "FINAL" for snapshot in h.fetches for g in snapshot)


def test_pwhl_pregame_background_standings(monkeypatch, tmp_path, capsys):
    h = set_up_controller(monkeypatch, tmp_path, lambda t: [game(status="PREGAME")])
    run_controller(h, capsys)
    assert any(r == ("standings", 0) for t,l,r in h.frames)
    assert any(r == ("standings", 1) for t,l,r in h.frames)
    assert len(h.standings) == 1 and not h.odds and not h.coords and not h.finals


def test_coordinate_cache_pending_race(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(coordinate_module, "ThreadPoolExecutor", lambda **kw: ManualExecutor(clock))
    calls = []
    def fetch(gid):
        calls.append(gid)
        return {"1676": LOCATIONS["1676"]} if len(calls) == 1 else LOCATIONS
    cache = coordinate_module.PWHLMorningCoordinateCache(fetcher=fetch, clock=clock.monotonic)
    try:
        cache.tick([game(latest=G1)])
        cache.tick([game(latest=G2)])
        assert cache.pending_count == 1
        clock.now += 4
        clock.executors[0].run_due()
        cache.tick([game(latest=G2)])
        assert cache.pending_count == 1
        clock.now += 4
        clock.executors[0].run_due()
        cache.tick([game(latest=G2)])
        assert cache.pending_count == 0 and len(calls) == 2
        assert cache.enrich(353, G2)["x"] == -82.12
        assert cache.enrich(353, G1)["x"] == 24.24
        assert "x" not in cache.enrich(353, dict(G2, team="MIN"))
        cache.tick([game(latest=G2)])
        assert len(clock.executors[0].calls) == 2
    finally:
        cache.close()


@pytest.mark.parametrize("num_goals,shootout,accepted", [(3,0,True),(2,0,False),(2,12,True),(1,12,False)])
def test_final_goal_cache_coverage(monkeypatch, num_goals, shootout, accepted):
    clock = Clock()
    monkeypatch.setattr(final_module, "ThreadPoolExecutor", lambda **kw: ManualExecutor(clock))
    report = dict(goals=FINAL_REPORT["goals"][:num_goals], shootout_events=shootout)
    cache = final_module.PWHLFinalGoalCache(fetcher=lambda _: report, clock=clock.monotonic)
    try:
        fixture = [game(status="FINAL")]
        cache.tick(fixture)
        clock.now += 4
        clock.executors[0].run_due()
        cache.tick(fixture)
        assert (cache.get_latest_goal(353) is not None) == accepted
        assert ("353" in cache.last_errors) != accepted
        assert cache.pending_count == 0
        if accepted:
            original = cache.get_latest_goal(353)
            original["scorer"] = "modified"
            assert cache.get_latest_goal(353)["scorer"] != "modified"
    finally:
        cache.close()


def test_feed_parsing_and_missing_coordinates():
    import json
    event = {"event": "goal", "details": {"game_goal_id": 1676,
        "scoredBy": {"firstName": "Test", "lastName": "Player"}, "assists": [],
        "period": {"longName": "1st"}, "time": "10:35",
        "team": {"abbreviation": "VEG"}, "xLocation": 528, "yLocation": 118}}
    events = coordinate_feed.decode_events("callback("+json.dumps([event])+ ");")
    recovered = postgame_feed.extract_game_goals(events)[0]
    assert recovered["team"] == "VGS"
    assert recovered["x"] == pytest.approx(24.235294)
    missing = copy.deepcopy(event); missing["details"]["xLocation"] = None
    result = postgame_feed.extract_game_goals([missing])[0]
    assert result["scorer"] == "Test Player" and "x" not in result


def test_standings_cache_and_rendering():
    clock = Clock(); calls = []
    def fetch():
        calls.append(True)
        if len(calls) > 1: raise ConnectionError("fixture outage")
        return {"VGS": {"regulation_wins": 2, "non_reg_wins": 1, "losses": 1,
                        "non_reg_losses": 2, "games_played": 6, "rank": 1}}
    snapshot = PWHLStandingsSnapshot(fetcher=fetch, clock=clock.monotonic)
    assert snapshot.refresh_if_due()
    assert not snapshot.refresh_if_due()
    frame = render_pwhl_standings(dict(away="VEG", home="MIN"), snapshot.get_standings())
    assert len(frame) == 32 and all(len(row) == 64 for row in frame)
    assert renderer.get_team_color("VEG", "PWHL") in [pixel for row in frame for pixel in row]
    assert renderer.get_team_color("VEG", "PWHL") == renderer.get_team_color("VGS", "PWHL")
    assert renderer.get_team_color("MIN", "PWHL") != renderer.get_team_color("MIN", "NHL")
    clock.now += 1800
    assert not snapshot.refresh_if_due() and snapshot.get_standings()["VGS"]["rank"] == 1
    assert not snapshot.refresh_if_due() and len(calls) == 2


def test_three_stars_renderer_save_percentage_and_name_fit(monkeypatch):
    calls = []
    monkeypatch.setattr(renderer, "draw_text", lambda frame,x,y,text,color,font=renderer.FONT_5X7,*a,**kw: calls.append((x,y,text,font)))
    goalie = {"name": {"default": "A. Long Goaltender"}, "position": "G", "saves": 36, "shotsAgainst": 38, "teamAbbrev": "PHI"}
    frame = renderer.render_three_stars([goalie, *STARS[:2]])
    assert len(frame) == 32 and all(len(row) == 64 for row in frame)
    assert any(text == ".947" for _,_,text,_ in calls)
    assert all(0 <= x and x + renderer.text_width(text, font) <= 64 for x,y,text,font in calls if text)
    assert full_three_stars({"summary": {"threeStars": STARS[:1]}}) == []


@pytest.mark.parametrize("duplicates", [False, True])
def test_final_validation_survives_schedule_disappearance(monkeypatch, duplicates):
    clock = Clock()
    monkeypatch.setattr(final_module, "ThreadPoolExecutor", lambda **kw: ManualExecutor(clock))
    incomplete = FINAL_REPORT["goals"][:2]
    if duplicates:
        incomplete = incomplete + incomplete[:1]
    cache = final_module.PWHLFinalGoalCache(
        fetcher=lambda _: dict(goals=incomplete, shootout_events=0), clock=clock.monotonic)
    try:
        cache.tick([game(status="FINAL")])
        clock.now += 4
        clock.executors[0].run_due()
        cache.tick([])
        assert cache.get_latest_goal(353) is None and "353" in cache.last_errors
    finally:
        cache.close()


def test_real_coordinate_worker_handles_pending_goal():
    # Use a real worker thread with a bounded synchronization event. No HTTP.
    import threading
    import time
    release, started = threading.Event(), threading.Event()
    calls = []
    def fetch(game_id):
        calls.append(game_id)
        if len(calls) == 1:
            started.set()
            assert release.wait(3)
            return {"1676": LOCATIONS["1676"]}
        return LOCATIONS
    cache = coordinate_module.PWHLMorningCoordinateCache(fetcher=fetch)
    try:
        cache.tick([game(latest=G1)])
        assert started.wait(3)
        cache.tick([game(latest=G2)])
        assert cache.pending_count == 1
        release.set()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            cache.tick([game(latest=G2)])
            if not cache.pending_count and "x" in cache.enrich(353, G2):
                break
            time.sleep(.005)
        assert cache.pending_count == 0 and len(calls) == 2
        assert cache.enrich(353, G2)["x"] == -82.12
        assert cache.enrich(353, G1)["x"] == 24.24
    finally:
        release.set()
        cache.close()


def test_standings_feed_conference_rows(monkeypatch):
    import json
    from urllib.parse import parse_qs, urlsplit
    from http_config import CA_BUNDLE
    rows = [{"name": "Eastern Conference"},
            {"team_code": "BOS", "games_played": "1", "rank": "1", "regulation_wins": "1"},
            {"name": "Western Conference"},
            {"team_code": "VGS", "games_played": "0", "rank": "1"}]
    def get(url, timeout, verify):
        query = parse_qs(urlsplit(url).query)
        assert query["view"] == ["statviewtype"] and query["season_id"] == ["11"]
        assert verify == CA_BUNDLE
        return SimpleNamespace(raise_for_status=lambda: None,
                               text="callback(" + json.dumps({"SiteKit": {"Standings": rows}}) + ");")
    monkeypatch.setattr(standings_feed.requests, "get", get)
    teams = standings_feed.get_pwhl_standings()
    assert set(teams) == {"BOS", "VGS"}
    assert teams["BOS"]["conference"] == "Eastern Conference" and teams["BOS"]["rank"] == 1
    assert teams["VGS"]["conference"] == "Western Conference" and teams["VGS"]["rank"] is None
