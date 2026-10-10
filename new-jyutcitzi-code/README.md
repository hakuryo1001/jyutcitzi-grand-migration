# new-jyutcitzi-code

New jyutcitzi pipeline: SPUA-B mapping, glyph compositor, SVG generation, font pack.

Composed-mode IDS follows [`../README.md`](../README.md) (unary ⺍, remaining-axis **only** exact `c[v]c`, short `/a/` = 下, syllabic **m**=五 / **ng**=乂, any ≤3-atom onset/coda cluster). Semanophore wraps are deferred. Legacy sources stay frozen under [`../old-code/jyutcitzi-code`](../old-code/jyutcitzi-code). Encoding docs live in [`../wiki`](../wiki).

## Layout

| Path | Role |
| --- | --- |
| `layout/` | Deterministic SVG compositor (duals, unary ⺍, remaining-axis, cluster columns) |
| `syllable/` | Jyutping → composed IDS / glyph_id / SPUA-B |
| `tools/` | `build_maps.py`, `generate_glyphs.py`, `build_font.py`, `test_syllable.py` |
| `maps/` | old→new SPUA-B seats + `extra-extended.json` for new glyphs |
| `glyphs/` | atom + syllable SVGs |
| `fonts/` | `JyutcitziSPUAB-Regular.ttf` |

## Build

```bash
cd new-jyutcitzi-code
python3 tools/build_maps.py
python3 tools/generate_glyphs.py
python3 tools/build_font.py
python3 tools/test_syllable.py
```

Needs: Python 3, `fonttools`, FontForge CLI.
