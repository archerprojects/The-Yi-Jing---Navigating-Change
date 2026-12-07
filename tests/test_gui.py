"""
The YiJing — Navigating Change
tests/test_gui.py — Off-screen checks of the main window and journal (audit B04, B06, E04)

Version 1.1.2 — Tuesday 8 December 2026
GNU GPL v3
"""

import json, unittest, warnings
from _setup import ScratchHome
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

_app = QApplication.instance() or QApplication([])


def _dispose(w):
    """Close and delete a window now, so its web pages go before Qt shuts down.
    Pending start-up timers run first, as they would in the app."""
    from PySide6.QtTest import QTest
    QTest.qWait(200)
    w.close(); w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QCoreApplication.processEvents()


class TestSoftwareSwitch(unittest.TestCase):
    """§18: --software turns Chromium's GPU off and is hidden from Qt."""

    def test_switch(self):
        from yijing_main import software_switch
        env = {"QTWEBENGINE_CHROMIUM_FLAGS": "--no-sandbox"}
        self.assertEqual(software_switch(["yj", "--software"], env), ["yj"])
        self.assertEqual(env["QTWEBENGINE_CHROMIUM_FLAGS"], "--no-sandbox --disable-gpu")
        software_switch(["yj", "--software"], env)                    # never added twice
        self.assertEqual(env["QTWEBENGINE_CHROMIUM_FLAGS"], "--no-sandbox --disable-gpu")
        env2 = {}
        self.assertEqual(software_switch(["yj", "-x"], env2), ["yj", "-x"])
        self.assertEqual(env2, {})                                     # no switch, nothing set
        software_switch(["yj", "--software"], env2)
        self.assertEqual(env2["QTWEBENGINE_CHROMIUM_FLAGS"], "--disable-gpu")


class TestMainWindow(unittest.TestCase):
    def test_model_refuses_bad_lines(self):
        from yijing_main import HexModel
        m = HexModel()
        for bad in ([7] * 5, [5, 0, "x", 7, 7, 7], [7, 7, 7]):
            with self.assertRaises(ValueError):
                m.set_lines(bad)
        self.assertEqual(m.lines, [7] * 6)                   # unchanged
        m.set_lines([9, 7, 8, 6, 7, 8]); self.assertEqual(m.hex_id(), 60)   # water over lake
        self.assertEqual(m.relating_id(), 47)                             # lake over water
        with self.assertRaises(ValueError):
            m.set_line(0, 5)

    def test_read_buttons_follow_the_cast(self):
        with ScratchHome():
            from yijing_main import MainWindow
            with warnings.catch_warnings():
                warnings.simplefilter("error", RuntimeWarning)  # no failed-disconnect warnings
                win = MainWindow()
                got = []
                win._hex_display.read_hex.connect(got.append)
                for lines in ([7] * 6, [9, 7, 8, 6, 7, 8], [6] * 6):
                    win.hex.set_lines(lines)
                    win._hex_display._prim_read_btn.click()
                    if win.hex.has_moving():
                        win._hex_display._rel_read_btn.click()
                self.assertEqual(got, [1, 60, 47, 2, 1])
            _dispose(win)

    def test_yarrow_line_detail_reaches_the_reading(self):
        # C04: the yarrow widget sends [east, west, set aside] per division; the window keeps six lines of it
        import random
        from yarrow_animation import YarrowAnimWidget, _division
        import journal as j
        with ScratchHome():
            from yijing_main import MainWindow
            win = MainWindow(); yw = YarrowAnimWidget()
            got = []
            yw.line_cast.connect(lambda i, v, d: got.append((i, v, d)))
            rng = random.Random(9)
            for _ in range(6):
                rds, pool = [], 49
                for k in range(3):
                    rd = _division(rng, pool, k == 0); rds.append(rd); pool = rd[6] - rd[1]
                yw._round_data = rds; yw._line_val = sum(rd[0] for rd in rds)
                yw._accept_line(seed=1)
            self.assertEqual([i for i, _v, _d in got], list(range(6)))
            for i, v, d in got:
                win._on_line_cast(i, v, d)
            self.assertIsNone(j.cast_detail_problem(win._cast_detail))
            self.assertEqual([d for _i, _v, d in got], win._cast_detail)
            yw.deleteLater()
            _dispose(win)

    def test_journal_panel_link_moves_the_panel(self):
        # F02: a link to any page of hexagram 5 makes 5 the panel's hexagram
        import os
        import journal as j
        with ScratchHome():
            j.add_user("rob")
            v = j.JournalView("rob")
            v._current_hex = 1
            opened = []
            v._load_trans_file = opened.append
            v._follow_trans(os.path.join(v._book_dir, "en", "wilhelm", "hex5", "hex5_3.html"))
            self.assertEqual(v._current_hex, 5)
            v._load_translation("legge")
            self.assertTrue(opened[-1].endswith(os.path.join("legge", "hex5", "hex5_0.html")), opened[-1])
            _dispose(v)

    def test_journal_view_skips_bad_records(self):
        with ScratchHome():
            import journal as j
            j.add_user("rob")
            with open(j._journal_path("rob"), "w", encoding="utf-8") as f:
                json.dump([{"id": "a", "hexagram": 5, "date": "2026-01-01"}, "junk",
                           {"id": "b", "hexagram": "abc"}], f)
            v = j.JournalView("rob")
            self.assertEqual(len(v._entries), 1)
            self.assertIn("2 unreadable entries not shown", v._list_status.text())
            _dispose(v)


if __name__ == "__main__":
    unittest.main()
