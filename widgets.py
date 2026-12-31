"""
The YiJing — Navigating Change
widgets.py — Shared widget classes and the book-page loader

Imported by both yijing_main.py and journal.py.
No circular dependencies.

Version 1.4.0 — Thursday 31 December 2026
GNU GPL v3
"""

import os, re, sys, html as _html

from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineSettings, QWebEngineNavigationRequest
from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices


# ── Reader-tab purpose lines (shown at the top of each translation tab) ───────
DESCRIPTIONS = {
    "master":   "Intent-driven: the dated historical frames cleared away, "
                "delivering each hexagram's meaning for your situation.",
    "askyi":    "A faithful modern literal translation \u2014 the original "
                "imagery, metaphors, names and settings kept intact.",
    "wilhelm":  "The classical poetic and philosophical rendering, in the "
                "received interpretive tradition.",
    "legge":    "The Victorian scholarly translation, with its historical "
                "names and commentary apparatus.",
    "hatcher":  "A spare, word-by-word literal reading, close to the Chinese "
                "line by line.",
    "zhongwen": "The original Chinese: the Zhouyi judgments and line texts.",
    "wings":    "The Ten Wings: the classical appendices and commentaries, "
                "in Chinese with Legge's translation.",
}

# Attribution shown with the Ask Yi layer (CC BY 4.0 requires a visible credit).
ASKYI_CREDIT = "The Ask Yi I Ching, translated by manpo (askyi.app), CC BY 4.0"

# The same credit inside the page, so Export to PDF carries it; the links open in the user's browser.
ASKYI_FOOTER = (
    '<p class="askyi-credit" style="font-size:0.75em;color:#777777;margin-top:2.5em;">'
    'The Ask Yi I Ching, translated by manpo '
    '(<a href="https://askyi.app">askyi.app</a>), '
    '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p>\n')


def tab_caption_html(author):
    """Rich-text purpose caption for a reader tab; Ask Yi also shows its credit."""
    purpose = DESCRIPTIONS.get(author, "")
    if not purpose:
        return ""
    out = f"<span style='font-size:12px;color:#555555;'>{_html.escape(purpose)}</span>"
    if author == "askyi":
        out += ("<br><span style='font-size:11px;color:#777777;'>"
                f"{_html.escape(ASKYI_CREDIT)}</span>")
    return out


def keep_window(owner, win):
    """Hold a parentless top-level window until it closes, then free it.
    Without a reference Python can collect the window and Qt destroys it;
    a parent would keep it alive but pin it above its owner on Linux WMs."""
    win.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    held = owner.__dict__.setdefault("_held_windows", set())
    held.add(win)
    win.destroyed.connect(lambda *_: held.discard(win))


# ══════════════════════════════════════════════════════════════════════════════
# BOOK PAGES — one loader for every reader (main reader, study view, journal)
# ══════════════════════════════════════════════════════════════════════════════
_CSS_CACHE = {}

def _reader_css(book_dir, name="reader.css"):
    """book/css/<name> (reader.css; rendering.css for the master rendering), read once.
    If it is missing the pages still show, unstyled, and the reason is printed."""
    path = os.path.join(book_dir, "css", name)
    if path not in _CSS_CACHE:
        try:
            with open(path, encoding="utf-8") as f:
                _CSS_CACHE[path] = f.read()
        except (OSError, UnicodeDecodeError) as e:
            print(f"Warning: reader stylesheet not loaded ({path}): {e}", file=sys.stderr)
            _CSS_CACHE[path] = ""
    return _CSS_CACHE[path]

def _error_page(message, path):
    return (f"<p style='color:#a00000'>{_html.escape(message)}<br>"
            f"<small>{_html.escape(path)}</small></p>")

def book_page_html(path, book_dir, hex_id=None):
    """A book page ready for setHtml: the legacy <LINK> tags stripped, reader.css
    injected (and rendering.css on the master rendering's pages), and the hexagram figure added to the title of an overview page
    (hex<N>_0.html; on the master rendering, every page) when hex_id is N. Pages are read as strict UTF-8: a damaged
    page shows an error naming it instead of quietly changed text.
    Ask Yi pages get their CC BY 4.0 credit as a footer."""
    if not os.path.exists(path):
        return _error_page("Page not found:", path)
    try:
        with open(path, encoding="utf-8") as f:
            page = f.read()
    except UnicodeDecodeError as e:
        return _error_page(f"This page is damaged (not valid UTF-8 at byte {e.start}) "
                           "and cannot be shown:", path)
    except OSError as e:
        return _error_page(f"This page could not be read: {e.strerror}", path)
    page = re.sub(r'<LINK[^>]*>', '', page, flags=re.IGNORECASE)
    css = _reader_css(book_dir)
    master = os.path.normpath(path).startswith(
        os.path.normpath(os.path.join(book_dir, "en", "master")) + os.sep)
    if master:                                              # the master rendering's own styles
        css += _reader_css(book_dir, "rendering.css")
    page = page.replace("</head>", f"<style>{css}</style></head>", 1)
    if os.path.normpath(path).startswith(
            os.path.normpath(os.path.join(book_dir, "en", "askyi")) + os.sep):
        page = page.replace("</body>", ASKYI_FOOTER + "</body>", 1)   # CC BY 4.0 credit
    name = os.path.basename(path)
    if hex_id is not None and (name == f"hex{hex_id}_0.html"
                               or (master and name.startswith(f"hex{hex_id}_"))):   # ours: every page
        if master:
            from hexheader import insert_header
            return insert_header(page, hex_id)
        from hexfig import inject_hex_figure
        page = inject_hex_figure(page, hex_id, size=28)
    return page


# ══════════════════════════════════════════════════════════════════════════════
# ZOOM-ENABLED WEB VIEW
# QWebEngineView — setZoomFactor scales entire page including all CSS font sizes
# Ctrl+wheel zoom works correctly on body text, headings, and paragraph classes
# ══════════════════════════════════════════════════════════════════════════════

_EXTERNAL = ("http", "https", "mailto")


class ZoomView(QWebEngineView):
    """WebEngine browser with Ctrl+wheel zoom.
    setZoomFactor() scales the entire rendered page uniformly.
    Web and mail links open in the user's own browser / mail app (through the
    desktop portal inside the Flatpak); in-app links navigate as usual.
    Other navigationRequested handlers must not accept() what they don't own —
    accepting is the default, and an explicit accept() would undo the reject here."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.page().navigationRequested.connect(self._external_links)
        self._zoom = 1.0
        s = self.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, False)
        s.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)

    def _external_links(self, request):
        url = request.url()
        if (url.scheme() in _EXTERNAL and request.navigationType() ==
                QWebEngineNavigationRequest.NavigationType.LinkClickedNavigation):
            request.reject()
            QDesktopServices.openUrl(url)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self._zoom = min(self._zoom + 0.1, 3.0)
            else:
                self._zoom = max(self._zoom - 0.1, 0.5)
            self.setZoomFactor(self._zoom)
            event.accept()
        else:
            super().wheelEvent(event)
