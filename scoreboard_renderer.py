# ============================================================
# scoreboard_renderer.py
#
# Pure 64x32 scoreboard rendering.
#
# This file knows NOTHING about:
#   - Tkinter
#   - Raspberry Pi
#   - rgbmatrix
#   - APIs
#
# It simply turns game data into a 64x32 RGB pixel buffer.
# ============================================================

WIDTH = 64
HEIGHT = 32


# ============================================================
# COLORS
# ============================================================

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GRAY = (120, 120, 120)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
YELLOW = (255, 220, 0)
ORANGE = (255, 120, 0)


# ============================================================
# TEAM COLORS
#
# These can be expanded as needed.
# ============================================================

TEAM_COLORS = {

    # NHL
    "ANA": (252, 76, 0),
    "BOS": (255, 184, 0),
    "BUF": (0, 38, 84),
    "CGY": (200, 16, 46),
    "CAR": (204, 0, 0),
    "CHI": (207, 10, 44),
    "COL": (109, 32, 119),
    "CBJ": (0, 38, 84),
    "DAL": (0, 104, 71),
    "DET": (206, 17, 38),
    "EDM": (252, 76, 0),
    "FLA": (200, 16, 46),
    "LAK": (162, 170, 173),
    "MIN": (21, 71, 52),
    "MTL": (175, 30, 45),
    "NSH": (255, 184, 28),
    "NJD": (206, 17, 38),
    "NYI": (0, 83, 155),
    "NYR": (0, 56, 168),
    "OTT": (196, 18, 48),
    "PHI": (247, 73, 2),
    "PIT": (252, 181, 20),
    "SEA": (153, 214, 214),
    "SJS": (0, 109, 117),
    "STL": (0, 47, 135),
    "TBL": (0, 40, 104),
    "TOR": (0, 32, 91),
    "UTA": (105, 45, 134),
    "VAN": (0, 88, 122),
    "VGK": (185, 151, 91),
    "WSH": (200, 16, 46),
    "WPG": (4, 30, 66),

    # PWHL — LED-readable colors, canonical VGS code.
    "BOS_PWHL": (50, 180, 135),
    "MIN_PWHL": (157, 104, 230),
    "MTL_PWHL": (202, 70, 100),
    "NY_PWHL": (45, 194, 184),
    "OTT_PWHL": (230, 45, 65),
    "TOR_PWHL": (75, 128, 235),
    "SEA_PWHL": (95, 175, 166),
    "VAN_PWHL": (75, 150, 213),
    "DET_PWHL": (205, 210, 218),
    "HAM_PWHL": (230, 132, 70),
    "VGS_PWHL": (96, 187, 91),
    "SJ_PWHL": (49, 164, 218),
}


# ============================================================
# 5x7 FONT
# ============================================================

