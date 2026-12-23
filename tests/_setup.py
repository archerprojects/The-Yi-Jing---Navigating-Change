"""
The YiJing — Navigating Change
tests/_setup.py — Shared test setup

Version 1.2.0 — Wednesday 23 December 2026
GNU GPL v3

Puts the app folder on the import path and runs Qt off-screen. Tests that touch
data files point HOME at a fresh temporary folder, so a real journal is never read
or written.
"""

import os, sys, tempfile

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")
sys.dont_write_bytecode = True


class ScratchHome:
    """Context for a test: HOME is a new empty folder, restored afterwards."""

    def __enter__(self):
        self._old = {k: os.environ.get(k) for k in ("HOME", "XDG_DATA_HOME", "HOST_XDG_DATA_HOME")}
        self._dir = tempfile.TemporaryDirectory(prefix="yijing-test-")
        os.environ["HOME"] = self._dir.name
        os.environ.pop("XDG_DATA_HOME", None)          # data goes to the scratch HOME, never a real folder
        os.environ.pop("HOST_XDG_DATA_HOME", None)
        return self._dir.name

    def __exit__(self, *exc):
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._dir.cleanup()
        return False
