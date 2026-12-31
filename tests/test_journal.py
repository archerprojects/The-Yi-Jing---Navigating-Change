"""
The YiJing — Navigating Change
tests/test_journal.py — Journal storage, per-account layout, migration, records,
cast detail and moon phase (audit C01, C02, C03, C04, C05, E02, E03, E05)

Version 1.4.0 — Thursday 31 December 2026
GNU GPL v3

Every test runs with HOME pointed at a new empty folder. The store now lives in
the app's own Flatpak data dir, ~/.var/app/<APP_ID>/data (storage_layout_directive
v1.0); under a scratch HOME that resolves inside the scratch folder.
"""

import json, os, stat, unittest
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


def _mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)

def _root():
    return j._yijing_dir()

def _root_files():
    return sorted(n for n in os.listdir(_root()) if os.path.isfile(os.path.join(_root(), n)))

def _legacy(home, users, profiles=None, journals=None):
    """Build a legacy flat store at ~/.local/share/yijing and return its path."""
    d = os.path.join(home, ".local", "share", "yijing"); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "users.json"), "w") as f:
        json.dump(users, f)
    with open(os.path.join(d, "profiles.json"), "w") as f:
        json.dump(profiles or {}, f)
    for fname, entries in (journals or {}).items():
        with open(os.path.join(d, fname), "w") as f:
            json.dump(entries, f)
    return d


class TestStores(unittest.TestCase):
    def test_write_leaves_no_temp_files(self):
        with ScratchHome():
            j.add_user("a"); j.add_user("b")
            self.assertEqual(j.load_users(), ["a", "b"])
            self.assertIn("users.json", _root_files())
            self.assertIn("users_backup.json", _root_files())
            self.assertFalse([n for n in _root_files() if n.endswith(".tmp")])
            with open(os.path.join(_root(), "users_backup.json")) as f:
                backup = json.load(f)                         # the previous version: only "a"
            self.assertEqual([m["name"] for m in backup.values()], ["a"])

    def test_temp_names_are_unique(self):
        with ScratchHome():
            seen = set(); real = j.os.replace
            def spy(src, dst):
                seen.add(src); real(src, dst)
            j.os.replace = spy
            try:
                for i in range(5):
                    j._save_index({f"id-{i}": {"name": "x"}})
            finally:
                j.os.replace = real
            self.assertEqual(len(seen), 9)                    # 5 writes, 4 backups: all different temp names

    def test_unreadable_store_never_overwritten(self):
        with ScratchHome():
            d = _root()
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
            jp = j._journal_paths(j._id_for("rob"))[0]
            with open(jp, encoding="utf-8") as f:
                obj = json.load(f)
            obj["entries"] += ["junk", {"id": "bad", "hexagram": "abc"}]
            with open(jp, "w", encoding="utf-8") as f:
                json.dump(obj, f)
            good, skipped = j.valid_entries(j.load_journal("rob"))
            self.assertEqual((len(good), skipped), (1, 2))
            j.delete_journal_entry(good[0]["id"], "rob")          # a save with bad records present
            self.assertEqual(j.load_journal("rob"), ["junk", {"id": "bad", "hexagram": "abc"}])


class TestPermissions(unittest.TestCase):
    """E03: the data folder, its subfolders and every store file are owner-only."""

    def test_folders_and_files_owner_only(self):
        with ScratchHome():
            j.add_user("rob")
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {})
            j.auto_save_entry(_Hex([8] * 6), "", "rob", {})      # second save writes the backup too
            d = _root()
            backups = []
            for dirpath, _dirs, files in os.walk(d):
                self.assertEqual(_mode(dirpath), 0o700, dirpath)
                for n in files:
                    self.assertEqual(_mode(os.path.join(dirpath, n)), 0o600, n)
                    if n.endswith("_backup.json"):
                        backups.append(n)
            self.assertTrue(backups)

    def test_open_folder_tightened(self):
        with ScratchHome():
            d = j.data_dir_path(); os.makedirs(d); os.chmod(d, 0o755)
            j._yijing_dir()
            self.assertEqual(_mode(d), 0o700)


