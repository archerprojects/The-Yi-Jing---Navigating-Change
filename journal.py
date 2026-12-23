"""
The YiJing — Navigating Change
journal.py — Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3
"""

import os, sys, re, json, shutil, stat, tempfile
from datetime import datetime, timezone

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QLineEdit, QScrollArea, QMessageBox,
    QDialog, QSplitter, QMenu,
)
from PySide6.QtCore import Qt, Signal, QByteArray, QTimer
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
import hexfig
import weighting
from hexdata import HEX_NAMES, HEX_CHARS, validate_lines, check_hex_id

# Version of the journal entry layout. 1: entries also keep the six cast line
# values ("lines"). Entries written before 1.1.1 have no "schema" field and are
# read as they are.
JOURNAL_SCHEMA = 1


def _old_data_dir():
    """Where 1.1.0 and earlier kept the data, whatever XDG_DATA_HOME says."""
    return os.path.join(os.path.expanduser("~"), ".local", "share", "yijing")

def data_dir_path():
    """The data folder: $XDG_DATA_HOME/yijing, else ~/.local/share/yijing. Inside
    Flatpak, XDG_DATA_HOME points into the sandbox, so the host's value, which
    Flatpak passes as HOST_XDG_DATA_HOME, is used. A relative value is ignored,
    as the XDG specification says."""
    var = "HOST_XDG_DATA_HOME" if os.path.exists("/.flatpak-info") else "XDG_DATA_HOME"
    base = os.environ.get(var, "")
    if not os.path.isabs(base):
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "yijing")

_dir_override = None    # set only when old data could not be moved: it is used where it is

def move_old_data():
    """Once, at start: if XDG_DATA_HOME puts the data folder somewhere other than
    ~/.local/share/yijing, the new folder is empty and the old one holds data,
    move the files across. Returns a message for the user, or None if nothing
    was done. On any failure the copies are removed, the old files stay, and
    the old folder is used for this run."""
    global _dir_override
    old, new = _old_data_dir(), data_dir_path()
    if os.path.realpath(old) == os.path.realpath(new) or not os.path.isdir(old):
        return None
    try:
        names = [n for n in os.listdir(old)
                 if n != "yijing.lock" and os.path.isfile(os.path.join(old, n))]
        if not names or (os.path.isdir(new) and os.listdir(new)):
            return None                       # nothing to move, or the new folder is already in use
    except OSError:
        return None
    copied = []
    try:
        os.makedirs(new, mode=0o700, exist_ok=True)
        for n in names:
            src, dst = os.path.join(old, n), os.path.join(new, n)
            shutil.copy2(src, dst); copied.append(dst)
            if os.path.getsize(src) != os.path.getsize(dst):
                raise OSError(f"{n} did not copy whole")
    except OSError as err:
        for dst in copied:
            try:
                os.remove(dst)
            except OSError:
                pass
        _dir_override = old
        return (f"Your profiles and journal could not be moved from {old} to {new} ({err}). "
                "They stay where they are and are used from there.")
    for n in names + ["yijing.lock"]:
        try:
            os.remove(os.path.join(old, n))
        except OSError:
            pass
    try:
        os.rmdir(old)
    except OSError:
        pass
    return (f"Your profiles and journal were moved from {old} to {new}, "
            "following your XDG_DATA_HOME setting.")

def _yijing_dir():
    """The data folder, owner-only (0700): other accounts cannot list or read it.
    Store files are owner-only too (0600), as tempfile.mkstemp creates them."""
    d = _dir_override or data_dir_path()
    os.makedirs(d, mode=0o700, exist_ok=True)
    try:
        if stat.S_IMODE(os.stat(d).st_mode) & 0o077:   # made by 1.1.0, or opened up since
            os.chmod(d, 0o700)
    except OSError as err:
        print(f"Could not make {d} owner-only: {err}", file=sys.stderr)
    return d

def acquire_app_lock():
    """The open file that holds the single-copy lock, or None if another copy of the
    app holds it. A kernel lock (flock) on the file itself: it works between Flatpak
    sandboxes, whose PIDs cannot see each other, and the kernel drops it when the
    process ends, even after a crash. If the file cannot be opened the app runs
    unlocked (returns -1) rather than refusing to start."""
    import fcntl
    path = os.path.join(_yijing_dir(), "yijing.lock")
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    except OSError as err:
        print(f"Could not open {path}: {err}; running without the single-copy lock", file=sys.stderr)
        return -1
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd

def _users_path():
    return os.path.join(_yijing_dir(), "users.json")

def _users_backup_path():
    return os.path.join(_yijing_dir(), "users_backup.json")

# Journal files are named alias + registration stamp (journal_rjv_20261028-091402.json)
# so no two accounts can share one. Accounts from before the stamp keep their
# old file (journal_rjv.json) until their next consultation moves them.

def _safe(username):
    return re.sub(r'[^a-zA-Z0-9_-]', '_', username)

_STAMP_RE = re.compile(r"_(\d{8}-\d{6}(?:-\d+)?)\.json$")

def _stamps_on_disk(username):
    prefix = f"journal_{_safe(username)}_"
    return [m.group(1) for f in os.listdir(_yijing_dir())
            if f.startswith(prefix) and not f.endswith("_backup.json")
            and (m := _STAMP_RE.search(f)) and f == f"{prefix}{m.group(1)}.json"]

def _registered(username):
    """The account's registration stamp, or None for a pre-stamp account. If the
    profiles store is unreadable, a single stamped file on disk is still found."""
    try:
        profiles = _load_store(_profile_path(), _profile_backup_path(), dict)
    except StoreError:
        found = _stamps_on_disk(username)
        return found[0] if len(found) == 1 else None
    return profiles.get(username, {}).get("registered")

def _journal_stem(username):
    stamp = _registered(username)
    return f"journal_{_safe(username)}" + (f"_{stamp}" if stamp else "")

def _journal_path(username="Default"):
    return os.path.join(_yijing_dir(), _journal_stem(username) + ".json")

def _journal_backup_path(username="Default"):
    return os.path.join(_yijing_dir(), _journal_stem(username) + "_backup.json")

def _new_stamp(username):
    """A registration stamp whose journal file name is not already taken, on disk
    or by another account whose alias cleans to the same name."""
    taken = set(_stamps_on_disk(username))
    try:
        profiles = _load_store(_profile_path(), _profile_backup_path(), dict)
        taken |= {p.get("registered") for a, p in profiles.items()
                  if a != username and _safe(a) == _safe(username)}
    except StoreError:
        pass
    base = datetime.now().strftime("%Y%m%d-%H%M%S"); stamp = base; n = 2
    while stamp in taken:
        stamp = f"{base}-{n}"; n += 1
    return stamp

def _orphan_stamp(username):
    """The stamp of this account's journal file left by an earlier move whose
    registration could not be saved, so a retry writes into the same file
    instead of leaving another copy. None if there is not exactly one such file,
    or if another account (alias cleaning to the same name) has claimed it."""
    found = _stamps_on_disk(username)
    if len(found) != 1:
        return None
    try:
        profiles = _load_store(_profile_path(), _profile_backup_path(), dict)
    except StoreError:
        return None
    claimed = {p.get("registered") for p in profiles.values() if isinstance(p, dict)}
    return None if found[0] in claimed else found[0]

