"""Verify the production controller's LIVE-only goal alert guard."""

import ast
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "status, should_skip",
    [
        ("LIVE", False),
        ("FINAL", True),
        ("PREGAME", True),
        ("POSTGAME", True),
        (None, True),
    ],
)
def test_goal_detection_excludes_non_live_games(status, should_skip):
    source = Path(__file__).with_name(
        "led_hockey.py"
    ).read_text(encoding="utf-8-sig")

    tree = ast.parse(source)

    loops = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.For)
        and isinstance(node.target, ast.Name)
        and node.target.id == "game"
        and isinstance(node.iter, ast.Name)
        and node.iter.id == "fresh_games"
    ]

    assert len(loops) == 1

    guard = loops[0].body[0]

    assert isinstance(guard, ast.If)
    assert any(
        isinstance(node, ast.Continue)
        for node in guard.body
    )

    expression = ast.Expression(body=guard.test)
    ast.fix_missing_locations(expression)

    condition = compile(expression, str(Path(__file__)), "eval")

    actual_skip = eval(
        condition,
        {"__builtins__": {}},
        {"game": {"status": status}},
    )

    assert actual_skip is should_skip
