"""
The YiJing — Navigating Change
tests/test_pages.py — Every book page through the shared loader (audit B03, F01, F03, F04; Legge text)

Version 1.3.0 — Monday 28 December 2026
GNU GPL v3
"""

import glob, os, re, tempfile, unittest
from _setup import APP_DIR
from widgets import book_page_html

BOOK = os.path.join(APP_DIR, "book")


class TestPages(unittest.TestCase):
    def test_every_page_loads_styled(self):
        with open(os.path.join(BOOK, "css", "reader.css"), encoding="utf-8") as f:
            reader = f.read()
        with open(os.path.join(BOOK, "css", "rendering.css"), encoding="utf-8") as f:
            rendering = f.read()
        link = '<link rel="stylesheet" href="../../../css/{}.css" type="text/css">'
        pages = sorted(glob.glob(os.path.join(BOOK, "en", "*", "hex*", "*.html")))
        self.assertGreater(len(pages), 2000)
        for path in pages:
            m = re.search(r"hex(\d+)_", os.path.basename(path))
            html = book_page_html(path, BOOK, int(m.group(1)))
            master = os.sep + os.path.join("en", "master") + os.sep in path   # 1.1.4: our rendering
            css = reader + rendering if master else reader
            self.assertIn(f"<style>{css}</style>", html, path)
            self.assertNotRegex(html.replace(css, ""), re.compile(r"<link", re.I), path)
            with open(path, encoding="utf-8") as f:              # F03: on disk, each page links reader.css
                links = re.findall(r"<link[^>]*>", f.read(), re.I)
            if master:
                from hexheader import READINGS
                hid = int(m.group(1))
                self.assertEqual(html.count('class="hex-header"'), 1, path)
                self.assertEqual(html.count('<svg'), 1, path)
                self.assertEqual(re.findall(r'<th scope="col">([^<]+)</th>', html),
                                 ["Figure", "Symbol", "Quality", "Action"], path)
                self.assertEqual(re.findall(r'<td>([^<]+)</td>', html),
                                 [str(hid), *READINGS[hid]], path)
                self.assertIn('class="composition"', html, path)
                self.assertEqual(links, [link.format("reader"), link.format("rendering")], path)
            else:
                self.assertNotIn('class="hex-header"', html, path)
                self.assertEqual(links, [link.format("reader")], path)
            self.assertNotIn("�", html, path)
            if path.endswith("_0.html") and 'class="title"' in html:
                self.assertIn("<svg", html, path)

    def test_master_rendering_pages(self):
        # 1.1.5: every page of our rendering is present and written, each with one distilled line under the Oracle
        master = os.path.join(BOOK, "en", "master")
        for hid in range(1, 65):
            names = [f"hex{hid}_{s}.html" for s in range(7)] + ([f"hex{hid}_all.html"] if hid in (1, 2) else [])
            self.assertEqual(sorted(os.listdir(os.path.join(master, f"hex{hid}"))), sorted(names), hid)
        written = 0
        for path in glob.glob(os.path.join(master, "hex*", "*.html")):
            with open(path, encoding="utf-8") as f:
                page = f.read()
            text = re.sub(r"<!--.*?-->|<[^>]+>", " ", page, flags=re.S).split()
            self.assertIn('class="title"', page, path)
            self.assertNotIn("Coming soon", " ".join(text), path)
            self.assertEqual(page.count('<p class="distilled">'), 1, path)
            self.assertNotRegex(page, r">\s*-&gt; ", path)          # the marker never shows
            written += 1
            for href in re.findall(r'<a class="src" href="([^"]+)"', page):   # each letter opens its source
                self.assertRegex(href, r"^\.\./\.\./\.\./\.\./content/sources/[A-L]\.html$", path)
                self.assertTrue(os.path.exists(os.path.normpath(os.path.join(os.path.dirname(path), href))), href)
            self.assertNotIn("target=", page, path)                # opens in the same view
        self.assertEqual(written, 450)

    def test_master_rendering_figure_on_every_page(self):
        # 1.1.4: in the reader, our rendering shows the hexagram figure on every page; the others on the overview
        for n in ("0", "2", "6"):
            html = book_page_html(os.path.join(BOOK, "en", "master", "hex3", f"hex3_{n}.html"), BOOK, 3)
            self.assertEqual(html.count("<svg"), 1, n)
        self.assertNotIn("<svg", book_page_html(os.path.join(BOOK, "en", "wilhelm", "hex3", "hex3_2.html"), BOOK, 3))
        self.assertEqual(book_page_html(os.path.join(BOOK, "en", "master", "hex20", "hex20_2.html"), BOOK, 20).count("<svg"), 1)

    def test_legge_line_statements_say_line(self):
        # Legge 1882 writes "The second line, divided"; no editor's [six]/[nine] markers
        pages = glob.glob(os.path.join(BOOK, "en", "legge", "hex*", "hex*_[1-6].html"))
        self.assertEqual(len(pages), 384)
        for path in pages:
            with open(path, encoding="utf-8") as f:
                text = re.sub(r"\s+", " ", f.read())
            self.assertNotRegex(text, r"\[(six|nine)\]", path)
            self.assertRegex(text, r"\bline, (un)?divided", path)

    def test_legge_headings_are_legges(self):
        # Legge 1882 heads each hexagram "THE KO HEXAGRAM": no Wilhelm titles or attributes on his pages
        import sys
        sys.path.insert(0, os.path.dirname(BOOK))
        from hexdata import TRIGRAMS, HEX_TRIGRAMS
        pages = glob.glob(os.path.join(BOOK, "en", "legge", "hex*", "hex*.html"))
        self.assertEqual(len(pages), 450)
        for path in pages:
            hid = int(re.search(r"hex(\d+)_", os.path.basename(path)).group(1))
            with open(path, encoding="utf-8") as f:
                s = f.read()
            m = re.search(r'<span class="han">[^<]+</span>\s*([^<]+?) / The \1 Hexagram<br>', s)
            self.assertIsNotNone(m, path)
            got = re.findall(r"<em>(?:above|below):</em>\s*([^<]+?)<br>", s)
            want = [f"{TRIGRAMS[t][1]} {TRIGRAMS[t][2]}" for t in HEX_TRIGRAMS[hid]]
            self.assertEqual(got, want, path)

    def test_wilhelm_is_own_rendering(self):
        # The Wilhelm pages carry the app's own English from the German, not the Baynes translation:
        # no Baynes signature wording, the agreed trigram labels, and the rendering's version comment
        import sys
        sys.path.insert(0, os.path.dirname(BOOK))
        from hexdata import TRIGRAMS, HEX_TRIGRAMS
        label = {"Qián": "The Creative, Heaven", "Kūn": "The Receptive, Earth", "Zhèn": "The Arousing, Thunder",
                 "Kǎn": "The Abysmal, Water", "Gèn": "Keeping Still, Mountain", "Lí": "The Clinging, Fire",
                 "Duì": "The Joyous, Lake", "Xùn": "The Gentle, Wind"}
        baynes = re.compile(r"superior man|inferior man|\bfurthers\b|\bsupreme success|\bsublime success|"
                            r"\bcangue\b|--|\[source\?\]", re.I)
        pages = glob.glob(os.path.join(BOOK, "en", "wilhelm", "hex*", "hex*.html"))
        self.assertEqual(len(pages), 450)
        for path in pages:
            hid = int(re.search(r"hex(\d+)_", os.path.basename(path)).group(1))
            with open(path, encoding="utf-8") as f:
                s = f.read()
            self.assertIn("Wilhelm English rendering, version", s, path)
            text = re.sub(r"<!--.*?-->|<[^>]+>", " ", s, flags=re.S)
            self.assertIsNone(baynes.search(text), f"{path}: {baynes.search(text) and baynes.search(text).group(0)}")
            got = re.findall(r"<em>(?:above|below):</em>\s*(\S+)\s+([^<]+?)<br>", s)
            names = [TRIGRAMS[t][1] for t in HEX_TRIGRAMS[hid]]
            self.assertEqual([g[0] for g in got], names, path)
            for name, lab in got:
                ok = (label[name], label[name] + ", Wood") if name == "Xùn" else (label[name],)
                self.assertIn(lab, ok, path)

    def test_chu_reading_is_xu(self):
        # 畜 in Hexagrams 9 and 26 is xù (Guoyu dictionary): never "Chu"/"Chù"
        pages = glob.glob(os.path.join(BOOK, "en", "*", "*", "*.html"))
        for path in pages:
            with open(path, encoding="utf-8") as f:
                self.assertNotRegex(f.read(), r"\b(Xiao|Xiǎo|Da|Dà) Ch[uù]\b", path)

    def test_hatcher_pinyin_is_toned(self):
        # Hatcher's cross-references name each hexagram in toned Pinyin, matching HEX_NAMES by number
        import sys
        sys.path.insert(0, os.path.dirname(BOOK))
        from hexdata import HEX_NAMES
        name = {n: v.split(" — ")[0] for n, v in HEX_NAMES.items()}
        source_typo = {("hex55_6.html", 36, "Brightness Obscured")}   # prose: "refers to Zhī Guà 36, Brightness Obscured"
        pages = glob.glob(os.path.join(BOOK, "en", "hatcher", "hex*", "hex*.html"))
        self.assertEqual(len(pages), 450)
        seen = 0
        for path in pages:
            with open(path, encoding="utf-8") as f:
                text = re.sub(r"<[^>]+>", " ", f.read())
            refs = re.findall(r"(?:guà \(\w+\):|Zhī Guà) (\d+)[,:] ([^,\n]+),", text)
            for num, got in refs:
                seen += 1
                key = (os.path.basename(path), int(num), got)
                if key not in source_typo:
                    self.assertEqual(got, name[int(num)], key)
            if os.path.basename(path).endswith("_6.html"):     # Hatcher Q3: 53.6 "16" → 18; 42.6 Sǔn restored
                self.assertNotRegex(text, r"\(\w+\): \d+, [A-Z][a-z]+ing\b", path)
            self.assertNotRegex(text, r"(?<![\w’'-])(zhi [Gg]ua|fan yao|jiao gua|Xiao Xiang|Tuan Zhuan"
                                      r"|Gua Ci|Yao Ci|Zhou|Zhouyi|Gua)(?![\w-])", path)
        self.assertGreater(seen, 600)

    def test_hatcher_using_nines_and_sixes(self):
        # F06/TXT06-10: his 01.7 and 02.7 as the "All lines moving" pages, with his own caution
        for hid, words in ((1, "Observe a group of dragons"), (2, "Worth enduring persistence")):
            path = os.path.join(BOOK, "en", "hatcher", f"hex{hid}", f"hex{hid}_all.html")
            html = book_page_html(path, BOOK, hid)
            self.assertIn(words, html)
            self.assertIn("as meaning “if all six lines change” is conjecture.", html)

    def test_damaged_page_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "hex1_1.html")
            with open(bad, "wb") as f:
                f.write(b"<html><head></head><body>caf\xe9</body></html>")
            html = book_page_html(bad, BOOK, 1)
            self.assertIn("damaged", html); self.assertIn("hex1_1.html", html)
            self.assertIn("not found", book_page_html(os.path.join(d, "none.html"), BOOK).lower())

    def test_journal_reader_uses_reader_css(self):
        with open(os.path.join(APP_DIR, "journal.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("book_page_html", src)
        self.assertNotIn("font-family:Georgia", src)       # the old hard-coded sheet is gone


if __name__ == "__main__":
    unittest.main()
