# Coherence (gutters)

`PYTHONPATH=.:font python font/tools/gutter_report.py` writes one JSON per face.

`gutter` is the gap from the first part's trailing ink edge to the second part's leading edge (font units). Negative means the parts interlock.

Baseline before Stage A (24 Oct 2026, post SVG-frame compile):

| face | Han ⿰ | johab | wrap | stem (川) |
| --- | --- | --- | --- | --- |
| source-han-sans-regular | -45.5 | +71 | +73 | 75 |
| source-han-serif-regular | -67 | +66 | +63 | 100 |
| pmingliu | -65 | +87 | +75 | 107 |

Han left-ink share is about 0.36–0.37. After Stage A (`cell.tuck=-0.02`, overlapping family slots):

| face | Han ⿰ | johab | wrap | D-LR |
| --- | --- | --- | --- | --- |
| source-han-sans-regular | -45.5 | -27.5 | -27 | -38 |
| source-han-serif-regular | -67 | -35 | -36.5 | -66 |
| pmingliu | -65 | -24 | -30.5 | -50 |

Glyph count 45148 → 48072 (shared equal-split boxes that used to alias across families now differ). Budget still PASS.

Stage B thicken (`k=0.5`, x-shift union) doubled every stem. Reverted to `k=0`. 丩 D-LR atom overrides kept.