FONT_5X7 = {

    "A": [
        "01110",
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
        "10001",
    ],

    "B": [
        "11110",
        "10001",
        "10001",
        "11110",
        "10001",
        "10001",
        "11110",
    ],

    "C": [
        "01111",
        "10000",
        "10000",
        "10000",
        "10000",
        "10000",
        "01111",
    ],

    "D": [
        "11110",
        "10001",
        "10001",
        "10001",
        "10001",
        "10001",
        "11110",
    ],

    "E": [
        "11111",
        "10000",
        "10000",
        "11110",
        "10000",
        "10000",
        "11111",
    ],

    "F": [
        "11111",
        "10000",
        "10000",
        "11110",
        "10000",
        "10000",
        "10000",
    ],

    "G": [
        "01111",
        "10000",
        "10000",
        "10111",
        "10001",
        "10001",
        "01111",
    ],

    "H": [
        "10001",
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
        "10001",
    ],

    "I": [
        "11111",
        "00100",
        "00100",
        "00100",
        "00100",
        "00100",
        "11111",
    ],

    "J": [
        "00111",
        "00010",
        "00010",
        "00010",
        "00010",
        "10010",
        "01100",
    ],

    "K": [
        "10001",
        "10010",
        "10100",
        "11000",
        "10100",
        "10010",
        "10001",
    ],

    "L": [
        "10000",
        "10000",
        "10000",
        "10000",
        "10000",
        "10000",
        "11111",
    ],

    "M": [
        "10001",
        "11011",
        "10101",
        "10101",
        "10001",
        "10001",
        "10001",
    ],

    "N": [
        "10001",
        "11001",
        "11001",
        "10101",
        "10011",
        "10011",
        "10001",
    ],

    "O": [
        "01110",
        "10001",
        "10001",
        "10001",
        "10001",
        "10001",
        "01110",
    ],

    "P": [
        "11110",
        "10001",
        "10001",
        "11110",
        "10000",
        "10000",
        "10000",
    ],

    "Q": [
        "01110",
        "10001",
        "10001",
        "10001",
        "10101",
        "10010",
        "01101",
    ],

    "R": [
        "11110",
        "10001",
        "10001",
        "11110",
        "10100",
        "10010",
        "10001",
    ],

    "S": [
        "01111",
        "10000",
        "10000",
        "01110",
        "00001",
        "00001",
        "11110",
    ],

    "T": [
        "11111",
        "00100",
        "00100",
        "00100",
        "00100",
        "00100",
        "00100",
    ],

    "U": [
        "10001",
        "10001",
        "10001",
        "10001",
        "10001",
        "10001",
        "01110",
    ],

    "V": [
        "10001",
        "10001",
        "10001",
        "10001",
        "10001",
        "01010",
        "00100",
    ],

    "W": [
        "10001",
        "10001",
        "10001",
        "10101",
        "10101",
        "11011",
        "10001",
    ],

    "X": [
        "10001",
        "10001",
        "01010",
        "00100",
        "01010",
        "10001",
        "10001",
    ],

    "Y": [
        "10001",
        "10001",
        "01010",
        "00100",
        "00100",
        "00100",
        "00100",
    ],

    "Z": [
        "11111",
        "00001",
        "00010",
        "00100",
        "01000",
        "10000",
        "11111",
    ],

    "0": [
        "01110",
        "10001",
        "10011",
        "10101",
        "11001",
        "10001",
        "01110",
    ],

    "1": [
        "00100",
        "01100",
        "00100",
        "00100",
        "00100",
        "00100",
        "01110",
    ],

    "2": [
        "01110",
        "10001",
        "00001",
        "00010",
        "00100",
        "01000",
        "11111",
    ],

    "3": [
        "11110",
        "00001",
        "00001",
        "01110",
        "00001",
        "00001",
        "11110",
    ],

    "4": [
        "00010",
        "00110",
        "01010",
        "10010",
        "11111",
        "00010",
        "00010",
    ],

    "5": [
        "11111",
        "10000",
        "10000",
        "11110",
        "00001",
        "00001",
        "11110",
    ],

    "6": [
        "01110",
        "10000",
        "10000",
        "11110",
        "10001",
        "10001",
        "01110",
    ],

    "7": [
        "11111",
        "00001",
        "00010",
        "00100",
        "01000",
        "01000",
        "01000",
    ],

    "8": [
        "01110",
        "10001",
        "10001",
        "01110",
        "10001",
        "10001",
        "01110",
    ],

    "9": [
        "01110",
        "10001",
        "10001",
        "01111",
        "00001",
        "00001",
        "01110",
    ],

    "!": [
        "00100",
        "00100",
        "00100",
        "00100",
        "00100",
        "00000",
        "00100",
    ],

    "-": [
        "00000",
        "00000",
        "00000",
        "11111",
        "00000",
        "00000",
        "00000",
    ],

    ":": [
        "00000",
        "00100",
        "00100",
        "00000",
        "00100",
        "00100",
        "00000",
    ],

    ".": [
        "00000",
        "00000",
        "00000",
        "00000",
        "00000",
        "00110",
        "00110",
    ],

    "@": [
        "01110",
        "10001",
        "10111",
        "10101",
        "10111",
        "10000",
        "01110",
    ],

    "/": [
        "00001",
        "00010",
        "00010",
        "00100",
        "01000",
        "01000",
        "10000",
    ],

    " ": [
        "00000",
        "00000",
        "00000",
        "00000",
        "00000",
        "00000",
        "00000",
    ],
}


