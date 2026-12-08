"""Asynchronous recovery of final PWHL game goals."""

import copy
import time
from concurrent.futures import ThreadPoolExecutor

from pwhl_postgame_goals import (
    fetch_game_report,
    latest_goal,
)


class PWHLFinalGoalCache:
    def __init__(
        self,
        fetcher=None,
        clock=None,
        retry_seconds=300,
    ):
        self._fetcher = (
            fetcher if fetcher is not None
            else fetch_game_report
        )
        self._clock = (
            clock if clock is not None
            else time.monotonic
        )
        self._retry_seconds = retry_seconds

        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="pwhl-final-goals",
        )

        self._pending = {}
        self._goals = {}
        self._completed = set()
        self._next_attempt = {}
        self.last_errors = {}
        self._closed = False

    @property
    def pending_count(self):
        return len(self._pending)

    def tick(self, games):
        """Collect and schedule requests without blocking."""
        if self._closed:
            return

        final_games = {}

        for game in games:
            if not isinstance(game, dict):
                continue

            if game.get("league") != "PWHL":
                continue

            if game.get("status") != "FINAL":
                continue

            game_id = game.get("game_id")

            if game_id is None:
                continue

            final_games[str(game_id)] = game

        now = self._clock()

        # Harvest completed background requests.
        for game_id, (future, requested_game) in list(self._pending.items()):
            if not future.done():
                continue

            del self._pending[game_id]

            try:
                result = future.result()

                if isinstance(result, dict):
                    goals = result.get("goals")
                    shootout_events = result.get(
                        "shootout_events"
                    )

                    if (
                        type(shootout_events) is not int
                        or shootout_events < 0
                    ):
                        raise ValueError(
                            "Invalid shootout event count"
                        )

                    has_shootout = shootout_events > 0

                else:
                    # Support existing list-based test fixtures.
                    goals = result
                    has_shootout = False

                if not isinstance(goals, list):
                    raise ValueError(
                        "Invalid final-goal response"
                    )

                if any(
                    not isinstance(goal, dict)
                    or goal.get("goal_id") is None
                    or not goal.get("scorer")
                    for goal in goals
                ):
                    raise ValueError(
                        "Malformed final-goal records"
                    )

                # Even if the schedule rotates away before the worker returns,
                # validate against the final score captured at submission.
                if len({str(goal["goal_id"]) for goal in goals}) != len(goals):
                    raise ValueError("Duplicate final-goal records")

                game = final_games.get(game_id, requested_game)

                if game:
                    try:
                        total_score = (
                            int(game.get("away_score") or 0)
                            + int(game.get("home_score") or 0)
                        )
                    except (TypeError, ValueError):
                        total_score = 0

                    # Do not permanently accept an incomplete
                    # goal list as the final result.
                    # Shootout wins may add one awarded
                    # goal to the final scoreboard.
                    required_goals = max(
                        0,
                        total_score - (
                            1 if has_shootout else 0
                        ),
                    )

                    if len(goals) < required_goals:
                        raise ValueError(
                            f"Incomplete final goal feed: "
                            f"{len(goals)}/{required_goals}"
                        )

                self._goals[game_id] = copy.deepcopy(goals)
                self._completed.add(game_id)
                self.last_errors.pop(game_id, None)

                print(
                    f"PWHL final goals recovered: "
                    f"game={game_id} count={len(goals)}"
                )

            except Exception as exc:
                self.last_errors[game_id] = str(exc)
                self._next_attempt[game_id] = (
                    now + self._retry_seconds
                )

                print(
                    f"PWHL final recovery failed: "
                    f"game={game_id}: {exc}"
                )

        # Submit only unresolved final games.
        for game_id in final_games:
            if game_id in self._completed:
                continue

            if game_id in self._pending:
                continue

            if now < self._next_attempt.get(game_id, 0):
                continue

            self._pending[game_id] = (
                self._executor.submit(self._fetcher, game_id),
                dict(final_games[game_id]),
            )

    def get_latest_goal(self, game_id):
        """Return recovered latest goal without HTTP."""
        if game_id is None:
            return None

        goals = self._goals.get(str(game_id), [])

        return copy.deepcopy(latest_goal(goals))

    def close(self):
        if self._closed:
            return

        self._closed = True
        self._executor.shutdown(
            wait=False,
            cancel_futures=True,
        )
