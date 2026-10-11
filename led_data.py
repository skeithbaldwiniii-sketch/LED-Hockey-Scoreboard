# ============================================================
# led_data.py
# Hockey data layer for the Raspberry Pi LED scoreboard
# ============================================================

import os
import requests

from datetime import datetime
from zoneinfo import ZoneInfo


# ============================================================
# CONFIGURATION
# ============================================================

EST = ZoneInfo("America/New_York")

NHL_SCOREBOARD_URL = (
    "https://api-web.nhle.com/v1/scoreboard/now"
)

PWHL_SCHEDULE_URL = (
    "https://lscluster.hockeytech.com/feed/"
    "index.php"
    "?feed=modulekit"
    "&view=schedule"
    "&key=446521baf8c38984"
    "&fmt=json"
    "&client_code=pwhl"
    "&lang=en"
    "&league_code=pwhl"
)

PWHL_PBP_URL = (
    "https://lscluster.hockeytech.com/feed/"
    "index.php"
    "?feed=gc"
    "&tab=pxpverbose"
    "&game_id={}"
    "&key=446521baf8c38984"
    "&client_code=pwhl"
)


# ============================================================
# REQUEST SESSION
# ============================================================

session = requests.Session()

if os.name == "nt":
    # Windows
    import certifi
    session.verify = certifi.where()
else:
    # Linux / Raspberry Pi
    system_ca = "/etc/ssl/certs/ca-certificates.crt"

    if os.path.exists(system_ca):
        session.verify = system_ca


# ============================================================
# CACHES
# ============================================================

# Last known combined score for each game.

_score_cache = {}


# Most recent known goal for each game.

_goal_cache = {}



def _extract_nhl_games(payload):
    """Validate the documented NHL score payload before treating it as fresh."""
    if not isinstance(payload, dict):
        raise ValueError("NHL score payload must be a JSON object")
    games = payload.get("games")
    if not isinstance(games, list):
        raise ValueError("NHL score payload is missing a games list")
    if any(not isinstance(game, dict) for game in games):
        raise ValueError("NHL score payload contains a non-object game")
    return games


def _extract_pwhl_games(payload):
    """Validate the HockeyTech schedule payload before treating it as fresh."""
    if not isinstance(payload, dict):
        raise ValueError("PWHL schedule payload must be a JSON object")
    sitekit = payload.get("SiteKit")
    if not isinstance(sitekit, dict):
        raise ValueError("PWHL schedule payload is missing SiteKit")
    games = sitekit.get("Schedule")
    if not isinstance(games, list):
        raise ValueError("PWHL schedule payload is missing a Schedule list")
    if any(not isinstance(game, dict) for game in games):
        raise ValueError("PWHL schedule payload contains a non-object game")
    return games


def merge_games_with_fetch_status(
    cached_games,
    fetched_nhl,
    nhl_ok,
    fetched_pwhl,
    pwhl_ok,
):
    """Replace successfully fetched leagues while preserving failed ones."""
    cached_nhl = [
        game for game in cached_games
        if game.get("league") == "NHL"
    ]
    cached_pwhl = [
        game for game in cached_games
        if game.get("league") == "PWHL"
    ]

    nhl_games = fetched_nhl if nhl_ok else cached_nhl
    pwhl_games = fetched_pwhl if pwhl_ok else cached_pwhl

    return nhl_games + pwhl_games


# ============================================================
# NHL
# ============================================================

def get_nhl_games():
    """
    Retrieve the NHL games for the active scoreboard schedule date.

    Keep the previous evening's schedule during the midnight hour,
    since the scoreboard's awake cycle ends at 1:00 AM Eastern.
    Play-by-play is only requested when a live game's
    score changes.
    """

    from datetime import timedelta

    now = datetime.now(EST)
    schedule_date = now.date()

    if now.hour == 0:
        schedule_date -= timedelta(days=1)

    try:
        nhl_date_url = (
            f"https://api-web.nhle.com/v1/score/{schedule_date}"
        )

        response = session.get(
            nhl_date_url,
            timeout=10
        )

        response.raise_for_status()
        data = response.json()

    except Exception as e:
        print(f"NHL API error: {e}")
        return []

    try:
        raw_games = _extract_nhl_games(data)
    except ValueError as exc:
        print(f"NHL API error: {exc}")
        return []

    games = []

    for game in raw_games:
        game_data = build_nhl_game(game)

        if game_data:
            games.append(game_data)

    return games


