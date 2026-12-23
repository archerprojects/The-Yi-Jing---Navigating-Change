#!/usr/bin/env python3
"""
The YiJing — Navigating Change
tools/pack_check.py — check a translation pack against the rules in TRANSLATION_PACKS.md

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3 or later

Usage:
    python3 tools/pack_check.py <pack folder> [--zip] [--out DIR] [--reference APP_FOLDER]

Every page of the pack is compared with its Navigating Change page in this app (book/en/master/,
and content/sources/ for optional source pages). Errors are listed by page and section; a pack
with any error is refused. With --zip, and only when there are no errors, the pack is written as
<id>-<version>.zip (in --out, or the current folder). Warnings never stop a pack.

Exit status: 0 no errors, 1 errors, 2 the command itself was wrong.
Needs only the Python standard library (3.8 or later).
"""

import datetime, html.parser, json, os, re, sys, zipfile

PACK_FORMAT = 1
MARKER = "⟦translate from the Chinese⟧"
LICENSE = "GPL-3.0-or-later"
WORK = "The YiJing — Navigating Change"
DECLARATION = ("The Image, Oracle and Small Image of every page were translated directly from the "
               "Chinese text on that page, not from any translation. The name, Description, distilled "
               "line, Reading and Commentary were translated from The YiJing — Navigating Change, "
               "with every citation kept.")
FIELDS = {"pack_format", "id", "name", "language", "version", "min_app_version", "date",
          "author", "contact", "license", "based_on", "sources", "declaration", "notice"}
OPTIONAL_FILES = {"README.md", "README.txt", "LICENSE", "COPYING"}
SOURCE_PAGES = {f"sources/{c}.html" for c in "ABCDEFGHIJKL"}
FORBIDDEN = [
    (r"<\s*(script|iframe|object|embed|style|form|input|button|frame|frameset|base|svg|math)\b",
     "forbidden element"),
    (r"\son[a-z]+\s*=", "event handler attribute"),
    (r"javascript:|vbscript:|data:", "script or data address"),
    (r"(https?|ftp|file):|(?:href|src)\s*=\s*[\"']//", "outside address"),
    (r"<\s*img\b|<\s*video\b|<\s*audio\b|<\s*source\b", "embedded media"),
]
WORDS = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
QUOTES = re.compile(r"「[^」]*」")


