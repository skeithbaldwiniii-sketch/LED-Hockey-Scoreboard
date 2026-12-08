"""
PWHL regular-season standings provider.

Data only. Does not initialize or modify the LED display.
"""

import json
from urllib.parse import (
    urlsplit, parse_qsl, urlencode, urlunsplit
)

import requests
from http_config import CA_BUNDLE
from led_data import PWHL_SCHEDULE_URL


PWHL_SEASON_ID = "11"


def _to_int(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return 0


def _decode_response(raw):
    raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("(")
        end = raw.rfind(")")

        if start < 0 or end <= start:
            raise

        return json.loads(raw[start + 1:end])


def _find_rows(obj):
    if isinstance(obj, list):
        if any(
            isinstance(row, dict)
            and row.get("team_code")
            for row in obj
        ):
            return obj

        for item in obj:
            found = _find_rows(item)
            if found is not None:
                return found

    elif isinstance(obj, dict):
        for value in obj.values():
            found = _find_rows(value)
            if found is not None:
                return found

    return None


def get_pwhl_standings(season_id=PWHL_SEASON_ID):
    parts = urlsplit(PWHL_SCHEDULE_URL)
    params = dict(parse_qsl(parts.query))

    params.update({
        "feed": "modulekit",
        "view": "statviewtype",
        "stat": "conference",
        "type": "standings",
        "season_id": str(season_id),
    })

    url = urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(params),
        "",
    ))

    response = requests.get(
        url,
        timeout=15,
        verify=CA_BUNDLE,
    )
    response.raise_for_status()

    data = _decode_response(response.text)
    rows = _find_rows(data)

    if rows is None:
        raise ValueError("PWHL standings rows not found")

    standings = {}
    conference = None

    for row in rows:
        if not isinstance(row, dict):
            continue

        code = str(row.get("team_code") or "").strip().upper()

        if not code:
            name = str(row.get("name") or "").strip()

            if "conference" in name.lower():
                conference = name

            continue

        games_played = _to_int(row.get("games_played"))

        standings[code] = {
            "team_code": code,
            "name": row.get("name"),
            "conference": conference,
            "games_played": games_played,
            "games_remaining": _to_int(
                row.get("games_remaining")
            ),
            "points": _to_int(row.get("points")),
            "rank": (
                _to_int(row.get("rank"))
                if games_played > 0
                else None
            ),
            "regulation_wins": _to_int(
                row.get("regulation_wins")
            ),
            "non_reg_wins": _to_int(
                row.get("non_reg_wins")
            ),
            "losses": _to_int(row.get("losses")),
            "non_reg_losses": _to_int(
                row.get("non_reg_losses")
            ),
        }

    return standings


if __name__ == "__main__":
    standings = get_pwhl_standings()

    print("PWHL REGULAR-SEASON STANDINGS")
    print("Teams:", len(standings))

    for team in standings.values():
        print(
            team["conference"],
            "|", team["team_code"],
            "| GP:", team["games_played"],
            "| PTS:", team["points"],
            "| RANK:", team["rank"],
        )
