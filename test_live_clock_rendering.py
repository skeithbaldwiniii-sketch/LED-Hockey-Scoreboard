"""Offline tests for production LED live-game status rendering."""

from unittest.mock import patch

import pytest
import scoreboard_renderer as renderer


@pytest.mark.parametrize(
    "period, clock, intermission, expected",
    [
        (2, "08:35", False, ["P2 08:35"]),
        (2, None, False, []),
        (None, "08:35", False, []),
        (None, None, False, []),
        (2, None, True, ["INTERMISSION"]),
    ],
)
def test_live_status_rendering(
    period, clock, intermission, expected
):
    game = {
        "league": "NHL",
        "game_id": 999999,
        "away": "BOS",
        "home": "NYR",
        "away_score": 2,
        "home_score": 1,
        "status": "LIVE",
        "period": period,
        "clock": clock,
        "in_intermission": intermission,
    }

    # Record text drawing while still executing the real renderer.
    with patch.object(
        renderer,
        "draw_text_center",
        wraps=renderer.draw_text_center,
    ) as draw_spy:
        frame = renderer.render_game(game)

    # Validate actual production frame dimensions.
    assert len(frame) == 32
    assert all(len(row) == 64 for row in frame)

    # Status text is drawn at row 23.
    status_lines = [
        call.args[2]
        for call in draw_spy.call_args_list
        if len(call.args) >= 3 and call.args[1] == 23
    ]

    assert status_lines == expected