# ============================================================
# 3x5 FONT
#
# Used for compact information such as:
#   @
#   P2 08:42
# ============================================================

FONT_3X5 = {

    "A": [
        "010",
        "101",
        "111",
        "101",
        "101",
    ],

    "B": [
        "110",
        "101",
        "110",
        "101",
        "110",
    ],

    "C": [
        "011",
        "100",
        "100",
        "100",
        "011",
    ],

    "D": [
        "110",
        "101",
        "101",
        "101",
        "110",
    ],

    "E": [
        "111",
        "100",
        "110",
        "100",
        "111",
    ],

    "F": [
        "111",
        "100",
        "110",
        "100",
        "100",
    ],

    "G": [
        "011",
        "100",
        "101",
        "101",
        "011",
    ],

    "H": [
        "101",
        "101",
        "111",
        "101",
        "101",
    ],

    "I": [
        "111",
        "010",
        "010",
        "010",
        "111",
    ],

    "J": [
        "001",
        "001",
        "001",
        "101",
        "010",
    ],

    "K": [
        "101",
        "110",
        "100",
        "110",
        "101",
    ],

    "L": [
        "100",
        "100",
        "100",
        "100",
        "111",
    ],

    "M": [
        "10001",
        "11011",
        "10101",
        "10001",
        "10001",
    ],

    "N": [
        "101",
        "111",
        "111",
        "111",
        "101",
    ],

    "O": [
        "010",
        "101",
        "101",
        "101",
        "010",
    ],

    "P": [
        "110",
        "101",
        "110",
        "100",
        "100",
    ],

    "Q": [
        "010",
        "101",
        "101",
        "011",
        "001",
    ],

    "R": [
        "110",
        "101",
        "110",
        "101",
        "101",
    ],

    "S": [
        "011",
        "100",
        "010",
        "001",
        "110",
    ],

    "T": [
        "111",
        "010",
        "010",
        "010",
        "010",
    ],

    "U": [
        "101",
        "101",
        "101",
        "101",
        "010",
    ],

    "V": [
        "101",
        "101",
        "101",
        "010",
        "010",
    ],

    "W": [
        "101",
        "101",
        "101",
        "111",
        "101",
    ],

    "X": [
        "101",
        "101",
        "010",
        "101",
        "101",
    ],

    "Y": [
        "101",
        "101",
        "010",
        "010",
        "010",
    ],

    "Z": [
        "111",
        "001",
        "010",
        "100",
        "111",
    ],

    "0": [
        "010",
        "101",
        "111",
        "101",
        "010",
    ],

    "1": [
        "010",
        "110",
        "010",
        "010",
        "111",
    ],

    "2": [
        "110",
        "001",
        "010",
        "100",
        "111",
    ],

    "3": [
        "110",
        "001",
        "010",
        "001",
        "110",
    ],

    "4": [
        "101",
        "101",
        "111",
        "001",
        "001",
    ],

    "5": [
        "111",
        "100",
        "110",
        "001",
        "110",
    ],

    "6": [
        "011",
        "100",
        "110",
        "101",
        "010",
    ],

    "7": [
        "111",
        "001",
        "010",
        "010",
        "010",
    ],

    "8": [
        "010",
        "101",
        "010",
        "101",
        "010",
    ],

    "9": [
        "010",
        "101",
        "011",
        "001",
        "110",
    ],

    " ": [
        "000",
        "000",
        "000",
        "000",
        "000",
    ],

    "-": [
        "000",
        "000",
        "111",
        "000",
        "000",
    ],

    "+": [
        "000",
        "010",
        "111",
        "010",
        "000",
    ],

    ":": [
        "000",
        "010",
        "000",
        "010",
        "000",
    ],

    ".": [
        "000",
        "000",
        "000",
        "000",
        "010",
    ],

    "@": [
        "010",
        "101",
        "111",
        "100",
        "011",
    ],

    "/": [
        "001",
        "001",
        "010",
        "100",
        "100",
    ],

    "!": [
        "010",
        "010",
        "010",
        "000",
        "010",
    ],
}


