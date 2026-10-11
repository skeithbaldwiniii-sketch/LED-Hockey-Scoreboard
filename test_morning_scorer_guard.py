import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


def run_scorer_guard(goals, scorer_index):
    source = Path(__file__).with_name("led_hockey.py")
    tree = ast.parse(source.read_text(encoding="utf-8-sig"))

    guards = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.Name)
        and node.test.id == "games"
        and any(
            isinstance(statement, ast.Assign)
            and any(
                isinstance(target, ast.Name)
                and target.id == "current_goals"
                for target in statement.targets
            )
            for statement in node.body
        )
    ]

    assert len(guards) == 1, "Expected one scorer-index safeguard"

    module = ast.fix_missing_locations(
        ast.Module(body=[guards[0]], type_ignores=[])
    )

    state = {
        "games": [{"goals": goals}],
        "current_index": 0,
        "morning_scorer_index": scorer_index,
        "morning_animation_key": "previous-animation",
        "last_morning_change": 10.0,
        "time": SimpleNamespace(monotonic=lambda: 100.0),
    }

    exec(compile(module, str(source), "exec"), state)
    return state


@pytest.mark.parametrize(
    "goals,index,expected_index,should_reset",
    [
        ([1, 2, 3], 4, 0, True),
        ([1, 2, 3], 2, 2, False),
        ([], 2, 0, True),
    ],
)
def test_morning_scorer_index_after_refresh(
    goals, index, expected_index, should_reset
):
    state = run_scorer_guard(goals, index)

    assert state["morning_scorer_index"] == expected_index

    if should_reset:
        assert state["morning_animation_key"] is None
        assert state["last_morning_change"] == 100.0
    else:
        assert state["morning_animation_key"] == "previous-animation"
        assert state["last_morning_change"] == 10.0
