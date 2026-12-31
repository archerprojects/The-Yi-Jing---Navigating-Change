"""
The YiJing — Navigating Change
tests/test_dice.py — The dice cast: two four-sided dice reproducing the classical
                     yarrow-stalk odds exactly (audit C01)

Version 1.4.0 — Thursday 31 December 2026
GNU GPL v3

The point of the dice cast is that the shown roll IS the result, so most of these
checks are exact, not statistical: the 16 cells are enumerated and the bands
counted directly.
"""
import random, unittest
from collections import Counter
import _setup  # noqa: F401
import dice


class TestDice(unittest.TestCase):
    def test_cells_constant(self):
        self.assertEqual(dice.CELLS, 16)                 # two four-sided dice

    def test_bands_classical_exact(self):
        # 16 outcomes split 1/5/7/3 — the yarrow-stalk odds with no approximation
        bands = dice.line_bands()
        self.assertEqual(bands, {6: 1, 7: 5, 8: 7, 9: 3})
        self.assertEqual(sum(bands.values()), dice.CELLS)

    def test_cell_is_a_bijection(self):
        cells = [dice.cell_of(a, b) for a in range(1, 5) for b in range(1, 5)]
        self.assertEqual(sorted(cells), list(range(dice.CELLS)))

    def test_every_cell_lands_in_one_band(self):
        bands = dice.line_bands()
        counts = Counter(dice.line_for_cell(c, bands) for c in range(dice.CELLS))
        self.assertEqual(dict(counts), {6: 1, 7: 5, 8: 7, 9: 3})

    def test_enumerated_odds_are_exact(self):
        counts = Counter(dice.line_from_faces(a, b)
                         for a in range(1, 5) for b in range(1, 5))
        self.assertEqual(dict(counts), {6: 1, 7: 5, 8: 7, 9: 3})

    def test_roll_matches_its_faces(self):
        # C01: the derived line must equal what the shown faces independently give
        rng = random.Random(12345); bands = dice.line_bands()
        for _ in range(5000):
            r = dice.roll_line(rng)
            d1, d2 = r["faces"]
            self.assertTrue(1 <= d1 <= 4 and 1 <= d2 <= 4)
            self.assertEqual(r["cell"], dice.cell_of(d1, d2))
            self.assertEqual(r["line"], dice.line_for_cell(r["cell"], bands))
            self.assertEqual(r["line"], dice.line_from_faces(d1, d2))

    def test_cast_is_six_lines_and_replays(self):
        c = dice.cast(1234)
        self.assertEqual(len(c["lines"]), 6)
        self.assertEqual(dice.replay(c["rolls"]), c["lines"])

    def test_replay_catches_tampering(self):
        c = dice.cast(99)
        rolls = [dict(r) for r in c["rolls"]]
        rolls[0]["line"] = ({6, 7, 8, 9} - {rolls[0]["line"]}).pop()   # a line its faces do not give
        with self.assertRaises(ValueError):
            dice.replay(rolls)

    def test_weighted_bands_sum_to_sixteen(self):
        for odds in ({6: 0.2, 7: 0.3, 8: 0.3, 9: 0.2},
                     {6: 0.05, 7: 0.45, 8: 0.45, 9: 0.05}):
            bands = dice.line_bands(odds)
            self.assertEqual(sum(bands.values()), 16)
            self.assertTrue(all(v >= 0 for v in bands.values()))

    def test_seed_is_reproducible(self):
        self.assertEqual(dice.cast(7)["lines"], dice.cast(7)["lines"])


if __name__ == "__main__":
    unittest.main()
