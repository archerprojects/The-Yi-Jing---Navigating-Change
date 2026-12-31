#!/usr/bin/env python3
"""The YiJing — Navigating Change · make_heading_font.py — Version 1.4.0 — Thursday 31 December 2026

Makes chillzhuokai_yijing.ttf, the app's heading font: a subset of ChillZhuoKai
v1.300 (SIL OFL 1.1) with only the characters the pages draw in it, that is, every
Han character inside class="han" in book/ and content/, in a page title, or on the
opening screen. No glyph is redrawn.

    python tools/make_heading_font.py ChillZhuoKai_R.ttf

Get ChillZhuoKai_R.ttf from https://github.com/Warren2060/ChillZhuoKai/releases/tag/v1.300
Needs fontTools; then check the result with `python -m ots chillzhuokai_yijing.ttf`."""
import glob
import hashlib
import os
import re
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(APP, "chillzhuokai_yijing.ttf")
SHA256 = "701f628d421f28c6cde41dd23c8c0998ffad6fe506d986ab70e8405b3354bb91"
FAMILY = "ChillZhuoKai"


def characters():
    found = set()
    for folder in ("book", "content"):
        for path in glob.glob(os.path.join(APP, folder, "**", "*.html"), recursive=True):
            with open(path, encoding="utf-8") as f:
                page = f.read()
            drawn = re.findall(r'class="han"[^>]*>([^<]+)<', page)
            drawn += re.findall(r'<p class="title">(.*?)</p>', page, re.S)
            if os.path.basename(path).startswith("opening"):
                drawn.append(page.split("<body>")[1])
            found |= {c for han in drawn for c in han if ord(c) > 0x2E80}
    return found


def main(source):
    with open(source, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != SHA256:
            sys.exit("Not ChillZhuoKai_R.ttf v1.300 — stopped.")
    chars = characters()
    options = subset.Options()
    options.layout_features = []
    options.glyph_names = False
    options.notdef_outline = True
    options.recalc_timestamp = False
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 9, 13, 14]
    options.name_languages = [0x409]
    options.drop_tables += ["DSIG", "GDEF", "GPOS", "GSUB"]
    font = TTFont(source)
    lacking = sorted(c for c in chars if ord(c) not in font.getBestCmap())
    if lacking:
        sys.exit("Not in the font: " + "".join(lacking))
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=[ord(c) for c in chars])
    cutter.subset(font)
    for name_id in (1, 4, 6):        # one family name, whatever the system language
        font["name"].setName(FAMILY, name_id, 3, 1, 0x409)
    font.save(OUT)
    print(f"{len(chars)} characters, {os.path.getsize(OUT)} bytes: {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
