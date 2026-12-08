"""Recover PWHL goals from HockeyTech for live/final display."""

import re

import requests
from http_config import CA_BUNDLE

from pwhl_goal_coordinates import (
    URL,
    PARAMS,
    decode_events,
    extract_goal_locations,
    normalize_team,
)


def player_name(player):
    if not isinstance(player, dict):
        return ""

    return " ".join(
        str(player.get(field) or "").strip()
        for field in ("firstName", "lastName")
    ).strip()


def extract_game_goals(events):
    """
    Recover all goal records, including those without coordinates.
    Match valid coordinates by HockeyTech's game_goal_id.
    """
    coordinates = extract_goal_locations(events)
    goals = []

    for event in events:
        if not isinstance(event, dict):
            continue

        if str(event.get("event", "")).lower() != "goal":
            continue

        details = event.get("details") or {}

        if not isinstance(details, dict):
            continue

        goal_id = details.get("game_goal_id")

        if goal_id is None:
            continue

        scorer = player_name(details.get("scoredBy"))

        if not scorer:
            continue

        period = details.get("period")

        if isinstance(period, dict):
            period = (
                period.get("longName")
                or period.get("shortName")
                or period.get("id")
            )

        team = details.get("team")

        if isinstance(team, dict):
            team = team.get("abbreviation")

        assists = []

        for player in details.get("assists") or []:
            name = player_name(player)

            if name:
                assists.append(name)

        goal = {
            "goal_id": goal_id,
            "team": normalize_team(team),
            "scorer": scorer,
            "assists": assists,
            "period": str(period or "").strip(),
            "time": str(details.get("time") or "").strip(),
        }

        location = coordinates.get(str(goal_id))

        if location:
            goal["x"] = location["x"]
            goal["y"] = location["y"]

        goals.append(goal)

    return goals


def chronological_key(goal):
    """Sort by period and elapsed game-clock time."""
    period = str(goal.get("period") or "").upper().strip()

    match = re.match(r"^(\d+)", period)

    if match:
        period_number = int(match.group(1))
    elif period.startswith("OT"):
        match = re.search(r"\d+", period)
        period_number = (
            3 + int(match.group())
            if match else 4
        )
    elif period.startswith("SO"):
        period_number = 100
    else:
        period_number = 0

    clock = str(goal.get("time") or "")
    match = re.fullmatch(r"(\d+):(\d{2})", clock)

    if match:
        elapsed = int(match.group(1)) * 60 + int(match.group(2))
    else:
        elapsed = -1

    return period_number, elapsed


def latest_goal(goals):
    """Return the latest recorded scorer, or None."""
    if not goals:
        return None

    # Stable ordering retains feed order for equal timestamps.
    return max(goals, key=chronological_key)


def fetch_game_goals(game_id):
    """Fetch one game's goal records; call from a background worker."""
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

    return extract_game_goals(
        decode_events(response.text)
    )



def fetch_game_report(game_id):
    """Fetch goals and explicit shootout-event metadata."""
    response = requests.get(
        URL,
        params={**PARAMS, "game_id": game_id},
        timeout=15,
        verify=CA_BUNDLE,
    )
    response.raise_for_status()

    events = decode_events(response.text)

    shootout_events = sum(
        1 for event in events
        if isinstance(event, dict)
        and str(event.get("event") or "").lower() == "shootout"
    )

    return {
        "goals": extract_game_goals(events),
        "shootout_events": shootout_events,
    }
