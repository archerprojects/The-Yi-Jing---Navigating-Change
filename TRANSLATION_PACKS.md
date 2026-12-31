# The YiJing — Navigating Change: translation packs

**Version 1.4.0 — Thursday 31 December 2026**

How to make a translation pack: *Navigating Change* in another language. This file is the rule book for pack makers. The two tools it names are in the `tools/` folder of the app's source code, <https://github.com/archerprojects/The-Yi-Jing---Navigating-Change>, and need only Python 3.8 or later.

The mission of a pack is the mission of the book: distill the intent of each passage. How the book is distilled, and the voice it is written in, are in [`DISTILLATION.md`](DISTILLATION.md).

---

## 1. What a pack is

A translation pack is *Navigating Change* — the app's own book of the 64 hexagrams — in one more language: a folder of 450 pages and a short description file, `pack.json`. In a later version the app will add an installed pack to the Study tab beside its own translations.

A pack holds the book only. The app's menus and buttons stay in English.

## 2. The source rule

Every page has two kinds of section, and each is translated from a different source.

| Sections | Translate from | Why |
|---|---|---|
| **Image, Oracle, Small Image** | **the Chinese line on the page**, directly | These are the ancient text. A translation of a translation drifts further from it at every step. |
| **Name, Description, distilled line, Reading, Commentary**, and the line labels, trigram names and section labels | **the English of *Navigating Change*** | These are our own writing; they have no Chinese original. |

- The starter pack (§6) leaves **no English** in the Image, Oracle and Small Image: only the Chinese and an empty slot, `⟦translate from the Chinese⟧`. Translate from the Chinese above it.
- You may *consult* other translations, ours included, and dictionaries, for ideas. You may not translate them or copy their wording.
- The formula words have fixed meanings in *Navigating Change* (吉 auspicious, 凶 ominous, 无咎 no fault, 贞 persevere, and the others). Choose one word in your language for each and use it everywhere, as we did.
- **The author.** Every pack has one author, named in `pack.json`: the person who makes the pack, puts their name to its declaration that this rule was followed, and answers for it. Others may help; the author answers for the whole. The checker cannot see how a text was translated: the declaration is the author's word, and the author's name goes with the pack wherever it goes (in `pack.json`, in the notice, in the zip, and in the app).

## 3. Licence and rights

- *Navigating Change* is © 2026 rjv (archerprojects), licensed **GPL-3.0-or-later**. The licence lets anyone translate it without asking, on its terms:
  - the pack is licensed **GPL-3.0-or-later** as a whole;
  - it says plainly that it is a translation, by whom and when (the `notice` in `pack.json`; GPL §5a);
  - it keeps our copyright and licence notices.
- **Citations.** Every bracketed letter **[A]**–**[L]** stays, with its source and place. The quotations behind them are free to translate: the Chinese commentators, Legge and Wilhelm are in the public domain, and our English of Wilhelm is GPL. Rutt, Shaughnessy, Hatcher and Huang are never quoted in the book, only summed up in our words; keep it that way.
- **Never** put into a pack wording from a translation still in copyright (for example Baynes, Rutt, Shaughnessy, Hatcher, Huang, Lynn, Cleary, Adler, or any modern translation in your own language), unless its rights holder has given you written permission.
- **Who answers for a pack.** A pack is the work of its makers, who distribute it and answer for its statements and its rights. The app only reads packs; a pack is not part of the app unless the app's makers have checked its licence and ship it themselves.

## 4. The folder

```
navigating-change-es/              any folder name; the zip uses the pack's id
├── pack.json                      the description (§5)
├── hex1/hex1_0.html … hex1_6.html, hex1_all.html
├── hex2/hex2_0.html … hex2_6.html, hex2_all.html
├── hex3/hex3_0.html … hex3_6.html
│   …                              450 pages in all, the same names as in the app
├── sources/A.html … L.html        optional: the twelve source pages, translated
└── README.md, README.txt, LICENSE, COPYING     optional
```

Nothing else belongs in a pack. Hidden files (names starting with a dot) are left out of the zip.

## 5. pack.json

The starter writes it; fill in every `FILL IN`. Every field is required.

```json
{
  "pack_format": 1,
  "id": "navigating-change-es",
  "name": "Navegando el cambio",
  "language": "es",
  "version": "1.0.0",
  "min_app_version": "1.3.0",
  "date": "2027-01-15",
  "author": "Your Name",
  "contact": "",
  "license": "GPL-3.0-or-later",
  "based_on": {"work": "The YiJing — Navigating Change", "version": "1.1.6"},
  "sources": {
    "chinese_sections": "the Chinese text on each page (the app's 中文 and Ten Wings, public domain)",
    "other_sections": "The YiJing — Navigating Change"
  },
  "declaration": "The Image, Oracle and Small Image of every page were translated directly from the Chinese text on that page, not from any translation. The name, Description, distilled line, Reading and Commentary were translated from The YiJing — Navigating Change, with every citation kept.",
  "notice": "Translation into es of The YiJing — Navigating Change 1.1.6 (© 2026 rjv, archerprojects; GPL-3.0-or-later) by Your Name, 2027-01-15. This is a modified version: translated."
}
```

