import ast
import unittest
from pathlib import Path


class TestControllerFetchContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source_path = Path(__file__).with_name("led_hockey.py")
        cls.source = source_path.read_text(encoding="utf-8-sig")
        cls.tree = ast.parse(cls.source, filename=str(source_path))

        cls.main = next(
            node
            for node in cls.tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "main"
        )

    def test_controller_passes_cached_games_and_mode_to_fetch_helper(self):
        calls = [
            node
            for node in ast.walk(self.main)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "get_games_with_fetch_status"
        ]

        self.assertTrue(
            calls,
            "main() must call get_games_with_fetch_status().",
        )

        call = calls[0]
        keywords = {item.arg: item.value for item in call.keywords}

        self.assertIsInstance(keywords.get("cached_games"), ast.Name)
        self.assertEqual(keywords["cached_games"].id, "games")
        self.assertIsInstance(keywords.get("mode"), ast.Name)
        self.assertEqual(keywords["mode"].id, "mode")

    def test_live_goal_detection_uses_only_fresh_games(self):
        live_blocks = [
            node
            for node in ast.walk(self.main)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and isinstance(node.test.left, ast.Name)
            and node.test.left.id == "mode"
            and len(node.test.ops) == 1
            and isinstance(node.test.ops[0], ast.Eq)
            and len(node.test.comparators) == 1
            and isinstance(node.test.comparators[0], ast.Constant)
            and node.test.comparators[0].value == "LIVE"
        ]

        goal_loops = [
            loop
            for block in live_blocks
            for loop in ast.walk(block)
            if isinstance(loop, ast.For)
            and isinstance(loop.iter, ast.Name)
            and loop.iter.id == "fresh_games"
        ]

        self.assertTrue(
            goal_loops,
            "LIVE goal detection must iterate over fresh_games.",
        )

    def test_controller_updates_display_cache_from_merged_games(self):
        assignments = [
            node
            for node in ast.walk(self.main)
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "games"
                for target in node.targets
            )
            and isinstance(node.value, ast.Name)
            and node.value.id == "new_games"
        ]

        self.assertTrue(
            assignments,
            "The controller must assign merged new_games to games.",
        )


if __name__ == "__main__":
    unittest.main()
