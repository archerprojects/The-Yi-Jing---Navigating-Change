"""
The YiJing — Navigating Change
tests/test_journal.py — Journal storage, records, cast detail and moon phase (audit C03, C04, D03, E02, E03, E04, E05, E06, E08, E09)

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3

Every test runs with HOME pointed at a new empty folder.
"""

import json, os, unittest
from datetime import datetime, timedelta, timezone
from _setup import ScratchHome
import journal as j
import weighting


class _Hex:
    """The parts of HexModel that auto_save_entry reads."""
    def __init__(self, lines):
        import hexdata
        self.lines = lines; self._hd = hexdata
    def hex_id(self): return self._hd.hex_id(self.lines)
    def has_moving(self): return any(v in (6, 9) for v in self.lines)
    def relating_id(self): return self._hd.relating_id(self.lines)


def _files(home):
    return sorted(os.listdir(os.path.join(home, ".local", "share", "yijing")))


class TestStores(unittest.TestCase):
    def test_write_leaves_no_temp_files(self):
        with ScratchHome() as home:
            j.save_users(["a"]); j.save_users(["a", "b"])
            self.assertEqual(_files(home), ["users.json", "users_backup.json"])
            self.assertEqual(j.load_users(), ["a", "b"])
            with open(os.path.join(home, ".local/share/yijing/users_backup.json")) as f:
                self.assertEqual(json.load(f), ["a"])          # backup holds the previous version

    def test_temp_names_are_unique(self):
        with ScratchHome():
            seen = set(); real = j.os.replace
            def spy(src, dst):
                seen.add(src); real(src, dst)
            j.os.replace = spy
            try:
                for _ in range(5):
                    j.save_users(["x"])
            finally:
                j.os.replace = real
            self.assertEqual(len(seen), 9)                   # 5 writes, 4 backups (none before the first): all different

    def test_unreadable_store_never_overwritten(self):
        with ScratchHome() as home:
            d = os.path.join(home, ".local/share/yijing"); os.makedirs(d)
            for name in ("users.json", "users_backup.json"):
                with open(os.path.join(d, name), "w") as f:
                    f.write("{ not json")
            with self.assertRaises(j.StoreError):
                j.add_user("new")
            with open(os.path.join(d, "users.json")) as f:
                self.assertEqual(f.read(), "{ not json")


class TestEntries(unittest.TestCase):
    def test_new_entry_keeps_lines_and_schema(self):
        with ScratchHome():
            j.add_user("rob")
            lines = [9, 7, 8, 6, 7, 8]
            eid = j.auto_save_entry(_Hex(lines), "Q?", "rob", {"cast_method": "coin"})
            e = j.load_journal("rob")[0]
            self.assertEqual(e["id"], eid)
            self.assertEqual(e["lines"], lines)
            self.assertEqual(e["schema"], j.JOURNAL_SCHEMA)
            self.assertEqual(e["moving_lines"], [1, 4])
            self.assertEqual(e["hexagram"], _Hex(lines).hex_id())
            self.assertEqual(e["relating"], _Hex(lines).relating_id())
            self.assertIsNone(j.entry_problem(e))

    def test_bad_records_found(self):
        good = {"id": "2026-01-01T10:00:00", "hexagram": 5, "relating": None, "moving_lines": []}
        self.assertIsNone(j.entry_problem(good))
        self.assertIsNone(j.entry_problem({"id": "x", "hexagram": 1}))   # older, fewer fields
        for bad in ("text", 7, None, [], {"hexagram": 1},
                    dict(good, hexagram="abc"), dict(good, hexagram=0), dict(good, hexagram=65),
                    dict(good, relating="2"), dict(good, moving_lines=[7]),
                    dict(good, lines=[7, 7]), dict(good, tags="a,b"), dict(good, question=5),
                    dict(good, weighting="on"), dict(good, weighting={"odds": {"coin": {"6": "x"}}}),
                    dict(good, weighting={"inputs": {"light": {"daylight": ["a"]}}})):
            self.assertIsNotNone(j.entry_problem(bad), repr(bad))

    def test_bad_records_skipped_and_kept(self):
        with ScratchHome():
            j.add_user("rob")
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {})
            path = j._journal_path("rob")
            with open(path, encoding="utf-8") as f:
                entries = json.load(f)
            entries += ["junk", {"id": "bad", "hexagram": "abc"}]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(entries, f)
            good, skipped = j.valid_entries(j.load_journal("rob"))
            self.assertEqual((len(good), skipped), (1, 2))
            j.delete_journal_entry(good[0]["id"], "rob")          # a save with bad records present
            self.assertEqual(j.load_journal("rob"), ["junk", {"id": "bad", "hexagram": "abc"}])


