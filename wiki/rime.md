# RIME

Schemas under [`rime/`](../rime/):

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jyutcitzi_johab` | SPUA-B letters + ZWJ for the johab font |
| 粵切字 (IDS 互通版) | `jyutcitzi_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) appear as separate candidates. No middle-dot delimiters.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (`jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`font/dist/`](../font/dist/) (e.g. Jyutcitzi Johab Sans).
3. Copy the YAML files in `rime/` into your Rime user folder, then Deploy.
4. On macOS, [`squirrel.custom.yaml`](../rime/squirrel.custom.yaml) sets the candidate font face to `Jyutcitzi Johab Sans`.

Default schema list: johab, ids, then `jyut6ping3`.

## Rebuild

```bash
python rime/tools/build_dicts.py
```

Encoder: [`jczspec`](../jczspec/). Legacy Jyutping sources: [`old-code/jyutcitzi-code/rime/src`](../old-code/jyutcitzi-code/rime/src).

## Typing notes

Same tone keys as before (`v`/`x`/`q`, optional `QWER` marks). Apostrophe `'` separates syllables. `R` → `々`. Semanophore attach in the IME is not in this version.
