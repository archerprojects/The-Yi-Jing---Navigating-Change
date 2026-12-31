"""
The YiJing — Navigating Change
journal.py — Version 1.4.0 — Thursday 31 December 2026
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


APP_ID = "io.archerprojects.YiJingNavigatingChange"   # the store lives in this app's own Flatpak data dir
_SHORT = "yijing"                                      # per-app short name (lock file; legacy store)
_LOCK  = f"{_SHORT}.lock"

# File-layout version of a per-account journal.json — an object
# {"format": 2, "owner": <user-id>, "entries": [...]}. Distinct from the per-entry
# "schema" field (JOURNAL_SCHEMA), which each entry keeps.
JOURNAL_FORMAT = 2


def _legacy_flat_dir():
    """Where 1.2.0 and earlier kept the data: the shared ~/.local/share/<short>.
    A migration source only (storage_layout_directive v1.0 §10)."""
    return os.path.join(os.path.expanduser("~"), ".local", "share", _SHORT)

def data_dir_path():
    """The store root: this app's OWN Flatpak data dir, ~/.var/app/<APP_ID>/data,
    the same whether the app runs inside Flatpak or directly. Inside Flatpak the
    sandbox's XDG_DATA_HOME already points there; a direct run builds the same host
    path. No app-named subfolder — <APP_ID> already namespaces it. Never
    ~/.local/share (that is a migration source only)."""
    if os.path.exists("/.flatpak-info"):
        base = os.environ.get("XDG_DATA_HOME", "")
        if os.path.isabs(base):
            return base
    return os.path.expanduser(os.path.join("~", ".var", "app", APP_ID, "data"))

def _secure_dir(d):
    """Create d if needed and keep it owner-only (0700)."""
    os.makedirs(d, mode=0o700, exist_ok=True)
    try:
        if stat.S_IMODE(os.stat(d).st_mode) & 0o077:   # opened up by an earlier version or since
            os.chmod(d, 0o700)
    except OSError as err:
        print(f"Could not make {d} owner-only: {err}", file=sys.stderr)
    return d

def _yijing_dir():
    """The store root, owner-only (0700). Store files are owner-only too (0600),
    as tempfile.mkstemp creates them."""
    return _secure_dir(data_dir_path())


# ── Single-instance lock ──────────────────────────────────────────────────────
_writes_blocked = False   # True when the app runs without the single-copy lock

def set_writes_blocked(blocked):
    """Called at startup: when the single-copy lock could not be taken, journal
    writes are refused (StoreError) rather than risk two copies corrupting the
    store (storage_layout_directive v1.0 §9)."""
    global _writes_blocked
    _writes_blocked = bool(blocked)

def acquire_app_lock():
    """The open file that holds the single-copy lock, or None if another copy of the
    app holds it. A kernel lock (flock) on the file itself: it works between Flatpak
    sandboxes, whose PIDs cannot see each other, and the kernel drops it when the
    process ends, even after a crash. If the file cannot be opened the app runs
    without the lock (returns -1); the caller then blocks journal writes."""
    import fcntl
    path = os.path.join(_yijing_dir(), _LOCK)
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


# ── Account index (users.json) and per-account folders ───────────────────────
# users.json maps a stable user-id to {name, created}; each account's profile and
# journal live in its own folder users/<user-id>/ (directive v1.0 §4–7). The id is
# a readable slug of the display name plus a short random suffix, so two aliases
# that clean to the same text never share storage.

def _index_path():
    return os.path.join(_yijing_dir(), "users.json")

def _index_backup_path():
    return os.path.join(_yijing_dir(), "users_backup.json")

def _load_index():
    """user-id -> {"name", "created"}. Falls back to the backup; raises StoreError
    if both exist but are unreadable; {} if neither exists."""
    return _load_store(_index_path(), _index_backup_path(), dict)

def _save_index(index):
    _write_store(_index_path(), _index_backup_path(), index)

def _users_root():
    return os.path.join(_yijing_dir(), "users")

def _user_dir(user_id, create=False):
    if create:
        _secure_dir(_users_root())                 # secure the parent too (makedirs leaves it at umask)
    d = os.path.join(_users_root(), user_id)
    return _secure_dir(d) if create else d

def _slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s or "user"

def _new_id(name, index):
    """A readable, collision-proof id: the name's slug + a short random suffix,
    re-drawn until it is not already a key in the index."""
    import secrets
    base = _slug(name)
    uid = f"{base}-{secrets.token_hex(2)}"
    while uid in index:
        uid = f"{base}-{secrets.token_hex(2)}"
    return uid

def _id_for(username):
    """The user-id whose index name is this display alias, or None."""
    try:
        index = _load_index()
    except StoreError:
        return None
    for uid, meta in index.items():
        if isinstance(meta, dict) and meta.get("name") == username:
            return uid
    return None

def _prune_index(index):
    """Keep only well-formed entries whose folder still exists (a hand-deleted
    folder drops its account on the next index write)."""
    return {uid: meta for uid, meta in index.items()
            if isinstance(meta, dict) and isinstance(meta.get("name"), str)
            and os.path.isdir(_user_dir(uid))}

def _ensure_account(username):
    """Give this display alias a user-id and folder, creating them (and the index
    entry) if missing. Returns the id. Raises StoreError if the index cannot be
    read, so it is never written over."""
    index = _load_index()
    for uid, meta in index.items():
        if isinstance(meta, dict) and meta.get("name") == username:
            _user_dir(uid, create=True)
            return uid
    uid = _new_id(username, index)
    index[uid] = {"name": username, "created": datetime.now().isoformat()}
    _user_dir(uid, create=True)
    _save_index(_prune_index(index))
    return uid

def _journal_paths(user_id):
    d = _user_dir(user_id)
    return os.path.join(d, "journal.json"), os.path.join(d, "journal_backup.json")

def _profile_paths(user_id):
    d = _user_dir(user_id)
    return os.path.join(d, "profile.json"), os.path.join(d, "profile_backup.json")


# ── One-time migration from the legacy flat store (directive v1.0 §10) ────────

def move_old_data():
    """Once, at start (after the lock): migrate the legacy flat store
    (~/.local/share/<short>) into the per-account layout. Returns a message for the
    user, or None if nothing was migrated. Crash-safe: built in a staging dir,
    verified, then published atomically (the users/ folder, then users.json as the
    completion marker). On failure the legacy store is left untouched and this run
    starts with an empty store, retried next start."""
    root = _yijing_dir()
    old  = _legacy_flat_dir()
    if os.path.isdir(_users_root()) and not os.path.exists(_index_path()):
        _rebuild_index_from_folders()          # crash between publishing users/ and users.json
        return None
    if os.path.exists(_index_path()) or os.path.isdir(_users_root()):
        _cleanup_stale_staging(root)
        return None
    if os.path.realpath(old) == os.path.realpath(root) or not os.path.isdir(old):
        return None
    old_users    = _read_json(os.path.join(old, "users.json"), list)[0] or []
    old_profiles = _read_json(os.path.join(old, "profiles.json"), dict)[0] or {}
    aliases = [u for u in old_users if isinstance(u, str) and u != "Default"]
    for a in old_profiles:                      # a profile with no users.json line still migrates
        if isinstance(a, str) and a != "Default" and a not in aliases:
            aliases.append(a)
    if not aliases:
        return None

    _cleanup_stale_staging(root)
    staging = tempfile.mkdtemp(prefix=".migrate-", dir=root)
    try:
        index = {}
        for alias in aliases:
            uid = _new_id(alias, index)
            index[uid] = {"name": alias, "created": _legacy_created(old_profiles, alias)}
            udir = os.path.join(staging, "users", uid); os.makedirs(udir, mode=0o700)
            prof = old_profiles.get(alias)
            prof = dict(prof) if isinstance(prof, dict) else _blank_profile(alias)
            prof.pop("registered", None); prof["alias"] = alias; prof["id"] = uid
            _plain_write(os.path.join(udir, "profile.json"), prof)
            _plain_write(os.path.join(udir, "journal.json"),
                         {"format": JOURNAL_FORMAT, "owner": uid,
                          "entries": _legacy_entries(old, alias, old_profiles)})
        _plain_write(os.path.join(staging, "users.json"), index)
        _verify_staging(staging, index)
    except (OSError, ValueError) as err:
        shutil.rmtree(staging, ignore_errors=True)
        print(f"Migration could not complete ({err}); the old data is kept at {old}",
              file=sys.stderr)
        return (f"Your profiles and journal could not be moved from {old} ({err}). "
                "They have been left where they are and nothing was changed; the move "
                "will be tried again next time the app starts.")
    os.rename(os.path.join(staging, "users"), _users_root())         # publish: folder first,
    _secure_dir(_users_root())                                       # staged parent was at umask
    os.replace(os.path.join(staging, "users.json"), _index_path())   # then the index marker
    shutil.rmtree(staging, ignore_errors=True)
    _remove_legacy(old)
    return (f"Your profiles and journal were moved from {old} into this app's own data "
            "folder, so they now stay with the app and survive upgrades.")

def _legacy_created(profiles, alias):
    p = profiles.get(alias)
    if isinstance(p, dict) and isinstance(p.get("created"), str):
        return p["created"]
    return datetime.now().isoformat()

def _legacy_entries(old, alias, profiles):
    """The alias's readings from the legacy flat store: its stamped journal file (or
    the pre-stamp journal_<safe>.json), each falling back to its _backup. [] if none."""
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", alias)
    p = profiles.get(alias)
    stamp = p.get("registered") if isinstance(p, dict) else None
    stems = ([f"journal_{safe}_{stamp}"] if stamp else []) + [f"journal_{safe}"]
    pat = re.compile(rf"^journal_{re.escape(safe)}_\d{{8}}-\d{{6}}(?:-\d+)?\.json$")
    try:
        for f in sorted(os.listdir(old)):
            if pat.match(f) and f[:-5] not in stems:
                stems.append(f[:-5])
    except OSError:
        pass
    for stem in stems:
        for name in (stem + ".json", stem + "_backup.json"):
            data, state = _read_json(os.path.join(old, name), list)
            if state == "ok":
                return data
    return []

def _plain_write(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.chmod(path, 0o600)

def _verify_staging(staging, index):
    idx, state = _read_json(os.path.join(staging, "users.json"), dict)
    if state != "ok" or idx != index:
        raise ValueError("index did not verify")
    for uid in index:
        udir = os.path.join(staging, "users", uid)
        prof, ps = _read_json(os.path.join(udir, "profile.json"), dict)
        jrn,  js = _read_json(os.path.join(udir, "journal.json"), dict)
        if ps != "ok" or js != "ok" or jrn.get("owner") != uid \
                or not isinstance(jrn.get("entries"), list):
            raise ValueError(f"account {uid} did not verify")

def _cleanup_stale_staging(root):
    try:
        for n in os.listdir(root):
            if n.startswith(".migrate-"):
                shutil.rmtree(os.path.join(root, n), ignore_errors=True)
    except OSError:
        pass

def _rebuild_index_from_folders():
    """Recover users.json from the account folders, after a crash between publishing
    the users/ folder and writing the index."""
    index = {}
    try:
        uids = os.listdir(_users_root())
    except OSError:
        return
    for uid in sorted(uids):
        prof, state = _read_json(os.path.join(_user_dir(uid), "profile.json"), dict)
        if state == "ok":
            name = prof.get("alias") if isinstance(prof.get("alias"), str) else uid
            index[uid] = {"name": name,
                          "created": prof.get("created") or datetime.now().isoformat()}
    if index:
        _save_index(index)

def _remove_legacy(old):
    """Remove the legacy flat store and the empty former data/<short> mount point."""
    shutil.rmtree(old, ignore_errors=True)
    stale = os.path.join(_yijing_dir(), _SHORT)
    try:
        if os.path.isdir(stale) and not os.listdir(stale):
            os.rmdir(stale)
    except OSError:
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
    """The display names of all accounts whose folder exists, in creation order.
    Empty list if none yet. strict=True re-raises StoreError for an unreadable
    index instead of returning []."""
    try:
        index = _load_index()
    except StoreError:
        if strict:
            raise
        return []
    out = []
    for uid, meta in index.items():
        if not isinstance(meta, dict):
            continue
        name = meta.get("name")
        if isinstance(name, str) and name != "Default" and os.path.isdir(_user_dir(uid)):
            out.append(name)
    return out

def add_user(alias):
    """Create an account for a new display alias — its id, folder and index entry.
    Returns the updated list of display names."""
    index = _load_index()                         # raises StoreError if unreadable (never overwritten)
    if alias and alias != "Default" and not any(
            isinstance(m, dict) and m.get("name") == alias for m in index.values()):
        uid = _new_id(alias, index)
        index[uid] = {"name": alias, "created": datetime.now().isoformat()}
        _user_dir(uid, create=True)
        _save_index(_prune_index(index))
    return load_users()


def load_journal(username="Default"):
    """Every record in the account's journal, as stored. Verifies the file's owner
    token matches this account first, so a cleaned name can never open another
    account's journal. Raises StoreError if the journal and its backup are both
    unreadable, or the owner does not match. [] if the account has no journal yet.
    Use valid_entries() before showing them."""
    uid = _id_for(username)
    if uid is None:
        return []
    jp, jb = _journal_paths(uid)
    obj = _load_store(jp, jb, dict)
    if not obj:
        return []
    if obj.get("owner") != uid:
        raise StoreError(jp)
    entries = obj.get("entries")
    return entries if isinstance(entries, list) else []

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
    """None if d is six lines of cast detail: dice [d1, d2] (each 1..4), three coin
    faces (2 or 3) each, or three yarrow divisions of [east, west, set aside] whole
    numbers each. Coin and yarrow are kept for readings cast before the dice method
    (the line is 2 values for dice, 3 for coin/yarrow, so the shapes never clash)."""
    if not isinstance(d, list) or len(d) != 6:
        return "not six lines"
    for line in d:
        if not isinstance(line, list):
            return "line not a list"
        dice = len(line) == 2 and all(type(n) is int and 1 <= n <= 4 for n in line)
        coins = len(line) == 3 and all(type(c) is int and c in (2, 3) for c in line)
        stalks = len(line) == 3 and all(isinstance(v, list) and len(v) == 3
                     and all(type(n) is int and n >= 0 for n in v) for v in line)
        if not (dice or coins or stalks):
            return "not dice, coin faces or yarrow divisions"
    return None

def cast_detail_text(method, d):
    """One line per hexagram line, bottom first: how it fell. Dice show the two
    faces (the line is read from them with the cast's odds); coin and yarrow, kept
    for older readings, show the faces or divisions and the line they make."""
    out = []
    for i, line in enumerate(d):
        if method == "dice":
            how, tail = f"dice {line[0]}, {line[1]}", ""
        elif method == "yarrow":
            # set aside: first division 5 or 9, later ones 4 or 8; the smaller counts 3, the larger 2
            val = sum(2 if a == (9 if k == 0 else 8) else 3 for k, (_e, _w, a) in enumerate(line))
            how, tail = "yarrow " + ", ".join(f"{e}|{w} → {a}" for e, w, a in line), f" = {val}"
        else:
            how, tail = "coins " + " ".join(str(c) for c in line), f" = {sum(line)}"
        out.append(f"Line {i + 1} · {how}{tail}")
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
    if _writes_blocked:
        raise StoreError("The app is running without the single-copy lock, so "
                         "nothing was saved to the journal.")
    uid = _ensure_account(username)
    jp, jb = _journal_paths(uid)
    _write_store(jp, jb, {"format": JOURNAL_FORMAT, "owner": uid, "entries": entries})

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
    entries = load_journal(username)
    entries.insert(0, entry)
    save_journal(entries, username)
    return entry["id"]


_METHOD_NAMES = {"coin": "Coin", "dice": "Dice", "yarrow": "Yarrow Stalks",
                 "manual": "Manual Cast Entry"}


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
        try:
            save_journal(entries, self._username)
        except StoreError as err:
            store_warning(self, err); return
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
        for author, label in (("master", "Navigating Change"), ("askyi", "Ask Yi"),
                              ("wilhelm", "Wilhelm"), ("legge", "Legge"),
                              ("hatcher", "Hatcher")):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setStyleSheet(self._BTN_STYLE)
            btn.clicked.connect(
                lambda _, a=author: self._load_translation(a))
            tab_bar.addWidget(btn)
            self._trans_btns[author] = btn
        tab_bar.addStretch()
        bv.addLayout(tab_bar)

        from widgets import tab_caption_html
        self._trans_caption = QLabel("")
        self._trans_caption.setTextFormat(Qt.RichText)
        self._trans_caption.setWordWrap(True)
        self._trans_caption.setContentsMargins(8, 0, 8, 4)
        self._trans_caption.setText(tab_caption_html("master"))
        bv.addWidget(self._trans_caption)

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
        if e.get("cast_detail") and e.get("cast_method") in ("coin", "dice", "yarrow"):
            row("How each line fell", "<br>" + cast_detail_text(e["cast_method"], e["cast_detail"]))
        moving = e.get("moving_lines",[])
        rid = rname = rchar = ""
        w = e.get("weighting") or {}
        if w.get("on"):
            row("Weighting", f"On · {w.get('strength','')}"
                + ("" if w.get("table_is_default", True) else " · own table"))
            method = e.get("cast_method")
            key = method if method in ("dice", "yarrow") else "coin"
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
        try:
            save_journal(entries, self._username)
        except StoreError as err:
            store_warning(self, err); return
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
        from widgets import tab_caption_html
        self._trans_caption.setText(tab_caption_html(author))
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


def load_profile(username, strict=False):
    uid = _id_for(username)
    if uid is None:
        return _blank_profile(username)
    pp, pb = _profile_paths(uid)
    try:
        prof = _load_store(pp, pb, dict)
    except StoreError:
        if strict:
            raise
        return _blank_profile(username)
    return prof or _blank_profile(username)

def save_profile(username, profile):
    uid = _ensure_account(username)
    pp, pb = _profile_paths(uid)
    prof = dict(profile); prof["alias"] = username; prof["id"] = uid
    _write_store(pp, pb, prof)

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

