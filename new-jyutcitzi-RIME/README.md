# new-jyutcitzi-RIME

RIME schemas for the **new** jyutcitzi encoding (SPUA-B font + IDS interchange).

Replaces the old BMP/SPUA-A “font” and middle-dot “web” keyboards. There are **no** `·` (middle-dot) delimiters in candidates.

## Schemas

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (IDS 互通版) | `jyutcitzi_ids` | Ideographic Description Sequences (`⿰`/`⿱`/`⿲`/`⿳`) |
| 粵切字 (SPUA-B 字體版) | `jyutcitzi_font` | Precomposed syllables in Supplementary PUA-B (`U+100000+`) |

Dual orthographic parses (e.g. `sdwenfs` → `sdw-en-fs` and `sdw-e-nfs`) appear as separate candidates.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (provides `jyut6ping3` / `jyut6ping3.phrase`).
2. Install the new font from [`../new-jyutcitzi-code/fonts/JyutcitziSPUAB-Regular.ttf`](../new-jyutcitzi-code/fonts/JyutcitziSPUAB-Regular.ttf). **Do not** mix old BMP/SPUA-A jyutcitzi fonts with goetsu-siauzy.
3. Copy the YAML files in this directory into your Rime user folder, then Deploy.
4. On macOS, `squirrel.custom.yaml` sets the candidate font face to `JyutcitziSPUAB-Regular`.

## Rebuild dictionaries

Dictionaries are generated from frozen `jyut6ping3` sources plus the shared syllable encoder:

```bash
cd ../new-jyutcitzi-code && python3 tools/build_maps.py   # if maps missing
cd ../new-jyutcitzi-RIME && python3 tools/build_dicts.py
```

Encoder: [`../new-jyutcitzi-code/syllable/`](../new-jyutcitzi-code/syllable/). Legacy sources stay under [`../old-code/`](../old-code/).

## Typing notes

Same tone keys as before (`v`/`x`/`q`, optional `QWER` marks). Apostrophe `'` separates syllables. `R` → `々`. Semanophore attach in the IME is not in this version.
