# The YiJing — Navigating Change: Third-party licences

**Version 1.4.0 — Thursday 31 December 2026**

This folder holds the licence texts and notices for the parts of the app that come
from others. `build.sh` copies it into the Flatpak at
`/app/share/licenses/io.archerprojects.YiJingNavigatingChange/`, together with the
app's own `LICENSE`.

The licence texts are copied word for word, so they carry no version stamp of
their own. Their sources are given below.

| Part | Copyright | Licence | Text in the Flatpak |
|---|---|---|---|
| The YiJing — Navigating Change | rjv (archerprojects), 2026 | GPL-3.0-or-later | `LICENSE` |
| Qt 6 and Qt for Python (PySide6 6.12.0, shiboken6 6.12.0), built into the program | The Qt Company and contributors | LGPL-3.0-only, GPL-2.0-only or GPL-3.0-only (the packages' own metadata) | `LGPL-3.0.txt`, `LICENSE` (GPL-3.0) |
| Coin animation frames (`coin_images.py`) from pyChing | © 1999–2006 Stephen M. Gava | GPL-2.0-or-later, used here under GPL-3.0 | `LICENSE` |
| iching-0.2, the program this app was ported from | © 2002 Jean Pierre Charalambos | GPL-2.0-or-later, used here under GPL-3.0 | `LICENSE` |
| AR PL UKai CN font, subset (`ukai_yijing.ttf`) | © 1994–1999 Arphic Technology Co., Ltd.; modifications © 2003–2007 Arne Goetje | Arphic Public License | `ARPHIC-PUBLIC-LICENSE.txt`, `UKAI-SUBSET.md` |
| 寒蝉拙楷体 ChillZhuoKai font v1.300, subset (`chillzhuokai_yijing.ttf`) | © ChillZhuoKai 2026 (Warren2060); © 2021 The Yuji Project Authors (Kataoka Yuji 片岡佑之) | SIL Open Font License 1.1 | `CHILLZHUOKAI-OFL.txt` |
| *The Ask Yi I Ching*, Edition 2 — the **Ask Yi** reader tab (`book/en/askyi/`) | © manpo (askyi.app) | CC BY 4.0 | `CC-BY-4.0.txt`, `ASK-YI-I-CHING.md` |

## Sources of the texts

- `LICENSE`: the GNU General Public License, version 3, identical to the copy in
  `/usr/share/common-licenses/GPL-3` (Linux Mint).
- `LGPL-3.0.txt`: the GNU Lesser General Public License, version 3, copied from
  `/usr/share/common-licenses/LGPL-3` (Linux Mint). LGPL-3.0 is a set of extra
  permissions on top of GPL-3.0, so both texts are included.
- `ARPHIC-PUBLIC-LICENSE.txt`: copied from the licence field (name ID 13) of
  `ukai_yijing.ttf` itself.
- `CHILLZHUOKAI-OFL.txt`: the font's copyright lines and the SIL Open Font License 1.1,
  copied verbatim from `github.com/Warren2060/ChillZhuoKai`. The app's copy of the font
  is cut down to the characters it shows and carries one family name, ChillZhuoKai;
  no glyph was redrawn. It stays under the same licence.
- `CC-BY-4.0.txt`: the Creative Commons Attribution 4.0 International legal code,
  copied verbatim from `creativecommons.org/licenses/by/4.0/legalcode.txt`.
- `ASK-YI-I-CHING.md`: this app's attribution and "changes made" notice for
  *The Ask Yi I Ching* by manpo (the Ask Yi reader tab), as CC BY 4.0 requires.
  The judgments and line texts are reproduced verbatim; only their presentation as
  reader HTML was changed, as listed there. The pinned edition's provenance is
  recorded there too.

## Not yet included

- **Chromium.** QtWebEngine, part of Qt, contains Chromium and its third-party
  components. Their notices are not in the PySide6 packages this app is built from.
- **The book texts** (Wilhelm in the app's own English rendering, Legge, Hatcher,
  the Chinese text and the Ten Wings) are credited in the README and on the About
  page.