def _set_registered(username, stamp):
    profiles = _load_store(_profile_path(), _profile_backup_path(), dict)
    profiles.setdefault(username, _blank_profile(username))["registered"] = stamp
    _write_store(_profile_path(), _profile_backup_path(), profiles)

def _ensure_registered(username):
    """Give a pre-stamp account its stamp, copying its readings into the stamped
    file first. The old file is left untouched. If the stamp cannot be saved the
    account simply stays on its old file and is tried again next time."""
    if _registered(username):
        return
    try:                                      # no stray copies: only move if the stamp can be saved
        _load_store(_profile_path(), _profile_backup_path(), dict)
    except StoreError:
        return
    entries = load_journal(username)          # old file, or its backup; StoreError if both unreadable
    stamp = _orphan_stamp(username) or _new_stamp(username)
    stem = f"journal_{_safe(username)}_{stamp}"
    _write_store(os.path.join(_yijing_dir(), stem + ".json"),
                 os.path.join(_yijing_dir(), stem + "_backup.json"), entries)
    try:
        _set_registered(username, stamp)
    except StoreError:
        pass


# ── Data stores (journal, users, profiles) ───────────────────────────────────
# A store that exists but cannot be read is never written over: reads fall
# back to the backup, and if both are unreadable StoreError is raised so the
# caller can warn and save nothing. The backup always holds the previous
# good version; writes go through a temp file and os.replace.

class StoreError(Exception):
    """A data file exists but neither it nor its backup can be read."""

def store_warning(parent, err):
    QMessageBox.warning(parent, "Not Saved",
        "A data file could not be read, so nothing was saved.\n"
        f"The existing file has been left untouched:\n{err.args[0]}")

def _read_json(path, kind):
    """(data, state) — state is 'ok', 'missing' or 'bad' (unreadable or wrong type)."""
    if not os.path.exists(path):
        return None, "missing"
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None, "bad"
    return (data, "ok") if isinstance(data, kind) else (None, "bad")

def _load_store(path, backup, kind):
    data, state = _read_json(path, kind)
    if state == "ok":
        return data
    bdata, bstate = _read_json(backup, kind)
    if bstate == "ok":
        return bdata
    if state == "missing" and bstate == "missing":
        return kind()
    raise StoreError(path)

