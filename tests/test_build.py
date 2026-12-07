"""
The YiJing — Navigating Change
tests/test_build.py — The build packs no host library the Flatpak runtime must supply (libgbm)

Version 1.1.2 — Tuesday 8 December 2026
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


if __name__ == "__main__":
    unittest.main()
