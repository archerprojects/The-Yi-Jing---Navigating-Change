#!/usr/bin/env python3
"""
The YiJing — Navigating Change
tools/pack_start.py — write a starter translation pack, as TRANSLATION_PACKS.md describes

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3 or later

Usage:
    python3 tools/pack_start.py <language code> <new folder> [--author "NAME"] [--sources]
                                [--reference APP_FOLDER]

Writes all 450 pages of Navigating Change into <new folder>, with pack.json to fill in.
In the Image, Oracle and Small Image the English under each Chinese line is removed and an empty
slot left in its place ("⟦translate from the Chinese⟧"): those are translated from the Chinese
above them, never from a translation. Every other section keeps the English of Navigating
Change, to be translated with its citations kept. --author names the one person who makes the
pack and its declaration (pack.json "author"); without it, the name is left to fill in. With --sources, the source pages A–L
(content/sources/) are copied too, for translation.

Needs only the Python standard library (3.8 or later).
"""

import datetime, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pack_check as pc                                    # noqa: E402  the rules live there

SLOT = re.compile(r'(<p class="text">\s*<span class="zh">[^<]*</span>\s*</p>\s*<p class="text">)'
                  r'([^<]*)(</p>)')
COMMENT = re.compile(r"<!--.*?-->", re.S)


def start(language, folder, root=None, sources=False, author=None):
    root = root or pc.app_folder()
    author = (author or "").strip() or "FILL IN: your name"
    if "\n" in author:
        raise ValueError("the author is one name on one line")
    if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", language):
        raise ValueError(f"not a language code: {language!r} (e.g. es, pt-BR, zh-Hant)")
    if os.path.exists(folder) and os.listdir(folder):
        raise ValueError(f"{folder} exists and is not empty")
    ver = pc.app_version(root) or "0.0.0"
    refs = pc.reference_pages(root)
    slots = 0
    for rel, ref in refs.items():
        with open(ref, encoding="utf-8") as f:
            page = f.read()
        page, n = SLOT.subn(lambda m: m.group(1) + pc.MARKER + m.group(3), page)
        slots += n
        name = rel.split("/")[-1][:-5]
        page = COMMENT.sub(
            f"<!-- {name} — translation pack ({language}) of {pc.WORK} {ver}, {pc.LICENSE}. "
            f"Image, Oracle and Small Image: from the Chinese. Other sections: from {pc.WORK}. -->",
            page, count=1)
        out = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="") as f:
            f.write(page)
    if sources:
        os.makedirs(os.path.join(folder, "sources"), exist_ok=True)
        for rel, src in pc.reference_sources(root).items():
            shutil.copyfile(src, os.path.join(folder, *rel.split("/")))
    today = datetime.date.today().isoformat()
    manifest = {
        "pack_format": pc.PACK_FORMAT,
        "id": f"navigating-change-{language.lower()}",
        "name": "FILL IN: the pack's name, in its own language",
        "language": language,
        "version": "0.1.0",
        "min_app_version": "1.3.0",
        "date": today,
        "author": author,
        "contact": "",
        "license": pc.LICENSE,
        "based_on": {"work": pc.WORK, "version": ver},
        "sources": {
            "chinese_sections": "the Chinese text on each page (the app's 中文 and Ten Wings, public domain)",
            "other_sections": pc.WORK,
        },
        "declaration": pc.DECLARATION,
        "notice": (f"Translation into {language} of {pc.WORK} {ver} (© 2026 rjv, archerprojects; "
                   f"{pc.LICENSE}) by {author}, {today}. This is a modified version: "
                   f"translated."),
    }
    with open(os.path.join(folder, "pack.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return len(refs), slots


def main(argv):
    args = argv[1:]
    sources = "--sources" in args
    opts = {"--reference": None, "--author": None}
    for k in opts:
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args): print(__doc__); return 2
            opts[k] = args[i + 1]; del args[i:i + 2]
    root = opts["--reference"]
    pos = [a for a in args if a != "--sources"]
    if len(pos) != 2 or any(a.startswith("-") for a in pos):
        print(__doc__); return 2
    try:
        pages, slots = start(pos[0], pos[1], root, sources, opts["--author"])
    except ValueError as e:
        print("error:", e); return 2
    print(f"written: {pages} pages, {slots} Chinese lines to translate, pack.json to fill in"
          + (", source pages A–L" if sources else ""))
    print("next: translate, then run  python3 tools/pack_check.py", pos[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