# ============================================================
# PIXEL BUFFER
# ============================================================

def new_frame():
    """Create a blank 64x32 RGB frame."""
    return [
        [BLACK for _ in range(WIDTH)]
        for _ in range(HEIGHT)
    ]


def set_pixel(frame, x, y, color):
    """Safely set one pixel."""
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        frame[y][x] = color


# ============================================================
# TEXT FUNCTIONS
# ============================================================

def text_width(text, font=FONT_5X7, spacing=1):
    """Return the width of a string in pixels."""
    width = 0

    for char in text.upper():
        glyph = font.get(char, font.get(" "))
        width += len(glyph[0]) + spacing

    if text:
        width -= spacing

    return width


def draw_text(frame, x, y, text, color=WHITE, font=FONT_5X7, spacing=1):
    """Draw text at x/y."""
    cursor_x = x

    for char in text.upper():

        glyph = font.get(char, font.get(" "))

        for row, line in enumerate(glyph):
            for col, pixel in enumerate(line):

                if pixel == "1":
                    set_pixel(
                        frame,
                        cursor_x + col,
                        y + row,
                        color
                    )

        cursor_x += len(glyph[0]) + spacing


def draw_text_center(
    frame,
    y,
    text,
    color=WHITE,
    font=FONT_5X7,
    spacing=1
):
    """Draw text horizontally centered."""
    width = text_width(text, font, spacing)
    x = (WIDTH - width) // 2
    draw_text(frame, x, y, text, color, font, spacing)


def fit_text(text, max_width, font=FONT_5X7, spacing=1):
    """
    Return the longest version of text that fits.

    If necessary, progressively abbreviate long names.
    """

    text = text.upper()

    if text_width(text, font, spacing) <= max_width:
        return text

    # Try initials + last name.
    parts = text.split()

    if len(parts) >= 2:

        abbreviated = []

        for part in parts[:-1]:
            if part:
                abbreviated.append(part[0] + ".")

        abbreviated.append(parts[-1])

        candidate = " ".join(abbreviated)

        if text_width(candidate, font, spacing) <= max_width:
            return candidate

        text = candidate

    # Hard truncate if still too long.
    result = ""

    for char in text:
        candidate = result + char

        if text_width(candidate, font, spacing) <= max_width:
            result = candidate
        else:
            break

    return result.rstrip()


# ============================================================
# TEAM COLOR
# ============================================================

def get_team_color(team, league=None):
    code = str(team or "").strip().upper()

    if str(league or "").upper() == "PWHL":
        if code == "VEG":
            code = "VGS"
        return TEAM_COLORS.get(f"{code}_PWHL", WHITE)

    return TEAM_COLORS.get(display_team_name(str(team or "").strip(), "NHL").upper(), WHITE)


# ============================================================
# LEAGUE HEADER
# ============================================================

def draw_league(frame, league):
    draw_text_center(
        frame,
        1,
        league,
        WHITE,
        FONT_3X5
    )


# ============================================================
# DISPLAY TEAM NAME
# ============================================================

NHL_DISPLAY_CODES = {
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
    "Seattle Kraken": "SEA",
    "San Jose Sharks": "SJS",
    "St Louis Blues": "STL",
    "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL",
    "Toronto Maple Leafs": "TOR",
    "Utah Mammoth": "UTA",
    "Vancouver Canucks": "VAN",
    "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH",
    "Winnipeg Jets": "WPG",
}


def display_team_name(team, league=None):
    """
    Return the compact display name used by the 64x32 LED.

    NHL games use the standard three-letter team code.
    PWHL and unknown names remain unchanged.
    """

    if not team:
        return ""

    if league == "NHL":
        return NHL_DISPLAY_CODES.get(
            team,
            team
        )

    return team


# ============================================================
# PREGAME
# ============================================================

