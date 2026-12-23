"""
The YiJing — Navigating Change
tests/test_build.py — The build packs no host library the Flatpak runtime must supply (libgbm);
the publish mirror can read .gitignore; the build checks for our rendering

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3
"""

import ast, os, re, unittest
from _setup import APP_DIR

SPEC = os.path.join(APP_DIR, "YiJingNavigatingChange.spec")


class TestBuild(unittest.TestCase):
    def test_build_uses_the_spec(self):
        with open(os.path.join(APP_DIR, "build.sh"), encoding="utf-8") as f:
            sh = f.read()
        self.assertIn("pyinstaller --noconfirm YiJingNavigatingChange.spec", sh)
        self.assertNotIn("--onefile", sh)          # options live in the spec only

    def test_spec_drops_libgbm(self):
        with open(SPEC, encoding="utf-8") as f:
            spec = f.read()
        m = re.search(r"^RUNTIME_ONLY\s*=\s*(\(.*\))\s*$", spec, re.M)
        self.assertIsNotNone(m)
        self.assertIn("libgbm.so", ast.literal_eval(m.group(1)))
        self.assertRegex(spec, r"a\.binaries\s*=\s*\[b for b in a\.binaries if not "
                               r"os\.path\.basename\(b\[0\]\)\.startswith\(RUNTIME_ONLY\)\]")
        # the filter runs before the binaries are handed to EXE
        self.assertLess(spec.index("a.binaries = ["), spec.index("exe = EXE("))

    def test_gitignore_has_no_negation(self):
        """The publish mirror (rsync --filter=':- .gitignore') can't honour git's "!" re-include,
        so a file kept that way would be left out of clean code."""
        with open(os.path.join(APP_DIR, ".gitignore"), encoding="utf-8") as f:
            neg = [ln for ln in f.read().splitlines() if ln.lstrip().startswith("!")]
        self.assertEqual(neg, [])
        with open(os.path.join(APP_DIR, ".gitignore"), encoding="utf-8") as f:
            self.assertNotRegex(f.read(), r"(?m)^\s*\*\.spec\s*$")   # the spec is source


class TestBuildFiles(unittest.TestCase):
    def test_preflight_checks_the_rendering(self):
        # 1.1.4: the build stops if our rendering's pages, styles or source pages are missing
        with open(os.path.join(APP_DIR, "build.sh"), encoding="utf-8") as f:
            sh = f.read()
        self.assertIn("book/css/rendering.css", sh)
        self.assertRegex(sh, r"for d in book/en/master .* content/sources; do")
        with open(SPEC, encoding="utf-8") as f:
            self.assertIn("('book', 'book'), ('content', 'content')", f.read())   # bundled whole

    def test_distillation_rules_ship(self):
        # 1.2.0: DISTILLATION.md is checked for and installed in share/doc beside TRANSLATION_PACKS.md
        with open(os.path.join(APP_DIR, "build.sh"), encoding="utf-8") as f:
            sh = f.read()
        self.assertIn("TRANSLATION_PACKS.md DISTILLATION.md book/css/reader.css", sh)
        self.assertIn('cp TRANSLATION_PACKS.md DISTILLATION.md "$SHARE/doc/${APP_ID}/"', sh)
        with open(os.path.join(APP_DIR, "DISTILLATION.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("## 2. The voice", text)
        for name in ("README.md", "TRANSLATION_PACKS.md"):
            with open(os.path.join(APP_DIR, name), encoding="utf-8") as f:
                self.assertIn("(DISTILLATION.md)", f.read())


if __name__ == "__main__":
    unittest.main()
