# Goetsuese / Jyutcitzi PUA detector

Classify **font-profile** text as Goetsuese (吴小字) or Jyutcitzi (粵切字) from which Private Use Area codepoints it uses. This package does not judge whether a Jyutcitzi composition is “legitimate.”

Runtime detection does **not** load the fonts. Analysis scripts scan the fonts once and freeze occupancy tables.

## Findings (from these two fonts)

| | Goetsu Siauzy | JyutcitziWithSourceHanSerifTCRegular |
|---|---|---|
| Inked PUA | 1085 | 35667 |
| `U+F021–U+F545` | 1085 ink, **232 empty** | **1317/1317 filled** |
| Exclusive PUA | **0** | 34582 |

Jyutcitzi occupies every Goetsuese slot that has ink, plus the 232 holes Goetsu Siauzy leaves (grid columns 26–31, e.g. `U+F03E`), plus `U+E000–EFFF`, `U+F546–F8FF`, and SPUA-A (`U+F0000+`).

So:

- Font-encoded Jyutcitzi is easy to detect: any Jyutcitzi-sure PUA (holes, E000, F546+, SPUA) → `jyutcitzi`.
- Overlap-only text with **2+** PUA characters is called `goetsuese` with length-based confidence. A **single** overlap character stays `ambiguous`.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Analyse the fonts

Fonts are read-only inputs:

- `fonts/goetsu-siauzy.ttf` — Goetsu TTF is an external input, not shipped here (place it at this path when analysing)
- `fonts/JyutcitziWithSourceHanSerifTCRegular.ttf`

```bash
python scripts/occupancy.py
python scripts/compare_occupancy.py
python scripts/list_glyphs.py
python scripts/classify_all_glyphs.py
python scripts/classify_text.py
python scripts/build_viewer_data.py
pytest
```

`compare_occupancy.py` writes `data/occupancy_sets.json` and copies it into the package.

## Glyph viewer

Static page (no Next.js). From this folder:

```bash
python scripts/build_viewer_data.py   # if occupancy_sets.json changed
python3 -m http.server 8000
```

Open http://localhost:8000/viewer/ — toggle Goetsuese / Jyutcitzi / side-by-side, filter ranges, paste PUA text in the preview box. `file://` will not load the JSON or fonts.

## Python API

```python
from goetsu_jcz_detect import detect

result = detect(some_text)
print(result.label, result.confidence, result.hint)
```

Labels:

- `jyutcitzi` — any Jyutcitzi-sure PUA (band holes, `U+E000–EFFF`, `U+F000–F020`, `U+F546–F8FF`, SPUA-A). Overlap glyphs in the same string do not change this.
- `goetsuese` — no Jyutcitzi-sure PUA, and at least two overlap-band PUA characters. Confidence is `1 - 0.5^(n-1)` (`n=2` → 0.5, `n=3` → 0.75, …). A single overlap character stays `ambiguous`.
- `ambiguous` — exactly one shared-ink PUA (too short to call)
- `mixed` — Goetsuese-only and Jyutcitzi-sure PUA together (does not occur with the current fonts)
- `none` — no PUA (hanzi, Latin, or web-style Jyutcitzi)

CLI: `goetsu-jcz-detect --json '…'` or `python -m goetsu_jcz_detect --json '…'`
