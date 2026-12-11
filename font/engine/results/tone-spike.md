# Tone-position spike

Date: 2026-10-24. Command: `PYTHONPATH=font python font/tools/tone_spike.py`.
Sheets and `report.json` live under `font/engine/results/tone-spike/`.

Thresholds were written before the sheets were opened:

- Arms 1, 2, 4: ≤5% of mark bbox overlapping on ≥95% of clusters; no cluster above 30%.
- Arm 3: hard zero overlap, and tone ink inside the `hhea` / `usWin` line box.

| Face | Arm 1 in-cell | Arm 2 corner | Arm 3 above |
| --- | --- | --- | --- |
| Sans | max 0.931 FAIL | max 0.661 FAIL | max 0.000, in-line, PASS |
| Serif | max 0.791 FAIL | max 0.599 FAIL | max 0.000, in-line, PASS |
| PMingLiU | max 0.685 FAIL | max 0.452 FAIL | max 0.000, overflow (top 1078 vs 824+199), FAIL |

Arm 2 reading tiles at 14/16 px are under each face's `2-reading.png`. The 0.10 em mark is about 1.6 px at 16 px. Attribution tiles (`2-attribution.png`) sit the mark ~7 units from the next square.

**Decision.** Arm 3 for every face. PMingLiU keeps the same TONE box; `compile_real` raises `hhea` / typo / `usWin` ascent to cover the mark. Arm 4 was not built.

Shipping TONE box: `[0.84, -0.13, 0.16, 0.12]`. The closer-tone pass left it at `[0.76, -0.13, 0.16, 0.12]` (right inset 0.08 em). The right edge is now flush with the cell (`x+w = 1`). FIT is identity `[0, 0, 1, 1]`. Do not move this box down or into the cell to chase old-code or kana closeness.

## Why not closer, overlay, or a kana pocket

Old faces baked the mark into a precomposed SVG (`old-code/jyutcitzi-code/font/tone_settings.py`). The letter was `scale_xy(0.8, 1)`; the mark sat in the leftover 0.20 em gutter (`SourceHanSansHWHC/Regular` apostrophe: `x_fac=0.71`, `y_offset=0`). That is FIT. We dropped the twins so the square stays unshrunk.

Kana dakuten sit inside the em, top-right, because か is drawn with an empty pocket and が only fills it (`ccmp` to the precomposed glyph, or GPOS mark-to-base into that pocket). The mark is a layer on empty design space, not on a stroke. Johab letters are CJK that fill the cell (并, 放, 攵, 气). There is no pocket.

Overlaying the tick into the unshrunk corner without changing the box is Arm 1 / 2 again (in-cell max overlap 0.93, corner 0.66). Paint-over hides contact; it does not make a gap. Invariant 3 forbids GPOS attach. A per-letter pocket is art on every phonetic, or a notched twin of FIT.

`test_geometry.py` reports a bbox ink-gap census (`MIN_TONE_GAP = 0.03` em, written before the numbers). Report-only: the oracle still gates hard-zero overlap and line-box containment. If wraps later sit under 0.03, that is a new plan (per-corner boxes), not another edit to this box.

First census (308 cases / face, 121 toned; bbox gap, not outline distance):

| Face | min | p50 | p95 | under 0.03 |
| --- | --- | --- | --- | --- |
| Sans | 0.015 | 0.048 | 0.111 | 36 (29.8%) |
| Serif | 0.021 | 0.041 | 0.077 | 16 (13.2%) |
| PMingLiU | 0.033 | 0.083 | 0.138 | 0 |

Wrap worst on Sans/Serif is `baa2` + s-bottom-left-support / s-bottom (thick), 0.015–0.021 em. Hard-zero still holds.
