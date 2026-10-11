import ast
from pathlib import Path


def _tree():
    return ast.parse(Path(__file__).with_name("led_hockey.py").read_text(encoding="utf-8"))


def _calls(tree, name):
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]


def test_controller_uses_fetch_status_helper_with_cache_and_mode():
    tree = _tree()
    calls = _calls(tree, "get_games_with_fetch_status")
    assert calls
    assert any({kw.arg for kw in call.keywords} >= {"cached_games", "mode"} for call in calls)


def test_live_goal_detection_uses_fresh_games():
    tree = _tree()
    source = Path(__file__).with_name("led_hockey.py").read_text(encoding="utf-8")
    goal_section = source.split("# GOAL DETECTION", 1)[1].split("# Detect NHL games that disappeared", 1)[0]
    assert "for game in fresh_games:" in goal_section
    assert "for game in new_games:" not in goal_section


def test_controller_preserves_merged_games_for_display_and_postgame_logic():
    tree = _tree()
    source = Path(__file__).with_name("led_hockey.py").read_text(encoding="utf-8")
    assert "carousel_games = list(new_games)" in source
    assert "games = carousel_games" in source


def test_controller_does_not_hardcode_linux_certificate_path():
    source = Path(__file__).with_name("led_hockey.py").read_text(encoding="utf-8")
    assert "/etc/ssl/certs/ca-certificates.crt" not in source


def test_controller_uses_two_panel_hardware_path():
    source = Path(__file__).with_name("led_hockey.py").read_text(encoding="utf-8")
    assert "PiLEDDisplay(chain=2)" in source
    assert "display.draw_dual_frame(frame, rink_frame)" in source
