"""
Cached PWHL standings snapshot.

No background threads or automatic polling.
The controller explicitly requests refreshes when needed.
"""

import copy
import time

from pwhl_standings import get_pwhl_standings


class PWHLStandingsSnapshot:

    def __init__(
        self,
        fetcher=None,
        clock=None,
        refresh_seconds=1800,
        retry_seconds=300,
    ):
        self.fetcher = (
            fetcher
            if fetcher is not None
            else get_pwhl_standings
        )

        self.clock = (
            clock if clock is not None
            else time.monotonic
        )

        self.refresh_seconds = refresh_seconds
        self.retry_seconds = retry_seconds

        self._standings = {}
        self._next_attempt = None

        self.last_error = None
        self.last_success_at = None

    def refresh_if_due(self):
        """Return True only after a successful refresh."""

        now = self.clock()

        if (
            self._next_attempt is not None
            and now < self._next_attempt
        ):
            return False

        # Throttle retries even when an API request fails.
        self._next_attempt = now + self.retry_seconds

        try:
            fresh = self.fetcher()

            if not isinstance(fresh, dict) or not fresh:
                raise ValueError(
                    "Empty or invalid PWHL standings"
                )

            if any(
                not isinstance(code, str)
                or not isinstance(team, dict)
                for code, team in fresh.items()
            ):
                raise ValueError(
                    "Malformed PWHL standings entries"
                )

        except Exception as exc:
            self.last_error = str(exc)
            return False

        # Publish only a successful snapshot.
        self._standings = copy.deepcopy(fresh)
        self.last_success_at = self.clock()
        self.last_error = None

        self._next_attempt = (
            self.last_success_at + self.refresh_seconds
        )

        return True

    def get_standings(self):
        """Return cached data without making an API request."""
        return copy.deepcopy(self._standings)
