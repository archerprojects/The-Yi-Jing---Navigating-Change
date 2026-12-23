"""
The YiJing — Navigating Change
tests/test_odds.py — Classical odds of coins and yarrow; weighting limits; no location (audit C01, D01, D02, D04)

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3
"""

import itertools, random, unittest
from fractions import Fraction
from datetime import datetime, timedelta, timezone
import _setup  # noqa: F401
import weighting as w


class _FixedRng:
    """Stands in for random.Random: randint and choice take given values in turn."""
    def __init__(self, picks):
        self._picks = list(picks)
    def randint(self, a, b):
        return self._picks.pop(0)
    def choice(self, seq):
        return seq[0]


class TestClassicalOdds(unittest.TestCase):
    def test_coin_odds_exact(self):
        """Three coins, 2 (yin) or 3 (yang), each 1/2: 6 1/8, 7 3/8, 8 3/8, 9 1/8."""
        counts = {6: 0, 7: 0, 8: 0, 9: 0}
        for faces in itertools.product((2, 3), repeat=3):
            counts[sum(faces)] += 1
        self.assertEqual({k: Fraction(v, 8) for k, v in counts.items()},
                         {k: Fraction(v).limit_denominator() for k, v in w.CLASSICAL["coin"].items()})

    def test_yarrow_odds_exact(self):
        """The app's own division rule (yarrow_animation._division), every
        remainder taken in turn with chance 1/4: 6 1/16, 7 5/16, 8 7/16, 9 3/16."""
        from yarrow_animation import _division
        dist = {6: Fraction(0), 7: Fraction(0), 8: Fraction(0), 9: Fraction(0)}
        for rs in itertools.product((1, 2, 3, 4), repeat=3):
            pool, value, first = 49, 0, True
            for r in rs:
                count, total, east, west, re_, rw, _p = _division(_FixedRng([r]), pool, first)
                self.assertEqual(east + west, 48 if first else pool - 1)   # real piles
                value += count; pool -= total; first = False
            dist[value] += Fraction(1, 64)
        self.assertEqual(dist, {k: Fraction(v).limit_denominator() for k, v in w.CLASSICAL["yarrow"].items()})

    def test_coin_faces_and_yarrow_plan_match_line(self):
        rng = random.Random(1)
        for v in (6, 7, 8, 9):
            for _ in range(50):
                faces = w.coin_faces(rng, v)
                self.assertEqual(sum(faces), v); self.assertTrue(set(faces) <= {2, 3})
                plan = w.yarrow_plan(rng, v)
                self.assertEqual(sum(plan), v); self.assertTrue(set(plan) <= {2, 3})

    def test_draw_line_follows_odds(self):
        rng = random.Random(3); n = 200000
        for odds in w.CLASSICAL.values():
            got = {k: 0 for k in odds}
            for _ in range(n):
                got[w.draw_line(rng, odds)] += 1
            for k, p in odds.items():
                self.assertAlmostEqual(got[k] / n, p, delta=0.005)


def _random_inputs(r):
    return {"strength": r.choice(w.STRENGTHS), "slept": r.uniform(3, 10),
            "woke": f"{r.randint(4, 11):02d}:{r.randint(0, 59):02d}",
            "mood": r.choice(list(w._MOOD_X)), "weather": [r.choice(list(w._WEATHER_X))],
            "profile": {"current_lat": r.uniform(-60, 60), "sex": r.choice(["male", "female"])}}


