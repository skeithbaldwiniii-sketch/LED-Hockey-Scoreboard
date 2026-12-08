"""Bounded NHL Three Stars polling and append-only controller timing log.

No LED imports; this module is safe to test on a development computer.
"""

import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from http_config import CA_BUNDLE

LANDING_URL = "https://api-web.nhle.com/v1/gamecenter/{}/landing"
FIELDS = (
    "game_id", "matchup", "event", "observed_at_utc",
    "first_final_observed_utc", "elapsed_since_final_seconds", "stars_count",
)


def full_three_stars(landing):
    """Return a verified three-player list, or [] while data is incomplete."""
    if not isinstance(landing, dict):
        return []
    summary = landing.get("summary") or {}
    if not isinstance(summary, dict):
        return []
    stars = summary.get("threeStars") or []
    if not isinstance(stars, list) or len(stars) < 3:
        return []
    stars = stars[:3]
    if not all(
        isinstance(star, dict)
        and isinstance(star.get("name"), dict)
        and star["name"].get("default")
        for star in stars
    ):
        return []
    return stars


class ThreeStarsTracker:
    def __init__(
        self,
        log_path,
        poll_seconds=60,
        max_wait_seconds=3600,
        max_requests_per_refresh=2,
        http_get=None,
        monotonic=None,
        utcnow=None,
    ):
        self.records = {}
        self.log_path = Path(log_path)
        self.poll_seconds = poll_seconds
        self.max_wait_seconds = max_wait_seconds
        self.max_requests_per_refresh = max_requests_per_refresh
        self.http_get = http_get or requests.get
        self.monotonic = monotonic or time.monotonic
        self.utcnow = utcnow or (lambda: datetime.now(timezone.utc))

    def _timestamp(self):
        return self.utcnow().astimezone(timezone.utc).isoformat(timespec="seconds")

    def _event(self, record, event):
        now = self.monotonic()
        elapsed = max(0.0, now - record["first_final_monotonic"])
        row = {
            "game_id": record["game"]["game_id"],
            "matchup": f'{record["game"].get("away", "?")} @ {record["game"].get("home", "?")}',
            "event": event,
            "observed_at_utc": self._timestamp(),
            "first_final_observed_utc": record["first_final_observed_utc"],
            "elapsed_since_final_seconds": round(elapsed, 1),
            "stars_count": len(record["stars"]),
        }
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            new_file = not self.log_path.exists() or self.log_path.stat().st_size == 0
            with self.log_path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                if new_file:
                    writer.writeheader()
                writer.writerow(row)
        except OSError as exc:
            # Never disable the scoreboard because logging failed.
            print("Three Stars CSV logging error:", exc)
        print(
            "THREE STARS TRACKER:", event,
            row["game_id"], row["matchup"],
            f'{row["elapsed_since_final_seconds"]}s',
            f'{row["stars_count"]}/3',
        )

    def observe_final(self, game):
        """Start timing the first time a completed NHL game is observed."""
        if not isinstance(game, dict):
            return None
        if game.get("league") != "NHL" or game.get("status") not in {"FINAL", "POSTGAME"}:
            return None
        game_id = game.get("game_id")
        if game_id is None:
            return None
        if game_id in self.records:
            record = self.records[game_id]
            # Keep the final score current while the game is in the feed.
            if game.get("away"):
                record["game"].update({
                    key: game[key]
                    for key in ("away", "home", "away_score", "home_score")
                    if key in game
                })
            return record
        now = self.monotonic()
        record = {
            "game": dict(game, status="POSTGAME"),
            "stars": [],
            "first_final_monotonic": now,
            "first_final_observed_utc": self._timestamp(),
            "next_poll_at": now,
            "ready": False,
            "expired": False,
            "displayed": False,
        }
        self.records[game_id] = record
        self._event(record, "final_observed")
        return record

    def _accept_landing(self, record, landing):
        if not isinstance(landing, dict) or landing.get("gameState") not in {"OFF", "FINAL"}:
            return False
        stars = full_three_stars(landing)
        if not stars:
            return False
        record["stars"] = stars
        record["ready"] = True
        self._event(record, "stars_available")
        return True

    def observe_disappeared_landing(self, game_id, landing):
        """Retain a vanished game only after Gamecenter confirms it ended."""
        if not isinstance(landing, dict) or landing.get("gameState") not in {"OFF", "FINAL"}:
            return None
        away = landing.get("awayTeam") or {}
        home = landing.get("homeTeam") or {}
        if not isinstance(away, dict) or not isinstance(home, dict):
            return None
        record = self.observe_final({
            "game_id": game_id,
            "league": "NHL",
            "away": away.get("abbrev"),
            "home": home.get("abbrev"),
            "away_score": away.get("score", 0),
            "home_score": home.get("score", 0),
            "status": "FINAL",
        })
        if record is None:
            return None
        self._accept_landing(record, landing)
        # Don't immediately duplicate this Gamecenter request.
        record["next_poll_at"] = self.monotonic() + self.poll_seconds
        return record

    def poll_due(self):
        """Poll at most N pending games per refresh; no repeated lookups after success."""
        now = self.monotonic()
        for record in self.records.values():
            if record["ready"] or record["expired"]:
                continue
            if now - record["first_final_monotonic"] >= self.max_wait_seconds:
                record["expired"] = True
                self._event(record, "timeout")

        due = sorted(
            (
                record for record in self.records.values()
                if not record["ready"] and not record["expired"]
                and record["next_poll_at"] <= now
            ),
            key=lambda record: record["next_poll_at"],
        )
        for record in due[: self.max_requests_per_refresh]:
            record["next_poll_at"] = self.monotonic() + self.poll_seconds
            game_id = record["game"]["game_id"]
            try:
                response = self.http_get(
                    LANDING_URL.format(game_id),
                    timeout=10,
                    verify=CA_BUNDLE,
                )
                response.raise_for_status()
                self._accept_landing(record, response.json())
            except (requests.RequestException, ValueError, TypeError) as exc:
                print("Three Stars lookup error:", game_id, exc)

    def record_displayed(self, game_id):
        record = self.records.get(game_id)
        if record and record["ready"] and not record["displayed"]:
            record["displayed"] = True
            self._event(record, "first_frame_sent")

    def clear(self):
        """Expire visible states at schedule OFF; leave CSV measurements intact."""
        self.records.clear()