class TestPermissions(unittest.TestCase):
    """E03: the data folder and every store file are readable by the owner only."""

    def test_folder_and_files_owner_only(self):
        import stat
        with ScratchHome():
            j.add_user("rob")
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {})
            j.auto_save_entry(_Hex([8] * 6), "", "rob", {})        # second save writes the backups too
            d = j._yijing_dir()
            self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700)
            names = os.listdir(d)
            self.assertTrue(any(n.endswith("_backup.json") for n in names))
            for n in names:
                self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, n)).st_mode), 0o600, n)

    def test_open_folder_tightened(self):
        import stat
        with ScratchHome() as home:
            d = os.path.join(home, ".local/share/yijing"); os.makedirs(d); os.chmod(d, 0o755)
            j._yijing_dir()
            self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700)


class TestDataFolder(unittest.TestCase):
    """E02: the data folder follows XDG_DATA_HOME; old data is moved once, safely."""

    def tearDown(self):
        j._dir_override = None

    def _old_with_data(self, home):
        old = os.path.join(home, ".local/share/yijing"); os.makedirs(old)
        for n, t in (("users.json", '["rob"]'), ("journal_rob_1.json", "[]")):
            with open(os.path.join(old, n), "w") as f:
                f.write(t)
        return old

    def test_path_rules(self):
        with ScratchHome() as home:
            self.assertEqual(j.data_dir_path(), os.path.join(home, ".local/share/yijing"))
            os.environ["XDG_DATA_HOME"] = os.path.join(home, "xdg")
            self.assertEqual(j.data_dir_path(), os.path.join(home, "xdg", "yijing"))
            os.environ["XDG_DATA_HOME"] = "relative/path"           # ignored, as XDG says
            self.assertEqual(j.data_dir_path(), os.path.join(home, ".local/share/yijing"))

    def test_nothing_moves_by_default(self):
        with ScratchHome() as home:
            self._old_with_data(home)
            self.assertIsNone(j.move_old_data())
            self.assertEqual(j.load_users(), ["rob"])

    def test_old_data_moved_once(self):
        with ScratchHome() as home:
            old = self._old_with_data(home)
            os.environ["XDG_DATA_HOME"] = os.path.join(home, "xdg")
            msg = j.move_old_data()
            self.assertIn("were moved", msg)
            self.assertFalse(os.path.exists(old))
            self.assertEqual(j.load_users(), ["rob"])
            self.assertEqual(sorted(os.listdir(j.data_dir_path())), ["journal_rob_1.json", "users.json"])
            self.assertIsNone(j.move_old_data())

    def test_folder_in_use_left_alone(self):
        with ScratchHome() as home:
            old = self._old_with_data(home)
            os.environ["XDG_DATA_HOME"] = os.path.join(home, "xdg")
            os.makedirs(j.data_dir_path())
            with open(os.path.join(j.data_dir_path(), "users.json"), "w") as f:
                f.write('["ann"]')
            self.assertIsNone(j.move_old_data())
            self.assertEqual(len(os.listdir(old)), 2)
            self.assertEqual(j.load_users(), ["ann"])

    def test_failed_move_keeps_old_data_in_use(self):
        with ScratchHome() as home:
            old = self._old_with_data(home)
            xdg = os.path.join(home, "xdg"); os.makedirs(xdg); os.chmod(xdg, 0o500)
            os.environ["XDG_DATA_HOME"] = xdg
            try:
                msg = j.move_old_data()
            finally:
                os.chmod(xdg, 0o700)
            self.assertIn("could not be moved", msg)
            self.assertEqual(len(os.listdir(old)), 2)
            self.assertEqual(j.load_users(), ["rob"])                  # used from where it is


