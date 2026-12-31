#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
# The YiJing (I Ching) — Navigating Change — AppImage Build Script
# Script version 1.4.0 — Thursday 31 December 2026
# Run from the project directory, with the build environment's Python on PATH:
#   ./build_appimage.sh [output folder]     (default: ../site release)
# Needs two files from the AppImage project in <output folder>/tools/:
#   appimagetool-x86_64.AppImage   github.com/AppImage/appimagetool/releases
#   runtime-x86_64                 github.com/AppImage/type2-runtime/releases
# The version is read from yijing_main.py. build.sh (the Flatpak) is not affected.
# ══════════════════════════════════════════════════════════════════════════════
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

OUT="${1:-../site release}"
VERSION=$(grep -oP '^APP_VER\s*=\s*"\K[^"]+' yijing_main.py)
APP_ID=$(grep -oP '^APP_ID\s*=\s*"\K[^"]+' yijing_main.py)
NAME="YiJingNavigatingChange"
TOOL="$OUT/tools/appimagetool-x86_64.AppImage"
RUNTIME="$OUT/tools/runtime-x86_64"
TARGET="$OUT/${NAME}-${VERSION}-x86_64.AppImage"
WORK="build/appimage"
APPDIR="$WORK/AppDir"

MISSING=()
for c in pyinstaller python; do command -v "$c" >/dev/null || MISSING+=("command: $c"); done
for f in "$TOOL" "$RUNTIME" "$NAME.spec" "$NAME-appimage.spec" LICENSE icon_256.png; do
  [ -f "$f" ] || MISSING+=("file: $f")
done
if [ "${#MISSING[@]}" -gt 0 ]; then
  echo "Build stopped — missing:" >&2; printf '  %s\n' "${MISSING[@]}" >&2; exit 1
fi
echo "Building AppImage, version ${VERSION} (${APP_ID})"

# ── Step 1: the app as a folder ───────────────────────────────────────────────
rm -rf "$WORK"; mkdir -p "$WORK"
pyinstaller --noconfirm --distpath "$WORK/dist" --workpath "$WORK/work" "$NAME-appimage.spec"

# ── Step 2: AppDir ────────────────────────────────────────────────────────────
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib" \
         "$APPDIR/usr/share/licenses/$APP_ID" "$APPDIR/usr/share/doc/$APP_ID"
mv "$WORK/dist/$NAME" "$APPDIR/usr/lib/$NAME"
cp LICENSE licenses/* "$APPDIR/usr/share/licenses/$APP_ID/"
cp TRANSLATION_PACKS.md DISTILLATION.md "$APPDIR/usr/share/doc/$APP_ID/"
cp icon_256.png "$APPDIR/$APP_ID.png"
ln -s "$APP_ID.png" "$APPDIR/.DirIcon"

cat > "$APPDIR/$APP_ID.desktop" << DESK
[Desktop Entry]
Type=Application
Name=The YiJing (I Ching) — Navigating Change
GenericName=YiJing Oracle
Comment=Cast hexagrams and consult the Book of Changes
Exec=YiJingNavigatingChange
Icon=${APP_ID}
Categories=Education;Literature;
StartupWMClass=YiJingNavigatingChange
Terminal=false
X-AppImage-Version=${VERSION}
DESK

cat > "$APPDIR/AppRun" << 'RUN'
#!/bin/sh
# The YiJing — Navigating Change — AppImage launcher
HERE="$(dirname "$(readlink -f "$0")")"

# Qt's web engine, which draws the book pages, isolates them in a user namespace
# and will not start without one. Ubuntu 23.10 and later, and some other systems,
# refuse that to downloaded apps. Only there, run it without that extra layer; it
# shows only the pages packed in this app, and web links open in the browser.
restricted=0
[ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null)" = 1 ] && restricted=1
[ "$(cat /proc/sys/kernel/unprivileged_userns_clone 2>/dev/null)" = 0 ] && restricted=1
if command -v unshare >/dev/null 2>&1 && ! unshare --user --map-root-user true 2>/dev/null; then
  restricted=1
fi
if [ "$restricted" = 1 ]; then
  export QTWEBENGINE_DISABLE_SANDBOX=1
fi

export YIJING_HOST_PATH="$PATH"
export PATH="$HERE/usr/bin:$PATH"              # for the xdg-open wrapper
exec "$HERE/usr/lib/YiJingNavigatingChange/YiJingNavigatingChange" "$@"
RUN

cat > "$APPDIR/usr/bin/xdg-open" << 'XDG'
#!/bin/sh
# Opens links with the system's own xdg-open and libraries, not the app's.
if [ -n "${LD_LIBRARY_PATH_ORIG:-}" ]; then
  export LD_LIBRARY_PATH="$LD_LIBRARY_PATH_ORIG"
else
  unset LD_LIBRARY_PATH
fi
export PATH="$YIJING_HOST_PATH"
unset QT_PLUGIN_PATH QML2_IMPORT_PATH QTWEBENGINE_DISABLE_SANDBOX YIJING_HOST_PATH LD_LIBRARY_PATH_ORIG
exec xdg-open "$@"
XDG
chmod 755 "$APPDIR/AppRun" "$APPDIR/usr/bin/xdg-open"

# ── Step 3: one file ──────────────────────────────────────────────────────────
PART="$WORK/$NAME.AppImage"
ARCH=x86_64 VERSION="$VERSION" "$TOOL" --no-appstream --runtime-file "$RUNTIME" "$APPDIR" "$PART"
chmod 755 "$PART"
mv -f "$PART" "$TARGET"
echo "AppImage: $TARGET (version $VERSION)"
