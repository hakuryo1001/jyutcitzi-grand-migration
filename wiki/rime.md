# RIME

Schemas under [`rime/`](../rime/):

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | Closed-set seat (+ Mn tone) or letters+ZWJ; plus linear candidates |
| 粵切字 (IDS 互通版) | `jcz_johab_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) appear as separate candidates. No middle-dot delimiters.

Stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not collide with a classical install’s `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Default `jcz_johab` monosyllables offer **two** candidates per Jyutping code:

- **Composed** (higher weight): closed-set shapes commit an algebraic SPUA-B seat plus optional Mn tone (one grapheme cluster). Extended shapes commit letters + ZWJ + Mn.
- **Linear**: same letters, no joiner — always uncomposed.

Phrases and lettered tables stay composed-only. IDS schema is unchanged. Interchange / export uses `decompose` (letters + ZWJ), not seats.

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

Same tone keys as before (`v`/`x`/`q`). Digits **1–8** commit combining marks (U+0315, U+0301, …). `R` → `々`. Semanophore wraps: after every plain johab/IDS candidate and **before** imported hanzi, `jcz_wrap_filter` lists every classified radical on each composed form (see [`rime/README.md`](../rime/README.md)).
