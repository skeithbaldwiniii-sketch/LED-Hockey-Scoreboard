# ============================================================
# led_hockey.py
#
# Physical Raspberry Pi hockey scoreboard.
#
# Data:
#     led_data.py
#
# Scheduling:
#     scheduler.py
#
# Rendering:
#     scoreboard_renderer.py
#
# Hardware:
#     led_pi.py
#
# Display:
#     64x32 HUB75 RGB LED matrix
# ============================================================

import time
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from three_stars_tracker import ThreeStarsTracker

from led_data import get_games_with_fetch_status
from http_config import CA_BUNDLE

from scheduler import get_display_mode

from odds_provider import OddsSnapshot
from pwhl_game_coordinate_cache import PWHLMorningCoordinateCache
from pwhl_final_goal_cache import PWHLFinalGoalCache
from pwhl_standings_cache import PWHLStandingsSnapshot
from pwhl_standings_renderer import render_pwhl_standings
from odds_renderer import (
    render_odds,
    render_odds_unavailable,
)

from scoreboard_renderer import (
    render_game,
    render_goal,
    render_goal_spotlight,
    render_no_games,
    render_final,
    render_three_stars,
)

from led_pi import PiLEDDisplay
from led_rink_renderer import LEDRinkRenderer


# ============================================================
# SETTINGS
# ============================================================

DATA_REFRESH_SECONDS = 10
CAROUSEL_SECONDS = 8
MORNING_SCORER_SECONDS = 3
GOAL_ALERT_SECONDS = 8


# ============================================================
# MAIN
# ============================================================

def build_goal_animation_path(goal):
    """Build an approximate shot-to-net path from reported event coordinates."""
    if not isinstance(goal, dict):
        return None

    x = goal.get("x")
    y = goal.get("y")

    if x is None or y is None:
        return None

    try:
        x = float(x)
        y = float(y)
    except (TypeError, ValueError):
        return None

    # Reject coordinates outside a plausible NHL rink coordinate range.
    if not (-100 <= x <= 100 and -42 <= y <= 42):
        return None

    # NHL rink coordinates use opposite x signs for the two ends.
    net_x = 89 if x >= 0 else -89

    return [(x, y), (net_x, 0.0)]


