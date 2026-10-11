# RIME

Schemas under [`rime/`](../rime/):

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | Composed (SPUA + ZWJ) and linear (SPUA, no joiner) candidates |
| 粵切字 (IDS 互通版) | `jcz_johab_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) appear as separate candidates. No middle-dot delimiters.

Stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not collide with a classical install’s `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Default `jcz_johab` monosyllables offer **two** candidates per Jyutping code: **composed** (SPUA letters + ZWJ, higher weight — Hangul-like square with the johab font; side-by-side letters without it) and **linear** (same letters, no joiner — always uncomposed). Phrases and lettered tables stay composed-only. IDS schema is unchanged. The font still maps the reserved dedicated joiner seat as a cmap alias.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (`jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`font/dist/`](../font/dist/) (e.g. Jyutcitzi Johab Sans).
3. Copy every `jcz_*` YAML file from `rime/` into your Rime user folder. Do not overwrite an existing `default.custom.yaml`, `squirrel.custom.yaml`, or classical `jyutcitzi_*` file.
4. Edit your existing `default.custom.yaml` and add `jcz_johab` and `jcz_johab_ids` beside any classical schemas, then Deploy.
5. On macOS, prepend `Jyutcitzi Johab Sans` to the font faces already listed in [`squirrel.custom.yaml`](../rime/squirrel.custom.yaml).

The sample [`default.custom.yaml`](../rime/default.custom.yaml) lists johab, IDS, then `jyut6ping3`. Beside classical schemas, merge those ids into the list instead of replacing the file.

## Rebuild

```bash
python rime/tools/build_dicts.py
```

Encoder: [`jczspec`](../jczspec/). Legacy Jyutping sources: [`old-code/jyutcitzi-code/rime/src`](../old-code/jyutcitzi-code/rime/src).

## Typing notes

Same tone keys as before (`v`/`x`/`q`). Digits **1/4** commit default marks apostrophe/quote; digits **7/8** select ¯/⁼. On the johab schema, `QWERAS` insert SPUA-B seats for ¯ ´ grave ⁼ ˝ ﾞ. IDS schema inserts Unicode marks. Speller delimiter apostrophe separates syllables (distinct from the tone-1 SPUA seat). `R` → `々`. Semanophore attach in the IME is not in this version.
