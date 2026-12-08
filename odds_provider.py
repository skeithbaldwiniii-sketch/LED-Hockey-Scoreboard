# ============================================================
# odds_provider.py
#
# NHL betting odds provider for the LED scoreboard.
#
# Responsibilities:
#   - Load Odds API credentials
#   - Retrieve NHL odds
#   - Normalize bookmaker data
#   - Match Odds API games to scoreboard games
#   - Maintain a once-per-day odds snapshot
#
# This module has no LED/hardware dependencies.
# ============================================================

from collections import Counter
from datetime import datetime, time as dt_time, timezone
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from http_config import CA_BUNDLE


# ============================================================
# SETTINGS
# ============================================================

BASE_URL = "https://api.the-odds-api.com/v4"
SPORT = "icehockey_nhl"
REGIONS = "us"
MARKETS = "h2h,spreads,totals"

EASTERN = ZoneInfo("America/New_York")

ODDS_REFRESH_HOUR = 16  # Legacy compatibility setting.
WEEKDAY_ODDS_REFRESH_HOURS = (16, 18)
WEEKEND_ODDS_REFRESH_HOURS = (10, 13, 16, 18)
MAX_ODDS_REFRESHES_WEEKDAY = 2
MAX_ODDS_REFRESHES_WEEKEND = 4
ODDS_START_TIME_TOLERANCE_SECONDS = 10 * 60


# ============================================================
# NHL TEAM IDENTITY
# ============================================================

NHL_TEAM_NAMES = {
    "Anaheim Ducks": "ANA",
    "Boston Bruins": "BOS",
    "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY",
    "Carolina Hurricanes": "CAR",
    "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL",
    "Columbus Blue Jackets": "CBJ",
    "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET",
    "Edmonton Oilers": "EDM",
    "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK",
    "Minnesota Wild": "MIN",
    "Montréal Canadiens": "MTL",
    "Montreal Canadiens": "MTL",
    "Nashville Predators": "NSH",
    "New Jersey Devils": "NJD",
    "New York Islanders": "NYI",
    "New York Rangers": "NYR",
    "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI",
    "Pittsburgh Penguins": "PIT",
    "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA",
    "St. Louis Blues": "STL",
    "St Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL",
    "Toronto Maple Leafs": "TOR",
    "Utah Mammoth": "UTA",
    "Vancouver Canucks": "VAN",
    "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH",
    "Winnipeg Jets": "WPG",
}


def team_code(name):
    """Convert an NHL team name or abbreviation to its scoreboard code."""
    if not name:
        return None

    name = name.strip()

    if name in NHL_TEAM_NAMES:
        return NHL_TEAM_NAMES[name]

    code = name.upper()
    if code in NHL_TEAM_NAMES.values():
        return code

    normalized = (
        name.lower()
        .replace(".", "")
        .replace("'", "")
        .replace("-", " ")
        .strip()
    )

    for full_name, code in NHL_TEAM_NAMES.items():
        candidate = (
            full_name.lower()
            .replace(".", "")
            .replace("'", "")
            .replace("-", " ")
            .strip()
        )

        if normalized == candidate:
            return code

    return None


# ============================================================
# ENVIRONMENT
# ============================================================

