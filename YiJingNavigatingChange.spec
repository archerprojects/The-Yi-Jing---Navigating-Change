# -*- mode: python ; coding: utf-8 -*-
# ══════════════════════════════════════════════════════════════════════════════
# The YiJing (I Ching) — Navigating Change — PyInstaller spec
# Version 1.4.0 — Thursday 31 December 2026
# build.sh step 1 runs: pyinstaller --noconfirm YiJingNavigatingChange.spec
# Same options build.sh used to pass on the command line, plus one exclusion:
# libgbm.so.1 is NOT packed. Inside the Flatpak, a copy taken from the build host
# looks for its driver in the host's /usr/lib/x86_64-linux-gnu/gbm/, which the
# sandbox does not have, so QtWebEngine cannot put pages on screen (blank pages;
# log: "MESA-LOADER: failed to open dri", "Compositor returned null texture").
# The runtime's own libgbm (GL extension) matches its drivers and is used instead.
# ══════════════════════════════════════════════════════════════════════════════
import os

# Host libraries that must come from the Flatpak runtime, never from the bundle
RUNTIME_ONLY = ("libgbm.so",)

a = Analysis(
    ['yijing_main.py'],
    pathex=[],
    binaries=[],
    datas=[('book', 'book'), ('content', 'content'), ('opening_image.png', '.'), ('ukai_yijing.ttf', '.'), ('chillzhuokai_yijing.ttf', '.'), ('coin_images.py', '.'), ('dice_animation.py', '.'), ('dice.py', '.'), ('icon_64.png', '.'), ('icon_128.png', '.'), ('icon_256.png', '.')],
    hiddenimports=['weighting', 'PySide6.QtPrintSupport', 'PySide6.QtWebEngineWidgets', 'PySide6.QtWebEngineCore', 'PySide6.QtWebChannel'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).startswith(RUNTIME_ONLY)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='YiJingNavigatingChange',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
