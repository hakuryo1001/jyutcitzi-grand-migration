# RIME

Schemas under [`rime/`](../rime/):

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | SPUA-B letters + ZWJ (+ Mn tone); plus linear candidates |
| 粵切字 (IDS 互通版) | `jcz_johab_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) stay inside the composed tier. No middle-dot delimiters.

Stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not collide with a classical install’s `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Monosyllables come from `lua_translator@jcz_spell` for the **exact** code typed. The typed keys are one syllable plus an optional suffix of `x` and `v`s (`x` may sit before or after the `v`s).

## Commit form (do not regress)

A composed johab candidate is **SPUA-B letters joined by `U+200D` (ZWJ)**. Tone is an Mn mark appended with no joiner. A wrap is that spelling plus another ZWJ and the radical.

Do **not** commit an algebraic seat (`U+109000+`, `to_johab_commit`). Those glyphs are empty placeholders. The font’s `ccmp` expands a seat into letters + ZWJ, and CoreText does not ligate that expansion, so the letters draw side by side at full advance. That is the “failed to compose” bug. Seats stay a `compose` / `decompose` alias only. The IME calls `to_johab` (letters + ZWJ). Linear is the same letters with no joiner.

## Menu order

`v` is the only tone key. **N** `v`s means tones **N–8** (tone N first). No `v` means no tone marks. `x` is the semanophore selector only. `q` is not a tone. What is on top is exactly the syllable typed (`sdw` is the `sdw` block, not a longer word that starts with those letters). No prefix completion, no 1- or 2-letter abbreviation.

| Keys | Order |
| --- | --- |
| `sdw` | toneless composed, then linear, then honzi |
| `sdwv` | composed tones 1–8, then linear, then honzi |
| `sdwvv` | composed tones 2–8, then linear, then honzi |
| `sdwx` | toneless composed, then every semanophore wrap, then linear, then honzi |
| `sdwxv` / `sdwvx` | composed tones 1–8, then those wraps with those tones, then linear, then honzi |

Tiers, when the keys call for them:

1. Composed jyutcitzi (toneless, or tones N–8 once `v` is typed).
2. Composed jyutcitzi with semanophore (only with `x` and no `v`).
3. Composed jyutcitzi with semanophore and tones (only with `x` and `v`).
4. Linear jyutcitzi — always, toneless, never wrapped, after the composed tiers.
5. Honzi — always last.

Phrases and lettered tables stay composed-only. The IDS schema uses the same key rules and emits IDS instead of letters + ZWJ.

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

Menu order and the ZWJ commit rule are above. `R` → `々`. Optional `Q` `W` `E` `A` `S` `D` punctuator keys still insert tone marks directly. Apostrophe `'` separates syllables. See [`rime/README.md`](../rime/README.md).