def get_nhl_games_with_status():
    """Return (games, success) for the NHL schedule request."""
    from datetime import timedelta

    now = datetime.now(EST)
    schedule_date = now.date()

    if now.hour == 0:
        schedule_date -= timedelta(days=1)

    try:
        url = f"https://api-web.nhle.com/v1/score/{schedule_date}"
        response = session.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        raw_games = _extract_nhl_games(data)
    except Exception as exc:
        print(f"NHL API error: {exc}")
        return [], False

    games = []

    # Snapshot caches before processing the league's games.
    score_cache_before = _score_cache.copy()
    goal_cache_before = _goal_cache.copy()

    try:
        # Validate the complete batch before processing games.
        for game in raw_games:
            _validate_nhl_game_record(game)

        # All records passed validation.
        for game in raw_games:
            game_data = build_nhl_game(game)

            if game_data:
                games.append(game_data)

    except (KeyError, TypeError, ValueError, AttributeError) as exc:

        # Roll back updates from games processed before the failure.
        _score_cache.clear()
        _score_cache.update(score_cache_before)

        _goal_cache.clear()
        _goal_cache.update(goal_cache_before)

        print(f"NHL game normalization error: {exc}")
        return [], False

    return games, True

def _parse_game_score(value, allow_missing=False):
    """
    Normalize nonnegative hockey scores.

    Pregame records may omit scores.
    Live and final records must provide valid scores.
    """

    if value is None or value == "":
        if allow_missing:
            return 0

        raise ValueError("Missing score for active/completed game")

    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid score")

    if isinstance(value, int):
        score = value

    elif (
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
    ):
        score = int(value)

    else:
        raise ValueError(f"Invalid game score: {value!r}")

    if score < 0:
        raise ValueError("Game score cannot be negative")

    return score

def _validate_nhl_game_record(game):
    """
    Validate essential NHL game fields without network
    requests or cache modifications.
    """

    game_id = game["id"]

    if (
        isinstance(game_id, bool)
        or not isinstance(game_id, (int, str))
        or game_id == ""
    ):
        raise ValueError("Invalid NHL game ID")

    game_state = game.get("gameState", "")

    valid_states = {
        "FUT", "PRE", "LIVE",
        "CRIT", "FINAL", "OFF",
    }

    if game_state not in valid_states:
        raise ValueError(
            f"Unsupported NHL game state: {game_state!r}"
        )

    allow_missing = game_state in ("FUT", "PRE")

    for team_key in ("awayTeam", "homeTeam"):
        team = game[team_key]

        if not isinstance(team, dict):
            raise ValueError(
                f"Invalid NHL team object: {team_key}"
            )

        abbrev = team["abbrev"]

        if not isinstance(abbrev, str) or not abbrev.strip():
            raise ValueError(
                f"Invalid NHL abbreviation: {team_key}"
            )

        _parse_game_score(
            team.get("score"),
            allow_missing=allow_missing,
        )

    if game_state in ("FUT", "PRE"):
        start_time = game.get("startTimeUTC")

        if start_time is not None and not isinstance(
            start_time, str
        ):
            raise ValueError("Invalid NHL start time")

    if game_state in ("LIVE", "CRIT"):
        for field in ("periodDescriptor", "clock"):
            value = game.get(field)

            if value is not None and not isinstance(
                value, dict
            ):
                raise ValueError(
                    f"Invalid NHL {field} payload"
                )

# ============================================================
# BUILD NHL GAME
# ============================================================

