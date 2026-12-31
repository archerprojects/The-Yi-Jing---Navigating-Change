"""
The YiJing — Navigating Change
tests/test_pages.py — Every book page through the shared loader (audit B03, F01, F03, F04; Legge text)

Version 1.4.0 — Thursday 31 December 2026
GNU GPL v3
"""

import glob, html as htmllib, json, os, re, tempfile, unittest
from _setup import APP_DIR
from widgets import ASKYI_CREDIT, ASKYI_FOOTER, book_page_html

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

    def test_askyi_pages(self):
        # 1.4.0: the Ask Yi reader (manpo, CC BY 4.0) — 450 pages, the full file set, text verbatim
        askyi = os.path.join(BOOK, "en", "askyi")
        for hid in range(1, 65):
            names = [f"hex{hid}_{s}.html" for s in range(7)] + ([f"hex{hid}_all.html"] if hid in (1, 2) else [])
            self.assertEqual(sorted(os.listdir(os.path.join(askyi, f"hex{hid}"))), sorted(names), hid)
        self.assertEqual(len(glob.glob(os.path.join(askyi, "hex*", "*.html"))), 450)
        # Ask Yi sits second in the reader, right after Navigating Change
        from yijing_main import SOURCES
        self.assertEqual(SOURCES[1], ("askyi", "askyi", "Ask Yi"))
        # verbatim: manpo's wording is reproduced unedited, including the known 35.6 tangle
        with open(os.path.join(askyi, "hex1", "hex1_0.html"), encoding="utf-8") as f:
            self.assertIn("Supreme. Successful. Favorable. Steadfast.", f.read())
        with open(os.path.join(askyi, "hex35", "hex35_6.html"), encoding="utf-8") as f:
            self.assertIn("the divination is hard to read", f.read())

    def test_askyi_pages_match_the_pinned_source(self):
        # 1.4.0: the whole visible text of all 450 pages against manpo's data
        def text(s):
            return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", "", s)).split())
        with open(os.path.join(APP_DIR, "tools", "askyi_source", "iching.json"), encoding="utf-8") as f:
            hexagrams = json.load(f)["hexagrams"]
        checked = 0
        for h in hexagrams:
            n = h["number"]
            head = (f"{h['name_zh']} {h['pinyin'][:1].upper()}{h['pinyin'][1:]} / {h['name']} "
                    f"above: {h['upper_trigram_zh']} {h['upper_trigram']} "
                    f"below: {h['lower_trigram_zh']} {h['lower_trigram']} ")
            want = {"0": h["judgment"]}
            for ln in h["lines"]:
                want[str(ln["position"])] = f"{ln['label']}. {ln['text']}"
            if h.get("all_lines"):
                want["all"] = f"{h['all_lines']['label']}. {h['all_lines']['text']}"
            for sec, body in want.items():
                path = os.path.join(BOOK, "en", "askyi", f"hex{n}", f"hex{n}_{sec}.html")
                with open(path, encoding="utf-8") as f:
                    self.assertEqual(text(f.read().split("<body>")[1]), head + body, path)
                checked += 1
        self.assertEqual(checked, 450)

    def test_every_name_is_in_the_heading_font(self):
        # 1.4.0: hexagram and trigram names are drawn wholly in ChillZhuoKai, in every tab (no fallback, no blanks)
        from PySide6.QtGui import QRawFont
        from PySide6.QtWidgets import QApplication
        self._app = QApplication.instance() or QApplication([])
        font = QRawFont(os.path.join(APP_DIR, "chillzhuokai_yijing.ttf"), 20)
        self.assertTrue(font.isValid())
        names = {}
        pages = glob.glob(os.path.join(BOOK, "en", "*", "hex*", "*.html"))
        pages += glob.glob(os.path.join(APP_DIR, "content", "**", "*.html"), recursive=True)
        for path in pages:
            with open(path, encoding="utf-8") as f:
                page = f.read()
            drawn = re.findall(r'class="han"[^>]*>([^<]+)<', page)
            drawn += re.findall(r'<p class="title">(.*?)</p>', page, re.S)
            if os.path.basename(path).startswith("opening"):
                drawn.append(page.split("<body>")[1])
            for han in drawn:
                for c in han:
                    if ord(c) > 0x2E80:
                        names.setdefault(c, path)
        self.assertGreater(len(names), 64)
        for c, path in names.items():
            glyph = font.glyphIndexesForString(c)[0]
            self.assertTrue(glyph and not font.pathForGlyph(glyph).isEmpty(), f"{c} in {path}")

    def test_heading_font_name_and_licence(self):
        # 1.4.0: the pages, the loaded font and the licence file agree
        from PySide6.QtGui import QFontDatabase
        from PySide6.QtWidgets import QApplication
        self._app = QApplication.instance() or QApplication([])
        fid = QFontDatabase.addApplicationFont(os.path.join(APP_DIR, "chillzhuokai_yijing.ttf"))
        self.assertEqual(QFontDatabase.applicationFontFamilies(fid), ["ChillZhuoKai"])
        with open(os.path.join(BOOK, "css", "reader.css"), encoding="utf-8") as f:
            self.assertIn("'ChillZhuoKai'", f.read())
        with open(os.path.join(APP_DIR, "licenses", "CHILLZHUOKAI-OFL.txt"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", text)
        self.assertIn("The Yuji Project Authors", text)

    def test_names_are_upright_in_every_tab(self):
        with open(os.path.join(BOOK, "css", "reader.css"), encoding="utf-8") as f:
            rule = re.search(r"^\.han\{(.*?)\}", f.read(), re.M | re.S).group(1)
        self.assertIn("font-weight:normal;font-style:normal;", rule)

    def test_askyi_credit_is_in_the_page(self):
        # 1.4.0: Export to PDF prints the page, so the credit is in it — on Ask Yi pages only
        self.assertEqual(re.sub(r"<[^>]+>", "", ASKYI_FOOTER).strip(), ASKYI_CREDIT)
        self.assertIn('href="https://askyi.app"', ASKYI_FOOTER)
        self.assertIn('href="https://creativecommons.org/licenses/by/4.0/"', ASKYI_FOOTER)
        for path in glob.glob(os.path.join(BOOK, "en", "*", "hex*", "*.html")):
            hid = int(re.search(r"hex(\d+)_", os.path.basename(path)).group(1))
            ours = os.sep + os.path.join("en", "askyi") + os.sep in path
            self.assertEqual(book_page_html(path, BOOK, hid).count(ASKYI_FOOTER), int(ours), path)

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
