import unittest
from unittest.mock import Mock, patch

import led_data


class TestFetchStatus(unittest.TestCase):
    def setUp(self):
        self.response = Mock()
        self.response.raise_for_status.return_value = None

    def test_nhl_failure_is_distinguished_from_empty_schedule(self):
        with patch.object(
            led_data.session, "get",
            side_effect=RuntimeError("simulated network failure"),
        ):
            games, success = led_data.get_nhl_games_with_status()

        self.assertEqual(games, [])
        self.assertFalse(success)

    def test_nhl_successful_empty_schedule(self):
        self.response.json.return_value = {"games": []}

        with patch.object(
            led_data.session, "get",
            return_value=self.response,
        ):
            games, success = led_data.get_nhl_games_with_status()

        self.assertEqual(games, [])
        self.assertTrue(success)

    def test_pwhl_failure_is_distinguished_from_empty_schedule(self):
        with patch.object(
            led_data.session, "get",
            side_effect=RuntimeError("simulated network failure"),
        ):
            games, success = led_data.get_pwhl_games_with_status()

        self.assertEqual(games, [])
        self.assertFalse(success)

    def test_pwhl_successful_empty_schedule(self):
        self.response.json.return_value = {
            "SiteKit": {"Schedule": []}
        }

        with patch.object(
            led_data.session, "get",
            return_value=self.response,
        ):
            games, success = led_data.get_pwhl_games_with_status()

        self.assertEqual(games, [])
        self.assertTrue(success)


    def test_nhl_failure_preserves_nhl_while_pwhl_updates(self):
        cached = [
            {"league": "NHL", "game_id": "old_nhl"},
            {"league": "PWHL", "game_id": "old_pwhl"},
        ]
        new_pwhl = [
            {"league": "PWHL", "game_id": "new_pwhl"},
        ]

        result = led_data.merge_games_with_fetch_status(
            cached_games=cached,
            fetched_nhl=[],
            nhl_ok=False,
            fetched_pwhl=new_pwhl,
            pwhl_ok=True,
        )

        self.assertEqual(
            result,
            [cached[0], new_pwhl[0]],
        )

    def test_pwhl_failure_preserves_pwhl_while_nhl_updates(self):
        cached = [
            {"league": "NHL", "game_id": "old_nhl"},
            {"league": "PWHL", "game_id": "old_pwhl"},
        ]
        new_nhl = [
            {"league": "NHL", "game_id": "new_nhl"},
        ]

        result = led_data.merge_games_with_fetch_status(
            cached_games=cached,
            fetched_nhl=new_nhl,
            nhl_ok=True,
            fetched_pwhl=[],
            pwhl_ok=False,
        )

        self.assertEqual(
            result,
            [new_nhl[0], cached[1]],
        )

    def test_successful_empty_schedules_clear_both_leagues(self):
        cached = [
            {"league": "NHL", "game_id": "old_nhl"},
            {"league": "PWHL", "game_id": "old_pwhl"},
        ]

        result = led_data.merge_games_with_fetch_status(
            cached_games=cached,
            fetched_nhl=[],
            nhl_ok=True,
            fetched_pwhl=[],
            pwhl_ok=True,
        )

        self.assertEqual(result, [])


    def test_morning_results_preserve_nhl_when_nhl_fetch_fails(self):
        pwhl_response = Mock()
        pwhl_response.raise_for_status.return_value = None
        pwhl_response.json.return_value = {
            "SiteKit": {"Schedule": []}
        }

        with patch.object(
            led_data.session,
            "get",
            side_effect=[
                RuntimeError("simulated NHL failure"),
                pwhl_response,
            ],
        ):
            games, nhl_ok, pwhl_ok = (
                led_data.get_previous_day_final_games(return_status=True)
            )

        self.assertEqual(games, [])
        self.assertFalse(nhl_ok)
        self.assertTrue(pwhl_ok)

    def test_morning_results_preserve_pwhl_when_pwhl_fetch_fails(self):
        nhl_response = Mock()
        nhl_response.raise_for_status.return_value = None
        nhl_response.json.return_value = {"games": []}

        with patch.object(
            led_data.session,
            "get",
            side_effect=[
                nhl_response,
                RuntimeError("simulated PWHL failure"),
            ],
        ):
            games, nhl_ok, pwhl_ok = (
                led_data.get_previous_day_final_games(return_status=True)
            )

        self.assertEqual(games, [])
        self.assertTrue(nhl_ok)
        self.assertFalse(pwhl_ok)

    def test_morning_results_successful_empty_feeds_are_successful(self):
        nhl_response = Mock()
        nhl_response.raise_for_status.return_value = None
        nhl_response.json.return_value = {"games": []}

        pwhl_response = Mock()
        pwhl_response.raise_for_status.return_value = None
        pwhl_response.json.return_value = {
            "SiteKit": {"Schedule": []}
        }

        with patch.object(
            led_data.session,
            "get",
            side_effect=[nhl_response, pwhl_response],
        ):
            games, nhl_ok, pwhl_ok = (
                led_data.get_previous_day_final_games(return_status=True)
            )

        self.assertEqual(games, [])
        self.assertTrue(nhl_ok)
        self.assertTrue(pwhl_ok)

    def test_morning_goal_lookup_failure_does_not_fail_schedule(self):
        nhl_response = Mock()
        nhl_response.raise_for_status.return_value = None
        nhl_response.json.return_value = {
            "games": [
                {
                    "id": 999981,
                    "gameState": "FINAL",
                    "awayTeam": {
                        "abbrev": "BOS",
                        "score": 3,
                    },
                    "homeTeam": {
                        "abbrev": "NYR",
                        "score": 2,
                    },
                    "periodDescriptor": {
                        "number": 3,
                    },
                    "clock": {
                        "timeRemaining": "00:00",
                    },
                }
            ]
        }

        pwhl_response = Mock()
        pwhl_response.raise_for_status.return_value = None
        pwhl_response.json.return_value = {
            "SiteKit": {"Schedule": []}
        }

        completed_game = {
            "league": "NHL",
            "game_id": "test-game",
            "status": "PREGAME",
            "goals": [],
        }

        with (
            patch.object(
                led_data.session,
                "get",
                side_effect=[nhl_response, pwhl_response],
            ),
            patch.object(
                led_data,
                "build_nhl_game",
                return_value=completed_game.copy(),
            ),
            patch.object(
                led_data,
                "get_latest_nhl_goal",
                side_effect=RuntimeError("simulated goal lookup failure"),
            ),
        ):
            games, nhl_ok, pwhl_ok = (
                led_data.get_previous_day_final_games(return_status=True)
            )

        self.assertTrue(nhl_ok)
        self.assertTrue(pwhl_ok)
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0]["status"], "FINAL")
        self.assertEqual(games[0]["goals"], [])

    def test_live_refresh_preserves_failed_league_and_returns_only_fresh_games(self):
        cached_nhl = {"league": "NHL", "game_id": "cached-nhl"}
        cached_pwhl = {"league": "PWHL", "game_id": "cached-pwhl"}
        fresh_pwhl = {"league": "PWHL", "game_id": "fresh-pwhl"}

        with (
            patch.object(led_data, "get_nhl_games_with_status", return_value=([], False)),
            patch.object(led_data, "get_pwhl_games_with_status", return_value=([fresh_pwhl], True)),
        ):
            merged, fresh = led_data.get_games_with_fetch_status(
                [cached_nhl, cached_pwhl], "LIVE"
            )

        self.assertEqual(merged, [cached_nhl, fresh_pwhl])
        self.assertEqual(fresh, [fresh_pwhl])

    def test_live_successful_empty_schedule_clears_that_league_cache(self):
        cached_nhl = {"league": "NHL", "game_id": "cached-nhl"}
        cached_pwhl = {"league": "PWHL", "game_id": "cached-pwhl"}

        with (
            patch.object(led_data, "get_nhl_games_with_status", return_value=([], True)),
            patch.object(led_data, "get_pwhl_games_with_status", return_value=([], False)),
        ):
            merged, fresh = led_data.get_games_with_fetch_status(
                [cached_nhl, cached_pwhl], "LIVE"
            )

        self.assertEqual(merged, [cached_pwhl])
        self.assertEqual(fresh, [])

    def test_morning_refresh_preserves_failed_league_and_returns_fresh_games(self):
        cached_nhl = {"league": "NHL", "game_id": "cached-final-nhl"}
        cached_pwhl = {"league": "PWHL", "game_id": "cached-final-pwhl"}
        fresh_nhl = {"league": "NHL", "game_id": "fresh-final-nhl"}

        with patch.object(
            led_data,
            "get_previous_day_final_games",
            return_value=([fresh_nhl], True, False),
        ):
            merged, fresh = led_data.get_games_with_fetch_status(
                [cached_nhl, cached_pwhl], "MORNING_RESULTS"
            )

        self.assertEqual(merged, [fresh_nhl, cached_pwhl])
        self.assertEqual(fresh, [fresh_nhl])

    def test_morning_successful_empty_league_clears_its_cache(self):
        cached_nhl = {"league": "NHL", "game_id": "cached-final-nhl"}
        cached_pwhl = {"league": "PWHL", "game_id": "cached-final-pwhl"}

        with patch.object(
            led_data,
            "get_previous_day_final_games",
            return_value=([], True, False),
        ):
            merged, fresh = led_data.get_games_with_fetch_status(
                [cached_nhl, cached_pwhl], "MORNING_RESULTS"
            )

        self.assertEqual(merged, [cached_pwhl])
        self.assertEqual(fresh, [])

    def test_legacy_functions_keep_list_return_types(self):
        with patch.object(led_data, "get_nhl_games", return_value=[]):
            self.assertIsInstance(led_data.get_nhl_games(), list)

        with patch.object(led_data, "get_pwhl_games", return_value=[]):
            self.assertIsInstance(led_data.get_pwhl_games(), list)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestMalformedSchedulePayloads(unittest.TestCase):
    def _response(self, payload):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = payload
        return response

    def test_nhl_missing_games_key_is_failure_not_successful_empty_schedule(self):
        response = self._response({"currentDate": "2026-10-10"})
        with patch.object(led_data.session, "get", return_value=response):
            games, success = led_data.get_nhl_games_with_status()
        self.assertEqual(games, [])
        self.assertFalse(success)

    def test_pwhl_missing_schedule_key_is_failure_not_successful_empty_schedule(self):
        response = self._response({"SiteKit": {"Teams": []}})
        with patch.object(led_data.session, "get", return_value=response):
            games, success = led_data.get_pwhl_games_with_status()
        self.assertEqual(games, [])
        self.assertFalse(success)

    def test_malformed_nhl_payload_preserves_cached_nhl_games(self):
        cached_nhl = {"league": "NHL", "game_id": "cached_nhl"}
        malformed_nhl = self._response({"currentDate": "2026-10-10"})
        valid_pwhl = self._response({"SiteKit": {"Schedule": []}})
        with patch.object(
            led_data.session,
            "get",
            side_effect=[malformed_nhl, valid_pwhl],
        ):
            merged, fresh = led_data.get_games_with_fetch_status(
                cached_games=[cached_nhl], mode="LIVE"
            )
        self.assertEqual(merged, [cached_nhl])
        self.assertEqual(fresh, [])

    def test_malformed_morning_nhl_payload_preserves_cached_nhl_games(self):
        cached_nhl = {"league": "NHL", "game_id": "cached_morning_nhl"}
        malformed_nhl = self._response({"currentDate": "2026-10-10"})
        valid_pwhl = self._response({"SiteKit": {"Schedule": []}})
        with patch.object(
            led_data.session,
            "get",
            side_effect=[malformed_nhl, valid_pwhl],
        ):
            merged, fresh = led_data.get_games_with_fetch_status(
                cached_games=[cached_nhl], mode="MORNING_RESULTS"
            )
        self.assertEqual(merged, [cached_nhl])
        self.assertEqual(fresh, [])