def build_nhl_game(game):
    """
    Convert an NHL API game into our normalized format.
    """

    away_team = game[
        "awayTeam"
    ]["abbrev"]

    home_team = game[
        "homeTeam"
    ]["abbrev"]


    game_state = game.get("gameState", "")

    valid_states = {
        "FUT",
        "PRE",
        "LIVE",
        "CRIT",
        "FINAL",
        "OFF",
    }

    if game_state not in valid_states:
        raise ValueError(
            f"Unsupported NHL game state: {game_state!r}"
        )

    # Pregame games may not have recorded scores.
    allow_missing_scores = game_state in ("FUT", "PRE")

    away_score = _parse_game_score(
        game["awayTeam"].get("score"),
        allow_missing=allow_missing_scores,
    )

    home_score = _parse_game_score(
        game["homeTeam"].get("score"),
        allow_missing=allow_missing_scores,
    )


    game_id = game[
        "id"
    ]


    # ========================================================
    # BASE OBJECT
    # ========================================================

    game_data = {

        "league": "NHL",

        "game_id": game_id,

        "away": away_team,

        "home": home_team,

        "away_score": away_score,

        "home_score": home_score,

        "status": None,

        "period": None,

        "clock": None,

        "start_time": None,

        "latest_goal": _goal_cache.get(
            game_id
        )
    }


    # ========================================================
    # PREGAME
    # ========================================================

    if game_state in ("FUT", "PRE"):

        game_data[
            "status"
        ] = "PREGAME"


        utc_time = game.get(
            "startTimeUTC"
        )


        if utc_time:

            game_data[
                "start_time_utc"
            ] = utc_time

            try:

                utc_dt = datetime.fromisoformat(
                    utc_time.replace(
                        "Z",
                        "+00:00"
                    )
                )

                est_dt = utc_dt.astimezone(
                    EST
                )

                game_data[
                    "start_time"
                ] = est_dt.strftime(
                    "%I:%M %p"
                ).lstrip("0")

            except ValueError:

                pass


        # No PBP needed.

        return game_data


    # ========================================================
    # FINAL
    # ========================================================

    if game_state in ("OFF", "FINAL"):

        game_data[
            "status"
        ] = "FINAL"


        # No PBP needed.

        return game_data


    # ========================================================
    # LIVE
    # ========================================================

    game_data[
        "status"
    ] = "LIVE"


    # Missing clock or period information is allowed.
    # Do not invent values when the API returns null.

    period_descriptor = game.get("periodDescriptor")

    if period_descriptor is None:
        period_descriptor = {}

    game_data["period"] = period_descriptor.get("number")

    clock_data = game.get("clock")

    if clock_data is None:
        clock_data = {}

    game_data["clock"] = clock_data.get("timeRemaining")


    # ========================================================
    # SCORE CHANGE DETECTION
    # ========================================================

    current_score = (
        away_score,
        home_score
    )


    previous_score = _score_cache.get(
        game_id
    )


    # First time seeing this live game.

    if previous_score is None:

        _score_cache[
            game_id
        ] = current_score


        # Get the existing latest goal once.

        latest_goal = get_latest_nhl_goal(
            game
        )


        if latest_goal:

            _goal_cache[
                game_id
            ] = latest_goal

            game_data[
                "latest_goal"
            ] = latest_goal


        return game_data


    # ========================================================
    # SCORE CHANGED
    # ========================================================

    if current_score != previous_score:

        _score_cache[
            game_id
        ] = current_score


        latest_goal = get_latest_nhl_goal(
            game
        )


        if latest_goal:

            _goal_cache[
                game_id
            ] = latest_goal

            game_data[
                "latest_goal"
            ] = latest_goal


    else:

        # Score hasn't changed.
        # Use cached goal information.

        game_data[
            "latest_goal"
        ] = _goal_cache.get(
            game_id
        )


    return game_data


# ============================================================
# NHL LATEST GOAL
# ============================================================

