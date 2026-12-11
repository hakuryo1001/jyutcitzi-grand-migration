# RIME

Schemas under [`rime/`](../rime/):

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | Algebraic seat when one exists, else SPUA-B letters + ZWJ (+ Mn tone); plus linear candidates |
| 粵切字 (IDS 互通版) | `jcz_johab_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) stay inside the composed tier. No middle-dot delimiters.

Stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not collide with a classical install’s `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Monosyllables come from `lua_translator@jcz_spell` for the **exact** code typed. The typed keys are one syllable plus an optional suffix of `x` and `v`s (`x` may sit before or after the `v`s; multiple `x`s pick a wrap family).

## Commit form (do not regress)

A composed johab candidate is an **algebraic seat** (`U+10B000+`, `to_johab_commit`) whenever the parse is closed-set (classical dual, remaining-axis, nucleus-coda, unary). Tone is an Mn mark appended with no joiner. Open clusters (e.g. `sdw`) have no seat and fall back to **SPUA-B letters joined by the dedicated SPUA joiner** (`U+10F056`, cmap alias of `jcz.J`). `U+200D` remains a cmap alias for old text. The ranges are [`spec/encoding.json`](../spec/encoding.json).

A wrap is that commit text plus another dedicated joiner and the **display** radical (block-offset mirror of the kanji; `亻` → `U+F73E6`). Nothing emits a variation selector. Linear is the hanzi letters themselves (`禾`, `円`, `乍`, …) with no joiner, no `⺍`, never wrapped, and never mirrored. A tone, when present, stays the Mn mark. Export / search uses `to_canonical`.

Seats expand under `ccmp`/`liga`/`rlig` into letters + ZWJ, then the same wrap chains apply. CoreText and HarfBuzz must both shape seat and seat+wrap runs to width 1000 with the carrier last — asserted by `font/tests/shaping/test_coretext.py`.

Backspace on macOS deletes one composed character: a seat (+ tone) is one character; a wrap’s radical is a second. Letters+ZWJ still delete one letter at a time (ZWJ only fuses emoji).

### Menu drawing (do not regress)

A wrap row’s **candidate text** is the same cluster the font shapes: seat or letters, dedicated SPUA joiner, and the display-mirror radical. No variation selector is emitted. Squirrel must show **one** cell (width 1000, carrier last), not the phonetic square beside a full-size radical.

The **comment** is the wrap-family name only (`s-left`, `s-top`, …). It is not an IDS recipe. Do not put `U+2FF0` (⿰) or a second copy of the radical in the comment — the johab face has no U+2FF0, so that used to draw as a dotted box plus a jumble next to the candidate.

The geometry oracle is a forced `CTLine` on the johab face alone ([`font/tests/shaping/test_coretext.py`](../font/tests/shaping/test_coretext.py)). Squirrel draws with TextKit and the cascade in [`rime/squirrel.custom.yaml`](../rime/squirrel.custom.yaml) (`Jyutcitzi Johab Sans` first). A green oracle does not by itself prove the menu. [`font/tests/shaping/test_squirrel_wrap.py`](../font/tests/shaping/test_squirrel_wrap.py) asserts the same wrap string under a Squirrel-like cascade.

Live IME joiner is the dedicated SPUA seat (`jcz.J`). `U+200D` stays a cmap alias: Playfair / PingFang default cascade itemizes at ZWJ into multiple johab `CTRun`s, so GSUB never sees the cluster ([textedit-cascade.md](../font/engine/results/textedit-cascade.md)). Do not mint a PUA seat per `(phonetic × radical × IDC)` to “fix” the menu — the menu is a client of the font’s wrap chains.

## Menu order

`v` is the only tone key. **N** `v`s means tones **N–8** (tone N first). No `v` means no tone marks. **N** `x`s pick wrap family **N** in `data/semanophores/all.json` order. `q` is not a tone. What is on top is exactly the syllable typed (`sdw` is the `sdw` block, not a longer word that starts with those letters). No prefix completion, no 1- or 2-letter abbreviation.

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

Tiers, when the keys call for them:

1. Composed jyutcitzi with semanophore (only when `1 ≤ n_x ≤ #families`). Classical-dual wraps first.
2. Composed jyutcitzi (toneless, or tones N–8 once `v` is typed). Classical dual first.
3. Linear jyutcitzi — always, toneless, never wrapped, after the composed tiers.
4. Honzi — always last.

Without `x`, tier 1 is skipped and the classical dual is still candidate 1.

Phrases and lettered tables stay composed-only (seats). The IDS schema uses the same key rules and emits IDS instead of seats / letters + ZWJ.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (`jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`font/dist/`](../font/dist/) (macOS: `swift font/tools/install_macos_fonts.swift font` — faces only).
3. On macOS, sync the johab schemas beside any classical install:

```bash
python rime/tools/install_macos_rime.py
```

That copies every `jcz_*.yaml` and `lua/jcz_wrap_*.lua`, merges schema ids / Squirrel faces into existing custom files (never replaces classical `jyutcitzi_*` or overwrites the sample customs blindly), and runs `rime_deployer --build`. See [`rime/README.md`](../rime/README.md).

The sample [`default.custom.yaml`](../rime/default.custom.yaml) lists johab, IDS, then `jyut6ping3` for a johab-only install. Live classical-plus-johab folders must use the installer merge, not a copy of that sample.

## Rebuild

```bash
python rime/tools/build_dicts.py
python rime/tools/install_macos_rime.py   # copy + Deploy
```

Encoder: [`jczspec`](../jczspec/). Legacy Jyutping sources: [`old-code/jyutcitzi-code/rime/src`](../old-code/jyutcitzi-code/rime/src).

## Typing notes

Menu order and the seat-first commit rule are above. `R` → `々`. Optional `Q` `W` `E` `A` `S` `D` punctuator keys still insert tone marks directly. Apostrophe `'` separates syllables. See [`rime/README.md`](../rime/README.md).