def _replace_atomically(path, text):
    """Write through a temporary file of its own (unique name, same folder) and
    os.replace it into place, so two writers never share a temp file."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path),
                               prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise

def _write_store(path, backup, data):
    if _read_json(path, type(data))[1] == "ok":
        with open(path, encoding="utf-8") as f:
            _replace_atomically(backup, f.read())
    _replace_atomically(path, json.dumps(data, ensure_ascii=False, indent=2))


def load_users(strict=False):
    """Return list of user aliases. Empty list if none created yet.
    strict=True raises StoreError instead of returning [] for an unreadable file."""
    try:
        users = _load_store(_users_path(), _users_backup_path(), list)
    except StoreError:
        if strict:
            raise
        return []
    # Filter out the old "Default" placeholder if present
    return [u for u in users if u != "Default"]

def save_users(users):
    _write_store(_users_path(), _users_backup_path(), users)

def add_user(alias):
    users = load_users(strict=True)
    if alias and alias not in users:
        users.append(alias)
        save_users(users)
        try:
            _set_registered(alias, _new_stamp(alias))
        except StoreError:
            pass                                  # stamped at its first consultation instead
    return users


def load_journal(username="Default"):
    """Every record in the journal, as stored. Raises StoreError if the journal and
    its backup are both unreadable. Use valid_entries() before showing them."""
    return _load_store(_journal_path(username), _journal_backup_path(username), list)

def _is_text(v):
    return isinstance(v, str)

def _is_text_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)

def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)

def entry_problem(e):
    """Why a journal record cannot be shown, or None if it is sound. Fields that
    are missing are allowed (older entries); fields that are present must have
    the right type and range."""
    if not isinstance(e, dict):
        return f"not an entry ({type(e).__name__})"
    if not _is_text(e.get("id")) or not e.get("id"):
        return "no id"
    try:
        check_hex_id(e.get("hexagram"))
        if e.get("relating") is not None:
            check_hex_id(e["relating"])
        if "lines" in e:
            validate_lines(e["lines"])
    except ValueError as err:
        return str(err)
    ml = e.get("moving_lines") or []
    if not isinstance(ml, list) or any(type(n) is not int or not 1 <= n <= 6 for n in ml):
        return "bad moving lines"
    for k in ("date", "time", "moon", "hexagram_name", "hexagram_char", "relating_name",
              "relating_char", "question", "mood", "circumstance", "reflection", "cast_method",
              "alias"):
        if k in e and not _is_text(e[k]):
            return f"bad {k}"
    for k in ("purpose", "tags"):
        if k in e and not _is_text_list(e[k]):
            return f"bad {k}"
    if "weather" in e and not (_is_text(e["weather"]) or _is_text_list(e["weather"])):
        return "bad weather"
    if e.get("cast_detail") and cast_detail_problem(e["cast_detail"]):
        return "bad cast detail"
    # empty values (None, {}, []) are read as "not recorded", as the journal view does
    w = e.get("weighting") or {}
    if not isinstance(w, dict):
        return "bad weighting"
    odds = w.get("odds") or {}
    if not isinstance(odds, dict) or not all(
            isinstance(o or {}, dict) and all(x is None or _is_number(x) for x in (o or {}).values())
            for o in odds.values()):
        return "bad weighting odds"
    inputs = w.get("inputs") or {}
    if not isinstance(inputs, dict):
        return "bad weighting inputs"
    light = inputs.get("light") or {}
    if not isinstance(light, dict) or not all(
            isinstance(v or [], list) and all(_is_number(x) for x in (v or [])) for v in light.values()):
        return "bad weighting light"
    return None

def cast_detail_problem(d):
    """None if d is six lines of cast detail: three coin faces (2 or 3) each, or
    three yarrow divisions of [east, west, set aside] whole numbers each."""
    if not isinstance(d, list) or len(d) != 6:
        return "not six lines"
    for line in d:
        if not isinstance(line, list) or len(line) != 3:
            return "not three per line"
        coins = all(type(c) is int and c in (2, 3) for c in line)
        stalks = all(isinstance(v, list) and len(v) == 3 and all(type(n) is int and n >= 0 for n in v)
                     for v in line)
        if not (coins or stalks):
            return "neither coin faces nor yarrow divisions"
    return None

def cast_detail_text(method, d):
    """One line per hexagram line, bottom first: how it fell."""
    out = []
    for i, line in enumerate(d):
        if method == "yarrow":
            # set aside: first division 5 or 9, later ones 4 or 8; the smaller counts 3, the larger 2
            val = sum(2 if a == (9 if k == 0 else 8) else 3 for k, (_e, _w, a) in enumerate(line))
            how = "yarrow " + ", ".join(f"{e}|{w} → {a}" for e, w, a in line)
        else:
            val = sum(line)
            how = "coins " + " ".join(str(c) for c in line)
        out.append(f"Line {i + 1} · {how} = {val}")
    return "<br>".join(out)

def valid_entries(entries):
    """(sound entries, number skipped). Skipped records stay in the file untouched:
    saves rewrite the full stored list, so nothing is lost or altered."""
    good = [e for e in entries if entry_problem(e) is None]
    skipped = len(entries) - len(good)
    if skipped:
        print(f"Journal: {skipped} unreadable entr{'y' if skipped == 1 else 'ies'} "
              "skipped (kept in the file)", file=sys.stderr)
    return good, skipped

def _is_entry(e, entry_id):
    return isinstance(e, dict) and e.get("id") == entry_id

def save_journal(entries, username="Default"):
    _write_store(_journal_path(username), _journal_backup_path(username), entries)

def delete_journal_entry(entry_id, username="Default"):
    entries = [e for e in load_journal(username) if not _is_entry(e, entry_id)]
    save_journal(entries, username)
    return entries

def auto_save_entry(hex_model, question, username, moment_data):
    now    = datetime.now()
    hid    = hex_model.hex_id()
    name   = HEX_NAMES.get(hid, f"Hexagram {hid}")
    moving = [i+1 for i, v in enumerate(hex_model.lines) if v in (6,9)]
    rid    = hex_model.relating_id() if hex_model.has_moving() else None
    rname  = HEX_NAMES.get(rid, "") if rid else ""
    entry = {
        "schema":        JOURNAL_SCHEMA,
        "id":            now.isoformat(),
        "date":          now.strftime("%Y-%m-%d"),
        "time":          now.strftime("%H:%M"),
        "moon":          moon_phase(),
        "hexagram":      hid,
        "hexagram_name": name,
        "hexagram_char": HEX_CHARS.get(hid, ""),
        "lines":         validate_lines(hex_model.lines),   # bottom-to-top: 6, 7, 8 or 9
        "moving_lines":  moving,
        "relating":      rid,
        "relating_name": rname,
        "relating_char": HEX_CHARS.get(rid, "") if rid else "",
        "question":      question,
        "purpose":       moment_data.get("purpose", []),
        "mood":          moment_data.get("mood", ""),
        "weather":       moment_data.get("weather", []),
        "circumstance":  "",
        "reflection":    "",
        "tags":          [],
        "cast_method":   moment_data.get("cast_method", "coin"),
        **({"cast_detail": moment_data["cast_detail"]} if moment_data.get("cast_detail") else {}),
        "weighting":     moment_data.get("weighting", {"on": False}),
    }
    _ensure_registered(username)
    entries = load_journal(username)
    entries.insert(0, entry)
    save_journal(entries, username)
    return entry["id"]


_METHOD_NAMES = {"coin": "Coin", "yarrow": "Yarrow Stalks", "manual": "Manual Cast Entry"}


_PHASES = ["🌑 New Moon", "🌒 Waxing Crescent", "🌓 First Quarter", "🌔 Waxing Gibbous",
           "🌕 Full Moon", "🌖 Waning Gibbous", "🌗 Last Quarter", "🌘 Waning Crescent"]

def moon_phase(when=None):
    """Phase name for a moment (default: now), from the moon's elongation from the
    sun — the same calculation the weighting uses (weighting.moon_state, Meeus) —
    with eight 45° windows centred on each phase.
    A plain date is taken at noon UTC; a naive datetime as local time."""
    if when is None:
        when = datetime.now(timezone.utc)
    elif not isinstance(when, datetime):
        when = datetime(when.year, when.month, when.day, 12, tzinfo=timezone.utc)
    elif when.tzinfo is None:
        when = when.astimezone(timezone.utc)
    elong = weighting.moon_state(when)["elong"]
    return _PHASES[int(((elong + 22.5) % 360.0) // 45.0) % 8]


class EditEntryDialog(QWidget):
    saved = Signal()

    def __init__(self, entry, username="Default", parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Edit Journal Entry")
        self.setMinimumWidth(520)
        self._entry    = entry
        self._username = username
        self._build()

    def _build(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(20, 20, 20, 20)
        vl.setSpacing(10)

        char  = self._entry.get("hexagram_char", "")
        hname = self._entry.get("hexagram_name", "")
        hid   = self._entry.get("hexagram", "")
        title = QLabel(f"<b>{char} {hid}. {hname}</b>  "
                       f"<span style='color:#888;'>"
                       f"{self._entry.get('date','')} "
                       f"{self._entry.get('time','')}</span>")
        title.setStyleSheet("font-size:13px;")
        vl.addWidget(title)

        _LS = "font-size:12px; font-weight:bold; color:#515150;"
        _FS = ("QLineEdit, QTextEdit { border:1px solid #c0c0bc; "
               "border-radius:3px; font-size:13px; padding:5px 8px; "
               "background:#fff; color:#1a1a1a; }")

        for attr, label, val in [
            ("_q",    "Question",    self._entry.get("question", "")),
            ("_mood", "Mood",        self._entry.get("mood", "")),
        ]:
            lbl = QLabel(label); lbl.setStyleSheet(_LS); vl.addWidget(lbl)
            w = QLineEdit(val); w.setStyleSheet(_FS); vl.addWidget(w)
            setattr(self, attr, w)

        for attr, label, val, h in [
            ("_circ", "Circumstance", self._entry.get("circumstance",""), 80),
            ("_refl", "Reflection",   self._entry.get("reflection",""),   100),
        ]:
            lbl = QLabel(label); lbl.setStyleSheet(_LS); vl.addWidget(lbl)
            w = QTextEdit(); w.setPlainText(val); w.setFixedHeight(h)
            w.setStyleSheet(_FS); vl.addWidget(w)
            setattr(self, attr, w)

        lbl = QLabel("Tags"); lbl.setStyleSheet(_LS); vl.addWidget(lbl)
        self._tags = QLineEdit(", ".join(self._entry.get("tags",[])))
        self._tags.setStyleSheet(_FS); vl.addWidget(self._tags)

        btn_row = QHBoxLayout(); btn_row.addStretch()
        cancel = QPushButton("Cancel"); cancel.clicked.connect(self.close)
        save_btn = QPushButton("Save")
        save_btn.setStyleSheet(
            "QPushButton { background:#515150; color:#fff; "
            "border:none; padding:6px 18px; border-radius:3px; }"
            "QPushButton:hover { background:#3a3a39; }")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel); btn_row.addWidget(save_btn)
        vl.addLayout(btn_row)

    def _save(self):
        try:
            entries = load_journal(self._username)
        except StoreError as err:
            store_warning(self, err); return
        for i, e in enumerate(entries):
            if _is_entry(e, self._entry.get("id")):
                entries[i]["question"]     = self._q.text().strip()
                entries[i]["mood"]         = self._mood.text().strip()
                entries[i]["circumstance"] = self._circ.toPlainText().strip()
                entries[i]["reflection"]   = self._refl.toPlainText().strip()
                entries[i]["tags"] = [
                    t.strip() for t in self._tags.text().split(",") if t.strip()]
                break
        save_journal(entries, self._username)
        self.saved.emit()
        self.close()


class JournalView(QWidget):
    load_hex = Signal(int)

    _BTN_STYLE = (
        "QPushButton { background:#515150; color:#fff; border:none; "
        "padding:4px 12px; border-radius:3px; font-size:11px; }"
        "QPushButton:hover { background:#3a3a39; }"
        "QPushButton:checked { background:#8b6914; }")
    _SECTION_LABEL = ("font-size:11px; font-weight:bold; color:#888; "
                      "text-transform:uppercase; letter-spacing:0.5px;")
    _BODY = "font-size:13px; color:#1a1a1a;"

    def __init__(self, username="Default", parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Reading Journal")
        self.resize(1100, 720)
        self._username      = username
        self._entries       = []
        self._current_entry = None
        self._current_hex   = None
        self._entry_buttons = {}
        self._build()
        self.refresh()

    def _build(self):
        from widgets import ZoomView
        base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        self._book_dir = os.path.join(base, "book")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        v_split = QSplitter(Qt.Vertical)
        h_split = QSplitter(Qt.Horizontal)

        left = QWidget()
        left.setMinimumWidth(180)
        left.setMaximumWidth(260)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(8, 8, 8, 8)
        lv.setSpacing(6)

        filter_row = QHBoxLayout()
        self._filter = QLineEdit()
        self._filter.setPlaceholderText("Filter…")
        self._filter.setStyleSheet(
            "QLineEdit { border:1px solid #c0c0bc; border-radius:3px; "
            "padding:4px 6px; font-size:12px; color:#1a1a1a; background:#fff; }")
        self._filter.textChanged.connect(self._apply_filter)
        filter_row.addWidget(self._filter)
        refresh_btn = QPushButton("↺")
        refresh_btn.setFixedWidth(28)
        refresh_btn.clicked.connect(self.refresh)
        refresh_btn.setStyleSheet(self._BTN_STYLE)
        filter_row.addWidget(refresh_btn)
        lv.addLayout(filter_row)

        self._list_scroll = QScrollArea()
        self._list_scroll.setWidgetResizable(True)
        self._list_scroll.setStyleSheet("QScrollArea { border:none; }")
        self._list_inner  = QWidget()
        self._list_layout = QVBoxLayout(self._list_inner)
        self._list_layout.setSpacing(2)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.addStretch()
        self._list_scroll.setWidget(self._list_inner)
        lv.addWidget(self._list_scroll, 1)

        self._list_status = QLabel("")
        self._list_status.setStyleSheet("font-size:10px; color:#aaa;")
        lv.addWidget(self._list_status)

        h_split.addWidget(left)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setStyleSheet("QScrollArea { border:none; }")
        self._detail = QWidget()
        self._detail.setStyleSheet("background:#f8f8f6;")
        self._detail_layout = QVBoxLayout(self._detail)
        self._detail_layout.setContentsMargins(16, 14, 16, 14)
        self._detail_layout.setSpacing(10)
        self._detail_layout.addStretch()
        right_scroll.setWidget(self._detail)
        h_split.addWidget(right_scroll)

        h_split.setSizes([200, 700])
        h_split.setStretchFactor(0, 0)
        h_split.setStretchFactor(1, 1)
        v_split.addWidget(h_split)

        bottom = QWidget()
        bv = QVBoxLayout(bottom)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(0)

        tab_bar = QHBoxLayout()
        tab_bar.setContentsMargins(8, 4, 8, 0)
        tab_bar.setSpacing(4)
        self._trans_btns = {}
        for author, label in (("master", "Navigating Change"), ("wilhelm", "Wilhelm"),
                              ("legge", "Legge"), ("hatcher", "Hatcher")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setStyleSheet(self._BTN_STYLE)
            btn.clicked.connect(
                lambda _, a=author: self._load_translation(a))
            tab_bar.addWidget(btn)
            self._trans_btns[author] = btn
        tab_bar.addStretch()
        bv.addLayout(tab_bar)

        self._trans_view = ZoomView()
        self._trans_view.page().navigationRequested.connect(
            self._on_trans_navigation)
        bv.addWidget(self._trans_view, 1)
        v_split.addWidget(bottom)

        v_split.setSizes([420, 280])
        v_split.setStretchFactor(0, 1)
        v_split.setStretchFactor(1, 0)

        root.addWidget(v_split, 1)

        self._current_author = "master"
        self._trans_btns["master"].setChecked(True)

    def refresh(self):
        self._skipped = 0
        try:
            self._entries, self._skipped = valid_entries(load_journal(self._username))
        except StoreError as err:
            self._entries = []
            QMessageBox.warning(self, "Journal Unreadable",
                "Your journal file could not be read. It has been left untouched, "
                f"and nothing will be saved to it:\n{err.args[0]}")
        self._apply_filter(self._filter.text())

    def _apply_filter(self, text):
        text = text.lower().strip()
        filtered = [e for e in self._entries
                    if not text or text in " ".join([
                        e.get("question",""), e.get("mood",""),
                        e.get("circumstance",""), e.get("reflection",""),
                        e.get("hexagram_name",""), e.get("moon",""),
                        " ".join(e.get("tags",[])),
                        " ".join(e.get("purpose",[])),
                    ]).lower()]
        self._render_list(filtered)

    def _render_list(self, entries):
        self._entry_buttons = {}
        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for e in entries:
            btn = QPushButton(f"{e.get('date','?')}  {e.get('time','')}")
            btn.setStyleSheet(
                "QPushButton { text-align:left; border:none; "
                "border-bottom:1px solid #e0e0dc; padding:6px 8px; "
                "font-size:12px; color:#1a1a1a; background:#f8f8f6; }"
                "QPushButton:hover { background:#eeeeed; }"
                "QPushButton:checked { background:#515150; color:#fff; "
                "font-weight:bold; }")
            btn.setCheckable(True)
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(
                lambda pos, entry=e, b=btn: self._show_context_menu(pos, entry, b))
            btn.clicked.connect(
                lambda _, entry=e, b=btn: self._select_entry(entry, b))
            self._list_layout.insertWidget(self._list_layout.count()-1, btn)
            self._entry_buttons[e.get("id")] = btn

        n = len(entries)
        sk = getattr(self, "_skipped", 0)
        self._list_status.setText(
            f"{n} entr{'y' if n==1 else 'ies'}" +
            (f" of {len(self._entries)}"
             if len(entries) != len(self._entries) else "") +
            (f"  ·  {sk} unreadable entr{'y' if sk==1 else 'ies'} not shown (kept in the file)"
             if sk else ""))

    def _show_context_menu(self, pos, entry, btn):
        self._select_entry(entry, btn)
        menu = QMenu(self)
        read_act   = menu.addAction("Read")
        edit_act   = menu.addAction("Edit")
        menu.addSeparator()
        delete_act = menu.addAction("Delete")
        action = menu.exec(btn.mapToGlobal(pos))
        if action == read_act:
            hid = entry.get("hexagram")
            if hid:
                self.load_hex.emit(int(hid))
        elif action == edit_act:
            self._open_edit(entry)
        elif action == delete_act:
            self._delete_entry(entry)

    def _select_entry(self, entry, btn):
        for b in self._entry_buttons.values():
            if b is not btn:
                b.setChecked(False)
        btn.setChecked(True)
        self._current_entry = entry
        self._render_detail(entry)
        hid = entry.get("hexagram")
        if hid:
            self._load_hex_in_panel(int(hid))

    def _entry_by_id(self, entry_id):
        return next((x for x in self._entries if x.get("id") == entry_id), None)

    def _reselect(self, entry_id):
        """Rebuild the list and show the saved entry again, with its new values."""
        self.refresh()
        e = self._entry_by_id(entry_id)
        if e is None:
            return
        btn = self._entry_buttons.get(entry_id)
        if btn is not None:
            self._select_entry(e, btn)
        else:                                   # hidden by the filter
            self._current_entry = e; self._render_detail(e)

    def _open_edit(self, entry):
        from widgets import keep_window
        entry_id = entry.get("id")
        entry = self._entry_by_id(entry_id) or entry   # always edit the latest saved values
        dlg = EditEntryDialog(entry, self._username)
        keep_window(self, dlg)
        dlg.saved.connect(lambda i=entry_id: self._reselect(i))
        dlg.show(); dlg.raise_()

    def _delete_entry(self, entry):
        hid   = entry.get("hexagram","?")
        hname = entry.get("hexagram_name","")
        date_ = entry.get("date","?")
        reply = QMessageBox.question(
            self, "Delete Entry",
            f"Delete this journal entry?\n\n{hid}. {hname}  —  {date_}\n\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        entry_id = entry.get("id")
        try:
            delete_journal_entry(entry_id, self._username)
        except StoreError as err:
            store_warning(self, err); return
        if self._current_entry and self._current_entry.get("id") == entry_id:
            self._current_entry = None
            while self._detail_layout.count() > 1:
                item = self._detail_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
        self.refresh()

    def _hex_figure_pixmap(self, hex_id, size=72):
        """Render the six-line hexagram figure for hex_id to a QPixmap."""
        svg = hexfig.hex_svg(hex_id, size)
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        dim = renderer.defaultSize()
        w = dim.width() or int(size * 1.4)
        h = dim.height() or size
        pm = QPixmap(w, h)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        renderer.render(p)
        p.end()
        return pm

    def _hex_figure_block(self, label, hex_id, caption):
        """Vertical block: small caption label over the rendered hex figure."""
        col = QVBoxLayout(); col.setSpacing(3)
        cap = QLabel(f"{label}  {caption}")
        cap.setStyleSheet("font-size:11px;color:#1a1a1a;font-weight:bold;background:transparent;")
        fig = QLabel()
        fig.setPixmap(self._hex_figure_pixmap(hex_id))
        fig.setStyleSheet("background:transparent;")
        col.addWidget(cap); col.addWidget(fig); col.addStretch()
        return col

    def _render_detail(self, e):
        while self._detail_layout.count() > 1:
            item = self._detail_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        def section(text):
            lbl = QLabel(text); lbl.setStyleSheet(self._SECTION_LABEL)
            self._detail_layout.insertWidget(self._detail_layout.count()-1, lbl)

        def row(label, value):
            if not value: return
            lbl = QLabel(f"<b>{label}:</b>  {value}")
            lbl.setStyleSheet(self._BODY); lbl.setWordWrap(True)
            self._detail_layout.insertWidget(self._detail_layout.count()-1, lbl)

        # ── ROW 1: Moment (left) | Auto-captured + Profile (right) ──────────
        prof = load_profile(e.get("alias", self._username))
        top_row = QHBoxLayout(); top_row.setSpacing(12)

        left_w = QWidget(); left_vl = QVBoxLayout(left_w)
        left_vl.setContentsMargins(0,0,0,0); left_vl.setSpacing(4)
        ts = QLabel(f"{e.get('date','')}  ·  {e.get('time','')}")
        ts.setStyleSheet("font-size:14px;font-weight:bold;color:#515150;")
        left_vl.addWidget(ts)
        q_lbl = QLabel(e.get("question",""))
        q_lbl.setStyleSheet("font-size:13px;color:#1a1a1a;font-style:italic;")
        q_lbl.setWordWrap(True); left_vl.addWidget(q_lbl)
        left_vl.addStretch(); top_row.addWidget(left_w, 1)

        right_w = QWidget(); right_vl = QVBoxLayout(right_w)
        right_vl.setContentsMargins(8,0,0,0); right_vl.setSpacing(2)
        right_w.setStyleSheet("border-left:1px solid #c0c0bc;")

        def r2(label, value):
            if not value: return
            lbl = QLabel(f"<span style='color:#888;font-size:11px;'>{label}</span>"
                         f"&nbsp;&nbsp;<span style='color:#1a1a1a;font-size:12px;'>{value}</span>")
            lbl.setWordWrap(True); right_vl.addWidget(lbl)

        weather = e.get("weather","")
        if isinstance(weather, list): weather = ", ".join(weather)
        r2("Moon",           e.get("moon",""))
        r2("Purpose",       ", ".join(e.get("purpose",[])))
        r2("Mood",           e.get("mood",""))
        r2("Weather",        weather)
        r2("Alias",          prof.get("alias",""))
        r2("Date of birth",  prof.get("dob",""))
        r2("Time of birth",  prof.get("tob",""))
        bl = prof.get("birth_lat",""); blo = prof.get("birth_lon","")
        r2("Birth location", f"{bl}, {blo}" if bl and blo else "")
        cl = prof.get("current_lat",""); clo = prof.get("current_lon","")
        r2("Current location", f"{cl}, {clo}" if cl and clo else "")
        right_vl.addStretch(); top_row.addWidget(right_w, 1)
        top_w = QWidget(); top_w.setLayout(top_row)
        self._detail_layout.insertWidget(self._detail_layout.count()-1, top_w)

        # ── ROW 2: Cast ───────────────────────────────────────────────────────
        section("Cast")
        hid   = e.get("hexagram","")
        hname = e.get("hexagram_name","")
        char  = e.get("hexagram_char","")
        row("Hexagram", f"{char}  {hid}. {hname}" if hid else "—")
        row("Method",   _METHOD_NAMES.get(e.get("cast_method", "coin"),
                                          e.get("cast_method", "coin").capitalize()))
        if e.get("cast_detail") and e.get("cast_method") in ("coin", "yarrow"):
            row("How each line fell", "<br>" + cast_detail_text(e["cast_method"], e["cast_detail"]))
        moving = e.get("moving_lines",[])
        rid = rname = rchar = ""
        w = e.get("weighting") or {}
        if w.get("on"):
            row("Weighting", f"On · {w.get('strength','')}"
                + ("" if w.get("table_is_default", True) else " · own table"))
            key = "yarrow" if e.get("cast_method") == "yarrow" else "coin"
            o = (w.get("odds") or {}).get(key) or {}
            row("Odds", "  ·  ".join(
                f"{k}: {100 * (o.get(str(k), o.get(k)) or 0):.1f}%" for k in (6, 7, 8, 9)))
            i = w.get("inputs") or {}
            light = i.get("light") or {}
            def mins(t): return sum((light.get(t) or []))
            row("Inputs", f"slept {i.get('slept','—')} h · woke {i.get('woke','—')} · "
                f"daylight {mins('daylight')} min · screens {mins('screen')} min · "
                f"red {mins('red')} min"
                + (f" · cycle day {i['cycle_day']} of {i['cycle_length']}" if i.get("cycle_day") else ""))
        elif w:
            row("Weighting", "Off")
        if moving:
            rid   = e.get("relating","")
            rname = e.get("relating_name","")
            rchar = e.get("relating_char","")
            row("Moving lines", ", ".join(str(n) for n in moving))
            row("Relating",     f"{rchar}  {rid}. {rname}")
        # Hexagram figures (Primary, and Relating if there are moving lines)
        fig_row = QHBoxLayout(); fig_row.setSpacing(28)
        fig_row.setContentsMargins(0, 0, 0, 0)
        if hid:
            fig_row.addLayout(self._hex_figure_block("Primary", int(hid),
                                                      f"{char} {hid}"))
        if moving and rid:
            fig_row.addLayout(self._hex_figure_block("Relating", int(rid),
                                                     f"{rchar} {rid}"))
        fig_row.addStretch()
        fig_w = QWidget(); fig_w.setLayout(fig_row)   # widget-wrapped: re-render deletes it
        self._detail_layout.insertWidget(self._detail_layout.count()-1, fig_w)

        hex_btn_row = QHBoxLayout()
        if hid:
            pb = QPushButton(f"Primary  {char} {hid}")
            pb.setStyleSheet(self._BTN_STYLE)
            pb.clicked.connect(lambda: self._load_hex_in_panel(int(hid)))
            hex_btn_row.addWidget(pb)
        if moving and rid:
            rb = QPushButton(f"Relating  {rchar} {rid}")
            rb.setStyleSheet(self._BTN_STYLE)
            rb.clicked.connect(lambda: self._load_hex_in_panel(int(rid)))
            hex_btn_row.addWidget(rb)
        hex_btn_row.addStretch()
        hex_btn_row.setContentsMargins(0, 0, 0, 0)
        hex_btn_w = QWidget(); hex_btn_w.setLayout(hex_btn_row)   # widget-wrapped: re-render deletes it
        self._detail_layout.insertWidget(self._detail_layout.count()-1, hex_btn_w)

        section("Circumstance")
        circ_lbl = QLabel(e.get("circumstance","") or "—")
        circ_lbl.setStyleSheet(self._BODY); circ_lbl.setWordWrap(True)
        self._detail_layout.insertWidget(self._detail_layout.count()-1, circ_lbl)

        section("Reflection")
        self._refl_edit = QTextEdit()
        self._refl_edit.setPlainText(e.get("reflection",""))
        self._refl_edit.setFixedHeight(100)
        self._refl_edit.setStyleSheet(
            "QTextEdit { border:1px solid #c0c0bc; border-radius:3px; "
            "font-size:13px; padding:6px; background:#fff; color:#1a1a1a; }")
        self._detail_layout.insertWidget(self._detail_layout.count()-1, self._refl_edit)

        section("Tags")
        self._tags_edit = QLineEdit()
        self._tags_edit.setText(", ".join(e.get("tags",[])))
        self._tags_edit.setStyleSheet(
            "QLineEdit { border:1px solid #c0c0bc; border-radius:3px; "
            "font-size:13px; padding:5px 8px; background:#fff; color:#1a1a1a; }")
        self._detail_layout.insertWidget(self._detail_layout.count()-1, self._tags_edit)

        btn_row_detail = QHBoxLayout()

        edit_btn = QPushButton("Edit Entry")
        edit_btn.setStyleSheet(
            "QPushButton { background:#8b6914; color:#fff; border:none; "
            "padding:6px 16px; border-radius:3px; font-size:12px; }"
            "QPushButton:hover { background:#a07820; }")
        edit_btn.clicked.connect(lambda: self._open_edit(e))
        btn_row_detail.addWidget(edit_btn)

        save_btn = QPushButton("Save Reflection && Tags")
        save_btn.setStyleSheet(
            "QPushButton { background:#515150; color:#fff; border:none; "
            "padding:6px 16px; border-radius:3px; font-size:12px; }"
            "QPushButton:hover { background:#3a3a39; }")
        save_btn.clicked.connect(lambda: self._save_edits(e))
        btn_row_detail.addWidget(save_btn)
        btn_row_detail.addStretch()

        btn_detail_w = QWidget()
        btn_detail_w.setLayout(btn_row_detail)
        self._detail_layout.insertWidget(self._detail_layout.count()-1, btn_detail_w)

    def _save_edits(self, entry):
        try:
            entries = load_journal(self._username)
        except StoreError as err:
            store_warning(self, err); return
        for i, e in enumerate(entries):
            if _is_entry(e, entry.get("id")):
                entries[i]["reflection"] = self._refl_edit.toPlainText().strip()
                entries[i]["tags"] = [
                    t.strip() for t in
                    self._tags_edit.text().split(",") if t.strip()]
                break
        save_journal(entries, self._username)
        self._reselect(entry.get("id"))
        self._list_status.setText(self._list_status.text() + "  ·  reflection and tags saved")

    def _load_hex_in_panel(self, hex_id):
        # browsing stays in the journal; only the "Read" menu action emits load_hex
        self._current_hex = hex_id
        self._load_translation(self._current_author)

    def _load_translation(self, author):
        self._current_author = author
        for a, btn in self._trans_btns.items():
            btn.setChecked(a == author)
        if self._current_hex is None:
            return
        hid  = self._current_hex
        path = os.path.join(
            self._book_dir, "en", author, f"hex{hid}", f"hex{hid}_0.html")
        self._load_trans_file(path)

    def _load_trans_file(self, path):
        from PySide6.QtCore import QUrl
        from widgets import book_page_html
        html = book_page_html(path, self._book_dir, self._current_hex)
        self._trans_view.setHtml(
            html, QUrl.fromLocalFile(os.path.dirname(path)+os.sep))

    def _on_trans_navigation(self, request):
        url  = request.url()
        path = url.toLocalFile()
        if path and path.endswith('.html') and 'hex' in path:
            # load after this callback returns — loading inside it aborts QtWebEngine
            request.reject(); QTimer.singleShot(0, lambda p=path: self._follow_trans(p))

    def _follow_trans(self, path):
        # links stay in the panel; a page of hexagram N makes N the panel's hexagram,
        # so the translation buttons then open N
        m = re.search(r'hex(\d+)/hex\1_(\d|all)\.html$', path.replace(os.sep, '/'))
        if m and m.group(2) == "0":
            self._load_hex_in_panel(int(m.group(1)))
        else:
            if m:
                self._current_hex = int(m.group(1))
            self._load_trans_file(path)


def _profile_path():
    return os.path.join(_yijing_dir(), "profiles.json")

def _profile_backup_path():
    return os.path.join(_yijing_dir(), "profiles_backup.json")

def load_profile(username, strict=False):
    try:
        profiles = _load_store(_profile_path(), _profile_backup_path(), dict)
    except StoreError:
        if strict:
            raise
        profiles = {}
    return profiles.get(username, _blank_profile(username))

def save_profile(username, profile):
    profiles = _load_store(_profile_path(), _profile_backup_path(), dict)
    stamp = profiles.get(username, {}).get("registered")
    if stamp and "registered" not in profile:     # a dialog opened before the stamp must not drop it
        profile = dict(profile, registered=stamp)
    profiles[username] = profile
    _write_store(_profile_path(), _profile_backup_path(), profiles)

def _blank_profile(username):
    return {
        "alias": username, "created": datetime.now().isoformat(),
        "dob": "", "tob": "", "birth_lat": "", "birth_lon": "",
        "current_lat": "", "current_lon": "", "notes": "",
        "sex": "", "sun_hours": "", "evening_light": "", "sleep_regular": "",
        "cycle_tracking": False, "cycle_start": "", "cycle_length": 28,
    }


_COORD_HINT = ("Find at maps.google.com — right-click the place; "
               "the first line of the menu is its latitude, longitude")


class ProfileDialog(QDialog):
    _FIELD_STYLE = (
        "QLineEdit { background:#ffffff; color:#1a1a1a; "
        "border:1px solid #c0c0bc; border-radius:3px; "
        "font-size:13px; padding:5px 8px; }"
        "QLineEdit:read-only { background:#f0f0ee; color:#888; }")
    _LABEL_STYLE = "font-size:12px; font-weight:bold; color:#515150;"
    _HINT_STYLE  = "font-size:11px; color:#888;"

    def __init__(self, username, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Profile — {username}")
        self.setMinimumWidth(480)
        self._username = username
        self._profile  = load_profile(username)
        self._build()

    def _build(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(24, 20, 24, 20)
        vl.setSpacing(12)

        hdr = QLabel(f"Profile: {self._username}")
        hdr.setStyleSheet("font-size:15px; font-weight:bold; color:#515150;")
        vl.addWidget(hdr)

        from PySide6.QtWidgets import QFormLayout
        form = QFormLayout(); form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignRight)

        self._alias = QLineEdit(self._profile.get("alias", self._username))
        self._alias.setReadOnly(True); self._alias.setStyleSheet(self._FIELD_STYLE)
        form.addRow(self._lbl("Alias"), self._alias)

        self._dob = QLineEdit(self._profile.get("dob",""))
        self._dob.setPlaceholderText("YYYY-MM-DD  (optional)")
        self._dob.setStyleSheet(self._FIELD_STYLE)
        form.addRow(self._lbl("Date of birth"), self._dob)

        self._tob = QLineEdit(self._profile.get("tob",""))
        self._tob.setPlaceholderText("HH:MM  (optional)")
        self._tob.setStyleSheet(self._FIELD_STYLE)
        form.addRow(self._lbl("Time of birth"), self._tob)

        birth_row, self._birth_lat, self._birth_lon = self._coord_row(
            self._profile.get("birth_lat",""), self._profile.get("birth_lon",""))
        form.addRow(self._lbl("Birth location"), birth_row)
        form.addRow("", self._hint(_COORD_HINT))

        curr_row, self._curr_lat, self._curr_lon = self._coord_row(
            self._profile.get("current_lat",""), self._profile.get("current_lon",""))
        form.addRow(self._lbl("Current location"), curr_row)
        form.addRow("", self._hint(_COORD_HINT))

        from PySide6.QtWidgets import QComboBox, QCheckBox, QSpinBox
        def combo(options, current):
            c = QComboBox()
            for label, value in options:
                c.addItem(label, value)
            i = c.findData(current); c.setCurrentIndex(i if i >= 0 else 0)
            return c
        form.addRow(self._lbl("Weighting"), self._hint(
            "Used only when weighting is on. Never shared or sent anywhere."))
        self._sex = combo([("—", ""), ("Male", "male"), ("Female", "female")],
                          self._profile.get("sex", ""))
        form.addRow(self._lbl("Sex"), self._sex)
        self._sun = combo([("—", ""), ("Under 1 hour", "<1"), ("1–3 hours", "1-3"),
                           ("3 hours or more", "3+")], self._profile.get("sun_hours", ""))
        form.addRow(self._lbl("Daytime sun"), self._sun)
        self._eve = combo([("—", ""), ("Bright (screens, cool lights)", "bright"),
                           ("Moderate", "moderate"), ("Dark (dim, warm)", "dark")],
                          self._profile.get("evening_light", ""))
        form.addRow(self._lbl("Evening light"), self._eve)
        self._reg = combo([("—", ""), ("Irregular", "irregular"), ("Somewhat regular", "somewhat"),
                           ("Consistent", "consistent")], self._profile.get("sleep_regular", ""))
        form.addRow(self._lbl("Sleep times"), self._reg)
        self._track = QCheckBox("Track my menstrual cycle")
        self._track.setChecked(bool(self._profile.get("cycle_tracking")))
        form.addRow(self._lbl("Cycle"), self._track)
        cyc = QHBoxLayout()
        self._cyc_start = QLineEdit(self._profile.get("cycle_start", ""))
        self._cyc_start.setPlaceholderText("last start YYYY-MM-DD")
        self._cyc_start.setStyleSheet(self._FIELD_STYLE); self._cyc_start.setFixedWidth(170)
        self._cyc_len = QSpinBox(); self._cyc_len.setRange(20, 45)
        self._cyc_len.setValue(int(self._profile.get("cycle_length") or 28))
        cyc.addWidget(self._cyc_start); cyc.addWidget(QLabel("  length")); cyc.addWidget(self._cyc_len)
        cyc.addWidget(QLabel("days")); cyc.addStretch()
        form.addRow("", cyc)
        def cycle_enabled():
            on = self._sex.currentData() == "female"
            self._track.setEnabled(on)
            on = on and self._track.isChecked()
            self._cyc_start.setEnabled(on); self._cyc_len.setEnabled(on)
        self._sex.currentIndexChanged.connect(cycle_enabled)
        self._track.toggled.connect(cycle_enabled); cycle_enabled()

        vl.addLayout(form)

        notes_lbl = QLabel("Notes"); notes_lbl.setStyleSheet(self._LABEL_STYLE)
        vl.addWidget(notes_lbl)
        self._notes = QTextEdit()
        self._notes.setPlainText(self._profile.get("notes",""))
        self._notes.setFixedHeight(80)
        self._notes.setStyleSheet(
            "QTextEdit { background:#ffffff; color:#1a1a1a; "
            "border:1px solid #c0c0bc; border-radius:3px; "
            "font-size:13px; padding:5px; }")
        vl.addWidget(self._notes)

        btn_row = QHBoxLayout(); btn_row.addStretch()
        cancel = QPushButton("Cancel"); cancel.clicked.connect(self.reject)
        save_btn = QPushButton("Save Profile")
        save_btn.setStyleSheet(
            "QPushButton { background:#515150; color:#fff; border:none; "
            "padding:6px 20px; border-radius:3px; }"
            "QPushButton:hover { background:#3a3a39; }")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel); btn_row.addWidget(save_btn)
        vl.addLayout(btn_row)

    def _lbl(self, text):
        lbl = QLabel(text); lbl.setStyleSheet(self._LABEL_STYLE); return lbl

    def _hint(self, text):
        lbl = QLabel(text); lbl.setStyleSheet(self._HINT_STYLE); return lbl

    def _coord_row(self, lat_val, lon_val):
        from PySide6.QtWidgets import QHBoxLayout
        row = QHBoxLayout()
        lat = QLineEdit(str(lat_val) if lat_val else "")
        lat.setPlaceholderText("Lat  e.g. 25.0330")
        lat.setStyleSheet(self._FIELD_STYLE); lat.setFixedWidth(130)
        lon = QLineEdit(str(lon_val) if lon_val else "")
        lon.setPlaceholderText("Long  e.g. 121.5654")
        lon.setStyleSheet(self._FIELD_STYLE); lon.setFixedWidth(130)
        row.addWidget(lat); row.addWidget(QLabel("  ")); row.addWidget(lon)
        row.addStretch()
        return row, lat, lon

    def _save(self):
        problems = []
        def fe(text, label, limit):
            t = text.strip()
            if not t: return ""
            try:
                v = float(t)
            except ValueError:
                v = None
            if v is None or not -limit <= v <= limit:
                problems.append(f"{label}: \"{t}\" is not a number between -{limit} and {limit}.")
            return v
        def fmt(text, label, pattern, example):
            t = text.strip()
            if t:
                try:
                    datetime.strptime(t, pattern)
                except ValueError:
                    problems.append(f"{label}: \"{t}\" should look like {example}.")
            return t

        dob = fmt(self._dob.text(), "Date of birth", "%Y-%m-%d", "1970-03-21")
        tracking = self._sex.currentData() == "female" and self._track.isChecked()
        cyc_start = fmt(self._cyc_start.text(), "Cycle start", "%Y-%m-%d", "2026-10-20") \
            if tracking else self._cyc_start.text().strip()
        tob = fmt(self._tob.text(), "Time of birth", "%H:%M", "14:05")
        coords = {
            "birth_lat":   fe(self._birth_lat.text(), "Birth latitude",    90),
            "birth_lon":   fe(self._birth_lon.text(), "Birth longitude",   180),
            "current_lat": fe(self._curr_lat.text(),  "Current latitude",  90),
            "current_lon": fe(self._curr_lon.text(),  "Current longitude", 180),
        }
        if problems:
            # nothing is saved and every field keeps what was typed, ready to correct
            QMessageBox.warning(self, "Check Profile",
                "Please correct these before saving:\n\n" + "\n".join(problems))
            return

        self._profile.update({
            "alias": self._username, "dob": dob, "tob": tob, **coords,
            "notes": self._notes.toPlainText().strip(),
            "sex": self._sex.currentData(), "sun_hours": self._sun.currentData(),
            "evening_light": self._eve.currentData(), "sleep_regular": self._reg.currentData(),
            "cycle_tracking": tracking, "cycle_start": cyc_start,
            "cycle_length": self._cyc_len.value(),
        })
        try:
            save_profile(self._username, self._profile)
        except StoreError as err:
            store_warning(self, err); return
        self.accept()


class FactorWeightingDialog(QDialog):
    """Journal → Factor Weighting: the weighting table, locked until unlocked.
    Values are kept per profile; Reset to Defaults restores the built-in table."""

    def __init__(self, username, parent=None):
        super().__init__(parent)
        import weighting
        self._w = weighting
        self.setWindowTitle("Factor Weighting")
        self.setMinimumWidth(720)
        self._username = username if username and username != "Guest" else None
        self._profile = load_profile(self._username) if self._username else {}
        self._table = weighting.table_for(self._profile.get("weights"))
        self._build()
        self._set_locked(True)

    def _build(self):
        from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QDoubleSpinBox, QHeaderView
        vl = QVBoxLayout(self)
        top = QHBoxLayout()
        who = (f"Weighting table for {self._username}." if self._username else
               "Guest: the built-in table is used and cannot be changed.")
        top.addWidget(QLabel(who)); top.addStretch()
        self._lock = QPushButton(); self._lock.setCheckable(True)
        self._lock.setEnabled(bool(self._username))
        self._lock.toggled.connect(lambda unlocked: self._set_locked(not unlocked))
        top.addWidget(self._lock)
        vl.addLayout(top)
        groups = {"direction": "Direction — the yin-yang cycle",
                  "change": "Amount of change — your state",
                  "limits": "Limits"}
        rows = self._w.FACTORS
        self._grid = QTableWidget(len(rows), 4)
        self._grid.setHorizontalHeaderLabels(["Factor", "Group", "Evidence / meaning", "Value"])
        self._grid.verticalHeader().setVisible(False)
        self._spins = {}
        for r, (key, label, group, evidence, _d, lo, hi, unit) in enumerate(rows):
            for c, text in enumerate((label, groups[group], evidence)):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemIsEnabled)
                self._grid.setItem(r, c, item)
            s = QDoubleSpinBox(); s.setRange(lo, hi)
            s.setDecimals(0 if unit == "%" else 2); s.setSingleStep(5 if unit == "%" else 0.05)
            s.setSuffix(" %" if unit == "%" else ""); s.setValue(self._table[key])
            self._grid.setCellWidget(r, 3, s); self._spins[key] = s
        hh = self._grid.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self._grid.setMinimumHeight(460)
        vl.addWidget(self._grid)
        note = QLabel("These are first settings, to be refined with further research. Each "
                      "journal entry records the values it was cast with.")
        note.setWordWrap(True); note.setStyleSheet("font-size:11px;color:#888;")
        vl.addWidget(note)
        btns = QHBoxLayout()
        self._reset = QPushButton("Reset to Defaults"); self._reset.clicked.connect(self._reset_defaults)
        btns.addWidget(self._reset); btns.addStretch()
        close = QPushButton("Close"); close.clicked.connect(self.reject)
        self._save_btn = QPushButton("Save"); self._save_btn.clicked.connect(self._save)
        btns.addWidget(close); btns.addWidget(self._save_btn)
        vl.addLayout(btns)

    def _set_locked(self, locked):
        self._lock.blockSignals(True); self._lock.setChecked(not locked); self._lock.blockSignals(False)
        self._lock.setText("🔒  Locked — click to unlock" if locked else "🔓  Unlocked — click to lock")
        for s in self._spins.values():
            s.setEnabled(not locked)
        self._reset.setEnabled(not locked and bool(self._username))
        self._save_btn.setEnabled(not locked and bool(self._username))

    def _reset_defaults(self):
        for key, s in self._spins.items():
            s.setValue(self._w.WEIGHT_DEFAULTS[key])

    def _save(self):
        values = {k: s.value() for k, s in self._spins.items()}
        problem = self._w.table_problem(values)
        if problem:
            QMessageBox.warning(self, "Not Saved", problem); return
        try:
            prof = load_profile(self._username, strict=True)
        except StoreError as err:
            store_warning(self, err); return
        if self._w.is_default(values):
            prof.pop("weights", None)          # back on the built-in table
        else:
            prof["weights"] = values
        try:
            save_profile(self._username, prof)
        except StoreError as err:
            store_warning(self, err); return
        self._set_locked(True)

