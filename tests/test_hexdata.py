"""
The YiJing — Navigating Change
tests/test_hexdata.py — Hexagrams, trigrams and changing lines (audit B04, B05, C01)

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3
"""

import itertools, unittest
import _setup  # noqa: F401
import hexdata as hd


def binary_id(lines):
    """Independent reference: lines bottom-to-top -> (upper, lower) trigram ids
    from the trigram line patterns, then the King Wen number."""
    pattern = {v: k for k, v in hd.TRIGRAM_LINES.items()}
    young = [7 if v in (7, 9) else 8 for v in lines]
    return hd.HEX_TABLE[(pattern[tuple(young[3:6])], pattern[tuple(young[0:3])])]


class TestTables(unittest.TestCase):
    def test_64_unique_hexagrams(self):
        self.assertEqual(len(hd.KING_WEN), 64)
        self.assertEqual(sorted(h for h, _s, _i in hd.KING_WEN), list(range(1, 65)))
        self.assertEqual(len(hd.HEX_TABLE), 64)                       # every trigram pair once
        self.assertEqual(set(hd.HEX_TABLE), set(itertools.product(range(1, 9), repeat=2)))
        self.assertEqual(set(hd.HEX_NAMES), set(range(1, 65)))
        self.assertEqual(set(hd.HEX_CHARS), set(range(1, 65)))
        self.assertEqual(len(set(hd.HEX_NAMES.values())), 64)

    def test_trigram_patterns_unique(self):
        self.assertEqual(len(set(hd.TRIGRAM_LINES.values())), 8)

    def test_king_wen_pairs(self):
        """Each pair (1-2, 3-4, …) is the same figure upside down, or, where that
        is itself, every line reversed (1-2, 27-28, 29-30, 61-62)."""
        for odd in range(1, 64, 2):
            a, b = hd.hex_lines(odd), hd.hex_lines(odd + 1)
            if a[::-1] == a:
                self.assertEqual(b, [15 - v for v in a], odd)
            else:
                self.assertEqual(b, a[::-1], odd)

    def test_known_hexagrams(self):
        self.assertEqual(hd.hex_id([7] * 6), 1)
        self.assertEqual(hd.hex_id([8] * 6), 2)
        self.assertEqual(hd.hex_id([7, 8, 8, 8, 7, 8]), 3)    # Zhun: thunder below water
        self.assertEqual(hd.hex_id([7, 7, 7, 8, 8, 8]), 11)   # Tai: heaven below earth
        self.assertEqual(hd.hex_id([8, 8, 8, 7, 7, 7]), 12)
        self.assertEqual(hd.hex_id([7, 8, 7, 8, 7, 8]), 63)
        self.assertEqual(hd.hex_id([8, 7, 8, 7, 8, 7]), 64)

    def test_hex_lines_round_trip(self):
        for h in range(1, 65):
            self.assertEqual(hd.hex_id(hd.hex_lines(h)), h)


class TestAllCasts(unittest.TestCase):
    def test_all_4096_casts(self):
        """Every combination of 6/7/8/9: primary, moving lines and relating
        hexagram against an independent calculation."""
        for lines in itertools.product(hd.LINE_VALUES, repeat=6):
            lines = list(lines)
            self.assertEqual(hd.hex_id(lines), binary_id(lines))
            moving = [i + 1 for i, v in enumerate(lines) if v in (6, 9)]
            self.assertEqual(hd.moving_lines(lines), moving)
            changed = [{6: 7, 9: 8}.get(v, v) for v in lines]
            self.assertEqual(hd.relating_lines(lines), changed)
            if moving:
                self.assertEqual(hd.relating_id(lines), binary_id(changed))
                self.assertNotEqual(hd.relating_id(lines), hd.hex_id(lines))
            else:
                self.assertIsNone(hd.relating_id(lines))


class TestValidation(unittest.TestCase):
    def test_bad_lines_raise(self):
        bad = [[7] * 5, [7] * 7, [], [5, 7, 7, 7, 7, 7], [7, 7, 7, 7, 7, 10],
               [0, 7, 7, 7, 7, 7], ["7"] * 6, [7.0] * 6, [True] * 6, [5, 0, "x", 7, 7, 7],
               None, 7, "777777"]
        for lines in bad:
            with self.assertRaises(ValueError, msg=repr(lines)):
                hd.hex_id(lines)

    def test_no_silent_hexagram_1(self):
        with self.assertRaises(ValueError):
            hd.hex_id([7, 7, 7])
        with self.assertRaises(ValueError):
            hd.trigram_id([5, 7, 7])

    def test_hex_number_check(self):
        for h in (0, 65, -1, "1", 1.0, None, True):
            with self.assertRaises(ValueError, msg=repr(h)):
                hd.check_hex_id(h)
            with self.assertRaises(ValueError):
                hd.hex_lines(h)
        self.assertEqual(hd.check_hex_id(64), 64)


if __name__ == "__main__":
    unittest.main()