def get_latest_nhl_goal(game, return_all=False):
    """
    Retrieve the most recent NHL goal from play-by-play.
    """

    game_id = game[
        "id"
    ]


    url = (
        "https://api-web.nhle.com/v1/"
        f"gamecenter/{game_id}/play-by-play"
    )


    try:

        response = session.get(
            url,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

    except Exception as e:

        print(
            f"NHL play-by-play error "
            f"({game_id}): {e}"
        )

        return None


    # ========================================================
    # PLAYER LOOKUP
    # ========================================================

    player_lookup = {}


    for player in data.get(
        "rosterSpots",
        []
    ):

        try:

            player_id = str(
                player["playerId"]
            )

            first_name = (
                player["firstName"]["default"]
            )

            last_name = (
                player["lastName"]["default"]
            )

            player_lookup[
                player_id
            ] = (
                f"{first_name} {last_name}"
            )

        except (
            KeyError,
            TypeError
        ):

            continue


    # ========================================================
    # GOALS
    # ========================================================

    goals = []


    for play in data.get(
        "plays",
        []
    ):

        if play.get(
            "typeCode"
        ) != 505:

            continue


        details = play.get(
            "details",
            {}
        )


        scorer_id = details.get(
            "scoringPlayerId"
        )

        assist1_id = details.get(
            "assist1PlayerId"
        )

        assist2_id = details.get(
            "assist2PlayerId"
        )


        # =====================================================
        # TEAM
        # =====================================================

        team_id = details.get(
            "eventOwnerTeamId"
        )


        if team_id == game[
            "awayTeam"
        ]["id"]:

            goal_team = game[
                "awayTeam"
            ]["abbrev"]

        elif team_id == game[
            "homeTeam"
        ]["id"]:

            goal_team = game[
                "homeTeam"
            ]["abbrev"]

        else:

            goal_team = "UNK"


        # =====================================================
        # ASSISTS
        # =====================================================

        assists = []


        if assist1_id:

            name = player_lookup.get(
                str(assist1_id)
            )

            if name:

                assists.append(
                    name
                )


        if assist2_id:

            name = player_lookup.get(
                str(assist2_id)
            )

            if name:

                assists.append(
                    name
                )


        # =====================================================
        # PERIOD / TIME
        # =====================================================

        period = (
            play.get(
                "periodDescriptor",
                {}
            ).get(
                "number"
            )
        )


        time = play.get(
            "timeInPeriod"
        )


        goals.append({

            "goal_id": play.get(
                "eventId"
            ),

            "x": details.get("xCoord"),
            "y": details.get("yCoord"),

            "team": goal_team,

            "scorer": player_lookup.get(
                str(scorer_id),
                "Unknown"
            ),

            "assists": assists,

            "period": period,

            "time": time
        })


    if not goals:
        return None

    if return_all:
        return goals

    return goals[-1]


# ============================================================
# PWHL
# ============================================================

def get_pwhl_games():
    """
    Retrieve today's PWHL games.

    Play-by-play is only requested when a live game's
    score changes.
    """

    try:

        response = session.get(
            PWHL_SCHEDULE_URL,
            timeout=10
        )

        response.raise_for_status()

        schedule_data = response.json()

    except Exception as e:

        print(
            f"PWHL API error: {e}"
        )

        return []


    try:
        games = _extract_pwhl_games(schedule_data)
    except ValueError as exc:
        print(f"PWHL API error: {exc}")
        return []


    today = datetime.now(
        EST
    ).strftime(
        "%Y-%m-%d"
    )


    normalized_games = []


    for game in games:

        if game.get(
            "date_played",
            ""
        ) != today:

            continue


        game_data = build_pwhl_game(
            game
        )


        if game_data:

            normalized_games.append(
                game_data
            )


    return normalized_games


def get_pwhl_games_with_status():
    """Return (games, success) for the PWHL schedule request."""
    try:
        response = session.get(PWHL_SCHEDULE_URL, timeout=10)
        response.raise_for_status()
        schedule_data = response.json()
        games = _extract_pwhl_games(schedule_data)
    except Exception as exc:
        print(f"PWHL API error: {exc}")
        return [], False

    today = datetime.now(EST).strftime("%Y-%m-%d")
    normalized_games = []

    # Snapshot caches before processing the league's games.
    score_cache_before = _score_cache.copy()
    goal_cache_before = _goal_cache.copy()

    try:
        # Validate today's complete PWHL batch first.
        for game in games:
            if game.get("date_played", "") != today:
                continue

            _validate_pwhl_game_record(game)

        # Only process games after the batch passes validation.
        for game in games:
            if game.get("date_played", "") != today:
                continue

            game_data = build_pwhl_game(game)

            if game_data:
                normalized_games.append(game_data)

    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        # KEEP YOUR EXISTING CACHE ROLLBACK CODE HERE.
        # Restore caches if any game fails normalization.
        _score_cache.clear()
        _score_cache.update(score_cache_before)

        _goal_cache.clear()
        _goal_cache.update(goal_cache_before)

        print(f"PWHL game normalization error: {exc}")
        return [], False

    return normalized_games, True

    try:
        for game in games:
            if game.get("date_played", "") != today:
                continue

            game_data = build_pwhl_game(game)

            if game_data:
                normalized_games.append(game_data)

    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        print(f"PWHL game normalization error: {exc}")
        return [], False

    return normalized_games, True

def _validate_pwhl_game_record(game):
    """
    Validate and normalize essential PWHL fields.

    No API requests or cache modifications occur here.
    Returns the fields needed by build_pwhl_game().
    """

    game_id = game["game_id"]
    away_team = game["visiting_team_code"]
    home_team = game["home_team_code"]

    game_status = game.get("game_status")

    if not isinstance(game_status, str) or not game_status.strip():
        raise ValueError(
            f"Invalid PWHL game status: {game_status!r}"
        )

    normalized_status = game_status.strip().casefold()

    unsupported_markers = (
        "postpon",
        "delay",
        "cancel",
        "suspend",
    )

    if (
        normalized_status in {"unknown", "undefined"}
        or any(
            marker in normalized_status
            for marker in unsupported_markers
        )
    ):
        raise ValueError(
            f"Unsupported PWHL game status: {game_status!r}"
        )

    started = game.get("started")

    is_started = (
        started == "1"
        or (type(started) is int and started == 1)
    )

    if "Final" in game_status:
        status = "FINAL"
    elif is_started:
        status = "LIVE"
    else:
        status = "PREGAME"

    allow_missing_scores = status == "PREGAME"

    away_score = _parse_game_score(
        game.get("visiting_goal_count"),
        allow_missing=allow_missing_scores,
    )

    home_score = _parse_game_score(
        game.get("home_goal_count"),
        allow_missing=allow_missing_scores,
    )

    return (
        game_id,
        away_team,
        home_team,
        away_score,
        home_score,
        status,
    )

# ============================================================
# BUILD PWHL GAME
# ============================================================

def build_pwhl_game(game):
    """
    Convert a PWHL API game into our normalized format.
    """

    (
        game_id,
        away_team,
        home_team,
        away_score,
        home_score,
        status,
    ) = _validate_pwhl_game_record(game)

    game_id = game[
        "game_id"
    ]


    away_team = game[
        "visiting_team_code"
    ]

    home_team = game[
        "home_team_code"
    ]


    game_status = game.get("game_status")

    # Reject missing or incorrectly typed status values.
    if not isinstance(game_status, str) or not game_status.strip():
        raise ValueError(
            f"Invalid PWHL game status: {game_status!r}"
        )

    normalized_status = game_status.strip().casefold()

    # These statuses must not enter the live-goal pipeline.
    unsupported_markers = (
        "postpon",
        "delay",
        "cancel",
        "suspend",
    )

    if (
        normalized_status in {"unknown", "undefined"}
        or any(
            marker in normalized_status
            for marker in unsupported_markers
        )
    ):
        raise ValueError(
            f"Unsupported PWHL game status: {game_status!r}"
        )

    started = game.get("started")

    is_started = (
        started == "1"
        or (type(started) is int and started == 1)
    )

    # Determine game state before validating scores.
    if "Final" in game_status:
        status = "FINAL"

    elif is_started:
        status = "LIVE"

    else:
        status = "PREGAME"

    allow_missing_scores = status == "PREGAME"

    away_score = _parse_game_score(
        game.get("visiting_goal_count"),
        allow_missing=allow_missing_scores,
    )

    home_score = _parse_game_score(
        game.get("home_goal_count"),
        allow_missing=allow_missing_scores,
    )

    game_data = {

        "league": "PWHL",

        "game_id": game_id,

        "away": away_team,

        "home": home_team,

        "away_score": away_score,

        "home_score": home_score,

        "status": status,

        "period": None,

        "clock": None,

        "start_time": None,

        "latest_goal": _goal_cache.get(
            game_id
        )
    }


    # ========================================================
    # PREGAME
    # ========================================================

    if status == "PREGAME":

        game_data[
            "start_time"
        ] = extract_pwhl_start_time(
            game
        )


        return game_data


    # ========================================================
    # FINAL
    # ========================================================

    if status == "FINAL":

        return game_data


    # ========================================================
    # LIVE
    # ========================================================

    current_score = (
        away_score,
        home_score
    )


    previous_score = _score_cache.get(
        game_id
    )


    # ========================================================
    # FIRST LIVE OBSERVATION
    # ========================================================

    if previous_score is None:

        _score_cache[
            game_id
        ] = current_score


        latest_goal = get_latest_pwhl_goal(
            game_id
        )


        if latest_goal:

            _goal_cache[
                game_id
            ] = latest_goal

            game_data[
                "latest_goal"
            ] = latest_goal


        return game_data


    # ========================================================
    # SCORE CHANGED
    # ========================================================

    if current_score != previous_score:

        _score_cache[
            game_id
        ] = current_score


        latest_goal = get_latest_pwhl_goal(
            game_id
        )


        if latest_goal:

            _goal_cache[
                game_id
            ] = latest_goal

            game_data[
                "latest_goal"
            ] = latest_goal


    else:

        game_data[
            "latest_goal"
        ] = _goal_cache.get(
            game_id
        )


    return game_data


# ============================================================
# PWHL START TIME
# ============================================================

def extract_pwhl_start_time(game):
    """
    Extract a display-friendly PWHL start time.
    """

    possible_fields = [

        "game_time",

        "start_time",

        "scheduled_time",

        "time"
    ]


    for field in possible_fields:

        value = game.get(
            field
        )


        if value:

            return str(
                value
            )


    return None


# ============================================================
# PWHL LATEST GOAL
# ============================================================

def get_latest_pwhl_goal(game_id, return_all=False):
    """
    Retrieve the most recent PWHL goal.
    """

    url = PWHL_PBP_URL.format(
        game_id
    )


    try:

        response = session.get(
            url,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

    except Exception as e:

        print(
            f"PWHL play-by-play error "
            f"({game_id}): {e}"
        )

        return None


    plays = (
        data
        .get("GC", {})
        .get("Pxpverbose", [])
    )


    goals = []


    PWHL_TEAM_IDS = {
        "1": "BOS",
        "2": "MIN",
        "3": "MTL",
        "4": "NY",
        "5": "OTT",
        "6": "TOR",
        "8": "SEA",
        "9": "VAN",
        "10": "DET",
        "11": "HAM",
        "12": "VEG",
        "13": "SJ",
    }


    for play in plays:

        if play.get(
            "event"
        ) != "goal":

            continue


        scorer = play.get(
            "goal_scorer"
        )


        if not scorer:

            continue


        assist1 = play.get(
            "assist1_player"
        )

        assist2 = play.get(
            "assist2_player"
        )


        assists = []


        if assist1:

            assists.append(
                f"{assist1['first_name']} "
                f"{assist1['last_name']}"
            )


        if assist2:

            assists.append(
                f"{assist2['first_name']} "
                f"{assist2['last_name']}"
            )


        team_id = str(
            play.get(
                "team_id",
                ""
            )
        )


        goal_team = (
            PWHL_TEAM_IDS.get(
                team_id,
                "UNK"
            )
        )


        goals.append({

            "goal_id": play.get(
                "id"
            ),

            "team": goal_team,

            "scorer": (
                f"{scorer['first_name']} "
                f"{scorer['last_name']}"
            ),

            "assists": assists,

            "period": play.get(
                "period"
            ),

            "time": play.get(
                "time"
            )
        })


    if not goals:

        return None


    if return_all:
        return goals

    return goals[-1]


# ============================================================
# ALL GAMES
# ============================================================

def get_all_games():
    """
    Retrieve today's NHL + PWHL games.
    """

    games = []


    games.extend(
        get_nhl_games()
    )


    games.extend(
        get_pwhl_games()
    )


    return games


def get_previous_day_final_games(return_status=False):
    """
    Retrieve completed NHL and PWHL games from the previous
    calendar day.

    Used by the weekday 6:00 AM - 7:00 AM morning-results mode.
    """

    from datetime import timedelta

    previous_day = (
        datetime.now(EST).date()
        - timedelta(days=1)
    )

    final_games = []

    nhl_ok = False
    pwhl_ok = False

    # ========================================================
    # NHL
    # ========================================================

    # Preserve the last verified internal cache state.
    nhl_score_cache_before = _score_cache.copy()
    nhl_goal_cache_before = _goal_cache.copy()

    # Keep NHL results separate until the entire batch succeeds.
    nhl_final_games = []

    try:
        nhl_date_url = (
            f"https://api-web.nhle.com/v1/score/{previous_day}"
        )

        response = session.get(
            nhl_date_url,
            timeout=10
        )

        response.raise_for_status()
        data = response.json()
        raw_games = _extract_nhl_games(data)

        # Validate the complete NHL batch before processing.
        # This prevents goal lookups for rejected batches.
        for game in raw_games:
            _validate_nhl_game_record(game)

        # Process only after every record passes validation.
        for game in raw_games:
            game_data = build_nhl_game(game)

            if not game_data:
                continue

            if game.get("gameState") in ("FINAL", "OFF"):
                game_data["status"] = "FINAL"

                try:
                    game_data["goals"] = (
                        get_latest_nhl_goal(
                            game,
                            return_all=True
                        ) or []
                    )

                except Exception as e:
                    print(f"NHL goal lookup error: {e}")
                    game_data["goals"] = []

                nhl_final_games.append(game_data)

        # Commit the results only after all games are processed.
        final_games.extend(nhl_final_games)
        nhl_ok = True

    except Exception as e:
        nhl_ok = False

        # Restore both caches after a failed batch.
        _score_cache.clear()
        _score_cache.update(nhl_score_cache_before)

        _goal_cache.clear()
        _goal_cache.update(nhl_goal_cache_before)

        print(f"NHL previous-day API error: {e}")

    # ========================================================
    # PWHL
    # ========================================================

    # Snapshot caches before processing PWHL games.
    pwhl_score_cache_before = _score_cache.copy()
    pwhl_goal_cache_before = _goal_cache.copy()

    # Stage PWHL results until the entire batch succeeds.
    pwhl_final_games = []

    try:
        response = session.get(
            PWHL_SCHEDULE_URL,
            timeout=10
        )

        response.raise_for_status()
        schedule_data = response.json()
        games = _extract_pwhl_games(schedule_data)

        previous_day_string = previous_day.strftime(
            "%Y-%m-%d"
        )

        # Validate all previous-day PWHL games before processing.
        # Games from other dates must not invalidate this batch.
        for game in games:

            if game.get(
                "date_played",
                ""
            ) != previous_day_string:
                continue

            _validate_pwhl_game_record(game)

        # Process games only after the complete batch passes.
        for game in games:

            if game.get(
                "date_played",
                ""
            ) != previous_day_string:
                continue

            game_data = build_pwhl_game(game)

            if not game_data:
                continue

            if game_data.get("status") == "FINAL":

                try:
                    game_data["goals"] = (
                        get_latest_pwhl_goal(
                            game_data["game_id"],
                            return_all=True
                        ) or []
                    )

                except Exception as e:
                    print(f"PWHL goal lookup error: {e}")
                    game_data["goals"] = []

                pwhl_final_games.append(game_data)

        # Commit results only after the full batch succeeds.
        final_games.extend(pwhl_final_games)
        pwhl_ok = True

    except Exception as e:
        pwhl_ok = False

        # Restore caches after a failed PWHL batch.
        _score_cache.clear()
        _score_cache.update(pwhl_score_cache_before)

        _goal_cache.clear()
        _goal_cache.update(pwhl_goal_cache_before)

        print(f"PWHL previous-day API error: {e}")

    if return_status:
        return final_games, nhl_ok, pwhl_ok

    return final_games

def get_games_with_fetch_status(cached_games, mode):
    """
    Refresh games without discarding a league's cache on fetch failure.

    Returns (merged_games, fresh_games). ``merged_games`` includes cached
    games for any league whose schedule request failed. ``fresh_games`` only
    contains games from successful schedule requests and is intended for
    side effects such as live goal detection.
    """
    if mode == "MORNING_RESULTS":
        fetched_games, nhl_ok, pwhl_ok = get_previous_day_final_games(
            return_status=True
        )
        fetched_nhl = [
            game for game in fetched_games if game.get("league") == "NHL"
        ]
        fetched_pwhl = [
            game for game in fetched_games if game.get("league") == "PWHL"
        ]
    else:
        fetched_nhl, nhl_ok = get_nhl_games_with_status()
        fetched_pwhl, pwhl_ok = get_pwhl_games_with_status()
        fetched_games = []
        if nhl_ok:
            fetched_games.extend(fetched_nhl)
        if pwhl_ok:
            fetched_games.extend(fetched_pwhl)

    merged_games = merge_games_with_fetch_status(
        cached_games=cached_games,
        fetched_nhl=fetched_nhl,
        nhl_ok=nhl_ok,
        fetched_pwhl=fetched_pwhl,
        pwhl_ok=pwhl_ok,
    )

    # Only successful fetches are eligible to trigger fresh-data side effects.
    fresh_games = []
    if nhl_ok:
        fresh_games.extend(fetched_nhl)
    if pwhl_ok:
        fresh_games.extend(fetched_pwhl)

    return merged_games, fresh_games


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    games = get_all_games()


    print()

    print(
        "=" * 60
    )

    print(
        "LED DATA TEST"
    )

    print(
        "=" * 60
    )


    if not games:

        print(
            "No games found today."
        )


    else:

        for game in games:

            print()

            print(
                f"{game['league']} | "
                f"{game['away']} @ "
                f"{game['home']}"
            )

            print(
                f"Status: "
                f"{game['status']}"
            )

            print(
                f"Score: "
                f"{game['away_score']} - "
                f"{game['home_score']}"
            )


            if game[
                "start_time"
            ]:

                print(
                    f"Start: "
                    f"{game['start_time']}"
                )


            if game[
                "latest_goal"
            ]:

                goal = game[
                    "latest_goal"
                ]


                print(
                    f"Latest goal: "
                    f"{goal['team']} - "
                    f"{goal['scorer']}"
                )


                if goal[
                    "assists"
                ]:

                    print(
                        "Assists: "
                        + ", ".join(
                            goal["assists"]
                        )
                    )


                print(
                    f"Time: "
                    f"P{goal['period']} "
                    f"{goal['time']}"
                )