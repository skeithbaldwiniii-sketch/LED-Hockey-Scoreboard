import ast
from pathlib import Path


def test_pregame_odds_are_restricted_to_nhl():
    tree = ast.parse(
        Path(__file__).with_name("led_hockey.py").read_text(
            encoding="utf-8-sig"
        )
    )

    odds_conditions = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue

        body = ast.Module(body=node.body, type_ignores=[])
        if "odds_snapshot.get_for_game" in ast.unparse(body):
            condition = ast.unparse(node.test)
            if "game.get('status') == 'PREGAME'" in condition:
                odds_conditions.append(condition)

    assert len(odds_conditions) == 1

    condition = odds_conditions[0]
    assert "game.get('league') == 'NHL'" in condition
    assert "mode != 'MORNING_RESULTS'" in condition
