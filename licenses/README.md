# The YiJing — Navigating Change: Third-party licences

**Version 1.2.0 — Wednesday 23 December 2026**

This folder holds the licence texts and notices for the parts of the app that come
from others. `build.sh` copies it into the Flatpak at
`/app/share/licenses/io.archerprojects.YiJingNavigatingChange/`, together with the
app's own `LICENSE` and the Aoyagi Reisho SIMO documents from `fonts/simo_docs/`.

The licence texts are copied word for word, so they carry no version stamp of
their own. Their sources are given below.

| Part | Copyright | Licence | Text in the Flatpak |
|---|---|---|---|
| The YiJing — Navigating Change | rjv (archerprojects), 2026 | GPL-3.0-or-later | `LICENSE` |
| Qt 6 and Qt for Python (PySide6 6.12.0, shiboken6 6.12.0), built into the program | The Qt Company and contributors | LGPL-3.0-only, GPL-2.0-only or GPL-3.0-only (the packages' own metadata) | `LGPL-3.0.txt`, `LICENSE` (GPL-3.0) |
| Coin animation frames (`coin_images.py`) from pyChing | © 1999–2006 Stephen M. Gava | GPL-2.0-or-later, used here under GPL-3.0 | `LICENSE` |
| iching-0.2, the program this app was ported from | © 2002 Jean Pierre Charalambos | GPL-2.0-or-later, used here under GPL-3.0 | `LICENSE` |
| AR PL UKai CN font, subset (`ukai_yijing.ttf`) | © 1994–1999 Arphic Technology Co., Ltd.; modifications © 2003–2007 Arne Goetje | Arphic Public License | `ARPHIC-PUBLIC-LICENSE.txt`, `UKAI-SUBSET.md` |
| 青柳隷書しも Aoyagi Reisho SIMO font, subset (`aoyagi_yijing.ttf`) | 青柳衡山 (Aoyagi Kōzan); digitised by SIMO | The author's terms, in Japanese | `simo_docs/usage_terms_ja.txt` (Shift-JIS, CP932), `simo_docs/font_notes_ja.pdf`, `simo_docs/font_notes_ja.doc` |

## Sources of the texts

- `LICENSE`: the GNU General Public License, version 3, identical to the copy in
  `/usr/share/common-licenses/GPL-3` (Linux Mint).
- `LGPL-3.0.txt`: the GNU Lesser General Public License, version 3, copied from
  `/usr/share/common-licenses/LGPL-3` (Linux Mint). LGPL-3.0 is a set of extra
  permissions on top of GPL-3.0, so both texts are included.
- `ARPHIC-PUBLIC-LICENSE.txt`: copied from the licence field (name ID 13) of
  `ukai_yijing.ttf` itself.
- `simo_docs/`: the documents distributed with the Aoyagi Reisho SIMO font,
  unchanged.

## Not yet included

- **Chromium.** QtWebEngine, part of Qt, contains Chromium and its third-party
  components. Their notices are not in the PySide6 packages this app is built from.
- **The book texts** (Wilhelm in the app's own English rendering, Legge, Hatcher,
  the Chinese text and the Ten Wings) are credited in the README and on the About
  page.