def render_pregame(game):

    frame = new_frame()

    league = game.get("league", "")
    away = display_team_name(
        game.get("away", ""),
        league
    )
    home = display_team_name(
        game.get("home", ""),
        league
    )
    start_time = game.get("start_time")

    draw_league(
        frame,
        league
    )

    # --------------------------------------------------------
    # Team colors
    #
    # Use the compact display code so the existing TEAM_COLORS
    # table continues to work.
    # --------------------------------------------------------

    away_color = get_team_color(
        away,
        league
    )

    home_color = get_team_color(
        home,
        league
    )

    # --------------------------------------------------------
    # Team positions
    #
    # Left team: x=0..27
    # Center @:   x=31
    # Right team: x=37..63
    #
    # Three-letter NHL codes fit comfortably in their
    # respective areas.
    # --------------------------------------------------------

    away_width = text_width(
        away,
        FONT_5X7
    )

    home_width = text_width(
        home,
        FONT_5X7
    )

    away_x = max(
        0,
        (27 - away_width) // 2
    )

    home_x = 37 + max(
        0,
        (27 - home_width) // 2
    )

    draw_text(
        frame,
        away_x,
        13,
        away,
        away_color
    )

    # --------------------------------------------------------
    # @
    # --------------------------------------------------------

    draw_text(
        frame,
        31,
        14,
        "@",
        WHITE,
        FONT_3X5
    )

    # --------------------------------------------------------
    # Home team
    # --------------------------------------------------------

    draw_text(
        frame,
        home_x,
        13,
        home,
        home_color
    )

    # --------------------------------------------------------
    # Start time
    # --------------------------------------------------------

    if start_time:
        time_text = str(start_time)
    else:
        time_text = "TBD"

    draw_text_center(
        frame,
        25,
        time_text,
        WHITE,
        FONT_3X5
    )

    return frame


# ============================================================
# LIVE
# ============================================================

def render_live(game):

    frame = new_frame()

    league = game.get("league", "")
    away = game.get("away", "")
    home = game.get("home", "")

    # Use compact NHL display codes for the 64x32 scoreboard.
    # Keep the original full names in the game data for API matching.
    display_away = display_team_name(away, league)
    display_home = display_team_name(home, league)

    away_score = game.get("away_score", 0)
    home_score = game.get("home_score", 0)

    period = game.get("period")
    clock = game.get("clock")

    draw_league(frame, league)

    # --------------------------------------------------------
    # Teams
    # --------------------------------------------------------

    away_color = get_team_color(away, league)
    home_color = get_team_color(home, league)

    draw_text(
        frame,
        2,
        13,
        display_away,
        away_color
    )

    score_text = f"{away_score} - {home_score}"

    draw_text_center(
        frame,
        14,
        score_text,
        WHITE,
	FONT_3X5
    )

    draw_text(
        frame,
        47,
        13,
        display_home,
        home_color
    )

    # --------------------------------------------------------
    # Period / clock
    # --------------------------------------------------------

    if game.get("in_intermission", False):

        status = fit_text("INTERMISSION", 60, FONT_3X5)

        draw_text_center(
            frame,
            23,
            status,
            YELLOW,
            FONT_3X5
        )

    elif period is not None and clock:

        status = f"P{period} {clock}"

        draw_text_center(
            frame,
            23,
            status,
            WHITE,
            FONT_3X5
        )

    return frame


