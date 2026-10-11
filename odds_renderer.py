# ============================================================
# odds_renderer.py
#
# 64x32 compact NHL odds panel.
#
# Uses the existing scoreboard renderer's:
#   - fonts
#   - pixel buffer
#   - text functions
#   - NHL team colors
#
# Layout:
#
#   ML   +145      -165
#   PL   +1.5 -155 -1.5 +135
#   O/U  5.5       O -110
#
# No sportsbook names are displayed.
# ============================================================

from scoreboard_renderer import (
    new_frame,
    draw_text,
    draw_text_center,
    fit_text,
    get_team_color,
    FONT_3X5,
    WHITE,
    GRAY,
    YELLOW,
)


WIDTH = 64


# ============================================================
# ODDS FORMATTING
# ============================================================

def format_price(price):

    if price is None:
        return "---"

    try:
        value = int(price)
    except (TypeError, ValueError):
        return "---"

    if value > 0:
        return f"+{value}"

    return str(value)


def format_point(point):

    if point is None:
        return "---"

    try:
        value = float(point)
    except (TypeError, ValueError):
        return "---"

    if value.is_integer():
        return str(int(value))

    return str(value)


# ============================================================
# UNAVAILABLE
# ============================================================

def render_odds_unavailable():

    frame = new_frame()

    draw_text_center(
        frame,
        1,
        "ODDS",
        WHITE,
        FONT_3X5,
    )

    draw_text_center(
        frame,
        13,
        "UNAVAILABLE",
        YELLOW,
        FONT_3X5,
    )

    return frame


# ============================================================
# ODDS PANEL
# ============================================================

def render_odds(game, odds):

    if not isinstance(odds, dict) or not odds:
        return render_odds_unavailable()

    frame = new_frame()

    away = game.get("away", "")
    home = game.get("home", "")

    away_color = get_team_color(
        away,
        game.get("league"),
    )

    home_color = get_team_color(
        home,
        game.get("league"),
    )

    # --------------------------------------------------------
    # Header
    # --------------------------------------------------------

    draw_text(
        frame,
        1,
        1,
        "ML",
        WHITE,
        FONT_3X5,
    )

    # --------------------------------------------------------
    # MONEYLINE
    # --------------------------------------------------------

    ml = odds.get("ml")

    if not isinstance(ml, dict):
        ml = {}

    away_ml = ml.get(away)
    home_ml = ml.get(home)

    away_price = format_price(
        away_ml.get("price") if isinstance(away_ml, dict) else None
    )

    home_price = format_price(
        home_ml.get("price") if isinstance(home_ml, dict) else None
    )

    # Draw away and home moneyline prices.
    draw_text(
        frame,
        17,
        1,
        away_price,
        away_color,
        FONT_3X5,
    )

    draw_text(
        frame,
        46,
        1,
        home_price,
        home_color,
        FONT_3X5,
    )

# --------------------------------------------------------
    # PUCK LINE
    # --------------------------------------------------------
    # Show the shared spread once in white. Price signs provide
    # the directional information; prices retain team colors.
    # --------------------------------------------------------

    pl = odds.get("pl")

    if isinstance(pl, dict) and pl:
        away_point = pl.get("away_point")

        away_pl = format_price(
            pl.get("away_price")
        )

        home_pl = format_price(
            pl.get("home_price")
        )

        try:
            spread = abs(float(away_point))

            if spread.is_integer():
                spread_text = str(int(spread))
            else:
                spread_text = str(spread)

        except (TypeError, ValueError):
            spread_text = ""

        draw_text(
            frame,
            1,
            11,
            spread_text,
            WHITE,
            FONT_3X5,
        )

        draw_text(
            frame,
            17,
            11,
            away_pl,
            away_color,
            FONT_3X5,
        )

        draw_text(
            frame,
            46,
            11,
            home_pl,
            home_color,
            FONT_3X5,
        )

    else:
        draw_text(
            frame,
            1,
            11,
            "---",
            GRAY,
            FONT_3X5,
        )

    # --------------------------------------------------------
    # TOTAL
    #
    # Current approved design shows:
    #   O/U 5.5 O -110
    #
    # Over is displayed because the compact panel does not
    # have enough room to comfortably display both prices.
    # --------------------------------------------------------

    draw_text(
        frame,
        1,
        21,
        "O/U",
        WHITE,
        FONT_3X5,
    )

    total = odds.get("total")

    if isinstance(total, dict) and total:

        line = format_point(
            total.get("line")
        )

        over_price = format_price(
            total.get("over_price")
        )

        draw_text(
            frame,
            17,
            21,
            line,
            WHITE,
            FONT_3X5,
        )

        draw_text(
            frame,
            36,
            21,
            "O",
            WHITE,
            FONT_3X5,
        )

        draw_text(
            frame,
            44,
            21,
            over_price,
            WHITE,
            FONT_3X5,
        )

    else:

        draw_text(
            frame,
            18,
            21,
            "---",
            GRAY,
            FONT_3X5,
        )

    return frame