class TestStoreRoot(unittest.TestCase):
    """The store root is the app's own Flatpak data dir, the same either way it is
    launched; it no longer follows ~/.local/share or XDG_DATA_HOME (directive §3)."""

    def test_path_is_app_data_dir(self):
        with ScratchHome() as home:
            expect = os.path.join(home, ".var", "app", j.APP_ID, "data")
            self.assertEqual(j.data_dir_path(), expect)
            os.environ["XDG_DATA_HOME"] = os.path.join(home, "xdg")
            self.assertEqual(j.data_dir_path(), expect)          # outside Flatpak, XDG is ignored


class TestMigration(unittest.TestCase):
    """C02/C03: the legacy flat store is migrated once, crash-safe, into the new layout."""

    def test_nothing_to_migrate(self):
        with ScratchHome():
            self.assertIsNone(j.move_old_data())
            self.assertEqual(j.load_users(), [])

    def test_migrates_legacy_once(self):
        with ScratchHome() as home:
            old = _legacy(home, ["rob"],
                          profiles={"rob": {"alias": "rob", "registered": "20261028-030028"}},
                          journals={"journal_rob_20261028-030028.json": [{"id": "old", "hexagram": 3}]})
            msg = j.move_old_data()
            self.assertIn("were moved", msg)
            self.assertFalse(os.path.exists(old))                # legacy removed on success
            self.assertEqual(j.load_users(), ["rob"])
            self.assertEqual(j.load_journal("rob"), [{"id": "old", "hexagram": 3}])
            uid = j._id_for("rob")
            with open(j._journal_paths(uid)[0]) as f:
                self.assertEqual(json.load(f)["owner"], uid)     # ownership token written
            self.assertIsNone(j.move_old_data())                 # idempotent

    def test_already_migrated_left_alone(self):
        with ScratchHome() as home:
            _legacy(home, ["rob"])
            j.add_user("ann")                                    # new store already in use
            self.assertIsNone(j.move_old_data())
            self.assertEqual(j.load_users(), ["ann"])

    def test_interrupted_publish_rebuilds_index(self):
        """users/ published but users.json not yet written (crash between the two)."""
        with ScratchHome():
            uid = "rob-abcd"
            d = j._user_dir(uid, create=True)
            j._plain_write(os.path.join(d, "profile.json"), {"alias": "rob", "id": uid})
            j._plain_write(os.path.join(d, "journal.json"),
                           {"format": j.JOURNAL_FORMAT, "owner": uid, "entries": []})
            self.assertFalse(os.path.exists(j._index_path()))
            self.assertIsNone(j.move_old_data())                 # rebuilds users.json from the folder
            self.assertTrue(os.path.exists(j._index_path()))
            self.assertEqual(j.load_users(), ["rob"])

    def test_failed_migration_keeps_legacy(self):
        with ScratchHome() as home:
            old = _legacy(home, ["rob"], journals={"journal_rob.json": [{"id": "old", "hexagram": 3}]})
            real = j._verify_staging
            def boom(*a):
                raise ValueError("forced")
            j._verify_staging = boom
            try:
                msg = j.move_old_data()
            finally:
                j._verify_staging = real
            self.assertIn("could not be moved", msg)
            self.assertTrue(os.path.exists(os.path.join(old, "users.json")))   # legacy intact
            self.assertEqual(j.load_users(), [])                 # new store empty, retried next start
            self.assertFalse([n for n in os.listdir(_root()) if n.startswith(".migrate-")])


class TestAccounts(unittest.TestCase):
    """C01/C05: each account is isolated in its own folder, keyed by a stable id."""

    def test_colliding_aliases_get_separate_accounts(self):
        with ScratchHome():
            j.add_user("A B"); j.add_user("A.B")                 # both cleaned to "A_B" in the old scheme
            self.assertNotEqual(j._id_for("A B"), j._id_for("A.B"))
            j.auto_save_entry(_Hex([7] * 6), "q1", "A B", {})
            j.auto_save_entry(_Hex([8] * 6), "q2", "A.B", {})
            self.assertEqual(j.load_journal("A B")[0]["question"], "q1")
            self.assertEqual(j.load_journal("A.B")[0]["question"], "q2")

    def test_ownership_token_blocks_cross_open(self):
        with ScratchHome():
            j.add_user("rob"); j.add_user("sam")
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {})
            rob, sam = j._id_for("rob"), j._id_for("sam")
            with open(j._journal_paths(rob)[0]) as f:
                robs = json.load(f)                              # owner is rob
            j._user_dir(sam, create=True)
            with open(j._journal_paths(sam)[0], "w") as f:       # drop rob's file into sam's folder
                json.dump(robs, f)
            with self.assertRaises(j.StoreError):
                j.load_journal("sam")                            # owner mismatch: refused

    def test_non_latin_alias(self):
        with ScratchHome():
            j.add_user("张三")
            self.assertIn("张三", j.load_users())
            j.auto_save_entry(_Hex([7] * 6), "", "张三", {})
            self.assertEqual(len(j.load_journal("张三")), 1)

    def test_hand_deleted_folder_removes_account(self):
        with ScratchHome():
            import shutil
            j.add_user("rob"); j.add_user("sam")
            shutil.rmtree(j._user_dir(j._id_for("rob")))         # user removes their folder by hand
            self.assertEqual(j.load_users(), ["sam"])            # dangling index entry ignored


