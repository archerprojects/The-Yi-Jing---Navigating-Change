# The Ask Yi I Ching — attribution and notice

**Version 1.4.0 — Thursday 31 December 2026**

The app's **Ask Yi** reader tab reproduces *The Ask Yi I Ching*, a translation
of the Book of Changes by **manpo**, used under the Creative Commons
Attribution 4.0 International License (CC BY 4.0).

## Required attribution
> The Ask Yi I Ching, translated by manpo (askyi.app), CC BY 4.0

- **Translator / copyright:** © manpo
- **Work:** *The Ask Yi I Ching*, **Edition 2 (v2.0.0)**, November 2026
- **Source / link:** https://askyi.app
- **Licence:** CC BY 4.0 — full text in [`CC-BY-4.0.txt`](CC-BY-4.0.txt);
  canonical: https://creativecommons.org/licenses/by/4.0/legalcode

## Pinned edition (the exact snapshot bundled)
The text is taken from one fixed, timestamped edition — never a live feed.
CC BY 4.0's grant is irrevocable, so this pinned, attributed copy cannot later
be withdrawn or recast as infringement.

- **Zenodo:** version DOI `10.5281/zenodo.24358846` (concept DOI `10.5281/zenodo.24358845`)
- **GitHub:** `manpoai/ask-yi-i-ching`, tag `v2.0.0`, commit `0905fd1d83b7d9145712b0a206ec688c0cb29b05` (2026-11-19)
- **Internet Archive:** `archive.org/details/ask-yi-i-ching-edition-2`
- **Source data in this repo:** `tools/askyi_source/iching.json`
  (sha256 `b5e0a819f983d16926d6c35491d2f4d93d1aa35659a08b6b9105841ec0711d27`),
  identical to the Zenodo and GitHub copies.

## Changes made (CC BY 4.0 §3(a)(1)(B) — "indicate if changes were made")
manpo's English judgments and line texts are reproduced **verbatim**. No wording
has been altered.

The changes are to presentation only:

- The text is re-set as the app's reader HTML pages (`book/en/askyi/`), generated
  by `tools/build_askyi_pages.py` from the pinned `iching.json`.
- A full stop is added after each line label ("Nine at the beginning.").
- The first letter of each hexagram's pinyin name is capitalised ("Qián").
- The Chinese judgment and line texts in manpo's edition are not shown in this tab.

## No endorsement
This bundling does not imply that manpo endorses the app or this presentation.