# ============================================================
# FINAL
def render_three_stars(three_stars):
    """Render the NHL's ranked Three Stars in a compact 64x32 layout.

    The API list already provides the first/second/third star ordering,
    so row numbers are omitted. Names use team colors, and statistics
    are right-aligned in white. Goalies show single-game save percentage
    in familiar hockey notation, e.g. .947 or 1.000.
    """

    frame = new_frame()

    draw_text_center(
        frame,
        1,
        "THREE STARS",
        WHITE,
        FONT_3X5,
    )

    if not three_stars:
        return frame

    for index, star in enumerate(three_stars[:3]):
        y = 9 + index * 7

        name_value = star.get("name") or {}
        if isinstance(name_value, dict):
            name = str(name_value.get("default") or "")
        else:
            name = str(name_value)

        team = star.get("teamAbbrev", "")
        player_color = get_team_color(team, "NHL")

        position = str(
            star.get("position") or star.get("positionCode") or ""
        ).upper()

        if position in {"G", "GOALIE"}:
            save_pct = None
            for key in ("savePctg", "savePercentage", "savePct"):
                value = star.get(key)
                if value is None or value == "":
                    continue
                try:
                    candidate = float(value)
                except (TypeError, ValueError):
                    continue
                if 0.0 <= candidate <= 1.0:
                    save_pct = candidate
                    break

            # Fallback for records with per-game saves and shots faced.
            if save_pct is None:
                try:
                    saves = int(star.get("saves"))
                    shots = int(star.get("shotsAgainst"))
                    if 0 < shots and 0 <= saves <= shots:
                        save_pct = saves / shots
                except (TypeError, ValueError):
                    pass

            stat_text = (
                f"{save_pct:.3f}".lstrip("0")
                if save_pct is not None else ""
            )
        else:
            goals = star.get("goals", 0) or 0
            assists = star.get("assists", 0) or 0
            points = star.get("points", 0) or 0

            if goals and assists:
                stat_text = f"{goals}G {assists}A"
            elif goals:
                stat_text = f"{goals}G"
            elif assists:
                stat_text = f"{assists}A"
            elif points:
                stat_text = f"{points}P"
            else:
                stat_text = ""

        # Right-align the statistic against the last LED column.
        # Leave at least a 2-pixel gap between name and statistic;
        # use any remaining pixels for the player's name.
        stat_x = WIDTH - 1 - text_width(stat_text, FONT_3X5) if stat_text else WIDTH
        name_max_width = max(0, stat_x - 3) if stat_text else WIDTH - 2
        # Preserve the full surname where removing one optional space
        # between initial and surname is enough to make it fit.
        if text_width(name, FONT_3X5) > name_max_width:
            compact_name = name.replace(". ", ".")
            if text_width(compact_name, FONT_3X5) <= name_max_width:
                name = compact_name
        name = fit_text(name, name_max_width, FONT_3X5)

        if name:
            draw_text(frame, 1, y, name, player_color, FONT_3X5)

        if stat_text:
            draw_text(frame, stat_x, y, stat_text, WHITE, FONT_3X5)

    return frame


# ============================================================

def render_final(game, scorer=None):

    frame = new_frame()

    league = game.get("league", "")
    away = game.get("away", "")
    home = game.get("home", "")

    # Use compact display codes for the 64x32 scoreboard.
    # Keep the original full names in the game data.
    display_away = display_team_name(away, league)
    display_home = display_team_name(home, league)

    away_score = game.get("away_score", 0)
    home_score = game.get("home_score", 0)

    draw_text_center(
        frame,
        1,
        f"{league} FINAL",
        WHITE,
        FONT_3X5
    )

    away_color = get_team_color(away, league)
    home_color = get_team_color(home, league)

    draw_text(
        frame,
        2,
        14,
        display_away,
        away_color
    )

    draw_text_center(
        frame,
        15,
        f"{away_score} - {home_score}",
        WHITE,
        FONT_3X5
    )

    draw_text(
        frame,
        47,
        14,
        display_home,
        home_color
    )

    # --------------------------------------------------------
    # GOAL SCORER
    # --------------------------------------------------------

    if scorer:
        scorer_name = format_scorer_name(scorer.get("scorer", ""))
        scoring_team = scorer.get("team", "")
        scorer_color = get_team_color(scoring_team, league)

        if scorer_name:
            draw_text_center(
                frame,
                24,
                scorer_name,
                scorer_color,
                FONT_3X5
            )

    return frame


# ============================================================
# GOAL ALERT
# ============================================================

def format_scorer_name(name):
    """Format a full player name as first initial + last name.

    Normalize accented characters to ASCII for reliable LED display.
    """

    if not name:
        return ""

    import unicodedata

    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")

    parts = name.strip().split()

    if len(parts) < 2:
        return name.strip()

    return f"{parts[0][0]}. {' '.join(parts[1:])}"


