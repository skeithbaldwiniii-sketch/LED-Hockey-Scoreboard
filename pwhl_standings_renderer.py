"""Compact 64x32 PWHL pregame records display."""

from scoreboard_renderer import (
    new_frame,
    draw_text,
    text_width,
    get_team_color,
    FONT_3X5,
    FONT_5X7,
    WHITE,
    GRAY,
)


ALIASES = {
    "VEG": "VGS",
    "VGS": "VEG",
}


def lookup_team(standings, code):
    code = str(code or "").strip().upper()
    return (
        standings.get(code)
        or standings.get(ALIASES.get(code, ""))
    )


def format_record(team):
    if not team:
        return "-"

    try:
        # W includes regulation and overtime/shootout wins.
        wins = (
            int(team["regulation_wins"])
            + int(team["non_reg_wins"])
        )
        losses = int(team["losses"])
        otl = int(team["non_reg_losses"])
    except (KeyError, TypeError, ValueError):
        return "-"

    return f"{wins}-{losses}-{otl}"


def format_rank(team):
    if not team:
        return ""

    if int(team.get("games_played") or 0) == 0:
        return ""

    rank = team.get("rank")

    if rank is None:
        return ""

    return f"R{rank}"


def render_pwhl_standings(game, standings):
    frame = new_frame()

    for code, y in (
        (game.get("away", ""), 6),
        (game.get("home", ""), 20),
    ):
        code = str(code).upper()
        team = lookup_team(standings or {}, code)

        # Display-optimized colors for dark PWHL teams.
        color = get_team_color(code, "PWHL")
        record = format_record(team)
        rank = format_rank(team)

        # Team abbreviation: larger font.
        draw_text(
            frame, 1, y,
            code, color, FONT_5X7
        )

        # W-L-OTL record.
        record_x = 20
        record_y = y

        # Prefer clearer 5x7 digits; use 3x5 if needed.
        record_font = FONT_5X7
        if text_width(record, record_font) > 42:
            record_font = FONT_3X5

        draw_text(
            frame, record_x, record_y,
            record, WHITE, record_font
        )

        # Conference rank only when space permits.
        if rank:
            rank_width = text_width(
                rank, FONT_3X5
            )
            rank_x = 63 - rank_width

            record_end = (
                record_x
                + text_width(record, record_font)
            )

            if record_end + 2 <= rank_x:
                draw_text(
                    frame, rank_x, record_y,
                    rank, GRAY, FONT_3X5
                )

    return frame
