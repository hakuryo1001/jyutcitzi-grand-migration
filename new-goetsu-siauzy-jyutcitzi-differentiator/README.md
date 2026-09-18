# Goetsuese / old Jyutcitzi / new Jyutcitzi (SPUA-B) differentiator

Three-way PUA occupancy detector and glyph viewer. Classifies font-encoded text as **Goetsuese** (吴小字) or **Jyutcitzi** (粵切字 — old BMP/SPUA-A or new SPUA-B). This package does not judge whether a Jyutcitzi composition is “legitimate.”

Runtime detection does **not** load the fonts. Analysis scripts scan the fonts once and freeze occupancy tables.

The frozen predecessor lives under [`../old-code/goetsu-siauzy-jyutcitzi-differentiator/`](../old-code/goetsu-siauzy-jyutcitzi-differentiator/).

## Findings (three fonts)

| | Goetsusioji | Old Jyutcitzi | New Jyutcitzi (SPUA-B) |
|---|---|---|---|
| Inked PUA | 1085 | 35667 | ~35559 |
| `U+F021–U+F545` | 1085 ink, **232 empty** | **1317/1317 filled** | **0** (band left free) |
| Exclusive vs Goetsu | **0** | 34582 | all SPUA-B |
| BMP PUA / SPUA-A ink | band only | yes | **0** (`seat_move_ok`) |

So:

- **New** font-encoded Jyutcitzi is easy: any SPUA-B in `jcz_new` → `jyutcitzi`.
- **Old** font-encoded Jyutcitzi: any Jyutcitzi-sure PUA (holes, E000, F546+, SPUA-A) → `jyutcitzi`.
- Overlap-only text with **2+** PUA characters is called `goetsuese` with length-based confidence. A **single** overlap character stays `ambiguous`.
- Overlap-band + SPUA-B in one string → `mixed` (two systems after the seat move).

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Analyse the fonts

Fonts are read-only inputs (symlinks under `fonts/`):

- `fonts/goetsusioji.ttf`
- `fonts/JyutcitziWithSourceHanSerifTCRegular.ttf` (legacy)
- `fonts/JyutcitziSPUAB-Regular.ttf` → `../new-jyutcitzi-code/fonts/`

Maps used by the viewer:

- `../new-jyutcitzi-code/maps/glyph-id.json`
- `../new-jyutcitzi-code/maps/old-to-new.tsv`
- `../new-jyutcitzi-code/maps/extra-extended.json`
- `../new-jyutcitzi-code/maps/conflicts.json`

```bash
# Reuse existing goetsu/old dumps; only scan the new font:
python scripts/occupancy.py --skip-legacy
# Or rescan all three:
# python scripts/occupancy.py

python scripts/compare_occupancy.py
python scripts/build_viewer_data.py
pytest
```

`compare_occupancy.py` writes `data/occupancy_sets.json` (including `jcz_new`) and copies it into the package. It also writes `data/overlap-F021-F545.html` with a mapped new-JCZ column.

## Glyph viewer (three-way)

Static page. From this folder:

```bash
python scripts/build_viewer_data.py   # if maps or occupancy_sets.json changed
python3 -m http.server 8000
```

Open http://localhost:8000/viewer/

- Toggle **Goetsuese / Old JCZ / New JCZ / All three**
- Each cell shows `old_cp → new_cp` plus `glyph_id`
- Filters include band holes, SPUA-B extras, and old-cp collisions (one row per `glyph_id`)
- Paste box remaps old↔new seats for the preview panes

`file://` will not load the JSON or fonts.

## Python API

```python
from goetsu_jcz_detect import detect

result = detect(some_text)
print(result.label, result.confidence, result.hint)
print(result.jcz_new)  # SPUA-B evidence
```

Labels:

- `jyutcitzi` — any Jyutcitzi-sure PUA (old exclusive **or** new SPUA-B)
- `goetsuese` — no Jyutcitzi-sure PUA, and at least two overlap-band PUA characters
- `ambiguous` — exactly one shared-ink PUA (too short to call)
- `mixed` — Goetsuese-only exclusive + Jyutcitzi-sure, **or** overlap-band + SPUA-B together
- `none` — no PUA (hanzi, Latin, or IDS interchange)

CLI: `goetsu-jcz-detect --json '…'` or `python -m goetsu_jcz_detect --json '…'`
