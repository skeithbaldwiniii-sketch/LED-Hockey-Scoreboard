"""Nonblocking per-game PWHL live and morning goal coordinates."""

import math
import time
from concurrent.futures import ThreadPoolExecutor

from pwhl_goal_coordinates import enrich_goal, fetch_goal_locations


class PWHLMorningCoordinateCache:
    def __init__(self, fetcher=None, clock=None, retry_seconds=300):
        self._fetcher = fetcher if fetcher is not None else fetch_goal_locations
        self._clock = clock if clock is not None else time.monotonic
        self._retry_seconds = retry_seconds

        self._executor = ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix="pwhl-goal-locations",
        )

        self._pending = {}
        self._locations = {}
        self._next_attempt = {}
        self.last_errors = {}
        self._closed = False
        self._observed_goal_ids = {}
        self._new_goal_during_pending = set()

    @property
    def pending_count(self):
        return len(self._pending)

    def tick(self, games):
        """Harvest completed requests and schedule missing games. Never wait."""
        if self._closed:
            return

        goals_by_game = {}

        for game in games:
            if not isinstance(game, dict) or game.get("league") != "PWHL":
                continue

            game_id = game.get("game_id")
            goals = game.get("goals") or []
            goals = list(goals) if isinstance(goals, list) else []

            latest_goal = game.get("latest_goal")
            if isinstance(latest_goal, dict):
                goals.append(latest_goal)

            if game_id is None or not isinstance(goals, list):
                continue

            valid = [
                goal for goal in goals
                if isinstance(goal, dict)
                and goal.get("goal_id") is not None
            ]

            if valid:
                goals_by_game[str(game_id)] = valid

        now = self._clock()
        newly_observed_games = set()

        for game_id, goals in goals_by_game.items():
            current_ids = {
                str(goal["goal_id"]) for goal in goals
            }
            observed = self._observed_goal_ids.setdefault(
                game_id, set()
            )

            if not current_ids.issubset(observed):
                newly_observed_games.add(game_id)
                observed.update(current_ids)

        # Remember new goals seen while an older request is running.
        for game_id in newly_observed_games:
            if game_id in self._pending:
                self._new_goal_during_pending.add(game_id)

        harvest_succeeded = set()

        # Collect completed requests without blocking.
        for game_id, future in list(self._pending.items()):
            if not future.done():
                continue

            del self._pending[game_id]

            try:
                fetched = future.result()

                if not isinstance(fetched, dict):
                    raise ValueError(
                        "Invalid PWHL goal-coordinate response"
                    )

                clean = {}

                for key, value in fetched.items():
                    if not isinstance(value, dict):
                        continue

                    try:
                        x = float(value["x"])
                        y = float(value["y"])
                    except (KeyError, TypeError, ValueError):
                        continue

                    if not (
                        math.isfinite(x)
                        and math.isfinite(y)
                        and -100 <= x <= 100
                        and -42 <= y <= 42
                    ):
                        continue

                    clean[str(key)] = {
                        **value,
                        "x": x,
                        "y": y,
                    }

                if not clean:
                    raise ValueError(
                        "No valid PWHL goal coordinates returned"
                    )

                merged = self._locations.setdefault(game_id, {})
                merged.update(clean)
                harvest_succeeded.add(game_id)

                expected = goals_by_game.get(game_id, [])

                matched = sum(
                    "x" in enrich_goal(goal, merged)
                    and "y" in enrich_goal(goal, merged)
                    for goal in expected
                )

                print(
                    f"PWHL goal coordinates: game={game_id} "
                    f"matched={matched}/{len(expected)}"
                )

                if expected and matched == len(expected):
                    # Completed game: no further requests needed.
                    self._next_attempt[game_id] = float("inf")
                    self.last_errors.pop(game_id, None)
                else:
                    # Retain partial matches and retry later.
                    self._next_attempt[game_id] = (
                        now + self._retry_seconds
                    )
                    self.last_errors[game_id] = (
                        "Incomplete goal-location match"
                    )

            except Exception as exc:
                self._next_attempt[game_id] = (
                    now + self._retry_seconds
                )
                self.last_errors[game_id] = str(exc)

                print(
                    f"PWHL goal coordinates failed: "
                    f"game={game_id}: {exc}"
                )

        # An older successful response might not contain a goal
        # scored while that request was pending. Allow one
        # immediate follow-up; subsequent incomplete responses
        # still use the normal retry interval.
        for game_id in tuple(self._new_goal_during_pending):
            if game_id in self._pending:
                continue

            self._new_goal_during_pending.discard(game_id)

            if game_id not in harvest_succeeded:
                continue

            expected = goals_by_game.get(game_id, [])
            existing = self._locations.get(game_id, {})

            if any(
                "x" not in enrich_goal(goal, existing)
                for goal in expected
            ):
                self._next_attempt.pop(game_id, None)

        # A new goal overrides a prior completed-game marker.
        # Apply this after harvesting any older in-flight request.
        for game_id in newly_observed_games:
            if game_id not in self._pending:
                self._next_attempt.pop(game_id, None)

        # Submit only games that still need coordinates.
        for game_id, goals in goals_by_game.items():
            if game_id in self._pending:
                continue

            existing = self._locations.get(game_id, {})

            if all(
                "x" in enrich_goal(goal, existing)
                and "y" in enrich_goal(goal, existing)
                for goal in goals
            ):
                continue

            if now < self._next_attempt.get(game_id, 0):
                continue

            self._pending[game_id] = self._executor.submit(
                self._fetcher,
                game_id,
            )

    def enrich(self, game_id, goal):
        """Read cached coordinates only; never perform HTTP."""
        return enrich_goal(
            goal,
            self._locations.get(str(game_id), {}),
        )

    def close(self):
        if not self._closed:
            self._closed = True
            self._executor.shutdown(
                wait=False,
                cancel_futures=True,
            )
