#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
# The YiJing (I Ching) — Navigating Change — Flatpak Build Script
# Script version 1.2.0 — Wednesday 23 December 2026
# Run from build directory:
#   ./build.sh            build the .flatpak bundle only (default — repo-safe)
#   ./build.sh --install  build, then install to the user Flatpak
#   ./build.sh --run      build, install, then launch (the old dev loop)
# Version is read automatically from yijing_main.py — do not edit here.
# ══════════════════════════════════════════════════════════════════════════════

set -e

# ── Options ───────────────────────────────────────────────────────────────────
INSTALL=0
RUN=0
for arg in "$@"; do
  case "$arg" in
    --install) INSTALL=1 ;;
    --run)     INSTALL=1; RUN=1 ;;
    -h|--help)
      echo "Usage: ./build.sh [--install] [--run]"
      echo "  (no flag)   build the .flatpak bundle only"
      echo "  --install   build, then install to the user Flatpak"
      echo "  --run       build, install, then launch"
      exit 0 ;;
    *) echo "Unknown option: $arg"; echo "Usage: ./build.sh [--install] [--run]"; exit 1 ;;
  esac
done

# ── Read identity from source ─────────────────────────────────────────────────
VERSION=$(grep 'APP_VER' yijing_main.py | head -1 | grep -oP '"\K[^"]+')
APP_ID=$(grep 'APP_ID' yijing_main.py | head -1 | grep -oP '"\K[^"]+')
RELEASE_DATE=$(grep -oP '^APP_DATE\s*=\s*"\K[^"]+' yijing_main.py | head -1)
BUNDLE="YiJingNavigatingChange-${VERSION}-x86_64.flatpak"
WORKDIR="yijing_fp"
REPO="yijing_repo"

echo "Building version ${VERSION} (${APP_ID})"

# ── Step 0: Preflight — every tool and file the build needs, before anything changes
MISSING=()
for tool in pyinstaller python flatpak appstreamcli; do
  command -v "$tool" >/dev/null 2>&1 || MISSING+=("command: $tool")
done
if command -v python >/dev/null 2>&1; then
  python -c "import PySide6.QtWebEngineWidgets, PySide6.QtSvg" 2>/dev/null \
    || MISSING+=("Python packages: PySide6 with QtWebEngine (pip install -r requirements.txt)")
fi
for f in yijing_main.py hexdata.py journal.py cast.py weighting.py widgets.py hexfig.py wheel.py \
         yarrow_animation.py coin_images.py opening_image.png YiJingNavigatingChange.spec ukai_yijing.ttf aoyagi_yijing.ttf \
         icon_64.png icon_128.png icon_256.png LICENSE TRANSLATION_PACKS.md DISTILLATION.md book/css/reader.css book/css/rendering.css \
         content/about.html content/help.html \
         licenses/README.md licenses/LGPL-3.0.txt licenses/ARPHIC-PUBLIC-LICENSE.txt licenses/UKAI-SUBSET.md \
         fonts/simo_docs/usage_terms_ja.txt fonts/simo_docs/font_notes_ja.pdf fonts/simo_docs/font_notes_ja.doc; do
  [ -f "$f" ] || MISSING+=("file: $f")
done
for d in book/en/master book/en/wilhelm book/en/legge book/en/hatcher book/en/zhongwen book/en/wings content content/sources; do
  [ -d "$d" ] || MISSING+=("folder: $d")
done
if ! flatpak info org.freedesktop.Platform//26.08 >/dev/null 2>&1; then
  MISSING+=("Flatpak runtime org.freedesktop.Platform//26.08 (the bundle runs on it; its glibc is checked below)")
fi
if [ -z "$VERSION" ] || [ -z "$APP_ID" ]; then
  MISSING+=("APP_VER / APP_ID in yijing_main.py")
