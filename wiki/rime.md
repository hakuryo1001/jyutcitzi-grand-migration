# RIME

Schemas under [`rime/`](../rime/):

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | Algebraic seat when one exists, otherwise a packed unseated phonetic; a radical is a selector pair; plus linear candidates |
| 粵切字 (IDS 互通版) | `jcz_johab_ids` | The same letters as linear johab, and the real radical character when `x` selects a family. No ideographic description characters |

Dual orthographic parses (e.g. `sdwenfs`) stay inside the composed tier. No middle-dot delimiters.

Stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not collide with a classical install’s `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Monosyllables come from `lua_translator@jcz_spell` for the **exact** code typed. The typed keys are one syllable plus an optional suffix of `x` and `v`s (`x` may sit before or after the `v`s; multiple `x`s pick a wrap family).

## Commit form (do not regress)

A composed johab candidate is an **algebraic seat** (`U+10B000+`, `to_johab_commit`) whenever the parse is closed-set (classical dual, remaining-axis, nucleus-coda, unary). Tone is an Mn mark appended with no joiner. An unseated syllable (`cc`, `ccc[v]`, `cc[v]ccc`, and the other composites with no seat) is the first letter, one continuation selector per later letter, then the tone, then the radical pair when there is one. The joiner spelling (`U+10F056`) still shapes when it is already in the text. `U+200D` remains a cmap alias. The ranges are [`spec/encoding.json`](../spec/encoding.json).

A wrap is that commit text plus two ideographic variation selectors. The pair names the radical (`亻` is the first pair in [`spec/radical_selectors.json`](../spec/radical_selectors.json)). The font rewrites the pair into the joiner and the radical glyph. Text that still has the joiner and the display mirror (`亻` → `U+F73E6`) keeps shaping. Linear is the hanzi letters themselves (`禾`, `円`, `乍`, …) with no joiner and no `⺍`. A linear semanophore is the radical's real character, one full glyph, once for the whole string: before the letters or after them. The side is `linear_side` in [`spec/encoding.json`](../spec/encoding.json), taken from that radical's slot. The commit is that character, in that order. A tone on a bare linear row, when present, stays the Mn mark. Export / search uses `to_canonical`.

Seats expand under `ccmp`/`liga`/`rlig` into letters + ZWJ, then the same wrap chains apply. CoreText and HarfBuzz must both shape seat and seat+wrap runs to width 1000 with the carrier last — asserted by `font/tests/shaping/test_coretext.py`.

Backspace on macOS deletes one composed character. A seat, a packed unseated syllable, and either of those plus a radical pair are each one character.

### Menu drawing (do not regress)

A wrap row’s **candidate text** is the same cluster the font shapes: the commit from above, plus the radical’s variation-selector pair. Squirrel must show **one** cell (width 1000, carrier last), not the phonetic square beside a full-size radical.

The **comment** is the wrap-family name only (`s-left`, `s-top`, …). It is not an IDS recipe. Do not put `U+2FF0` (⿰) or a second copy of the radical in the comment — the johab face has no U+2FF0, so that used to draw as a dotted box plus a jumble next to the candidate.

The geometry oracle is a forced `CTLine` on the johab face alone ([`font/tests/shaping/test_coretext.py`](../font/tests/shaping/test_coretext.py)). Squirrel draws with TextKit and the cascade in [`rime/squirrel.custom.yaml`](../rime/squirrel.custom.yaml) (`Jyutcitzi Johab Sans` first). A green oracle does not by itself prove the menu. [`font/tests/shaping/test_squirrel_wrap.py`](../font/tests/shaping/test_squirrel_wrap.py) asserts the same wrap string under a Squirrel-like cascade.

Live IME joiner is the dedicated SPUA seat (`jcz.J`). `U+200D` stays a cmap alias: Playfair / PingFang default cascade itemizes at ZWJ into multiple johab `CTRun`s, so GSUB never sees the cluster ([textedit-cascade.md](../font/engine/results/textedit-cascade.md)). Do not mint a PUA seat per `(phonetic × radical × IDC)` to “fix” the menu — the menu is a client of the font’s wrap chains.

## Menu order

`v` is the only tone key. **N** `v`s means tones **N–8** (tone N first). No `v` means no tone marks. **N** `x`s pick wrap family **N** in `data/semanophores/all.json` order. `q` is not a tone. What is on top is exactly the syllable typed (`sdw` is the `sdw` block, not a longer word that starts with those letters). No prefix completion, no 1- or 2-letter abbreviation.

Rows in [`rime/jcz_johab.favourites.dict.yaml`](../rime/jcz_johab.favourites.dict.yaml) whose code is those exact keys sit in front of the tiers below. A code may be several syllables written together, and each row is one spelling of that code. `gigat` is the first: the bare seats for `gi` and `gat`, those seats with 言, then the linear spelling 言丩子言丩乜. File order is menu order. Both schemas use it.

| Keys | Order |
| --- | --- |
| `sdw` | toneless composed (classical dual first), then linear, then honzi |
| `sdwv` | composed tones 1–8 (classical dual of tone N first), then linear, then honzi |
| `sdwvv` | composed tones 2–8 (classical dual of tone 2 first), then linear, then honzi |
| `sdwx` | **s-left** wraps of the classical dual, other wraps, composed, linear, honzi |
| `sdwxx` | **s-right** wraps of the classical dual, other wraps, composed, linear, honzi |
| `sdwxxxx` | **s-bottom** wraps of the classical dual, other wraps, composed, linear, honzi |
| `sdwxv` / `sdwvx` | s-left wraps of the classical dual (tones 1–8), other wraps, composed, linear, honzi |
| `sdwxxv` / `sdwvxx` | s-right wraps of the classical dual (tones 1–8), other wraps, composed, linear, honzi |

`x` ladder (family index = number of `x`s; more `x`s than families → no wrap tier):

| `x`s | Family |
| --- | --- |
| 1 | s-left |
| 2 | s-right |
| 3 | s-top |
| 4 | s-bottom |
| 5 | s-surrounding |
| 6 | s-cap |
| 7 | s-top-left-cover |
| 8 | s-top-right-cover |
| 9 | s-bottom-left-support |

Within a family, radicals run thin → medium → thick in file order.

Linear placement of that same family (`linear_side`):

| Side | Families |
| --- | --- |
| Front, before the letters | s-left, s-top, s-top-left-cover, s-bottom-left-support, s-surrounding, s-cap |
| End, after the letters | s-right, s-bottom, s-top-right-cover |

`ei'ai'i'samx` is one linear string. The apostrophe joins the syllables, and the trailing `x`s pick one family for the whole string. 亻 (`s-left`) sits at the front. 人 is an `s-bottom` radical, so that character sits at the end. The phrase stays a row of full glyphs. The IDS schema does the same for one syllable and does not join an apostrophe span.

