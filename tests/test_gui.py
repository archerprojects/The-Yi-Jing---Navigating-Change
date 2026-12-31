"""
The YiJing — Navigating Change
tests/test_gui.py — Off-screen checks of the main window and journal (audit B04, B06, E04)

Version 1.4.0 — Thursday 31 December 2026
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
    def test_page_keeps_its_minimum_width(self):
        """Wide system fonts must not squeeze the opening screen's user column."""
        from PySide6.QtWidgets import QWidget
        import yijing_main
        stack = yijing_main._CurrentPageStack()
        page = QWidget(); page.setMinimumWidth(250)
        stack.addWidget(page)
        self.assertGreaterEqual(stack.minimumSizeHint().width(), 250)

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

    def test_dice_line_detail_reaches_the_reading(self):
        # C04: the dice panel sends [d1, d2] per line; the window keeps six lines of it
        from dice_animation import DicePanel
        import journal as j
        with ScratchHome():
            from yijing_main import MainWindow
            win = MainWindow(); dp = DicePanel()
            got = []
            dp.line_cast.connect(lambda i, v, d: got.append((i, v, d)))
            for _ in range(6):
                dp._start_animation()      # draw the authoritative roll
                dp._timer.stop()           # skip the cosmetic spin frames
                dp._anim_frame = dp._FRAMES
                dp._anim_step()            # settle on the drawn faces and emit the line
            self.assertEqual([i for i, _v, _d in got], list(range(6)))
            for i, v, d in got:
                self.assertEqual(len(d), 2)                     # [d1, d2]
                win._on_line_cast(i, v, d)
            self.assertIsNone(j.cast_detail_problem(win._cast_detail))
            self.assertEqual([d for _i, _v, d in got], win._cast_detail)
            dp.deleteLater()
            _dispose(win)

    def test_dice_panel_width_matches_the_coin_panel(self):
        # The dice panel must not be wider than the coin panel: in casting mode the
        # hex pane is capped to its content and the rest goes to the cast panel, so a
        # bloated cast panel makes the whole split shift when the relating column
        # appears on a moving line. A full-width wrapped intro label once nearly
        # doubled the dice panel (≈478 vs ≈242); guard that it stays comparable.
        from cast import _CoinCastPanel
        from dice_animation import DicePanel
        cp = _CoinCastPanel(); cp.layout().activate()
        dp = DicePanel();      dp.layout().activate()
        coin_w = cp.sizeHint().width()
        dice_w = dp.sizeHint().width()
        self.assertLessEqual(
            dice_w, coin_w + 40,
            f"dice panel ({dice_w}px) is far wider than the coin panel ({coin_w}px)")
        cp.deleteLater(); dp.deleteLater()

    def test_journal_panel_link_moves_the_panel(self):
        # F02: a link to any page of hexagram 5 makes 5 the panel's hexagram
        import os
        import journal as j
        with ScratchHome():
            j.add_user("rob")
            v = j.JournalView("rob")
            v._current_hex = 1
            # 1.4.0: the panel opens on Navigating Change, then Ask Yi, Wilhelm, Legge, Hatcher
            self.assertEqual(v._current_author, "master")
            self.assertEqual(list(v._trans_btns), ["master", "askyi", "wilhelm", "legge", "hatcher"])
            self.assertEqual(v._trans_btns["master"].text(), "Navigating Change")
            opened = []
            v._load_trans_file = opened.append
            v._follow_trans(os.path.join(v._book_dir, "en", "wilhelm", "hex5", "hex5_3.html"))
            self.assertEqual(v._current_hex, 5)
            v._load_translation("legge")
            self.assertTrue(opened[-1].endswith(os.path.join("legge", "hex5", "hex5_0.html")), opened[-1])
            _dispose(v)

    def test_study_opens_every_translation(self):
        # 1.1.3: a hexagram picked in Study opens full window in every translation, at the start;
        # 1.1.4: our rendering (Navigating Change) is the first tab, the others follow in order
        from yijing_main import SOURCES, STUDY_SOURCES
        with ScratchHome():
            from yijing_main import MainWindow
            win = MainWindow()
            win._set_mode_study()
            win._show_study_hex(23)
            self.assertIs(win._main_stack.currentWidget(), win._study_reader)
            self.assertEqual(STUDY_SOURCES, SOURCES)
            self.assertEqual(SOURCES[0], ("master", "master", "Navigating Change"))
            self.assertEqual([win._study_tabs.tabText(i) for i in range(win._study_tabs.count())],
                             [label for _, _, label in STUDY_SOURCES])
            self.assertEqual(win._study_tabs.currentIndex(), 0)
            self.assertIs(win._study_tabs.currentWidget(), win._study_browsers["master"])
            # 1.2.0: Navigating Change leads the cast reading too
            self.assertEqual([win._tabs.tabText(i) for i in range(win._tabs.count())],
                             [label for _, _, label in SOURCES])
            self.assertEqual(win._tabs.currentIndex(), 0)
            self.assertIs(win._tabs.currentWidget(), win._browsers["master"])
            for key, author, label in STUDY_SOURCES:
                b = win._study_browsers[key]
                self.assertEqual((b._current_hex_id, b._section), (23, 0), key)
                self.assertEqual(b._pages()[0], "hex23_0.html", key)
            self.assertEqual(win._study_back_btn.text(), "◀  Back to the Wheel")
            win._back_to_reading()
            self.assertIs(win._main_stack.currentWidget(), win._study_page)
            _dispose(win)

    def test_study_new_hexagram_starts_from_the_beginning(self):
        import os
        from yijing_main import BOOK_DIR
        with ScratchHome():
            from yijing_main import MainWindow
            win = MainWindow()
            win._set_mode_study()
            win._show_study_hex(23)
            win._study_tabs.setCurrentIndex(2)                     # Legge
            win._study_browsers["legge"]._nav(3)                    # line 3
            win._show_study_hex(5)
            self.assertEqual(win._study_tabs.currentIndex(), 0)
            for b in win._study_browsers.values():
                self.assertEqual((b._current_hex_id, b._section), (5, 0))
            # a link to another hexagram, in any tab, opens it the same way
            legge = win._study_browsers["legge"]
            win._study_tabs.setCurrentIndex(2); legge._nav(2)
            legge._follow(os.path.join(BOOK_DIR, "en", "legge", "hex44", "hex44_0.html"))
            self.assertEqual(win._study_tabs.currentIndex(), 0)
            for b in win._study_browsers.values():
                self.assertEqual((b._current_hex_id, b._section), (44, 0))
            self.assertEqual(win._study_back_btn.text(), "◀  Back to the Wheel")
            _dispose(win)

    def test_cast_does_not_move_study(self):
        with ScratchHome():
            from yijing_main import MainWindow
            win = MainWindow()
            win._show_study_hex(23)
            for b in win._browsers.values():
                b.set_active(True)                                  # as after Proceed
            win.hex.set_lines([9, 7, 8, 6, 7, 8])                    # a cast: hexagram 60
            for b in win._study_browsers.values():
                self.assertEqual(b._current_hex_id, 23)
            self.assertEqual(win._browsers["wilhelm"]._current_hex_id, 60)
            _dispose(win)

    def test_journal_view_skips_bad_records(self):
        with ScratchHome():
            import journal as j
            j.add_user("rob")
            uid = j._id_for("rob")
            with open(j._journal_paths(uid)[0], "w", encoding="utf-8") as f:
                json.dump({"format": j.JOURNAL_FORMAT, "owner": uid,
                           "entries": [{"id": "a", "hexagram": 5, "date": "2026-01-01"}, "junk",
                                       {"id": "b", "hexagram": "abc"}]}, f)
            v = j.JournalView("rob")
            self.assertEqual(len(v._entries), 1)
            self.assertIn("2 unreadable entries not shown", v._list_status.text())
            _dispose(v)


if __name__ == "__main__":
    unittest.main()
