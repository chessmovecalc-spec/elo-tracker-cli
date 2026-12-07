import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import elo_tracker as et  # noqa: E402


class ExpectedScore(unittest.TestCase):
    def test_equal_ratings(self):
        self.assertAlmostEqual(et.expected_score(1500, 1500), 0.5)

    def test_200_points_weaker(self):
        # 1 / (1 + 10^(200/400)) = 1 / (1 + 3.1623) = 0.2403
        self.assertAlmostEqual(et.expected_score(1500, 1700), 0.2403, places=4)

    def test_400_cap(self):
        # a 500-point gap counts as 400: 1 / (1 + 10) = 0.0909
        self.assertAlmostEqual(et.expected_score(1500, 2000), 1 / 11, places=6)
        self.assertAlmostEqual(et.expected_score(2000, 1500), 10 / 11, places=6)


class KFactor(unittest.TestCase):
    def test_new_player(self):
        self.assertEqual(et.k_factor(1800, 29, 1800), 40)

    def test_established(self):
        self.assertEqual(et.k_factor(1800, 30, 1800), 20)

    def test_junior_under_2300(self):
        self.assertEqual(et.k_factor(2100, 80, 2100, birth_year=2010, game_year=2026), 40)

    def test_junior_over_2300(self):
        self.assertEqual(et.k_factor(2310, 80, 2310, birth_year=2010, game_year=2026), 20)

    def test_reached_2400_stays_10(self):
        self.assertEqual(et.k_factor(2380, 200, 2405), 10)


class RatingChange(unittest.TestCase):
    def test_upset_win_k20(self):
        # 20 * (1 - 0.2403) = +15.19
        self.assertAlmostEqual(et.rating_change(1500, 1700, 1, 20), 15.19, places=2)

    def test_draw_k40(self):
        # 40 * (0.5 - 0.7597) = -10.39
        self.assertAlmostEqual(et.rating_change(1700, 1500, 0.5, 40), -10.39, places=2)


class Performance(unittest.TestCase):
    def test_five_of_seven(self):
        # p = 0.714 -> 0.71 -> dp 158 ; 1650 + 158 = 1808
        self.assertEqual(et.performance_rating([1650] * 7, 5), 1808)

    def test_negative_score(self):
        # 2/6 = 0.333 -> 0.33 -> dp -125
        self.assertEqual(et.performance_rating([1800] * 6, 2), 1675)

    def test_perfect(self):
        self.assertEqual(et.performance_rating([1500, 1600], 2), 2350)


class CommandLine(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            et.main(["--db", self.db, *argv])
        return buf.getvalue()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "games.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_full_flow(self):
        self.run_cli("init", "--rating", "1500", "--games", "40")
        out = self.run_cli("add", "1700", "win", "--date", "2026-11-01")
        self.assertIn("+15.2", out)
        self.assertIn("1515.2", out)
        self.run_cli("add", "1500", "draw", "--date", "2026-11-02")
        hist = self.run_cli("history")
        self.assertEqual(len(hist.strip().splitlines()), 3)
        with open(self.db) as fh:
            self.assertEqual(len(json.load(fh)["games"]), 2)
        perf = self.run_cli("perf")
        self.assertIn("Score: 1.5/2", perf)

    def test_bad_result(self):
        with self.assertRaises(ValueError):
            et.parse_result("maybe")


if __name__ == "__main__":
    unittest.main()
