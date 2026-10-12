# Baseline float fix (cell frame)

## Red (before)

- Letters mapped via `unit_box_to_font` into y ∈ [0, 1000].
- Host Honzi ink: Sans/Serif ≈ −104..865; PMingLiU ≈ −191..816 (typo asc 820).
- Measured jcz glyphs: minY ≈ 1..5, maxY ≈ 999 → floated ~110–190 units above Honzi.
- Tones used `ideo_unit_box_to_font` (host ink) → different vertical frame from letters.
- Oracle `unit_to_font_box` copied the same 0..1000 mapping → false green.

## Green (after)

- `rules.json#cell.frame = "ideo"`; `compile_real.cell_box_to_font` for all unit boxes.
- Report writes `cell_frame` / `cell_mode`.
- Oracle loads frame from report; ink-in-frame + ascender + host-parity (single full-cell).
- Contact sheet: each tile is johab + 漢 with a baseline guide.

```bash
PYTHONPATH=font python font/tests/shaping/test_geometry.py --expect-red  # on pre-fix TTF
PYTHONPATH=font python font/build/compile_real.py
PYTHONPATH=font python font/tests/shaping/test_geometry.py
PYTHONPATH=font python font/tools/contact_sheet.py
```