| Field | What it holds |
|---|---|
| `pack_format` | `1`, the format this file describes |
| `id` | lower-case letters, digits and hyphens, 3–64 characters; names the zip |
| `name` | the pack's name in its own language, shown on its tab |
| `language` | a language code: `es`, `pt-BR`, `zh-Hant`, … |
| `version` | the pack's own version, `1.0.0`; raise it with every release of the pack |
| `min_app_version` | the oldest app that can read it: `1.3.0` for now (see section 7) |
| `date` | the date of this version, `YYYY-MM-DD` |
| `author` | one name: the person who makes the pack and its declaration (§2). It must also appear in the `notice`. Helpers may be thanked in a README. |
| `contact` | an address for corrections, or empty |
| `license` | `GPL-3.0-or-later`, always |
| `based_on` | the version of *Navigating Change* you translated |
| `sources` | the two sources of §2 |
| `declaration` | exactly the text above, unchanged: the author's statement that §2 was followed |
| `notice` | the GPL notice: what was translated, from which version, by whom, when |

## 6. Making a pack

**1. Start.** From the app's source folder:

```
python3 tools/pack_start.py es ../navigating-change-es --author "Your Name"
```

This writes all 450 pages and `pack.json`, with your name as the author and in the notice. Add `--sources` to copy the twelve source pages too.

**2. Translate**, page by page, in any text editor that saves UTF-8. Each page is plain HTML. Translate **the text between the tags** and nothing else.

| Keep exactly | Translate |
|---|---|
| every tag and attribute: `<p class="…">`, `<blockquote>`, `<b>`, `<i>`, `<br>` | the hexagram's English name after the pinyin (`Xū / Waiting`) |
| the Chinese: `<span class="zh">…</span>`, `<span class="han">…</span>`, and every quotation in 「 」 | the trigram names (`Kǎn Water`) and `above:` / `below:` |
| every link: `href="…"` | the line labels (`Nine in the second place`) |
| every citation: `<a class="src" … data-src="B" data-loc="5.2 注">[B]</a>`: its letter, `data-src` and `data-loc` | the section labels: Description, Image, Oracle, Small Image, Reading, Commentary |
| the pinyin | each `⟦translate from the Chinese⟧`, from the Chinese line above it |
| | the distilled line, Description, Reading and Commentary |
| | a citation's hover text, `title="Wang Bi (226–249) · 5.2 注"`, if your language writes the names differently (keep the place, `5.2 注`) |

An example, the Oracle of 5.2:

```html
<p class="text"><span class="zh">需于沙，小有言，终吉。</span></p>
<p class="text">⟦translate from the Chinese⟧</p>
<p class="distilled">Ignore the talk; it passes.</p>
```

becomes, in Spanish:

```html
<p class="text"><span class="zh">需于沙，小有言，终吉。</span></p>
<p class="text">Esperando en la arena. Hay algo de habladuría. Auspicioso al final.</p>
<p class="distilled">No hagas caso de lo que se dice; pasa.</p>
```

Do not add or remove tags, scripts, styles, pictures or links to the internet. The app shows packs with its own styles.

**3. Check.**

```
python3 tools/pack_check.py ../navigating-change-es
```

Every page is compared with its page in *Navigating Change*. Each problem is named by page and section, for example `hex5/hex5_2.html: Oracle: Chinese changed`. **Errors** must be fixed:
- a page missing, or a file that does not belong;
- a page that is not UTF-8;
- markup, a link or a citation changed, added or removed;
- a Chinese line or a 「 」 quotation changed;
- an empty slot left, or the English of *Navigating Change* still there;
- a script, style, picture, outside address or event handler;
- a `pack.json` field missing, wrong or still saying `FILL IN`; an `author` that is not one name, or is not named in the `notice`.

**Warnings** do not stop a pack: a short text the same as the English (a name, or a section label that is spelled the same in your language), or a pack based on an older version of *Navigating Change* than the app checking it.

**4. Zip.** When the check passes:

```
python3 tools/pack_check.py ../navigating-change-es --zip
```

writes `navigating-change-es-1.0.0.zip`. Only a pack with no errors is zipped. The check ends by naming the author and the declaration, and the zip carries the author's name in its comment. This zip is what you give to others.

## 7. Installing a pack (planned)

The app cannot read packs yet, 1.4.0 included. The version that will is not settled; until it is, `min_app_version` stays `1.3.0` as the tools write it.

Planned (the details may change before it is released): **Study ▸ Translation Packs… ▸ Add…**, and choose the zip. The app runs the same check before it installs anything, and refuses a pack with errors, saying why. An installed pack is kept in the app's data folder (`~/.var/app/io.archerprojects.YiJingNavigatingChange/data/packs/<id>/`), appears as a tab in the Study reader, and can be turned off or removed in the same window. Each pack shows its author, licence and sources, and is marked as not part of the app.

## 8. When *Navigating Change* changes

The book is revised from time to time. The checker always compares a pack with the *Navigating Change* of the app it runs in, and warns when `based_on.version` is older. To bring a pack up to date, start a new pack with the newer app, carry your translations across, translate what changed, raise the pack's `version`, and set `based_on.version` to the new one.

---

*End of translation packs, version 1.4.0 — Thursday 31 December 2026*
