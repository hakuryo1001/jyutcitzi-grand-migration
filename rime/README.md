# rime — Jyutcitzi IME

RIME schemas for johab (SPUA-B letters + ZWJ) and IDS interchange.

There are **no** middle-dot delimiters in candidates. The retired precomposed-seat schema (`U+100000+`) is gone.

File stems use the `jcz_` prefix (`jcz_johab`, `jcz_johab_ids`, `jcz_core.lettered`) so they do not overwrite a classical install that already has `jyutcitzi_web`, `jyutcitzi_font`, or `jyutcitzi_core.lettered`.

Johab monosyllables offer composed (closed-set algebraic seat + Mn tone, or letters+ZWJ for extended) and linear (SPUA, no joiner) candidates. Pair with a current **Jyutcitzi Johab** face so the composed pick shows Hangul-like squares.

## Schemas

| Schema | `schema_id` | Output |
| --- | --- | --- |
| 粵切字 (Johab 組字版) | `jcz_johab` | SPUA-B letters + ZWJ |
| 粵切字 (IDS 互通版) | `jcz_johab_ids` | Ideographic Description Sequences |

Dual orthographic parses (e.g. `sdwenfs`) appear as separate candidates.

## Install

1. Install [RIME Cantonese](https://github.com/rime/rime-cantonese) (provides `jyut6ping3` / `jyut6ping3.phrase`).
2. Install a johab face from [`../font/dist/`](../font/dist/). **Do not** mix old BMP/SPUA-A jyutcitzi fonts with goetsu-siauzy.
3. Copy every `jcz_*` YAML file from this directory into your Rime user folder. **Do not** overwrite an existing `default.custom.yaml`, `squirrel.custom.yaml`, or classical `jyutcitzi_*` file.
4. Edit your existing `default.custom.yaml` and add `jcz_johab` and `jcz_johab_ids` beside any classical schemas (e.g. `jyutcitzi_web`, `jyutcitzi_font`), then Deploy.
5. On macOS, prepend `Jyutcitzi Johab Sans` to the font faces already listed in `squirrel.custom.yaml` (keep the classical faces for the old keyboards).

The sample [`default.custom.yaml`](default.custom.yaml) in this directory is for a johab-only install. Beside classical schemas, merge the new ids into the list instead of copying the sample over.

## Rebuild dictionaries

```bash
# from repo root, with jczspec installed (pip install -e .)
python rime/tools/build_dicts.py
```

Encoder: [`../jczspec/`](../jczspec/). Legacy Jyutping sources stay under [`../old-code/`](../old-code/).

## Typing notes

Same tone keys as before (`v`/`x`/`q`, optional `QWER` marks). Apostrophe `'` separates syllables. `R` → `々`. Semanophore attach in the IME is not in this version.