class TestSingleCopy(unittest.TestCase):
    """E05: only one copy of the app holds the lock; it frees when that copy ends."""

    def test_second_copy_refused_until_first_ends(self):
        import subprocess, sys, textwrap
        with ScratchHome():
            first = j.acquire_app_lock()
            self.assertIsInstance(first, int); self.assertGreaterEqual(first, 0)
            self.assertIsNone(j.acquire_app_lock())                 # same process, second open
            probe = textwrap.dedent(f'''
                import sys; sys.path.insert(0, {j.os.path.dirname(j.__file__)!r})
                import journal; print("refused" if journal.acquire_app_lock() is None else "got it")''')
            run = lambda: subprocess.run([sys.executable, "-c", probe], capture_output=True,
                                         text=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen")).stdout.strip()
            self.assertEqual(run(), "refused")                       # another process
            os.close(first)                                         # the first copy ends
            self.assertEqual(run(), "got it")
            again = j.acquire_app_lock(); self.assertIsInstance(again, int); self.assertGreaterEqual(again, 0)
            os.close(again)


class TestCastDetail(unittest.TestCase):
    """C04: how each line fell is kept with the entry, checked on reading, and shown."""

    @staticmethod
    def _yarrow_line(rng):
        from yarrow_animation import _division
        rds, pool = [], 49
        for k in range(3):
            rd = _division(rng, pool, k == 0); rds.append(rd); pool = rd[6] - rd[1]
        return [[rd[2], rd[3], rd[1]] for rd in rds], sum(rd[0] for rd in rds)

    def test_coin_detail_saved(self):
        with ScratchHome():
            j.add_user("rob")
            faces = [[3, 3, 3], [2, 2, 3], [2, 3, 3], [2, 2, 2], [3, 2, 2], [3, 3, 2]]
            lines = [sum(f) for f in faces]
            j.auto_save_entry(_Hex(lines), "", "rob", {"cast_method": "coin", "cast_detail": faces})
            e = j.load_journal("rob")[0]
            self.assertEqual(e["cast_detail"], faces)
            self.assertIsNone(j.entry_problem(e))
            self.assertIn("Line 1 · coins 3 3 3 = 9", j.cast_detail_text("coin", faces))

    def test_manual_cast_has_no_detail(self):
        with ScratchHome():
            j.add_user("rob")
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {"cast_method": "manual"})
            self.assertNotIn("cast_detail", j.load_journal("rob")[0])

    def test_yarrow_detail_reads_back_to_the_line(self):
        import random
        rng = random.Random(5)
        for _ in range(500):
            detail, values = zip(*(self._yarrow_line(rng) for _ in range(6)))
            self.assertIsNone(j.cast_detail_problem(list(detail)))
            text = j.cast_detail_text("yarrow", list(detail)).split("<br>")
            self.assertEqual([int(t.rsplit("= ", 1)[1]) for t in text], list(values))
            for (e, w, a), first in zip(detail[0], (True, False, False)):
                self.assertIn(a, (5, 9) if first else (4, 8))

    def test_bad_detail_refused(self):
        base = {"id": "x", "hexagram": 1, "lines": [7] * 6}
        for bad in ([[3, 3, 3]] * 5, [[3, 3, 4]] * 6, [[3, 3]] * 6, "333", [[[1, 2]] * 3] * 6):
            self.assertEqual(j.entry_problem(dict(base, cast_detail=bad)), "bad cast detail")
        self.assertIsNone(j.entry_problem(dict(base, cast_detail=[])))      # empty: not recorded


class TestRegistration(unittest.TestCase):
    def _old_account(self, home):
        """A pre-stamp account: profile without "registered", journal_rob.json."""
        d = os.path.join(home, ".local/share/yijing"); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "users.json"), "w") as f:
            json.dump(["rob"], f)
        with open(os.path.join(d, "profiles.json"), "w") as f:
            json.dump({"rob": {"alias": "rob"}}, f)
        with open(os.path.join(d, "journal_rob.json"), "w") as f:
            json.dump([{"id": "old", "hexagram": 3}], f)
        return d

    def test_failed_registration_retries_same_file(self):
        with ScratchHome() as home:
            d = self._old_account(home)
            real = j._set_registered
            def fail(*a):
                raise j.StoreError("profiles.json")
            j._set_registered = fail
            try:
                j._ensure_registered("rob")
            finally:
                j._set_registered = real
            first = [f for f in _files(home) if f.startswith("journal_rob_") and not f.endswith("_backup.json")]
            self.assertEqual(len(first), 1)
            j._ensure_registered("rob")                              # the retry
            after = [f for f in _files(home) if f.startswith("journal_rob_") and not f.endswith("_backup.json")]
            self.assertEqual(after, first)                           # no second copy
            self.assertEqual(j.load_journal("rob"), [{"id": "old", "hexagram": 3}])
            self.assertTrue(os.path.exists(os.path.join(d, "journal_rob.json")))   # old file untouched

    def test_claimed_stamp_not_reused(self):
        with ScratchHome() as home:
            d = self._old_account(home)
            with open(os.path.join(d, "journal_rob_20260101-000000.json"), "w") as f:
                json.dump([], f)
            with open(os.path.join(d, "profiles.json"), "w") as f:     # another account holds that stamp
                json.dump({"rob": {"alias": "rob"}, "rob?": {"registered": "20260101-000000"}}, f)
            self.assertIsNone(j._orphan_stamp("rob"))


class TestMoon(unittest.TestCase):
    def test_one_calculation(self):
        """The journal's moon name comes from the weighting's elongation."""
        for day in range(0, 365, 3):
            when = datetime(2026, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=day)
            el = weighting.moon_state(when)["elong"]
            self.assertEqual(j.moon_phase(when), j._PHASES[int(((el + 22.5) % 360) // 45) % 8])

    def test_eclipse_dates(self):
        """Eclipses fall at new and full moon: the total lunar eclipse of
        3 March 2026 and the annular solar eclipse of 17 February 2026."""
        self.assertEqual(j.moon_phase(datetime(2026, 3, 3, 11, 30, tzinfo=timezone.utc)), "🌕 Full Moon")
        self.assertEqual(j.moon_phase(datetime(2026, 2, 17, 12, 0, tzinfo=timezone.utc)), "🌑 New Moon")


if __name__ == "__main__":
    unittest.main()
