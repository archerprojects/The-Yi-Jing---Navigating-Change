"""
The YiJing — Navigating Change
tests/test_pack_tools.py — the translation pack tools (tools/pack_start.py, tools/pack_check.py)

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3
"""

import json, os, re, shutil, subprocess, sys, tempfile, unittest, zipfile
from _setup import APP_DIR

TOOLS = os.path.join(APP_DIR, "tools")
sys.path.insert(0, TOOLS)
import pack_check as pc      # noqa: E402
import pack_start as ps      # noqa: E402

QUOTE = re.compile(r"(「[^」]*」)")


def fake_translate(text):
    """Stand-in for a translator: every text with Latin letters is changed; Chinese, citation
    letters and 「」 quotations are left as they are."""
    def seg(s):
        if not re.search(r"[A-Za-z⟦]", s) or re.fullmatch(r"\s*\[[A-L]\]\s*", s):
            return s
        lead, core, trail = re.match(r"(\s*)(.*?)(\s*)$", s, re.S).groups()
        return lead + "ES " + core.replace(pc.MARKER, "texto").swapcase() + trail
    def node(m):
        return ">" + "".join(seg(p) if not QUOTE.fullmatch(p) else p
                             for p in QUOTE.split(m.group(1))) + "<"
    return re.sub(r">([^<]+)<", node, text)


class TestPackTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.fresh = os.path.join(cls.tmp, "fresh")
        cls.pages, cls.slots = ps.start("es", cls.fresh)
        cls.good = os.path.join(cls.tmp, "good")
        shutil.copytree(cls.fresh, cls.good)
        for d, _, files in os.walk(cls.good):
            for f in files:
                if f.endswith(".html"):
                    p = os.path.join(d, f)
                    with open(p, encoding="utf-8") as h: t = h.read()
                    with open(p, "w", encoding="utf-8") as h: h.write(fake_translate(t))
        man_path = os.path.join(cls.good, "pack.json")
        with open(man_path, encoding="utf-8") as f: man = json.load(f)
        man["name"] = "Navegando el cambio"
        man["author"] = "Ana Prueba"
        man["notice"] = man["notice"].replace("FILL IN: your name", "Ana Prueba")
        with open(man_path, "w", encoding="utf-8") as f: json.dump(man, f, ensure_ascii=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def variant(self, change):
        d = tempfile.mkdtemp(dir=self.tmp)
        shutil.copytree(self.good, d, dirs_exist_ok=True)
        change(d)
        return pc.check_pack(d)

    def edit(self, folder, rel, fn):
        p = os.path.join(folder, *rel.split("/"))
        with open(p, encoding="utf-8") as f: t = f.read()
        t2 = fn(t)
        self.assertNotEqual(t, t2, "the test's own edit did nothing")
        with open(p, "w", encoding="utf-8") as f: f.write(t2)

    def assertRefused(self, errors, pattern):
        self.assertTrue(any(re.search(pattern, e) for e in errors),
                        f"no error matching {pattern!r} in {errors[:5]}")

    # ── the starter ──
    def test_starter_has_every_page_and_slot(self):
        self.assertEqual(self.pages, 450)
        self.assertEqual(self.slots, 900)
        with open(os.path.join(self.fresh, "hex5", "hex5_2.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("需于沙，小有言，终吉。", page)
        self.assertNotIn("Waiting on the sand. There is a little talk.", page)   # no English to work from
        self.assertIn(pc.MARKER, page)
        self.assertIn("The difficulty is closer", page)                          # Reading kept to translate
        self.assertIn('data-src="B" data-loc="5.2 注"', page)                    # citations kept

    def test_starter_refuses_bad_language_and_used_folder(self):
        with self.assertRaises(ValueError): ps.start("Spanish", os.path.join(self.tmp, "x"))
        with self.assertRaises(ValueError): ps.start("es", self.fresh)

    def test_fresh_starter_is_refused(self):
        errors, _, _ = pc.check_pack(self.fresh)
        self.assertRefused(errors, r"empty slot is still there")
        self.assertRefused(errors, r"still in English")
        self.assertRefused(errors, r"FILL IN")

    # ── a translated pack ──
    def test_translated_pack_passes_and_zips(self):
        errors, warnings, man = pc.check_pack(self.good)
        self.assertEqual(errors, [])
        out = tempfile.mkdtemp(dir=self.tmp)
        path = pc.write_zip(self.good, man, out)
        self.assertEqual(os.path.basename(path), "navigating-change-es-0.1.0.zip")
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
        self.assertEqual(len(names), 451)
        with zipfile.ZipFile(path) as z:
            self.assertIn("author: Ana Prueba", z.comment.decode("utf-8"))
        self.assertTrue(all(n.startswith("navigating-change-es/") and ".." not in n for n in names))

    def test_command_line(self):
        out = tempfile.mkdtemp(dir=self.tmp)
        r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "pack_check.py"),
                            self.good, "--zip", "--out", out], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-500:])
        self.assertIn("The pack passes.", r.stdout)
        self.assertIn("Author: Ana Prueba — declares: The Image, Oracle", r.stdout)
        r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "pack_check.py"),
                            self.fresh, "--zip", "--out", out], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(os.listdir(out), ["navigating-change-es-0.1.0.zip"])   # no zip for a bad pack

    # ── what must be refused ──
    def test_changed_chinese(self):
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex5/hex5_2.html",
                                                        lambda t: t.replace("需于沙，小有言", "需于水，小有言")))
        self.assertRefused(errors, r"hex5/hex5_2.html: Oracle: Chinese changed")

    def test_changed_quotation(self):
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex5/hex5_2.html",
                                                        lambda t: t.replace("「沙是水傍之地", "「沙是水之地", 1)))
        self.assertRefused(errors, r"Commentary: a Chinese quotation")

    def test_dropped_citation(self):
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex5/hex5_2.html",
            lambda t: re.sub(r'<a class="src"[^>]*data-src="C"[^>]*>\[C\]</a>', "", t, count=1)))
        self.assertRefused(errors, r"hex5/hex5_2.html: .*markup differs")

    def test_changed_locator(self):
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex5/hex5_2.html",
                                                        lambda t: t.replace('data-loc="5.2 注"', 'data-loc="5.3 注"', 1)))
        self.assertRefused(errors, r"citation: data-loc changed")

    def test_script(self):
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex1/hex1_0.html",
                                                        lambda t: t.replace("<body>", "<body><script>x()</script>", 1)))
        self.assertRefused(errors, r"hex1/hex1_0.html: file: forbidden element")

    def test_remote_link(self):
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex5/hex5_2.html",
                                                        lambda t: t.replace('href="../hex63/hex63_0.html"',
                                                                            'href="https://example.org/"', 1)))
        self.assertRefused(errors, r"outside address")

    def test_leftover_english(self):
        english = ("The difficulty is closer, and people begin to talk: criticism, blame, gossip. "
                   "Do not answer it. Remain composed and generous; it is minor, and it passes, "
                   "like a film of water on the sand.")   # 1.2.0: the 5.2 Reading of the distillation
        errors, _, _ = self.variant(lambda d: self.edit(d, "hex5/hex5_2.html",
                                                        lambda t: t.replace(fake_translate(">" + english + "<")[1:-1], english)))
        self.assertRefused(errors, r"hex5/hex5_2.html: Reading: still in English")

    def test_missing_page_and_stray_file(self):
        def change(d):
            os.remove(os.path.join(d, "hex64", "hex64_6.html"))
            with open(os.path.join(d, "notes.txt"), "w") as f: f.write("x")
        errors, _, _ = self.variant(change)
        self.assertRefused(errors, r"hex64/hex64_6.html: page missing")
        self.assertRefused(errors, r"notes.txt: not part of a pack")

    def test_not_utf8(self):
        def change(d):
            with open(os.path.join(d, "hex2", "hex2_1.html"), "ab") as f: f.write(b"\xff")
        errors, _, _ = self.variant(change)
        self.assertRefused(errors, r"hex2/hex2_1.html: file: not UTF-8")

    def test_starter_takes_the_author(self):
        d = os.path.join(self.tmp, "named")
        ps.start("pt-BR", d, author="Ana Prueba")
        with open(os.path.join(d, "pack.json"), encoding="utf-8") as f: man = json.load(f)
        self.assertEqual(man["author"], "Ana Prueba")
        self.assertIn("by Ana Prueba,", man["notice"])
        self.assertNotIn("translators", man)
        shutil.rmtree(d)

    def set_manifest(self, **fields):
        def change(d):
            p = os.path.join(d, "pack.json")
            with open(p, encoding="utf-8") as f: man = json.load(f)
            for k, v in fields.items():
                if v is None: del man[k]
                else: man[k] = v
            with open(p, "w", encoding="utf-8") as f: json.dump(man, f, ensure_ascii=False)
        return self.variant(change)[0]

    def test_author_missing(self):
        self.assertRefused(self.set_manifest(author=None), r"field missing: author")

    def test_author_list_or_empty(self):
        self.assertRefused(self.set_manifest(author=["Ana", "Luis"]), r"author must be text")
        self.assertRefused(self.set_manifest(author="  "), r"author must be text")

    def test_author_not_in_notice(self):
        self.assertRefused(self.set_manifest(author="Luis Otro"), r"notice must name the author")

    def test_old_translators_field(self):
        self.assertRefused(self.set_manifest(translators=["Ana"]), r"unknown field: translators")

    def test_bad_manifest(self):
        def change(d):
            p = os.path.join(d, "pack.json")
            with open(p, encoding="utf-8") as f: man = json.load(f)
            man["license"] = "MIT"; man["declaration"] = "translated"; man["extra"] = 1
            del man["date"]
            with open(p, "w", encoding="utf-8") as f: json.dump(man, f)
        errors, _, _ = self.variant(change)
        for pat in (r"license must be GPL-3.0-or-later", r"declaration must be", r"unknown field: extra",
                    r"field missing: date"):
            self.assertRefused(errors, pat)


if __name__ == "__main__":
    unittest.main()
