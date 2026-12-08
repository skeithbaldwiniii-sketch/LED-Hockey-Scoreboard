"""Optional goal-shot locations from PWHL HockeyTech event feed."""

import json
import math

import requests
from http_config import CA_BUNDLE

URL = "https://lscluster.hockeytech.com/feed/index.php"

PARAMS = {
    "feed": "statviewfeed",
    "view": "gameCenterPlayByPlay",
    "key": "446521baf8c38984",
    "client_code": "pwhl",
    "site_id": "0",
    "league_id": "1",
}


def normalize_team(code):
    code = str(code or "").strip().upper()
    return "VGS" if code == "VEG" else code


def decode_events(body):
    """HockeyTech may label JSONP as application/json."""
    text = body.strip()

    try:
        events = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("(")
        end = text.rfind(")")

        if (
            start < 0
            or end <= start
            or text[end + 1:].strip() not in ("", ";")
        ):
            raise ValueError(
                "Unexpected HockeyTech response format"
            )

        events = json.loads(text[start + 1:end])

    if not isinstance(events, list):
        raise ValueError(
            "Expected PWHL play-by-play event list"
        )

    return events


def extract_goal_locations(events):
    """Return ID-indexed goals with valid locations."""
    result = {}

    for event in events:
        if (
            not isinstance(event, dict)
            or str(event.get("event", "")).lower() != "goal"
        ):
            continue

        details = event.get("details")

        if (
            not isinstance(details, dict)
            or details.get("game_goal_id") is None
        ):
            continue

        raw_x = details.get("xLocation")
        raw_y = details.get("yLocation")

        if isinstance(raw_x, bool) or isinstance(raw_y, bool):
            continue

        try:
            raw_x = float(raw_x)
            raw_y = float(raw_y)
        except (TypeError, ValueError):
            continue

        if not (
            math.isfinite(raw_x)
            and math.isfinite(raw_y)
        ):
            continue

        if not (
            0 <= raw_x <= 850
            and 0 <= raw_y <= 400
        ):
            continue

        x = raw_x / 850 * 200 - 100
        y = raw_y / 400 * 85 - 42.5

        if abs(y) > 42:
            continue

        period = details.get("period")

        if isinstance(period, dict):
            period = (
                period.get("longName")
                or period.get("shortName")
            )

        team = details.get("team")

        if isinstance(team, dict):
            team = team.get("abbreviation")

        goal_id = str(details["game_goal_id"])

        result[goal_id] = {
            "x": x,
            "y": y,
            "period": str(period or "").strip(),
            "time": str(details.get("time") or "").strip(),
            "team": normalize_team(team),
        }

    return result


def fetch_goal_locations(game_id):
    """Fetch validated PWHL goal locations for one game."""

    response = requests.get(
        URL,
        params={
            **PARAMS,
            "game_id": game_id,
        },
        timeout=15,
        verify=CA_BUNDLE,
    )

    response.raise_for_status()

    return extract_goal_locations(
        decode_events(response.text)
    )


def enrich_goal(goal, locations):
    """
    Attach coordinates only when the goal identity agrees.
    Preserve original scorer information.
    """

    enhanced = dict(goal)

    location = locations.get(
        str(goal.get("goal_id"))
    )

    if not location:
        return enhanced

    for field in ("period", "time"):
        left = str(
            goal.get(field) or ""
        ).strip().lower()

        right = str(
            location.get(field) or ""
        ).strip().lower()

        if left and right and left != right:
            return enhanced

    if (
        goal.get("team")
        and location.get("team")
        and normalize_team(goal["team"])
        != normalize_team(location["team"])
    ):
        return enhanced

    enhanced["x"] = location["x"]
    enhanced["y"] = location["y"]

    return enhanced
