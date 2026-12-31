# The YiJing (I Ching) — Navigating Change

A desktop oracle for consulting the YiJing (I Ching) — 易經, "The Book of Changes" —
Cast a hexagram by coin or dice, read it across four translations and
the app's own book, *Navigating Change*, and keep a private reading journal — all in one
offline Linux application.

**Version:** 1.4.0 — Thursday 31 December 2026
**Flatpak ID:** `io.archerprojects.YiJingNavigatingChange`
**Platform:** Linux (Flatpak) · x86_64 · tested on X11; Wayland is enabled but not yet tested
**Developer:** archerprojects — <archer.projects@proton.me> · GitHub [@archerprojects](https://github.com/archerprojects)
**Licence:** GPL-3.0-or-later (see [`LICENSE`](LICENSE) and [Credits & Licensing](#credits--licensing))

---

## Purpose

The YiJing is an ancient Chinese text used as a guide for reflection on change.
Its structure is 64 hexagrams, each built from six lines that are either broken
(yin) or unbroken (yang). A question is brought to the oracle, a hexagram is cast,
and the result — together with any moving lines and the hexagram it changes into —
is read for insight.

*Navigating Change* makes that process self-contained and unhurried: it casts
authentically, presents the reading clearly, and records it, without needing a
network connection or any external service.

Its own book, *Navigating Change*, distills the intent of each passage from the sources, in language people now will understand and hear.
How it is distilled is in [`DISTILLATION.md`](DISTILLATION.md).

## Features

- **Two casting methods.** Coin toss (the four line types fall 1, 3, 3 and 1 times in 8)
  and dice — two four-sided dice whose sixteen rolls split 1, 5, 7 and 3, reproducing the
  yarrow stalks' exact odds (Old Yin is rare — 1 in 16). The roll is cast first and the
  line read from the faces.
  Each line is drawn from its own seed: the moment of the click (to the millisecond), the
  pointer's position, and the question, purpose, mood and weather, hashed together with
  SHA-256. This is a deliberate choice: the moment decides which cast arises, never the odds.
  No two moments share a seed, and the same moment with the same question would give the
  same cast.
- **Manual cast entry.** Cast off-screen with real coins, dice or yarrow stalks, then enter the
  six lines by hand — the reading flows through the same question form, readers,
  and journal entry as a live cast.
- **Navigating Change, the app's own book.** All 64 hexagrams distilled from the sources —
  the Ten Wings, the classical commentators, Legge, Wilhelm and modern scholarship — into
  present-day language: for each hexagram and line, the Chinese, the Image, the Oracle with a
  distilled line that drives home its intent, the Small Image, a Reading, and a Commentary
  that shows the evidence, every source cited by letter and opening its own page. It opens
  first in every reading, in Study and in the journal, beside Ask Yi, Wilhelm, Legge, Hatcher, 中文 and
  the Ten Wings to compare it with.
  How it is written is in [`DISTILLATION.md`](DISTILLATION.md).
- **Six reading sources beside it.** *The Ask Yi I Ching* by manpo (a faithful modern
  literal translation, CC BY 4.0), Richard Wilhelm (in our own English rendering of his
  German), James Legge, and Bradford Hatcher — plus the original Chinese text (中文)
  of the Zhouyi and the Ten Wings (十翼) commentaries in Chinese with Legge's
  translation — switchable per reading, with a full book reader panel.
- **Primary and relating hexagrams.** Moving lines and the resulting hexagram are
  shown side by side, with upper/lower trigram detail.
- **Weighting (optional, experimental).** Off by default. When on, the moment shifts the
  odds of the four line types within fixed limits: the yin-yang cycle of time of day, season
  and moon sets the direction, and the asker's state (mood, sleep, light, body clock and other
  research-weighted inputs) sets the amount of change. Every weight sits in a lockable
  Factor Weighting table, and each journal entry records what was used. The research behind
  each input shows its effect on mood, sleep and alertness; no study shows that any of them
  changes how a cast falls. Linking your state to the odds is this app's choice, not a
  scientific finding.
- **Reading journal.** Per-profile entries capturing the question, purpose, mood,
  weather, moon phase, and the cast result.
- **Trigram lookup and study.** Browse all 64 hexagrams and the eight trigrams.
  The study section also carries the five Ten Wings treatises complete — the
  Great Treatise I & II (繫辭), the Discussion of the Trigrams (說卦), the Sequence
  (序卦), and the Hexagrams in Irregular Order (雜卦) — bilingually.
- **Profiles.** Multiple consulting profiles, plus a Guest mode that does not journal.

## Screenshots

*The opening screen — select a profile and bring a question to the oracle:*

![Opening screen](screenshots/opening.jpg)

*A new coin cast, ready to begin:*

![Casting screen](screenshots/casting.jpg)

*The same screen set to cast by dice:*

![Casting by dice](screenshots/casting_dice.jpg)

*A completed reading, opening in Navigating Change — Hexagram 15 (謙 Qiān, Modesty)
with four moving lines, changing to Hexagram 41 (損 Sǔn, Decrease):*

![Completed reading](screenshots/reading.jpg)

---

## Install

The YiJing runs as a Flatpak. Two steps, each one command pasted into a terminal.

> [!IMPORTANT]
> **Install with the commands below.** The YiJing installs system-wide, for every account
> on the computer, so Flatpak managers list it and update it. Software Manager can't open
> a `.flatpak` file. The commands use `sudo` and ask for your password.

**1. The runtime (once per machine).** The YiJing needs the freedesktop 26.08 runtime
from Flathub: about 283 MB to download, and Flatpak also fetches its graphics and
language extensions. Linux Mint and Fedora already have Flatpak; on Ubuntu or Debian,
first run `sudo apt install flatpak`. Open a terminal (**Ctrl+Alt+T**) and paste:

```bash
sudo flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo && sudo flatpak install -y flathub org.freedesktop.Platform//26.08
```

**2. The YiJing (to install, and to update).**

> [!TIP]
> Download the `.flatpak` file (for example `YiJingNavigatingChange-1.2.0-x86_64.flatpak`)
> from the **Assets** list at the bottom of the latest release:
> https://github.com/archerprojects/The-Yi-Jing---Navigating-Change/releases/latest
>
> Your browser saves it to your **Downloads** folder. Then open a terminal
> (**Ctrl+Alt+T**) and paste the command below. It installs the newest YiJing file in
> Downloads system-wide; you don't need to change folder or type the version.

```bash
sudo flatpak install -y --reinstall "$(ls -t ~/Downloads/YiJingNavigatingChange-*-x86_64.flatpak | head -1)"
```

**3. Run.** Open **The YiJing (I Ching) — Navigating Change** from the Education menu, or:

```bash
flatpak run io.archerprojects.YiJingNavigatingChange
```

**4. Chinese text (optional).** The hexagram names and the main Chinese lines in Navigating Change use fonts that come packaged with the app. The remaining Chinese glyphs, in the 中文 and Ten Wings tabs and in the commentaries, use the installed Chinese font set from your computer. If these characters do not show, you will need to install a Chinese font set and restart the app. We recommend Hanazono. On Linux Mint, Ubuntu or Debian:

```bash
sudo apt install fonts-hanazono
```

### Update

Download the new `.flatpak` from the latest release and paste the step 2 command again.
It replaces the installed copy. Your profiles and journal are kept: they
live in the app's own data folder, `~/.var/app/io.archerprojects.YiJingNavigatingChange/data/`, and
installing never touches them. If you uninstall the app, don't choose to delete its data
(`--delete-data`) unless you want your journal deleted too.

Coming from 1.2.0 or earlier, the app moves your data there from `~/.local/share/yijing/`
on its first start, and tells you. If you had set `XDG_DATA_HOME`, move your `yijing` folder
from there to `~/.local/share/yijing/` before that first start.

Apart from its own folder, the app can see only that old one, not the rest of your home
folder; Export to PDF saves through your desktop's own Save dialog.
If it says "This version … is already installed", you already have the latest release.

### If you installed an earlier copy with `--user`

Earlier instructions installed The YiJing in your home installation (`--user`). That copy
starts instead of the system-wide one, and Flatpak managers don't list it. To see every copy:

```bash
flatpak list --app --columns=application,version,installation | grep -i yijing
```

If one says `user`, remove it. Your profiles and journal are kept:

```bash
flatpak uninstall --user io.archerprojects.YiJingNavigatingChange
```

### If the pages are blank or the app closes at start

This usually means the graphics driver and Flatpak's copy of the graphics libraries don't
match. Start the app once without the graphics card:

```bash
flatpak run io.archerprojects.YiJingNavigatingChange --software
```

Updating the graphics driver and then running `sudo flatpak update` usually cures it, after
which the app starts normally from its menu entry again.

---

## Architecture

The application is built with **Python 3 / PySide6** (Qt for Python). Translation
texts and the book reader are rendered as HTML through **QWebEngineView**. Coins,
dice, and hexagram figures are drawn with **QPainter**. Reading data is
stored locally per profile.

### Source layout

| File | Responsibility |
|---|---|
| `hexdata.py` | Trigram and hexagram tables (King Wen order, names, characters) and the line-value rules; refuses anything but six values of 6, 7, 8 or 9. |
| `yijing_main.py` | Main window, layout and mode switching, `HexDisplay`, hex-panel sizing, reading flow. Holds the app-identity block (`APP_NAME`, `APP_VER`, `APP_DATE`, `APP_ID`): `build.sh` and the About page read the version, release date and ID from here. The README and each file's header carry their own version stamps, as the project's file rules require. |
| `cast.py` | Cast panel and coin engine: `CastPanel`, coin cast panel, `CoinWidget`, `LineWidget`, manual-cast application, coin-image loader. |
| `dice.py` | Hexagram dice engine: two four-sided dice, the classical 1:5:7:3-of-16 bands, roll and replay. No Qt. |
| `dice_animation.py` | Dice panel and animated four-sided-dice widget. |
| `coin_images.py` | Base64-encoded cash-coin animation frames. |
| `journal.py` | Reading journal, profiles, entry storage and record checks, moon-phase name. |
| `weighting.py` | Optional weighting of the cast: the factor table, astronomy, and the odds within their limits. |
| `wheel.py` | `WheelWidget` — the 64-hexagram study wheel (drag, flick, spin, click, hover). |
| `hexfig.py` | SVG hexagram-figure injection into book HTML. |
| `widgets.py` | `ZoomView` (a `QWebEngineView` subclass with Ctrl+wheel zoom) and `book_page_html`, the one page loader used by every reader. |
| `book/css/reader.css` | The reader stylesheet, injected into every book and study page. |
| `book/css/rendering.css` | The stylesheet of *Navigating Change*'s own pages: the Chinese lines, the distilled line, the source letters. |
| `book/en/master/` | *Navigating Change*: 450 pages, the overview and six lines of each hexagram, plus the extra line of 1 and 2. |
| `content/sources/` | The twelve source pages A–L that the Commentary's letters open. |
| `tests/` | Automated tests (Python's `unittest`); see Building → Tests. |
| `tools/` | Translation pack tools, `pack_start.py` and `pack_check.py`: standard-library Python, not part of the app or the bundle; see Translation packs. |
| `TRANSLATION_PACKS.md` | The rules for making a translation pack; installed with the Flatpak in `share/doc/`. |
| `DISTILLATION.md` | The rules *Navigating Change* is distilled by, and its voice; installed with the Flatpak in `share/doc/`. |
| `licenses/` | Third-party licence texts and notices, installed with the Flatpak. |
| `requirements.txt` | The exact Python packages of the build environment. |
| `build.sh` | Build script. Reads version and app ID from `yijing_main.py`; produces the PyInstaller bundle and the Flatpak. |

### Runtime assets

The following assets are bundled into the Flatpak at build time and are **required to
build a working application**:

- `book/`, `content/` — reader sources (Navigating Change, Ask Yi, Wilhelm, Legge, Hatcher, 中文,
  Ten Wings),
  the reader stylesheet, and study content
- `opening_image.png` — artwork
- `ukai_yijing.ttf` — AR PL UKai CN subset (CJK body text)
- `chillzhuokai_yijing.ttf` — ChillZhuoKai subset (hexagram names and Chinese headings)
- `icon_64.png`, `icon_128.png`, `icon_256.png` — application icons

> **Note for contributors:** assets live alongside the source in this repository.
> If you obtain the source without the `book/`, `content/`, font, and image assets,
> the build will complete but the application will be missing its translations,
> artwork, and CJK font.

### Font subset

`chillzhuokai_yijing.ttf` is a subset of 寒蝉拙楷体 (ChillZhuoKai) v1.300, with only the
characters the app draws in it: the hexagram and trigram names, the Ten Wings headings,
and the Chinese on the opening, Help and About pages. No glyph is redrawn. The font's
simplified characters were generated by its author with zi2zi-JiT, in the style of Yuji Syuku.

If a page gains a new name or heading, make the subset again from the
[full font](https://github.com/Warren2060/ChillZhuoKai/releases/tag/v1.300):

```sh
python tools/make_heading_font.py ChillZhuoKai_R.ttf
python -m ots chillzhuokai_yijing.ttf
```

The first command needs fontTools, the second the OpenType Sanitizer; QtWebEngine
rejects a font that fails it.

---

## Building

### Prerequisites

- **Python 3.15**, with the packages in `requirements.txt` installed in a virtual
  environment: PySide6 6.12 (Qt 6, including QtWebEngine) and PyInstaller 6.22
- **flatpak** and **appstreamcli** (Debian, Ubuntu and Mint: `sudo apt install flatpak appstream`)
- The **freedesktop runtime and SDK 26.08**:

  ```sh
  flatpak install flathub org.freedesktop.Platform//26.08 org.freedesktop.Sdk//26.08
  ```

- **A host whose glibc is no newer than the runtime's** (26.08 has glibc 2.44). PyInstaller
  runs on the host and links against its glibc, so a newer host makes a bundle that will
  not start. `build.sh` checks this before building and stops if it fails.

### Build

From the project directory:

```sh
./build.sh              # build the .flatpak bundle only
./build.sh --install    # build, then install to the user Flatpak
./build.sh --run        # build, install, then launch
```

`build.sh` reads the version and Flatpak ID directly from `yijing_main.py`, runs
PyInstaller, and packages the Flatpak (`YiJingNavigatingChange-<version>-x86_64.flatpak`).
The About page reads the same value at runtime, so bumping `APP_VER` in
`yijing_main.py` is the only change needed to version a release.

`build.sh` first checks that every tool and file it needs is present, and stops with
a list of anything missing before it changes anything.

### Tests

From the project directory, with the build environment's Python:

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests
```

The tests use a temporary home folder, so they never read or change a real journal.

### Run

After installation:

```sh
flatpak run io.archerprojects.YiJingNavigatingChange
```

### Translation packs

Anyone may translate *Navigating Change* into another language as a translation pack.
[`TRANSLATION_PACKS.md`](TRANSLATION_PACKS.md) gives the rules: the Image, Oracle and Small Image
are translated directly from the Chinese, never from a translation; every other section is
translated from *Navigating Change* with all its citations kept; a pack is GPL-3.0-or-later
and has one author, who puts their name to its declaration.
Start and check a pack with:

```sh
python3 tools/pack_start.py es ../navigating-change-es --author "Your Name"
python3 tools/pack_check.py ../navigating-change-es --zip
```

The app does not read packs yet; that is planned for a later version.

---

## Credits & Licensing

*The YiJing — Navigating Change* is a Python/PySide6 reimagining that builds on
earlier free-software work and public-domain scholarship. It is released under the
**GNU General Public License, version 3 or later** (GPL-3.0-or-later). The full
licence text is in [`LICENSE`](LICENSE). Third-party texts and fonts keep their own
licences; *The Ask Yi I Ching* is CC BY 4.0.

| Contributor | Work | Licence / status |
|---|---|---|
| Jean Pierre Charalambos | iching-0.2 original (2002), which supplied the Wilhelm and Legge page set and the one-line Overall Meaning summaries on the Legge pages | GPL-2.0-or-later |
| Stephen M. Gava | pyChing coin animation frames | GPL-2.0-or-later |
| Richard Wilhelm | *I Ging. Das Buch der Wandlungen* (Jena: Eugen Diederichs, 1924) | German text public domain |
| — | English rendering of Wilhelm's *I Ging*, translated for this app from the 1924 German (2026): a machine-assisted draft, reviewed against the German | GPL-3.0-or-later |
| James Legge | *The Yî King*, Sacred Books of the East vol. XVI (Oxford: Clarendon Press, 1882; 2nd ed. 1899), including the Ten Wings appendixes | Public domain |
| Bradford Hatcher | *The Book of Changes: Yijing, Word by Word*, vols. 1–2 (hermetica.info, 2009) | © 2009 Bradford Hatcher (d. 2020); published free of charge. The author licenses redistribution of intact files bearing the copyright notice; this app re-sets his text as HTML with tone-marked Pinyin and recorded corrections, a form that license does not expressly cover. |
| manpo | *The Ask Yi I Ching*, Edition 2 (askyi.app, 2026) — the Ask Yi reader tab | © manpo; CC BY 4.0; judgments and line texts verbatim, re-set as reader HTML (changes listed in `licenses/ASK-YI-I-CHING.md`); pinned snapshot (Zenodo DOI 10.5281/zenodo.24358846) |
| Arphic Technology; Arne Goetje | AR PL UKai CN font (modifications © 2003–2007 Arne Goetje) | Arphic Public License |
| Warren2060; Kataoka Yuji (片岡佑之) and The Yuji Project Authors | 寒蝉拙楷体 ChillZhuoKai font, extended from Yuji Syuku (hexagram names and headings; subset) | © ChillZhuoKai 2026; © 2021 The Yuji Project Authors; SIL Open Font License 1.1 (`licenses/CHILLZHUOKAI-OFL.txt`) |
| — | Zhouyi base text, 卦辭/爻辭 (Chinese Wikisource & ctext.org, pulled 2026-06) | Public domain |
| — | Ten Wings 十翼, Chinese text (ctext.org, pulled 2026-06) | Public domain |
| — | *Navigating Change*, the app's own book of the 64 hexagrams, distilled from the sources (2026) | GPL-3.0-or-later |
| Wang Bi, Kong Yingda, Cheng Yi, Zhu Xi, Liu Yiming | The classical commentaries quoted in *Navigating Change* (sources B–F) | Public domain |
| Richard Rutt; Edward L. Shaughnessy; Bradford Hatcher; Alfred Huang | Modern studies cited in *Navigating Change* (sources I–L) for their ideas only, in our own words, never quoted | © their authors and publishers |
| rjv | Python/PySide6 port, redesign, content (2026) | GPL-3.0-or-later |

The coin animation frames in `coin_images.py` are the original pyChing image data by
Stephen M. Gava and retain their GPL-2.0-or-later attribution; the casting logic has been
rewritten for this project.

The licence texts for the third-party parts, and the notice of how the UKai font was
changed, are in [`licenses/`](licenses/); the Flatpak installs them in
`/app/share/licenses/io.archerprojects.YiJingNavigatingChange/`.

---

## Disclaimer

This program comes with ABSOLUTELY NO WARRANTY. It is free software, and you are
welcome to redistribute it under the conditions of the GNU General Public License.
The YiJing is offered here as a tool for reflection, not prediction.
