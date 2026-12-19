import unittest
from types import SimpleNamespace
from unittest.mock import patch

from bintu.scraper import robots

ALLOW_ALL = "User-agent: *\nDisallow:\n"


class RobotsRetryTests(unittest.TestCase):
    def setUp(self):
        robots.clear_robots_cache()
        self.addCleanup(robots.clear_robots_cache)
        self.settings = SimpleNamespace()

    def lookup(self, side_effect, origin="https://retry.example"):
        with patch.object(robots, "_fetch_robots_text", side_effect=side_effect) as fetch:
            rules, problem = robots._rules_for_origin(origin, self.settings)
        return fetch, rules, problem

    def test_transient_failure_then_success(self):
        fetch, rules, problem = self.lookup(
            [robots.RobotsUnreachable("connection problem (TimeoutError)", transient=True), ALLOW_ALL]
        )
        self.assertEqual(fetch.call_count, 2)
        self.assertIsNotNone(rules)
        self.assertIsNone(problem)

    def test_transient_failure_twice_is_reported_and_cached(self):
        error = robots.RobotsUnreachable("HTTP 503", transient=True)
        fetch, rules, problem = self.lookup([error, error])
        self.assertEqual(fetch.call_count, 2)
        self.assertIsNone(rules)
        self.assertEqual(problem, "HTTP 503")
        fetch, rules, _ = self.lookup([ALLOW_ALL])
        self.assertEqual(fetch.call_count, 0)
        self.assertIsNone(rules)

    def test_permanent_failure_is_not_retried(self):
        fetch, rules, problem = self.lookup([robots.RobotsUnreachable("invalid gzip")])
        self.assertEqual(fetch.call_count, 1)
        self.assertIsNone(rules)
        self.assertEqual(problem, "invalid gzip")

    def test_transient_defaults_to_false(self):
        self.assertFalse(robots.RobotsUnreachable("x").transient)


if __name__ == "__main__":
    unittest.main()