class TestWeightingLimits(unittest.TestCase):
    T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def _check(self, odds, table, strength):
        lim = table["limit_" + strength.lower()] / 100.0
        floor = table["floor"] / 100.0
        for m, p0 in w.CLASSICAL.items():
            self.assertAlmostEqual(sum(odds[m].values()), 1.0, places=12)
            for k in p0:
                self.assertGreaterEqual(odds[m][k], p0[k] * max(1 - lim, floor) - 1e-12)
                self.assertLessEqual(odds[m][k], p0[k] * (1 + lim) + 1e-12)

    def test_limits_hold_for_any_table(self):
        r = random.Random(11)
        for _ in range(3000):
            t = {k: r.uniform(lo, hi) for k, _l, _g, _e, _d, lo, hi, _u in w.FACTORS}
            inp = _random_inputs(r)
            when = self.T0 + timedelta(hours=r.uniform(0, 8760))
            self._check(w.compute(inp, t, when)["odds"], t, inp["strength"])

    def test_full_floor_gives_classical_odds(self):
        r = random.Random(12)
        t = dict(w.WEIGHT_DEFAULTS); t["floor"] = 100.0
        for _ in range(300):
            when = self.T0 + timedelta(hours=r.uniform(0, 8760))
            self.assertEqual(w.compute(_random_inputs(r), t, when)["odds"], w.CLASSICAL)

    def test_zero_limit_gives_classical_odds(self):
        t = dict(w.WEIGHT_DEFAULTS); t["limit_moderate"] = 0.0
        inp = _random_inputs(random.Random(13)); inp["strength"] = "Moderate"
        self.assertEqual(w.compute(inp, t, self.T0)["odds"], w.CLASSICAL)

    def test_fit_within(self):
        p0 = w.CLASSICAL["yarrow"]
        lo = {k: v * 0.5 for k, v in p0.items()}; hi = {k: v * 1.5 for k, v in p0.items()}
        q = w.fit_within({6: 0.0, 7: 0.9, 8: 0.05, 9: 0.05}, lo, hi)
        self.assertAlmostEqual(sum(q.values()), 1.0, places=12)
        for k in q:
            self.assertTrue(lo[k] - 1e-12 <= q[k] <= hi[k] + 1e-12, (k, q[k]))

    def test_table_order_check(self):
        t = dict(w.WEIGHT_DEFAULTS)
        self.assertIsNone(w.table_problem(t))
        t["limit_subtle"] = 40.0                     # above Moderate 30
        self.assertIn("Subtle", w.table_problem(t))
        t = dict(w.WEIGHT_DEFAULTS); t["limit_strong"] = 20.0
        self.assertIsNotNone(w.table_problem(t))
        t = dict(w.WEIGHT_DEFAULTS); t["floor"] = 150.0
        self.assertIsNotNone(w.table_problem(t))


class TestNoLocation(unittest.TestCase):
    """D02: with no location, no latitude is invented; day length is left out of the daylight factor."""

    def _inputs(self, profile):
        light = {"daylight": [10, 10, 5, 0, 0], "screen": [30, 0, 0, 20, 10], "red": [0] * 5}
        return {"strength": w.STRENGTHS[0], "slept": 7, "woke": "07:00", "mood": list(w._MOOD_X)[0],
                "weather": [], "light": light, "profile": profile}

    def test_day_length_not_used(self):
        t = dict(w.WEIGHT_DEFAULTS)
        D, night_blue = 25.0 * 0.8 + 0.25 * 30, 0.5 * 20 + 10
        lit = 0.6 * (120 - D) / 120 + 0.25 * night_blue / 120
        for when in (datetime(2026, 6, 21, 12, tzinfo=timezone.utc), datetime(2026, 12, 21, 12, tzinfo=timezone.utc)):
            r = w.compute(self._inputs({"sex": "male"}), t, when)
            self.assertIsNone(r["now"]["day_length"])
            self.assertFalse(r["now"]["location_set"])
            self.assertAlmostEqual(r["factors"]["daylight"], round(lit / 0.85, 4), places=4)
            text = w.now_text(r["now"], "Full Moon")
            self.assertIn("no location (north assumed, day length not used)", text)
            self.assertNotIn("daylight", text)

    def test_day_length_used_with_location(self):
        t = dict(w.WEIGHT_DEFAULTS)
        when = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        r = w.compute(self._inputs({"sex": "male", "current_lat": 52.0}), t, when)
        self.assertTrue(r["now"]["location_set"])
        self.assertLess(r["now"]["day_length"], 9.0)        # midwinter at 52° N
        self.assertIn("daylight · ", w.now_text(r["now"], "Full Moon"))


if __name__ == "__main__":
    unittest.main()
