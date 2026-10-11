# rime — Jyutcitzi IME

RIME schemas for johab (SPUA-B letters + ZWJ) and IDS interchange.

There are **no** middle-dot delimiters in candidates. The retired precomposed-seat schema (`U+100000+`) is gone.

## Schemas

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jyutcitzi_johab` | SPUA-B letters + ZWJ |
| 粵切字 (IDS 互通版) | `jyutcitzi_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) appear as separate candidates.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (provides `jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`../font/dist/`](../font/dist/). **Do not** mix old BMP/SPUA-A jyutcitzi fonts with goetsu-siauzy.
3. Copy the YAML files in this directory into your Rime user folder, then Deploy.
4. On macOS, `squirrel.custom.yaml` sets the candidate font face to `Jyutcitzi Johab Sans`.

## Rebuild dictionaries

```bash
# from repo root, with jczspec installed (pip install -e .)
python rime/tools/build_dicts.py
```

Encoder: [`../jczspec/`](../jczspec/). Legacy Jyutping sources stay under [`../old-code/`](../old-code/).

## Typing notes

Same tone keys as before (`v`/`x`/`q`, optional `QWER` marks). Apostrophe `'` separates syllables. `R` → `々`. Semanophore attach in the IME is not in this version.
