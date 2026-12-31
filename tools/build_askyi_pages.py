#!/usr/bin/env python3
"""
The YiJing (I Ching) — Navigating Change
Ask Yi reader-page generator
Version 1.4.0 — Thursday 31 December 2026

Generates the Ask Yi reader pages (book/en/askyi/) from the pinned
snapshot of *The Ask Yi I Ching*, translated by manpo (askyi.app), CC BY 4.0,
Edition 2 / v2.0.0.

The translation text is emitted VERBATIM — no edits to manpo's wording.
The only transformation is re-setting the text as the app's reader HTML
(reader.css template), which the "changes indicated" notice in
licenses/ASK-YI-I-CHING.md records.

Source (pinned): tools/askyi_source/iching.json
  sha256 b5e0a819f983d16926d6c35491d2f4d93d1aa35659a08b6b9105841ec0711d27
  Zenodo DOI 10.5281/zenodo.24358846 · GitHub commit 0905fd1 · Internet Archive
Attribution: The Ask Yi I Ching, translated by manpo (askyi.app), CC BY 4.0

Run from the live code folder:
    python3 tools/build_askyi_pages.py
Options:
    --source PATH   source JSON (default tools/askyi_source/iching.json)
    --out DIR       output dir  (default book/en/askyi)
"""

import argparse
import html
import json
import os

HEAD = (
    '<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN">\n'
    "<html>\n<head>\n"
    '<link rel="stylesheet" href="../../../css/reader.css" type="text/css">\n'
    "</head>\n\n<body>\n\n"
)
TAIL = "\n</body>\n</html>\n"


def esc(s):
    return html.escape(s or "", quote=False)


def cap_pinyin(p):
    p = p or ""
    return p[:1].upper() + p[1:] if p else p


def header_block(h):
    """title + trigram composition — repeated on every page of a hexagram."""
    title = (
        '<blockquote>\n<p class="title">\n'
        f'<span class="han">{esc(h["name_zh"])}</span> '
        f'{esc(cap_pinyin(h["pinyin"]))} / {esc(h["name"])}<br>\n'
        "</p>\n"
        '<p class="composition">\n'
        f'<em>above:</em> <span class="han">{esc(h["upper_trigram_zh"])}</span> '
        f'{esc(h["upper_trigram"])}<br>\n'
        f'<em>below:</em> <span class="han">{esc(h["lower_trigram_zh"])}</span> '
        f'{esc(h["lower_trigram"])}<br>\n'
        "</p>\n</blockquote>\n"
    )
    return title


def overview_page(h):
    return (
        HEAD
        + header_block(h)
        + '\n<p class="abstract">\n'
        + esc(h["judgment"])
        + "\n<br>\n</p>\n"
        + TAIL
    )


def line_page(h, label, text):
    return (
        HEAD
        + header_block(h)
        + '\n<blockquote>\n<p class="text">\n'
        + f"<em>{esc(label)}</em> {esc(text)}\n"
        + "</p>\n</blockquote>\n"
        + TAIL
    )


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)  # live code folder
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.path.join(here, "askyi_source", "iching.json"))
    ap.add_argument("--out", default=os.path.join(root, "book", "en", "askyi"))
    args = ap.parse_args()

    with open(args.source, encoding="utf-8") as f:
        data = json.load(f)

    written = 0
    for h in data["hexagrams"]:
        n = h["number"]
        d = os.path.join(args.out, f"hex{n}")
        os.makedirs(d, exist_ok=True)

        # _0 overview (judgment)
        with open(os.path.join(d, f"hex{n}_0.html"), "w", encoding="utf-8") as f:
            f.write(overview_page(h))
        written += 1

        # _1.._6 lines (by position)
        lines = {ln["position"]: ln for ln in h["lines"]}
        for pos in range(1, 7):
            ln = lines[pos]
            # manpo labels have no trailing period; add one as a lead-in.
            label = ln["label"].rstrip(".") + "."
            with open(os.path.join(d, f"hex{n}_{pos}.html"), "w", encoding="utf-8") as f:
                f.write(line_page(h, label, ln["text"]))
            written += 1

        # _all for hex 1 (用九) and hex 2 (用六) only
        al = h.get("all_lines")
        if al:
            label = al["label"].rstrip(".") + "."
            with open(os.path.join(d, f"hex{n}_all.html"), "w", encoding="utf-8") as f:
                f.write(line_page(h, label, al["text"]))
            written += 1

    print(f"Ask Yi pages written: {written} into {args.out}")


if __name__ == "__main__":
    main()