def render_goal(game, goal):

    frame = new_frame()

    league = game.get("league", "")

    scoring_team = goal.get(
        "team",
        ""
    )

    scorer = goal.get(
        "scorer",
        ""
    )

    assists = goal.get(
        "assists",
        []
    )

    period = goal.get(
        "period"
    )

    clock = goal.get(
        "time"
    )

    # --------------------------------------------------------
    # GOAL!
    # --------------------------------------------------------

    draw_text_center(
        frame,
        1,
        "GOAL!",
        YELLOW,
        FONT_3X5
    )

    # --------------------------------------------------------
    # Scoring team
    # --------------------------------------------------------

    team_color = get_team_color(
        scoring_team,
        league
    )

    draw_text_center(
        frame,
        9,
        scoring_team,
        team_color,
        FONT_3X5
    )

    # --------------------------------------------------------
    # Scorer
    # --------------------------------------------------------

    scorer_text = fit_text(
        format_scorer_name(scorer),
        60,
        FONT_3X5
    )

    scorer_width = text_width(
        scorer_text,
        FONT_3X5
    )

    scorer_x = max(
        0,
        (WIDTH - scorer_width) // 2 - 2
    )

    draw_text(
        frame,
        scorer_x,
        15,
        scorer_text,
        WHITE,
        FONT_3X5
    )

    # --------------------------------------------------------
    # Assists
    # --------------------------------------------------------

    if assists:

        assist_text = " / ".join(
            fit_text(
                assist,
                20
            )
            for assist in assists
        )

        assist_text = fit_text(
            assist_text,
            62,
            FONT_3X5
        )

        draw_text_center(
            frame,
            21,
            assist_text,
            WHITE,
            FONT_3X5
        )

    # --------------------------------------------------------
    # Period / time
    # --------------------------------------------------------

    if period is not None and clock:

        status = f"P{period} {clock}"

        draw_text_center(
            frame,
            27,
            status,
            WHITE,
            FONT_3X5
        )

    return frame


def render_goal_spotlight(game, goal):
    """Render a compact player-focused goal card on the right panel."""
    frame = new_frame()

    league = game.get("league", "")
    team = goal.get("team", "")
    scorer = format_scorer_name(goal.get("scorer") or "Unknown")
    assists = [
        format_scorer_name(name)
        for name in (goal.get("assists") or [])
        if name
    ]
    period = goal.get("period")
    clock = goal.get("time")

    # Header
    draw_text_center(frame, 1, "LATEST GOAL", YELLOW, FONT_3X5)

    # Scorer takes the place previously occupied by the team-name row.
    team_color = get_team_color(team, league) if team else WHITE
    scorer_text = fit_text(scorer, 62, FONT_3X5)
    draw_text_center(frame, 8, scorer_text, team_color, FONT_3X5)

    # Each assist gets its own row where possible.
    if assists:
        if len(assists) == 1:
            draw_text_center(
                frame, 17, fit_text(assists[0], 64, FONT_3X5),
                WHITE, FONT_3X5,
            )
        else:
            draw_text_center(
                frame, 15, fit_text(assists[0], 64, FONT_3X5),
                WHITE, FONT_3X5,
            )
            draw_text_center(
                frame, 21, fit_text(assists[1], 64, FONT_3X5),
                WHITE, FONT_3X5,
            )
            if len(assists) > 2:
                draw_text_center(
                    frame, 26, fit_text("+" + str(len(assists) - 2) + " MORE", 62, FONT_3X5),
                    GRAY, FONT_3X5,
                )
    else:
        draw_text_center(frame, 19, "UNASSISTED", GRAY, FONT_3X5)

    # Period and game clock stay at the bottom.
    if period is not None and clock:
        status = f"P{period} {clock}"
    elif period is not None:
        status = f"PERIOD {period}"
    else:
        status = ""

    if status:
        draw_text_center(frame, 27, status, GRAY, FONT_3X5)

    return frame


# ============================================================
# NO GAMES
# ============================================================

def render_no_games():

    frame = new_frame()

    draw_text_center(
        frame,
        13,
        "NO GAMES",
        WHITE
    )

    return frame


# ============================================================
# GENERIC GAME RENDERER
# ============================================================

def render_game(game):

    status = game.get(
        "status",
        "PREGAME"
    )

    if status == "LIVE":
        return render_live(game)

    if status == "FINAL":
        return render_final(game)

    return render_pregame(game)
