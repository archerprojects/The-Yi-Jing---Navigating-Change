# -*- mode: python ; coding: utf-8 -*-
# ══════════════════════════════════════════════════════════════════════════════
# The YiJing (I Ching) — Navigating Change — PyInstaller spec for the AppImage
# Version 1.4.0 — Thursday 31 December 2026
# build_appimage.sh runs it. The file list comes from YiJingNavigatingChange.spec,
# so the AppImage and the Flatpak always hold the same app; only the packing
# differs: a folder instead of one self-extracting file, so it starts faster.
# ══════════════════════════════════════════════════════════════════════════════
import os

with open(os.path.join(SPECPATH, "YiJingNavigatingChange.spec"), encoding="utf-8") as f:
    shared, found, _ = f.read().partition("\nexe = EXE(")
assert found, "YiJingNavigatingChange.spec has changed: no 'exe = EXE(' line"
exec(shared)                                   # defines a (without libgbm) and pyz

# Libraries every desktop has, which must match its own graphics drivers and
# fonts: an older copy in the bundle can stop a newer system's drivers loading.
# From the AppImage project's exclude list.
HOST_LIBS = ("libstdc++.so", "libgcc_s.so", "libX11.so", "libX11-xcb.so", "libxcb.so.",
             "libxcb-dri2.so", "libxcb-dri3.so", "libdrm.so", "libwayland-client.so",
             "libasound.so", "libfontconfig.so", "libfreetype.so", "libharfbuzz.so",
             "libfribidi.so", "libexpat.so", "libz.so", "libcom_err.so", "libgpg-error.so",
             "libp11-kit.so")
a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).startswith(HOST_LIBS)]

exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="YiJingNavigatingChange",
          debug=False, strip=False, upx=False, console=True)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="YiJingNavigatingChange")
