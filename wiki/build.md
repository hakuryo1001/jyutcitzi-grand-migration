# Build

## Font / maps / glyphs

From [`new-jyutcitzi-code/`](../new-jyutcitzi-code/):

```bash
cd new-jyutcitzi-code
python3 tools/build_maps.py
python3 tools/generate_glyphs.py
python3 tools/build_font.py
python3 tools/test_syllable.py
```

Requirements: Python 3, `fonttools`, FontForge CLI (`brew install fontforge`).

Outputs (under `new-jyutcitzi-code/`):

- `maps/glyph-id.json`, `maps/old-to-new.tsv`, `maps/conflicts.json`
- `glyphs/atoms/`, `glyphs/syllables/`
- `fonts/JyutcitziSPUAB-Regular.ttf` — SPUA-B cmap
- `syllable/` — shared Jyutping → IDS / SPUA-B encoder (no middle-dot delimiters)

## RIME dictionaries

```bash
cd new-jyutcitzi-RIME
python3 tools/build_dicts.py
```

Writes `jyutcitzi_ids*.dict.yaml` and `jyutcitzi_font*.dict.yaml` (plus `jyutcitzi_core.lettered.dict.yaml`).

## Transliterate smoke test

```bash
cd new-jyutcitzi-transliterate
python3 tests/test_smoke.py
```