def load_api_key():
    """
    Load ODDS_API_KEY from the environment, falling back to the project .env.

    The key is never printed or returned to display code.
    """
    key = os.environ.get("ODDS_API_KEY", "").strip().strip('"').strip("'")
    if key:
        return key

    env_file = Path(__file__).resolve().parent / ".env"

    if not env_file.exists():
        raise RuntimeError(
            "ODDS_API_KEY not set in environment and .env file not found"
        )

    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith("ODDS_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"').strip("'")
            if key:
                return key

    raise RuntimeError(
        "ODDS_API_KEY not found in environment or .env"
    )


# ============================================================
# MARKET HELPERS
# ============================================================

def find_market(bookmaker, key):

    for market in bookmaker.get("markets", []):

        if market.get("key") == key:
            return market

    return None


def best_price(items, field="price"):

    if not items:
        return None

    return max(
        items,
        key=lambda item: item.get(
            field,
            float("-inf"),
        ),
    )


# ============================================================
# NORMALIZATION
# ============================================================

def normalize_event(event):

    away_name = event.get("away_team")
    home_name = event.get("home_team")

    away = team_code(away_name)
    home = team_code(home_name)

    # Unsupported team identity means this event must not
    # be matched to the LED scoreboard.
    if not away or not home:
        return None

    bookmakers = event.get("bookmakers", [])

    result = {
        "event_id": event.get("id"),
        "away": away,
        "home": home,
        "away_name": away_name,
        "home_name": home_name,
        "start_utc": event.get("commence_time"),
        "bookmakers": len(bookmakers),
        "ml": {},
        "pl": None,
        "total": None,
    }

    # --------------------------------------------------------
    # MONEYLINE
    # --------------------------------------------------------

    moneyline = {}

    for bookmaker in bookmakers:

        market = find_market(
            bookmaker,
            "h2h",
        )

        if not market:
            continue

        for outcome in market.get(
            "outcomes",
            [],
        ):

            name = outcome.get("name")
            price = outcome.get("price")

            code = team_code(name)

            if code and price is not None:

                moneyline.setdefault(
                    code,
                    [],
                ).append(
                    {
                        "price": price,
                        "book": bookmaker.get("title"),
                    }
                )

    for code, prices in moneyline.items():

        selected = best_price(prices)

        if selected:

            result["ml"][code] = {
                "price": selected["price"],
                "book": selected["book"],
            }

    # --------------------------------------------------------
    # PUCK LINE
    #
    # Only compare prices when the actual spread pair is
    # identical. This prevents comparing +1.5 against +2.5.
    # --------------------------------------------------------

    spread_books = []

    for bookmaker in bookmakers:

        market = find_market(
            bookmaker,
            "spreads",
        )

        if not market:
            continue

        away_outcome = None
        home_outcome = None

        for outcome in market.get(
            "outcomes",
            [],
        ):

            code = team_code(
                outcome.get("name")
            )

            if code == away:
                away_outcome = outcome

            elif code == home:
                home_outcome = outcome

        if (
            away_outcome
            and home_outcome
            and away_outcome.get("point") is not None
            and home_outcome.get("point") is not None
        ):

            spread_books.append(
                {
                    "away_point": away_outcome["point"],
                    "home_point": home_outcome["point"],
                    "away_price": away_outcome.get("price"),
                    "home_price": home_outcome.get("price"),
                    "book": bookmaker.get("title"),
                }
            )

    if spread_books:

        pair_counts = Counter(
            (
                item["away_point"],
                item["home_point"],
            )
            for item in spread_books
        )

        selected_pair, _ = (
            pair_counts.most_common(1)[0]
        )

        matching = [
            item
            for item in spread_books
            if (
                item["away_point"],
                item["home_point"],
            ) == selected_pair
        ]

        away_prices = [
            item
            for item in matching
            if item["away_price"] is not None
        ]

        home_prices = [
            item
            for item in matching
            if item["home_price"] is not None
        ]

        away_best = (
            max(
                away_prices,
                key=lambda item: item["away_price"],
            )
            if away_prices
            else None
        )

        home_best = (
            max(
                home_prices,
                key=lambda item: item["home_price"],
            )
            if home_prices
            else None
        )

        result["pl"] = {
            "away_point": selected_pair[0],
            "home_point": selected_pair[1],
            "away_price": (
                away_best["away_price"]
                if away_best
                else None
            ),
            "home_price": (
                home_best["home_price"]
                if home_best
                else None
            ),
        }

    # --------------------------------------------------------
    # TOTALS
    # --------------------------------------------------------

    total_books = []

    for bookmaker in bookmakers:

        market = find_market(
            bookmaker,
            "totals",
        )

        if not market:
            continue

        over = None
        under = None

        for outcome in market.get(
            "outcomes",
            [],
        ):

            if outcome.get("name") == "Over":
                over = outcome

            elif outcome.get("name") == "Under":
                under = outcome

        if (
            over
            and under
            and over.get("point") is not None
            and under.get("point") is not None
        ):

            total_books.append(
                {
                    "line": over["point"],
                    "over_price": over.get("price"),
                    "under_price": under.get("price"),
                }
            )

    if total_books:

        line_counts = Counter(
            item["line"]
            for item in total_books
        )

        selected_line, _ = (
            line_counts.most_common(1)[0]
        )

        matching = [
            item
            for item in total_books
            if item["line"] == selected_line
        ]

        over_prices = [
            item
            for item in matching
            if item["over_price"] is not None
        ]

        under_prices = [
            item
            for item in matching
            if item["under_price"] is not None
        ]

        over_best = (
            max(
                over_prices,
                key=lambda item: item["over_price"],
            )
            if over_prices
            else None
        )

        under_best = (
            max(
                under_prices,
                key=lambda item: item["under_price"],
            )
            if under_prices
            else None
        )

        result["total"] = {
            "line": selected_line,
            "over_price": (
                over_best["over_price"]
                if over_best
                else None
            ),
            "under_price": (
                under_best["under_price"]
                if under_best
                else None
            ),
        }

    return result


def normalize_events(events):

    normalized = []

    for event in events:

        item = normalize_event(event)

        if item is not None:
            normalized.append(item)

    return normalized


# ============================================================
# API
# ============================================================

def fetch_nhl_odds():

    key = load_api_key()

    response = requests.get(
        f"{BASE_URL}/sports/{SPORT}/odds/",
        params={
            "apiKey": key,
            "regions": REGIONS,
            "markets": MARKETS,
            "oddsFormat": "american",
        },
        timeout=30,
        verify=CA_BUNDLE,
    )

    response.raise_for_status()

    return (
        response.json(),
        {
            "remaining": response.headers.get(
                "x-requests-remaining"
            ),
            "used": response.headers.get(
                "x-requests-used"
            ),
            "last_cost": response.headers.get(
                "x-requests-last"
            ),
        },
    )


# ============================================================
# GAME MATCHING
# ============================================================

def _parse_utc(value):
    """Parse an ISO timestamp into a UTC-aware datetime."""
    if not value:
        return None

    try:
        text = str(value).strip()

        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        dt = datetime.fromisoformat(text)

        if dt.tzinfo is None:
            dt = dt.replace(
                tzinfo=timezone.utc
            )

        return dt.astimezone(timezone.utc)

    except (TypeError, ValueError):
        return None


def _start_times_match(
    game_start,
    odds_start,
    tolerance_seconds=ODDS_START_TIME_TOLERANCE_SECONDS,
):
    """
    Require game and odds start times to be within
    the configured tolerance of each other.
    """

    game_dt = _parse_utc(game_start)
    odds_dt = _parse_utc(odds_start)

    if game_dt is None or odds_dt is None:
        return False

    difference = abs(
        (game_dt - odds_dt).total_seconds()
    )

    return difference <= tolerance_seconds


def match_odds_to_game(
    game,
    odds_records,
):
    """
    Safely match an NHL pregame to an odds record.

    Requirements:
        1. Game must be PREGAME.
        2. Game must be NHL.
        3. Away team must match exactly.
        4. Home team must match exactly.
        5. Game start time must exist.
        6. Odds start time must exist.
        7. Start times must be within the configured tolerance.

    If any condition fails, return None.
    """

    if game.get("status") != "PREGAME":
        return None

    if game.get("league") != "NHL":
        return None

    away = team_code(
        game.get("away")
    )

    home = team_code(
        game.get("home")
    )

    game_start = game.get(
        "start_time_utc"
    )

    if not away or not home:
        return None

    if not game_start:
        return None

    for record in odds_records:

        record_away = team_code(
            record.get("away")
        )

        record_home = team_code(
            record.get("home")
        )

        if record_away != away:
            continue

        if record_home != home:
            continue

        odds_start = record.get(
            "start_utc"
        )

        if not _start_times_match(
            game_start,
            odds_start,
        ):
            continue

        return record

    return None


class OddsSnapshot:

    def __init__(self):
        self.records = []
        self.refresh_date = None
        self.refresh_count = 0
        self.last_refresh_hour = None
        self.last_error = None
        self.last_metadata = {}

    def _schedule_for(self, now):
        if now.weekday() < 5:
            return (
                WEEKDAY_ODDS_REFRESH_HOURS,
                MAX_ODDS_REFRESHES_WEEKDAY,
            )
        return (
            WEEKEND_ODDS_REFRESH_HOURS,
            MAX_ODDS_REFRESHES_WEEKEND,
        )

    def should_refresh(self, now=None):
        if now is None:
            now = datetime.now(EASTERN)

        refresh_hours, max_refreshes = self._schedule_for(now)

        # A new day starts a new refresh allowance.
        count = self.refresh_count if self.refresh_date == now.date() else 0
        last_hour = (
            self.last_refresh_hour
            if self.refresh_date == now.date()
            else None
        )

        if count >= max_refreshes:
            return False

        reached_hours = [hour for hour in refresh_hours if now.hour >= hour]
        if not reached_hours:
            return False

        checkpoint = max(reached_hours)
        return last_hour != checkpoint

    def refresh(self, now=None):
        if now is None:
            now = datetime.now(EASTERN)

        # Fetch and normalize before replacing the existing snapshot.
        events, metadata = fetch_nhl_odds()
        new_records = normalize_events(events)

        if self.refresh_date != now.date():
            self.refresh_count = 0

        self.records = new_records
        self.refresh_date = now.date()
        self.refresh_count += 1
        self.last_metadata = metadata
        self.last_error = None
        return self.records

    def refresh_if_due(self, games=None, now=None):
        # Preserve the old positional-datetime call behavior.
        legacy_positional_call = isinstance(games, datetime) and now is None
        if legacy_positional_call:
            now = games
            games = None
        if now is None:
            now = datetime.now(EASTERN)

        if not self.should_refresh(now):
            return False

        refresh_hours, _ = self._schedule_for(now)
        reached_hours = [hour for hour in refresh_hours if now.hour >= hour]
        if not reached_hours:
            return False

        checkpoint = max(reached_hours)

        # Mark the scheduled checkpoint, not the actual wall-clock hour.
        # A failed request must not be retried repeatedly at this checkpoint.
        if self.refresh_date != now.date():
            self.refresh_count = 0
        self.refresh_date = now.date()
        self.last_refresh_hour = checkpoint

        pregame_nhl_games = [
            game for game in (games or [])
            if (
                game.get("league") == "NHL"
                and game.get("status") == "PREGAME"
            )
        ]

        if not pregame_nhl_games and not legacy_positional_call:
            self.last_error = None
            return False

        try:
            self.refresh(now)
            # refresh() increments the successful count but doesn't overwrite
            # last_refresh_hour, so checkpoint tracking remains stable.
            self.last_refresh_hour = checkpoint
            return True

        except Exception as exc:
            # Avoid storing exception text that could contain the API key.
            self.last_error = (
                f"{type(exc).__name__}: odds refresh failed; "
                "details suppressed to protect API credentials"
            )
            return False

    def get_for_game(self, game):

        return match_odds_to_game(
            game,
            self.records,
        )

    def clear(self):
        self.records = []
        self.refresh_date = None
        self.refresh_count = 0
        self.last_refresh_hour = None
        self.last_error = None
        self.last_metadata = {}
