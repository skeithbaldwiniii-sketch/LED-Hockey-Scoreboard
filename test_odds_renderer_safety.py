import pytest
import odds_renderer


GAME = {
    "league": "NHL",
    "status": "PREGAME",
    "away": "PHI",
    "home": "TBL",
}


@pytest.mark.parametrize(
    "odds",
    [
        {"ml": {"PHI": None, "TBL": {"price": -135}},
         "pl": None, "total": None},
        {"ml": {"PHI": {"price": 125}},
         "pl": {}, "total": {}},
        {"ml": [], "pl": ["invalid"], "total": "invalid"},
        None,
    ],
)
def test_partial_odds_render_without_crashing(odds):
    frame = odds_renderer.render_odds(GAME, odds)

    assert len(frame) == 32
    assert all(len(row) == 64 for row in frame)


@pytest.mark.parametrize(
    "missing_team,position",
    [
        ("PHI", (17, 1)),
        ("TBL", (46, 1)),
    ],
)
def test_missing_moneyline_uses_placeholder(
    monkeypatch, missing_team, position
):
    drawn = []

    def capture(frame, x, y, text, *args):
        drawn.append((x, y, text))

    monkeypatch.setattr(
        odds_renderer, "draw_text", capture
    )

    ml = {
        "PHI": {"price": 125},
        "TBL": {"price": -135},
    }
    ml[missing_team] = None

    odds_renderer.render_odds(
        GAME, {"ml": ml}
    )

    assert (*position, "---") in drawn


def test_missing_partial_market_prices_use_placeholders(
    monkeypatch,
):
    drawn = []

    def capture(frame, x, y, text, *args):
        drawn.append((x, y, text))

    monkeypatch.setattr(
        odds_renderer, "draw_text", capture
    )

    odds_renderer.render_odds(
        GAME,
        {
            "ml": {},
            "pl": {
                "away_point": 1.5,
                "away_price": None,
                "home_price": 120,
            },
            "total": {
                "line": 5.5,
                "over_price": None,
            },
        },
    )

    assert (17, 11, "---") in drawn
    assert (46, 11, "+120") in drawn
    assert (44, 21, "---") in drawn
