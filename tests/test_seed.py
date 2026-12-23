"""
The YiJing — Navigating Change
tests/test_seed.py — The cast seed (audit item C02)

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3

cast_seed() hashes the moment, the cursor position and the context together.
Same inputs give the same seed; any change gives another; moments that the old
XOR fold merged now stay apart; and the coin odds are unchanged.
"""

import random, unittest

import _setup  # noqa: F401  (path and off-screen Qt)
from cast import cast_seed

MS = 1_796_000_000_000        # a moment in late 2026, in milliseconds
CTX = {"question": "What now?", "purpose": "Guidance", "mood": "Calm", "weather": "Rain"}


class SeedTest(unittest.TestCase):

    def test_same_inputs_same_seed(self):
        self.assertEqual(cast_seed(MS, 400, 300, CTX), cast_seed(MS, 400, 300, dict(CTX)))
        self.assertEqual(cast_seed(MS, 400, 300), cast_seed(MS, 400, 300, None))
        self.assertEqual(cast_seed(MS, 400, 300), cast_seed(MS, 400, 300, {}))

    def test_old_xor_collision_is_gone(self):
        # Under ms ^ (x << 16) ^ y these two clicks, 65,536 ms and one pixel apart, matched.
        a, b = (MS, 400, 300), (MS ^ (1 << 16), 401, 300)
        self.assertEqual(a[0] ^ (a[1] << 16) ^ a[2], b[0] ^ (b[1] << 16) ^ b[2])
        self.assertNotEqual(cast_seed(*a), cast_seed(*b))

    def test_each_input_changes_the_seed(self):
        base = cast_seed(MS, 400, 300, CTX)
        for changed in (cast_seed(MS + 1, 400, 300, CTX), cast_seed(MS, 401, 300, CTX),
                        cast_seed(MS, 400, 301, CTX), cast_seed(MS, 400, 300),
                        cast_seed(MS, 400, 300, dict(CTX, question="What next?")),
                        cast_seed(MS, 400, 300, dict(CTX, mood="Restless"))):
            self.assertNotEqual(base, changed)

    def test_coin_odds_unchanged(self):
        # One line per millisecond at a fixed cursor, cast the way cast.py casts coins.
        n = 1_000_000
        counts = {6: 0, 7: 0, 8: 0, 9: 0}
        for i in range(n):
            rng = random.Random(cast_seed(MS + i, 400, 300, CTX))
            counts[sum(rng.choice([2, 3]) for _ in range(3))] += 1
        for value, p in ((6, 1 / 8), (7, 3 / 8), (8, 3 / 8), (9, 1 / 8)):
            sd = (n * p * (1 - p)) ** 0.5
            self.assertLess(abs(counts[value] - n * p), 5 * sd, f"line {value}: {counts[value]} of {n}")


if __name__ == "__main__":
    unittest.main()