def app_folder():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app_version(root):
    try:
        with open(os.path.join(root, "yijing_main.py"), encoding="utf-8") as f:
            m = re.search(r'^APP_VER\s*=\s*"([^"]+)"', f.read(), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def reference_pages(root):
    """{relative path in a pack: path of the Navigating Change page it translates}"""
    book = os.path.join(root, "book", "en", "master")
    pages = {}
    for d in sorted(os.listdir(book)):
        if re.fullmatch(r"hex\d+", d):
            for f in sorted(os.listdir(os.path.join(book, d))):
                if f.endswith(".html"):
                    pages[f"{d}/{f}"] = os.path.join(book, d, f)
    return pages


def reference_sources(root):
    src = os.path.join(root, "content", "sources")
    return {f"sources/{c}.html": os.path.join(src, f"{c}.html") for c in "ABCDEFGHIJKL"}


# ── Pages ──────────────────────────────────────────────────────────────────────────────────

class _Events(html.parser.HTMLParser):
    """A page as markup events and the text between them (comments and the doctype left out)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.marks, self.texts, self._buf = [], [], []

    def _cut(self):
        self.texts.append("".join(self._buf)); self._buf = []

    def handle_starttag(self, tag, attrs):
        self._cut(); self.marks.append(("start", tag, tuple(attrs)))

    def handle_startendtag(self, tag, attrs):
        self._cut(); self.marks.append(("start", tag, tuple(attrs))); self._cut()
        self.marks.append(("end", tag, ()))

    def handle_endtag(self, tag):
        self._cut(); self.marks.append(("end", tag, ()))

    def handle_data(self, data):
        self._buf.append(data)

    def close(self):
        super().close(); self._cut()


def parse(text):
    p = _Events(); p.feed(text); p.close()
    return p.marks, p.texts


def _contexts(marks):
    """For each text slot (the text before mark i, and after the last), what it is: zh (a Chinese
    line), han (the hexagram character), cite (a citation letter), slot (the translation of the
    Chinese line just above it), sec (a section label) or text."""
    kinds, stack = [], []            # stack of (tag, class)
    p_has_zh = False                 # the open <p> holds a Chinese line
    last_p_zh = False                # the <p> closed most recently held a Chinese line
    slot_open = False                # the open <p> is the translation of that line
    for i in range(len(marks) + 1):
        classes = [c for _, c in stack]
        if "zh" in classes: kind = "zh"
        elif "han" in classes: kind = "han"
        elif ("a", "src") in stack: kind = "cite"
        elif "sec" in classes: kind = "sec"
        elif slot_open: kind = "slot"
        else: kind = "text"
        kinds.append(kind)
        if i == len(marks):
            break
        ev, tag, attrs = marks[i]
        cls = dict(attrs).get("class", "")
        if tag in ("br", "meta", "link"):
            continue
        if ev == "start":
            stack.append((tag, cls))
            if tag == "p":
                slot_open = cls == "text" and last_p_zh
                p_has_zh = False
            if tag == "span" and cls == "zh":
                p_has_zh = True
        elif stack and stack[-1][0] == tag:
            stack.pop()
            if tag == "p":
                last_p_zh, slot_open = p_has_zh, False
    return kinds


def _sections(marks, texts):
    """The section label each text slot lies under (the English label of the reference page)."""
    names, cur, in_sec = [], "head", False
    for i in range(len(texts)):
        if in_sec and texts[i].strip():
            cur = texts[i].strip()
        names.append(cur)
        if i < len(marks):
            ev, tag, attrs = marks[i]
            if tag == "p":
                in_sec = ev == "start" and dict(attrs).get("class") == "sec"
    return names


def _latin_words(s):
    return WORDS.findall(QUOTES.sub(" ", s))


def check_page(rel, cand_path, ref_path, errors, warnings):
    def err(where, msg): errors.append(f"{rel}: {where}: {msg}")
    def warn(where, msg): warnings.append(f"{rel}: {where}: {msg}")

    try:
        with open(cand_path, "rb") as f: raw = f.read()
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        err("file", f"not UTF-8 (byte {e.start})"); return
    except OSError as e:
        err("file", f"cannot be read ({e.strerror})"); return
    for pat, what in FORBIDDEN:
        m = re.search(pat, re.sub(r"<!--.*?-->", "", text, flags=re.S), re.I)
        if m:
            err("file", f"{what}: {m.group(0)!r}")
    with open(ref_path, encoding="utf-8") as f:
        ref = f.read()
    cm, ct = parse(text)
    rm, rt = parse(ref)
    if [(e, t, a) for e, t, a in cm if not (t == "a" and e == "start")] != \
       [(e, t, a) for e, t, a in rm if not (t == "a" and e == "start")] or \
       len(cm) != len(rm):
        # find the first difference, to say where
        for i, (x, y) in enumerate(zip(cm, rm)):
            if x[:2] != y[:2] or (x[1] != "a" and x != y):
                err(_sections(rm, rt)[min(i, len(rt) - 1)],
                    f"markup differs from Navigating Change at element {i + 1}: "
                    f"{_show(x)} where the original has {_show(y)}")
                break
        else:
            err("page", f"markup differs from Navigating Change: {len(cm)} elements where the "
                        f"original has {len(rm)}")
        return
    for x, y in zip(cm, rm):                                   # links and citations, attribute by attribute
        if x[1] == "a" and x[0] == "start":
            xa, ya = dict(x[2]), dict(y[2])
            for k in sorted(set(xa) | set(ya)):
                if k == "title":
                    if not xa.get("title", "").strip():
                        err("citation", f"hover text missing on {ya.get('data-src', 'a link')}")
                    continue
                if xa.get(k) != ya.get(k):
                    err("link" if k == "href" else "citation",
                        f"{k} changed: {xa.get(k)!r} where the original has {ya.get(k)!r}")
    kinds = _contexts(rm)
    secs = _sections(rm, rt)
    for i, (c, r) in enumerate(zip(ct, rt)):
        kind, where = kinds[i], secs[i]
        cs, rs = c.strip(), r.strip()
        if MARKER in c or "⟦" in c or "⟧" in c:
            err(where, "not yet translated (the empty slot is still there)")
            continue
        if kind in ("zh", "han"):
            if cs != rs:
                err(where, f"Chinese changed: {cs[:40]!r} where the original has {rs[:40]!r}")
            continue
        if kind == "cite":
            if cs != rs:
                err(where, f"citation letter changed: {cs!r} where the original has {rs!r}")
            continue
        if QUOTES.findall(c) != QUOTES.findall(r):
            err(where, "a Chinese quotation 「…」 was changed, added or removed")
        if kind == "slot":
            if not cs:
                err(where, "translation of the Chinese is empty")
            elif cs == rs:
                err(where, "still the English of Navigating Change: translate it from the Chinese")
            continue
        if rs and cs == rs:
            n = len(_latin_words(rs))
            if kind == "sec":
                warn(where, f"section label {rs!r} is the same as the English")
            elif n >= 4:
                err(where, f"still in English: {rs[:60]!r}")
            elif n >= 1:
                warn(where, f"same as the English: {rs[:60]!r}")
        elif rs and not cs:
            err(where, f"empty where the original has text: {rs[:60]!r}")


def _show(m):
    ev, tag, attrs = m
    if ev == "end": return f"</{tag}>"
    a = "".join(f' {k}="{v}"' for k, v in attrs if k in ("class", "href"))
    return f"<{tag}{a}>"


# ── Manifest ───────────────────────────────────────────────────────────────────────────────

def check_manifest(path, app_ver, errors, warnings):
    def err(msg): errors.append(f"pack.json: {msg}")
    try:
        with open(path, encoding="utf-8") as f:
            man = json.load(f)
    except FileNotFoundError:
        err("missing"); return None
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        err(f"not valid UTF-8 JSON ({e})"); return None
    if not isinstance(man, dict):
        err("must be one JSON object"); return None
    for k in sorted(FIELDS - set(man)): err(f"field missing: {k}")
    for k in sorted(set(man) - FIELDS): err(f"unknown field: {k}")

    def text(k, pattern=None, what=""):
        v = man.get(k)
        if k not in man: return None
        if not isinstance(v, str) or not v.strip():
            err(f"{k} must be text"); return None
        if pattern and not re.fullmatch(pattern, v):
            err(f"{k} is not {what}: {v!r}")
        return v

    if man.get("pack_format") != PACK_FORMAT and "pack_format" in man:
        err(f"pack_format must be {PACK_FORMAT}")
    text("id", r"[a-z0-9]+(-[a-z0-9]+)*", "lower-case letters, digits and hyphens")
    if isinstance(man.get("id"), str) and not 3 <= len(man["id"]) <= 64:
        err("id must be 3 to 64 characters")
    text("name")
    text("language", r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", "a language code such as es, pt-BR or zh-Hant")
    text("version", r"\d+\.\d+\.\d+", "a version such as 1.0.0")
    text("min_app_version", r"\d+\.\d+\.\d+", "a version such as 1.3.0")
    d = text("date", r"\d{4}-\d{2}-\d{2}", "a date as YYYY-MM-DD")
    if d and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        try: datetime.date.fromisoformat(d)
        except ValueError: err(f"date is not a real date: {d}")
    au = text("author")                                # one author per pack, who makes the declaration
    if isinstance(au, str) and au.strip() and "FILL IN" not in au:
        if au != au.strip() or "\n" in au:
            err("author must be one name on one line, without spaces around it")
        elif isinstance(man.get("notice"), str) and au not in man["notice"]:
            err(f"notice must name the author, {au!r}")
    if "contact" in man and not isinstance(man["contact"], str):
        err("contact must be text (it may be empty)")
    if "license" in man and man["license"] != LICENSE:
        err(f"license must be {LICENSE}: a translation of Navigating Change keeps its licence")
    b = man.get("based_on")
    if "based_on" in man:
        if not isinstance(b, dict) or set(b) != {"work", "version"}:
            err('based_on must be {"work": …, "version": …}')
        else:
            if b["work"] != WORK: err(f"based_on.work must be {WORK!r}")
            if not isinstance(b["version"], str) or not re.fullmatch(r"\d+\.\d+\.\d+", b["version"]):
                err("based_on.version must be a version such as 1.1.6")
            elif app_ver and b["version"] != app_ver:
                warnings.append(f"pack.json: based on Navigating Change {b['version']}; this app is "
                                f"{app_ver}: pages are checked against {app_ver}")
    s = man.get("sources")
    if "sources" in man:
        if not isinstance(s, dict) or set(s) != {"chinese_sections", "other_sections"}:
            err('sources must be {"chinese_sections": …, "other_sections": …}')
        else:
            if "Chinese" not in str(s["chinese_sections"]):
                err("sources.chinese_sections must name the Chinese text")
            if WORK not in str(s["other_sections"]):
                err(f"sources.other_sections must name {WORK}")
    if "declaration" in man and man["declaration"] != DECLARATION:
        err("declaration must be the text given in TRANSLATION_PACKS.md, unchanged")
    n = man.get("notice")
    if "notice" in man:
        if not isinstance(n, str) or WORK not in n or LICENSE not in n:
            err(f"notice must name {WORK} and {LICENSE}")
    for k, v in man.items():
        if "FILL IN" in json.dumps(v, ensure_ascii=False):
            err(f"{k} still says FILL IN")
    return man


# ── The whole pack ─────────────────────────────────────────────────────────────────────────

def check_pack(folder, root=None):
    """(errors, warnings, manifest) for the pack in folder."""
    root = root or app_folder()
    errors, warnings = [], []
    refs, srcs = reference_pages(root), reference_sources(root)
    found = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for f in sorted(filenames):
            full = os.path.join(dirpath, f)
            rel = os.path.relpath(full, folder).replace(os.sep, "/")
            if f.startswith("."):
                warnings.append(f"{rel}: hidden file, left out of the pack"); continue
            if os.path.islink(full):
                errors.append(f"{rel}: links are not allowed in a pack"); continue
            found.append(rel)
        for d in list(dirnames):
            if os.path.islink(os.path.join(dirpath, d)):
                errors.append(f"{os.path.relpath(os.path.join(dirpath, d), folder)}: links are not allowed")
                dirnames.remove(d)
    man = check_manifest(os.path.join(folder, "pack.json"), app_version(root), errors, warnings)
    have = set(found)
    for rel in sorted(set(refs) - have):
        errors.append(f"{rel}: page missing")
    for rel in sorted(have - set(refs) - {"pack.json"} - OPTIONAL_FILES - SOURCE_PAGES):
        errors.append(f"{rel}: not part of a pack (only pack.json, the pages, sources/A–L.html, "
                      f"README, LICENSE or COPYING)")
    for rel in sorted(have & set(refs)):
        check_page(rel, os.path.join(folder, rel), refs[rel], errors, warnings)
    for rel in sorted(have & SOURCE_PAGES):
        check_page(rel, os.path.join(folder, rel), srcs[rel], errors, warnings)
    return errors, warnings, man


def pack_files(folder, root=None):
    refs = reference_pages(root or app_folder())
    keep = set(refs) | {"pack.json"} | OPTIONAL_FILES | SOURCE_PAGES
    return sorted(r for r in keep if os.path.isfile(os.path.join(folder, r)))


def write_zip(folder, man, out_dir, root=None):
    name = f"{man['id']}-{man['version']}.zip"
    path = os.path.join(out_dir, name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.comment = f"{man['name']} ({man['language']} {man['version']}) — author: {man['author']}".encode("utf-8")
        for rel in pack_files(folder, root):
            info = zipfile.ZipInfo(f"{man['id']}/{rel}", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(folder, rel), "rb") as f:
                z.writestr(info, f.read())
    return path


def main(argv):
    args = argv[1:]
    opts = {"--zip": False, "--out": ".", "--reference": None}
    pos = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--zip": opts["--zip"] = True
        elif a in ("--out", "--reference") and i + 1 < len(args): opts[a] = args[i + 1]; i += 1
        elif a.startswith("-"): print(__doc__); return 2
        else: pos.append(a)
        i += 1
    if len(pos) != 1 or not os.path.isdir(pos[0]):
        print(__doc__); return 2
    errors, warnings, man = check_pack(pos[0], opts["--reference"])
    for w in warnings: print("warning:", w)
    for e in errors: print("error:", e)
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    if errors:
        print("The pack is not ready.")
        return 1
    print("The pack passes.")
    print(f"Author: {man['author']} — declares: {man['declaration']}")
    if opts["--zip"]:
        print("written:", write_zip(pos[0], man, opts["--out"], opts["--reference"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