class TestWritesBlocked(unittest.TestCase):
    """C03: with no single-copy lock, journal writes are refused rather than risked."""

    def tearDown(self):
        j.set_writes_blocked(False)

    def test_blocked_writes_raise(self):
        with ScratchHome():
            j.add_user("rob")
            j.set_writes_blocked(True)
            with self.assertRaises(j.StoreError):
                j.auto_save_entry(_Hex([7] * 6), "", "rob", {})
            self.assertEqual(j.load_journal("rob"), [])          # nothing was written
            j.set_writes_blocked(False)
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {})      # works again once locked
            self.assertEqual(len(j.load_journal("rob")), 1)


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

    def test_dice_detail_saved(self):
        import dice, random
        with ScratchHome():
            j.add_user("rob")
            rolls = [dice.roll_line(random.Random(i)) for i in range(6)]
            detail = [list(r["faces"]) for r in rolls]
            lines = [r["line"] for r in rolls]
            j.auto_save_entry(_Hex(lines), "", "rob", {"cast_method": "dice", "cast_detail": detail})
            e = j.load_journal("rob")[0]
            self.assertEqual(e["cast_detail"], detail)
            self.assertIsNone(j.entry_problem(e))
            self.assertIn(f"Line 1 · dice {detail[0][0]}, {detail[0][1]}",
                          j.cast_detail_text("dice", detail))

    def test_manual_cast_has_no_detail(self):
        with ScratchHome():
            j.add_user("rob")
            j.auto_save_entry(_Hex([7] * 6), "", "rob", {"cast_method": "manual"})
            self.assertNotIn("cast_detail", j.load_journal("rob")[0])

    def test_dice_detail_replays_to_its_faces(self):
        import dice, random
        rng = random.Random(5)
        for _ in range(500):
            rolls = [dice.roll_line(rng) for _ in range(6)]
            detail = [list(r["faces"]) for r in rolls]
            self.assertIsNone(j.cast_detail_problem(detail))
            self.assertEqual(dice.replay(rolls), [r["line"] for r in rolls])
            text = j.cast_detail_text("dice", detail).split("<br>")
            self.assertEqual(len(text), 6)
            for (d1, d2), t in zip(detail, text):
                self.assertIn(f"dice {d1}, {d2}", t)

    def test_old_yarrow_detail_still_reads(self):
        """Back-compat: a reading cast by yarrow before the dice method still
        validates and renders — the journal keeps the yarrow branch."""
        line = [[20, 28, 9], [22, 25, 4], [16, 16, 8]]      # three divisions: east|west → set aside
        detail = [line] * 6
        self.assertIsNone(j.cast_detail_problem(detail))
        text = j.cast_detail_text("yarrow", detail)
        self.assertIn("Line 1 · yarrow 20|28 → 9, 22|25 → 4, 16|16 → 8", text)

    def test_bad_detail_refused(self):
        base = {"id": "x", "hexagram": 1, "lines": [7] * 6}
        for bad in ([[3, 3, 3]] * 5, [[3, 3, 4]] * 6, [[3, 5]] * 6, "333", [[[1, 2]] * 3] * 6):
            self.assertEqual(j.entry_problem(dict(base, cast_detail=bad)), "bad cast detail")
        self.assertIsNone(j.entry_problem(dict(base, cast_detail=[])))      # empty: not recorded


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
