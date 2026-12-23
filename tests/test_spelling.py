"""
The YiJing — Navigating Change
tests/test_spelling.py — Each text keeps its own spelling standard

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3

Legge's translation (his 64 hexagrams, the Ten Wings pages and the five treatise
pages in content/) is in Legge's British spelling, as printed in 1882. The app's
own pages and the README are in American spelling. Wilhelm (the app's own English
rendering of the German) and Hatcher are not checked here.
"""

import glob, os, re, unittest

import _setup  # noqa: F401
APP = _setup.APP_DIR
TREATISES = ("xici_1", "xici_2", "shuogua", "xugua", "zagua")

# American forms Legge never printed (his own 'harmonize' and 'acknowledgment' are allowed)
AMERICAN = r"\b(honor|color|favor|neighbor|vigor|labor|splendor|clamor|vapor|endeavor)(s|ed|ing|able|ably|ite|hood)?\b" \
           r"|\b(center|centers|centered|defense|plow|plowed)\b" \
           r"|\b(realiz|recogniz|characteriz|symboliz|energiz|moraliz|revolutioniz)\w*"
BRITISH = r"\b(honour|colour|favour|neighbour|vigour|labour|splendour|clamour|behaviour)\w*" \
          r"|\b(centre|centres|centred|defence|plough|sceptic\w*)\b" \
          r"|\b(realis|recognis|characteris|emphasis(e|ed|ing)|organis|canonis|civilis|analys(ed|ing)|personalis|spiritualis|philosophis)\w*"


def _text(path):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    s = re.sub(r"<(style|script)\b.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<!--.*?-->|<[^>]+>", " ", s, flags=re.S)
    return s.replace("(Molting)", "")        # Wilhelm's title for Hexagram 49, shown on Legge pages


class TestSpelling(unittest.TestCase):
    def test_legge_texts_british(self):
        paths = (glob.glob(os.path.join(APP, "book", "en", "legge", "*", "*.html"))
                 + glob.glob(os.path.join(APP, "book", "en", "wings", "*", "*.html"))
                 + [os.path.join(APP, "content", n + ".html") for n in TREATISES])
        self.assertGreater(len(paths), 900)
        for p in paths:
            self.assertIsNone(re.search(AMERICAN, _text(p), re.I), p)

    def test_app_pages_american(self):
        own = [p for p in glob.glob(os.path.join(APP, "content", "*.html"))
               if os.path.basename(p)[:-5] not in TREATISES] + [os.path.join(APP, "README.md")]
        for p in own:
            m = re.search(BRITISH, _text(p), re.I)
            self.assertIsNone(m, f"{p}: {m and m.group(0)}")


if __name__ == "__main__":
    unittest.main()