def main():

    print("=" * 60)
    print("HOCKEY LED SCOREBOARD")
    print("=" * 60)

    print()
    print("Initializing LED display...")

    display = PiLEDDisplay(chain=2)
    rink_renderer = LEDRinkRenderer()
    idle_rink_frame = rink_renderer.render()

    print("LED display initialized.")
    print()
    print("Starting hockey scoreboard...")
    print()

    games = []
    schedule_games = []
    three_stars_tracker = ThreeStarsTracker(
        log_path=Path(__file__).resolve().parent
        / "diagnostics" / "three_stars_controller.csv",
    )
    postgame_games = three_stars_tracker.records
    current_index = 0

    last_data_refresh = 0
    last_carousel_change = time.monotonic()

    odds_snapshot = OddsSnapshot()
    pwhl_coordinate_cache = PWHLMorningCoordinateCache()
    pwhl_final_cache = PWHLFinalGoalCache()

    # Separate, nonblocking PWHL standings worker.
    pwhl_snapshot = PWHLStandingsSnapshot()
    pwhl_executor = ThreadPoolExecutor(
        max_workers=1,
        thread_name_prefix="pwhl-standings",
    )
    pwhl_future = None
    pwhl_next_submit_at = 0.0

    # Morning-results scorer carousel.
    morning_scorer_index = 0
    morning_game_id = None
    last_morning_change = time.monotonic()

    goal_alert = None
    goal_alert_until = 0

    goal_animation_path = None
    goal_animation_started = 0.0
    GOAL_PUCK_TRAVEL_SECONDS = 1.4

    # Right-panel goal spotlight state.
    spotlight_key = None
    spotlight_phase = "CARD_INITIAL"
    spotlight_phase_started = time.monotonic()
    SPOTLIGHT_CARD_SECONDS = 2.5
    morning_animation_key = None
    morning_animation_started = 0.0

    # Remember the most recent goal we've already displayed.
    known_goals = {}

    # Track the currently active scheduler mode.
    previous_mode = None

    try:

        while True:

            now = time.monotonic()

            # ====================================================
            # DETERMINE SCHEDULE MODE
            # ====================================================

            mode = get_display_mode()

            # Detect a transition between OFF, MORNING_RESULTS,
            # and LIVE modes.
            if mode != previous_mode:

                print()
                print(
                    f"Schedule mode changed: "
                    f"{previous_mode} -> {mode}"
                )

                # Reset display state when changing modes.
                games = []
                schedule_games = []
                current_index = 0
                last_data_refresh = 0
                last_carousel_change = time.monotonic()

                # Reset morning scorer carousel.
                morning_scorer_index = 0
                morning_game_id = None
                last_morning_change = time.monotonic()

                goal_alert = None
                goal_alert_until = 0

                spotlight_key = None
                spotlight_phase = "CARD_INITIAL"
                spotlight_phase_started = time.monotonic()
                morning_animation_key = None
                morning_animation_started = 0.0

                # Expire prior post-game entries when the display
                # enters OFF mode, preventing yesterday's Three Stars
                # from returning to the next day's live carousel.
                if mode == "OFF" and previous_mode != "OFF":
                    expired_count = len(postgame_games)
                    three_stars_tracker.clear()
                    if expired_count:
                        print(
                            "Cleared retained post-game entries:",
                            expired_count,
                        )

                previous_mode = mode

            # ====================================================
            # OFF MODE
            # ====================================================

            if mode == "OFF":

                display.clear()

                time.sleep(1)

                continue

            # ====================================================
            # REFRESH HOCKEY DATA
            # ====================================================

            if (
                now - last_data_refresh
                >= DATA_REFRESH_SECONDS
            ):

                print(
                    f"Refreshing hockey data "
                    f"({mode})..."
                )

                try:
                    # ------------------------------------------------
                    # Release 2A fetch-status contract
                    #
                    # Keep cached games for a league whose schedule fetch
                    # failed, while keeping fresh_games separate for side
                    # effects such as live goal alerts.
                    # ------------------------------------------------

                    new_games, fresh_games = get_games_with_fetch_status(
                        cached_games=schedule_games,
                        mode=mode,
                    )

                    if new_games is None:
                        new_games = []
                    if fresh_games is None:
                        fresh_games = []

                    # Refresh the NHL odds snapshot at scheduled
                    # checkpoints whenever PREGAME NHL games exist.
                    # This keeps market prices reasonably current
                    # without refreshing on every data cycle.
                    #
                    # Odds failures must never stop the scoreboard.
                    try:
                        odds_refreshed = odds_snapshot.refresh_if_due(
                            games=new_games
                        )

                        print(
                            "ODDS DEBUG:",
                            f"refreshed={odds_refreshed}",
                            f"records={len(odds_snapshot.records)}",
                            f"error={odds_snapshot.last_error!r}",
                        )

                    except Exception as exc:
                        print(
                            "Odds refresh error:",
                            type(exc).__name__
                        )

                    # ------------------------------------------------
                    # PWHL STANDINGS BACKGROUND REFRESH
                    # ------------------------------------------------

                    if pwhl_future is not None and pwhl_future.done():
                        success = False

                        try:
                            success = bool(pwhl_future.result())
                            if success:
                                print(
                                    "PWHL standings refreshed:",
                                    len(pwhl_snapshot.get_standings()),
                                    "teams",
                                )
                            elif pwhl_snapshot.last_error:
                                print(
                                    "PWHL standings refresh failed:",
                                    pwhl_snapshot.last_error,
                                )
                        except Exception as exc:
                            print("PWHL worker error:", exc)
                        finally:
                            pwhl_future = None
                            pwhl_next_submit_at = (
                                time.monotonic()
                                + (1800 if success else 300)
                            )

                    eligible_pwhl = (
                        mode == "LIVE"
                        and any(
                            g.get("league") == "PWHL"
                            and g.get("status") == "PREGAME"
                            for g in new_games
                        )
                    )

                    if (
                        eligible_pwhl
                        and pwhl_future is None
                        and time.monotonic() >= pwhl_next_submit_at
                    ):
                        pwhl_future = pwhl_executor.submit(
                            pwhl_snapshot.refresh_if_due
                        )

                    # =================================================
                    # GOAL DETECTION
                    #
                    # Only active during normal LIVE mode.
                    # =================================================

                    if mode == "LIVE":

                        for game in fresh_games:

                            # FINAL games must not produce new-goal alerts.
                            if game.get("status") != "LIVE":
                                continue

                            game_id = game.get(
                                "game_id"
                            )

                            latest_goal = game.get(
                                "latest_goal"
                            )

                            if not game_id:
                                continue

                            if not latest_goal:
                                continue

                            goal_id = latest_goal.get(
                                "goal_id"
                            )

                            if not goal_id:
                                continue

                            previous_goal = (
                                known_goals.get(
                                    game_id
                                )
                            )

                            # First time seeing a live game:
                            # record the current goal without
                            # announcing it.
                            if previous_goal is None:

                                known_goals[
                                    game_id
                                ] = goal_id

                                continue

                            # A different goal ID means a new goal.
                            if goal_id != previous_goal:

                                print()
                                print(
                                    "!!! GOAL DETECTED !!!"
                                )

                                print(
                                    game.get("league"),
                                    game.get("away"),
                                    game.get("away_score"),
                                    "-",
                                    game.get("home_score"),
                                    game.get("home")
                                )

                                print(
                                    "Scorer:",
                                    latest_goal.get(
                                        "scorer"
                                    )
                                )

                                print()

                                goal_animation_path = (
                                    build_goal_animation_path(latest_goal)
                                )
                                goal_animation_started = time.monotonic()

                                known_goals[
                                    game_id
                                ] = goal_id

                    # ------------------------------------------------
                    # Begin postgame monitoring as soon as a FINAL NHL
                    # game appears, even if it stays in the schedule.
                    # ------------------------------------------------
                    if mode == "LIVE":
                        for completed_game in fresh_games:
                            three_stars_tracker.observe_final(completed_game)

                    # ------------------------------------------------
                    # Detect NHL games that disappeared from the active
                    # game list. Verify them through the Gamecenter
                    # landing endpoint before retaining them as
                    # post-game entries.
                    # ------------------------------------------------

                    if mode == "LIVE" and games:

                        previous_game_ids = {
                            game.get("game_id")
                            for game in games
                            if (
                                game.get("league") == "NHL"
                                and game.get("status") != "POSTGAME"
                            )
                        }

                        new_game_ids = {
                            game.get("game_id")
                            for game in new_games
                            if game.get("league") == "NHL"
                        }

                        disappeared_game_ids = (
                            previous_game_ids - new_game_ids
                        )

                        for game_id in disappeared_game_ids:

                            if game_id in postgame_games:
                                continue

                            try:

                                landing_url = (
                                    "https://api-web.nhle.com/v1/"
                                    f"gamecenter/{game_id}/landing"
                                )

                                landing_response = requests.get(
                                    landing_url,
                                    timeout=10,
                                    verify=CA_BUNDLE,
                                )

                                if landing_response.status_code != 200:
                                    print(
                                        "Post-game lookup failed:",
                                        game_id,
                                        landing_response.status_code,
                                    )
                                    continue

                                landing_data = (
                                    landing_response.json()
                                )

                                game_state = landing_data.get(
                                    "gameState"
                                )

                                if game_state not in {
                                    "OFF",
                                    "FINAL",
                                }:
                                    print(
                                        "Disappeared NHL game is not final:",
                                        game_id,
                                        game_state,
                                    )
                                    continue

                                record = (
                                    three_stars_tracker.observe_disappeared_landing(
                                        game_id, landing_data,
                                    )
                                )
                                if record:
                                    print(
                                        "POST-GAME STORED:", game_id,
                                        game_state,
                                        record["game"].get("away"),
                                        record["game"].get("away_score"),
                                        "-",
                                        record["game"].get("home_score"),
                                        record["game"].get("home"),
                                    )

                            except Exception as exc:

                                print(
                                    "Post-game lookup error:",
                                    game_id,
                                    exc,
                                )

                    if mode == "LIVE":
                        # Bounded retries: at most two landing requests
                        # per refresh, approximately once/minute/game.
                        three_stars_tracker.poll_due()

                    # ------------------------------------------------
                    # Replace current game list.
                    #
                    # Retain completed NHL games that disappeared from
                    # the active feed so they remain in the carousel.
                    # ------------------------------------------------

                    current_game_id = None

                    if games and current_index < len(games):
                        current_game_id = games[
                            current_index
                        ].get("game_id")

                    # Ready/pending postgame state takes precedence over
                    # a FINAL entry still present in the daily schedule.
                    schedule_games = list(new_games)
                    carousel_games = list(new_games)
                    for index, incoming_game in enumerate(new_games):
                        record = (
                            postgame_games.get(incoming_game.get("game_id"))
                            if incoming_game.get("league") == "NHL"
                            and mode == "LIVE"
                            else None
                        )
                        if record and incoming_game.get("status") == "FINAL":
                            carousel_games[index] = record["game"]

                    for postgame in (
                        postgame_games.values() if mode == "LIVE" else ()
                    ):
                        postgame_game = postgame.get("game")

                        if not postgame_game:
                            continue

                        postgame_id = postgame_game.get("game_id")

                        if any(
                            game.get("game_id") == postgame_id
                            for game in carousel_games
                        ):
                            continue

                        carousel_games.append(postgame_game)

                    games = carousel_games

                    # Try to keep the same game on screen after the
                    # refresh. If it disappeared and was retained as a
                    # post-game, this keeps it in place.
                    if current_game_id is not None:
                        for index, game in enumerate(games):
                            if game.get("game_id") == current_game_id:
                                current_index = index
                                break
                        else:
                            current_index = 0
                    elif games:
                        current_index = 0
                    else:
                        current_index = 0

                    # Keep index valid.
                    if games:

                        if current_index >= len(games):

                            current_index = 0

                    else:

                        current_index = 0

                    # ------------------------------------------------
                    # Track the currently displayed morning game.
                    #
                    # If the game changes, restart its scorer carousel
                    # from the first goal.
                    # ------------------------------------------------

                    if mode == "MORNING_RESULTS":

                        if games:
                            current_game_id = games[
                                current_index
                            ].get("game_id")
                        else:
                            current_game_id = None

                        if current_game_id != morning_game_id:

                            morning_game_id = current_game_id
                            morning_scorer_index = 0
                            last_morning_change = (
                                time.monotonic()
                            )

                        # Keep scorer index valid if refreshed goal history shrinks.
                        if games:
                            current_goals = games[current_index].get("goals") or []

                            if morning_scorer_index >= len(current_goals) and morning_scorer_index != 0:
                                morning_scorer_index = 0
                                morning_animation_key = None
                                last_morning_change = time.monotonic()

                    print(
                        f"Games found: {len(games)}"
                    )

                except Exception as exc:

                    print(
                        "Data refresh error:",
                        exc
                    )

                last_data_refresh = now

            # ====================================================
            # PWHL GAME GOAL COORDINATES
            # ====================================================

            if mode in ("MORNING_RESULTS", "LIVE"):
                pwhl_coordinate_cache.tick(games)

                if mode == "LIVE":
                    pwhl_final_cache.tick(games)

            # ====================================================
            # NO GAMES
            # ====================================================

            if not games:

                frame = render_no_games()

                display.draw_dual_frame(frame, idle_rink_frame)

                time.sleep(0.1)

                continue

            # ====================================================
            # CAROUSEL
            # ====================================================

            if mode == "MORNING_RESULTS":

                game = games[current_index]
                goals = game.get("goals") or []

                # ------------------------------------------------
                # Games with goals:
                #
                # Display each scorer for MORNING_SCORER_SECONDS.
                # After the final scorer, move to the next game.
                # ------------------------------------------------

                if goals:

                    if (
                        time.monotonic()
                        - last_morning_change
                        >= max(
                            MORNING_SCORER_SECONDS,
                            GOAL_PUCK_TRAVEL_SECONDS + 0.2,
                        )
                    ):

                        morning_scorer_index += 1

                        # Finished all scorers for this game.
                        if morning_scorer_index >= len(goals):

                            current_index = (
                                current_index + 1
                            ) % len(games)

                            morning_scorer_index = 0

                            if games:
                                morning_game_id = games[
                                    current_index
                                ].get("game_id")
                            else:
                                morning_game_id = None

                        last_morning_change = (
                            time.monotonic()
                        )

                # ------------------------------------------------
                # Shutouts / 0-0 games:
                #
                # No scorers to display, so use the normal
                # five-second game carousel.
                # ------------------------------------------------

                else:

                    if (
                        time.monotonic()
                        - last_morning_change
                        >= CAROUSEL_SECONDS
                    ):

                        current_index = (
                            current_index + 1
                        ) % len(games)

                        morning_scorer_index = 0

                        if games:
                            morning_game_id = games[
                                current_index
                            ].get("game_id")
                        else:
                            morning_game_id = None

                        last_morning_change = (
                            time.monotonic()
                        )

            else:

                # ------------------------------------------------
                # Normal LIVE carousel.
                #
                # This preserves the existing live behavior.
                # ------------------------------------------------

                if (
                    time.monotonic()
                    - last_carousel_change
                    >= CAROUSEL_SECONDS
                ):

                    current_index = (
                        current_index + 1
                    ) % len(games)

                    last_carousel_change = (
                        time.monotonic()
                    )

            # ====================================================
            # RENDER CURRENT GAME
            # ====================================================

            game = games[current_index]

            if mode == "MORNING_RESULTS":

                goals = game.get("goals") or []

                if goals:

                    scorer = goals[
                        morning_scorer_index
                    ]

                    frame = render_final(
                        game,
                        scorer
                    )

                else:

                    frame = render_final(
                        game
                    )

            elif game.get("status") == "POSTGAME":

                frame = render_final(
                    game
                )

            else:

                frame = render_game(
                    game
                )

            rink_frame = idle_rink_frame

            # ------------------------------------------------
            # POST-GAME THREE STARS
            #
            # Completed NHL games remain in the carousel.
            # The left panel uses the existing final layout.
            # The right panel shows the game's Three Stars.
            # ------------------------------------------------
            if game.get("status") == "POSTGAME":

                postgame = postgame_games.get(
                    game.get("game_id")
                )

                if postgame:
                    if postgame.get("ready"):
                        rink_frame = render_three_stars(
                            postgame["stars"]
                        )

            # ------------------------------------------------
            # PREGAME ODDS
            #
            # Keep the existing matchup rendering on the left.
            # Replace the right-panel rink with the validated
            # daily odds snapshot for pregame NHL games.
            #
            # If the odds do not match the exact game identity
            # and start time, show ODDS UNAVAILABLE.
            # ------------------------------------------------
            if (
                mode != "MORNING_RESULTS"
                and game.get("league") == "PWHL"
                and game.get("status") == "PREGAME"
            ):
                rink_frame = render_pwhl_standings(
                    game, pwhl_snapshot.get_standings(),
                )

            if (
                mode != "MORNING_RESULTS"
                and game.get("league") == "NHL"
                and game.get("status") == "PREGAME"
            ):
                odds = odds_snapshot.get_for_game(game)

                if odds:
                    rink_frame = render_odds(
                        game,
                        odds,
                    )
                else:
                    rink_frame = render_odds_unavailable()

            # Morning results: animate the goal belonging to the scorer
            # currently displayed on the left panel.
            if (
                mode == "MORNING_RESULTS"
                and game.get("status") != "POSTGAME"
            ):
                goals = game.get("goals") or []

                if goals:
                    scorer = goals[morning_scorer_index]

                    if game.get("league") == "PWHL":
                        scorer = pwhl_coordinate_cache.enrich(
                            game.get("game_id"),
                            scorer,
                        )

                    path = build_goal_animation_path(scorer)

                    scorer_key = (
                        game.get("league"),
                        game.get("game_id"),
                        scorer.get("goal_id"),
                        morning_scorer_index,
                        scorer.get("scorer"),
                        (
                            bool(path)
                            if game.get("league") == "PWHL"
                            else None
                        ),
                    )

                    if scorer_key != morning_animation_key:
                        morning_animation_key = scorer_key
                        morning_animation_started = time.monotonic()
                        last_morning_change = morning_animation_started

                    elapsed = (
                        time.monotonic() - morning_animation_started
                    )

                    # Animate only when real, usable coordinates exist.
                    # After the puck reaches the net, hold the scoring flash
                    # until this scorer's display interval ends.
                    if path:
                        progress = min(
                            1.0,
                            elapsed / GOAL_PUCK_TRAVEL_SECONDS,
                        )
                        rink_frame = rink_renderer.render(
                            path=path,
                            progress=progress,
                            goal_flash=(
                                elapsed >= GOAL_PUCK_TRAVEL_SECONDS
                            ),
                        )
                else:
                    morning_animation_key = (
                        game.get("league"),
                        game.get("game_id"),
                        None,
                    )

            elif (
                game.get("status") != "PREGAME"
                and game.get("status") != "POSTGAME"
            ):
                latest_goal = game.get("latest_goal")

                if game.get("league") == "PWHL":

                    if game.get("status") == "FINAL":
                        recovered = pwhl_final_cache.get_latest_goal(
                            game.get("game_id")
                        )
                        if recovered:
                            latest_goal = recovered

                    if latest_goal:
                        latest_goal = pwhl_coordinate_cache.enrich(
                            game.get("game_id"),
                            latest_goal,
                        )

                if latest_goal:
                    candidate_path = build_goal_animation_path(
                        latest_goal
                    )

                    goal_key = (
                        game.get("league"),
                        game.get("game_id"),
                        latest_goal.get("goal_id"),
                    )

                    # Restart a PWHL spotlight when its delayed
                    # shot coordinates become available.
                    if game.get("league") == "PWHL":
                        goal_key += (
                            tuple(candidate_path[0])
                            if candidate_path else None,
                        )

                    if goal_key != spotlight_key:
                        spotlight_key = goal_key
                        spotlight_phase = "CARD_INITIAL"
                        spotlight_phase_started = time.monotonic()
                        goal_animation_path = candidate_path

                    elapsed = time.monotonic() - spotlight_phase_started

                    if (
                        spotlight_phase == "CARD_INITIAL"
                        and elapsed >= SPOTLIGHT_CARD_SECONDS
                    ):
                        spotlight_phase = "ANIMATION"
                        spotlight_phase_started = time.monotonic()
                        elapsed = 0.0

                    if spotlight_phase == "ANIMATION":
                        elapsed = time.monotonic() - spotlight_phase_started

                        if goal_animation_path:
                            progress = min(
                                1.0,
                                elapsed / GOAL_PUCK_TRAVEL_SECONDS,
                            )
                            rink_frame = rink_renderer.render(
                                path=goal_animation_path,
                                progress=progress,
                                goal_flash=(
                                    elapsed >= GOAL_PUCK_TRAVEL_SECONDS
                                ),
                            )

                        if elapsed >= GOAL_PUCK_TRAVEL_SECONDS:
                            spotlight_phase = "CARD_FINAL"
                            spotlight_phase_started = time.monotonic()
                            rink_frame = render_goal_spotlight(
                                game, latest_goal
                            )
                    else:
                        rink_frame = render_goal_spotlight(game, latest_goal)
                else:
                    # A game without a goal has no goal spotlight.
                    new_key = (
                        game.get("league"),
                        game.get("game_id"),
                        None,
                    )
                    if new_key != spotlight_key:
                        spotlight_key = new_key
                        spotlight_phase = "CARD_INITIAL"
                        spotlight_phase_started = time.monotonic()
                    rink_frame = idle_rink_frame

            display.draw_dual_frame(frame, rink_frame)
            if mode == "LIVE" and game.get("status") == "POSTGAME":
                # Only record presentation after the physical draw returns.
                three_stars_tracker.record_displayed(game.get("game_id"))

            # Small delay prevents the loop
            # from hammering the CPU.
            time.sleep(0.05)

    except KeyboardInterrupt:

        print()
        print("Stopping scoreboard...")

    finally:

        pwhl_final_cache.close()
        pwhl_coordinate_cache.close()

        pwhl_executor.shutdown(
            wait=False,
            cancel_futures=True,
        )
        display.close()

        print("LED display cleared.")
        print("Goodbye.")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
