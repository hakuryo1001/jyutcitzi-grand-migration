# Release axes

This repository is the workshop. `font/dist/` stays gitignored. People do not clone the repo to get a font. A later public object is a tagged release, not this tree.

The code in this tree is under the MIT license at the repository root. `old-code/` stays a submodule so the proprietary hosts and the Adobe source files are not what a stranger gets by default.

## What a later zip may contain

Sans, and Serif beside it if a second face is wanted. Both derive from Source Han, which is the SIL Open Font License. The reserved name "Source" is already avoided in the family names. The zip carries [`font/docs/OFL.txt`](../font/docs/OFL.txt) (the OFL text and the Adobe copyright) next to the TTF.

Leave these faces out of that zip:

- **PMingLiU.** [font/docs/limitations.md](../font/docs/limitations.md) says the built face is not redistributable.
- **BabelStone and Kai.** Their host licenses are not written down next to the file. They also skip embedded hanzi because the donor does not fit under the glyph ceiling.

RIME ships as the `jcz_*` schemas, the Lua, and the favourites table. [`rime/tools/install_macos_rime.py`](../rime/tools/install_macos_rime.py) merges those into an existing install. It does not replace `default.custom.yaml`.

## Version axes

Cut these tags only after the gate in [build.md](build.md) is green on the tree they name. The names below are the compatibility promise. They are not applied by this page.

| Tag | Freezes | Later changes |
| --- | --- | --- |
| `encoding-1` | [`spec/`](../spec/) after the 龷 and ⺻ deletions: the seat formula, `radical_selectors.json`, `letter_continuations.json` | New radicals append. A deleted index is never reused. The font can change without changing a committed character |
| `font-1.0` | Jyutcitzi Johab Sans, and Serif if it ships, built from `encoding-1`, with tuck `+0.015` | A later aesthetic fix is `font-1.1` and does not require a RIME redeploy |
| RIME | The `jcz_*` schemas, Lua, and favourites table | Install beside a classical schema. Do not ship a replacement `default.custom.yaml` |

## Known limits

Recorded in [font/docs/limitations.md](../font/docs/limitations.md):

- On Sans and Serif the unary mark ⺍ sits high on tall single letters. 丩 and 亾 are the worst. Every composed unary is that mark over one letter.
- On Kai the 廴 stroke can cut the phonetic.
- An application that does not shape OpenType shows the spelling, not the square. That includes Google Docs, many terminals, and pdfLaTeX.
- Windows and Word were not re-measured after the packed spelling.

Composed Jyutcitzi is the packed johab commit. Linear text is the letters as Chinese characters. The architecture reader is [`latex-architecture/`](../latex-architecture/).
