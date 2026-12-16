# rime — Jyutcitzi IME

RIME schemas for the johab commit and for linear text.

There are **no** middle-dot delimiters in candidates. The retired precomposed-seat schema (`U+100000+`) is gone. Composed Jyutcitzi is the packed johab commit. Linear text is the letters as Chinese characters.

File stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not overwrite a classical install that already has `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Monosyllables come from `lua_translator@jcz_spell` (exact parse): a closed-set seat, or a packed unseated phonetic, then wraps as a selector pair, then linear. Pair with a current **Jyutcitzi Johab** face so the composed pick shows one square. Menu order and the commit rules: [../wiki/rime.md](../wiki/rime.md).

## Schemas

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | Seat, or packed unseated phonetic; a radical is a selector pair |
| 粵切字 (線性) | `jcz_johab_ids` | The letters as Chinese characters, plus the real radical. No ideographic description character |

Dual orthographic parses (e.g. `sdwenfs`) appear as separate candidates.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (provides `jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`../font/dist/`](../font/dist/) — on macOS: `swift font/tools/install_macos_fonts.swift font` (font only; not this step).
3. On macOS, sync this directory into `~/Library/Rime` **beside** any classical install:

```bash
# from repo root (after build_dicts when tables changed)
python rime/tools/install_macos_rime.py
python rime/tools/install_macos_rime.py --dry-run    # print plan only
python rime/tools/install_macos_rime.py --no-deploy  # copy/merge; Deploy yourself
```

The installer overwrites every `jcz_*.yaml` plus the johab Lua modules under `lua/`, ensures `rime.lua` exports `jcz_favourites`, `jcz_spell`, `jcz_wrap_filter`, and `jcz_linear_span`, merges `jcz_johab` / `jcz_johab_ids` into an existing `default.custom.yaml`, and prepends `Jyutcitzi Johab Sans` on the Squirrel face keys. Favourite words live in `jcz_johab.favourites.dict.yaml` (exact code, file order) and are listed before the syllable tiers. It never touches classical `jyutcitzi_*`, `installation.yaml`, `user.yaml`, `build/`, or `sync/`. Johab dicts import `jyut6ping3` / `jyut6ping3.phrase`; if those YAML sources are missing from the user folder, the installer copies them from Squirrel SharedSupport (`…/Squirrel.app/Contents/SharedSupport/`). Then it runs Squirrel’s `rime_deployer --build` unless `--no-deploy`. A failed Deploy exits non-zero (files may still be in place).

The sample [`default.custom.yaml`](default.custom.yaml) / [`squirrel.custom.yaml`](squirrel.custom.yaml) in this directory are johab-only references. Do **not** copy them over a live classical-plus-johab folder — use the installer.

## Rebuild dictionaries

```bash
# from repo root, with jczspec installed (pip install -e .)
python rime/tools/build_dicts.py
python rime/tools/install_macos_rime.py   # copy regenerated tables + Deploy
```

Also regenerates `lua/jcz_wrap_data.lua`, `lua/jcz_spell_data.lua`, and encode fixtures. The installer copies whatever is already under `rime/`; it does not run `build_dicts` itself.

Encoder: [`../jczspec/`](../jczspec/). Legacy Jyutping sources stay under [`../old-code/`](../old-code/).

## Typing notes

The menu is the **exact** syllable typed (no 1-/2-letter abbrev, no prefix completion). Apostrophe `'` separates syllables. `R` → `々`. After a character is committed, typing that same character again keeps it and offers `々` (`同前`) on the next row, for a Johab square or one Honzi. Optional `QWERASD` punctuator marks still insert tone glyphs directly.

| Keys | Candidates (then linear, then honzi) |
| --- | --- |
| `sdw` | toneless composed `sdw` |
| `sdwv` / `sdwvv` | composed tones 1–8 / 2–8 |
| `sdwx` | s-left wraps, then composed, then linear with each s-left radical as a full glyph in front |
| `sdwxv` / `sdwvx` | composed tones 1–8, then those wraps with those tones |

`v` is the only tone key: **N** `v`s means tones **N–8**. `x` is the semanophore selector only (no tone). Linear jyutcitzi is always last among jyutcitzi; a selected family adds each radical as one full glyph before or after the letters, then the bare linear row. `ei'ai'i'samx` is that linear span for the whole apostrophe-joined string. Imported hanzi from `jyut6ping3` stay after that. Dual parses (e.g. `sdwenfs`) stay inside the composed tier. Requires the current johab face (cmap14 for alternate wrap slots).