Tiers, when the keys call for them:

1. Favourites whose code is the exact keys (`jcz_favourites`).
2. Composed jyutcitzi with semanophore (only when `1 ≤ n_x ≤ #families`). Classical-dual wraps first.
3. Composed jyutcitzi (toneless, or tones N–8 once `v` is typed). Classical dual first.
4. Linear jyutcitzi — always, toneless, after the composed tiers. When `1 ≤ n_x ≤ #families`, each radical of that family is a full glyph on the family's side, then the bare linear row. More `x`s than families leaves the bare linear row only.
5. Honzi — always last.

Without `x`, the wrap tier is skipped. With no favourites row for those keys, the classical dual is candidate 1.

Phrases and lettered tables stay composed-only (seats). The IDS schema uses the same key rules. Its candidates are the letters, with the real radical character before or after them when `x` selects a family. It does not commit an ideographic description character.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (`jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`font/dist/`](../font/dist/) (macOS: `swift font/tools/install_macos_fonts.swift font` — faces only).
3. On macOS, sync the johab schemas beside any classical install:

```bash
python rime/tools/install_macos_rime.py
```

That copies every `jcz_*.yaml` and the johab Lua modules under `rime/lua/`, merges schema ids / Squirrel faces into existing custom files (never replaces classical `jyutcitzi_*` or overwrites the sample customs blindly), and runs `rime_deployer --build`. See [`rime/README.md`](../rime/README.md).

The sample [`default.custom.yaml`](../rime/default.custom.yaml) lists johab, IDS, then `jyut6ping3` for a johab-only install. Live classical-plus-johab folders must use the installer merge, not a copy of that sample.

## Rebuild

```bash
python rime/tools/build_dicts.py
python rime/tools/install_macos_rime.py   # copy + Deploy
```

Encoder: [`jczspec`](../jczspec/). Legacy Jyutping sources: [`old-code/jyutcitzi-code/rime/src`](../old-code/jyutcitzi-code/rime/src).

## Typing notes

Menu order and the seat-first commit rule are above. `R` → `々`. After a character is committed, typing that same character again keeps it and offers `々` (`同前`) on the next row, for a Johab square or one Honzi. Optional `Q` `W` `E` `A` `S` `D` punctuator keys still insert tone marks directly. Apostrophe `'` separates syllables. See [`rime/README.md`](../rime/README.md).