fi
if ! [[ "$RELEASE_DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || ! date -d "$RELEASE_DATE" >/dev/null 2>&1; then
  MISSING+=("APP_DATE in yijing_main.py as a real date, YYYY-MM-DD (now: '${RELEASE_DATE}')")
fi
if [ "${#MISSING[@]}" -gt 0 ]; then
  echo "Build stopped — missing:" >&2
  printf '  %s\n' "${MISSING[@]}" >&2
  exit 1
fi

# glibc rule: PyInstaller runs on this host and links against its glibc, so the
# host's glibc must be no newer than the runtime's, or the bundle will not start.
HOST_GLIBC=$(ldd --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+$')
RT_GLIBC=$(flatpak run --command=ldd org.freedesktop.Platform//26.08 --version 2>/dev/null \
           | head -1 | grep -oE '[0-9]+\.[0-9]+$')
if [ -z "$HOST_GLIBC" ] || [ -z "$RT_GLIBC" ]; then
  echo "Build stopped — could not read the glibc version (host: ${HOST_GLIBC:-?}, runtime 26.08: ${RT_GLIBC:-?})" >&2
  exit 1
fi
if [ "$(printf '%s\n%s\n' "$HOST_GLIBC" "$RT_GLIBC" | sort -V | tail -1)" != "$RT_GLIBC" ]; then
  echo "Build stopped — this host's glibc ${HOST_GLIBC} is newer than runtime 26.08's glibc ${RT_GLIBC}." >&2
  echo "  A bundle built here would not start on the runtime. Build on an older host, or move to a newer runtime." >&2
  exit 1
fi
echo "glibc: host ${HOST_GLIBC}, runtime 26.08 ${RT_GLIBC} — OK"

# ── Step 1: PyInstaller ───────────────────────────────────────────────────────
# Options and the runtime-only library exclusion (libgbm) live in the spec
pyinstaller --noconfirm YiJingNavigatingChange.spec

# ── Step 2: Flatpak structure ─────────────────────────────────────────────────
rm -rf "$WORKDIR" "$REPO"

# Desktop file, icons and metainfo live in files/share (where the AppStream
# compose step reads them) and are copied to export/share (what the desktop sees).
SHARE="$WORKDIR/files/share"
mkdir -p "$WORKDIR/files/bin" \
         "$SHARE/applications" \
         "$SHARE/icons/hicolor/256x256/apps" \
         "$SHARE/icons/hicolor/128x128/apps" \
         "$SHARE/icons/hicolor/64x64/apps" \
         "$SHARE/metainfo" \
         "$SHARE/licenses/${APP_ID}/simo_docs" \
         "$SHARE/doc/${APP_ID}"

cp dist/YiJingNavigatingChange "$WORKDIR/files/bin/"
chmod +x "$WORKDIR/files/bin/YiJingNavigatingChange"

# Licence texts and notices: the app's own, third-party ones, and the SIMO font documents
cp LICENSE licenses/* "$SHARE/licenses/${APP_ID}/"
cp fonts/simo_docs/* "$SHARE/licenses/${APP_ID}/simo_docs/"

# The translation pack directive (the pack tools stay in the source: tools/), and the distillation rules
cp TRANSLATION_PACKS.md DISTILLATION.md "$SHARE/doc/${APP_ID}/"

cp icon_256.png "$SHARE/icons/hicolor/256x256/apps/${APP_ID}.png"
cp icon_128.png "$SHARE/icons/hicolor/128x128/apps/${APP_ID}.png"
cp icon_64.png  "$SHARE/icons/hicolor/64x64/apps/${APP_ID}.png"

cat > "$SHARE/applications/${APP_ID}.desktop" << DESK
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
DESK

cat > "$SHARE/metainfo/${APP_ID}.metainfo.xml" << META
<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>${APP_ID}</id>
  <name>The YiJing (I Ching) — Navigating Change</name>
  <summary>Cast hexagrams and consult the Book of Changes</summary>
  <launchable type="desktop-id">${APP_ID}.desktop</launchable>
  <developer id="io.archerprojects"><name>archerprojects</name></developer>
  <url type="homepage">https://github.com/archerprojects/The-Yi-Jing---Navigating-Change</url>
  <content_rating type="oars-1.1"/>
  <metadata_license>MIT</metadata_license>
  <project_license>GPL-3.0-or-later</project_license>
  <description>
    <p>Cast hexagrams by coin or yarrow and read across five sources —
    Wilhelm, Legge, Hatcher, the Chinese text, and the Ten Wings — with a
    reading journal, study wheel, commentaries, and history. Python/PySide6.</p>
    <p>Its own book, Navigating Change, distills the intent of all 64 hexagrams
    from the classical commentaries into present-day language, with a
    Commentary that cites every source. It opens first in every reading.</p>
  </description>
  <releases><release version="${VERSION}" date="${RELEASE_DATE}"/></releases>
</component>
META

# AppStream catalogue (what software centres read) into files/share/app-info
appstreamcli compose --prefix=/ --origin="${APP_ID}" --components="${APP_ID}" \
    --result-root="$WORKDIR/files" \
    --data-dir="$SHARE/app-info/xmls" \
    --icons-dir="$SHARE/app-info/icons/flatpak" \
    "$WORKDIR/files"

mkdir -p "$WORKDIR/export/share"
cp -r "$SHARE/applications" "$SHARE/icons" "$SHARE/metainfo" "$WORKDIR/export/share/"

cat > "$WORKDIR/metadata" << META
[Application]
name=${APP_ID}
runtime=org.freedesktop.Platform/x86_64/26.08
sdk=org.freedesktop.Sdk/x86_64/26.08
command=YiJingNavigatingChange

[Context]
shared=ipc;
sockets=wayland;fallback-x11;
devices=dri;
filesystems=xdg-data/yijing:create;~/.local/share/yijing;
META

# ── Step 3: Export and bundle ─────────────────────────────────────────────────
flatpak build-export --arch=x86_64 "$REPO" "$WORKDIR" stable
flatpak build-update-repo "$REPO"

flatpak build-bundle --arch=x86_64 \
    --runtime-repo=https://flathub.org/repo/flathub.flatpakrepo \
    "$REPO" \
    "${BUNDLE}" \
    "$APP_ID" stable

echo "Bundle: ${BUNDLE} (version ${VERSION})"

# ── Step 4: Install and run (only with --install / --run) ─────────────────────
if [ "$INSTALL" -eq 1 ]; then
  # developer test install, per-user (project rule); users install system-wide (README).
  # Remove it after testing: flatpak uninstall --user io.archerprojects.YiJingNavigatingChange
  flatpak install --user --noninteractive --reinstall "${BUNDLE}"
  echo "Installed ${APP_ID}"
  if [ "$RUN" -eq 1 ]; then
    flatpak run "$APP_ID"
  fi
fi
