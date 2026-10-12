# Geometry oracle — Phase 0 red baseline

- Date: 2026-10-12
- Font: `dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf`
- Command: `PYTHONPATH=font:. python font/tests/shaping/test_geometry.py`
- uharfbuzz: 0.56.3; scripts seen: `Hani`

## Result

**RED** (expected): 79 / 98 cases failed.

Dominant failure: **carrier is not last** — the last phonetic `.tf` twin has advance 1000 and the `T.mk` tone glyph (advance 0) follows it, so tone ink is drawn one em to the right of the cell.

Samples:

- `baa1` → carrier_idx=2 last=3 (`…nu.full.tf` then `T.mk.full`)
- `linear-aa1` → two carriers; tone ink outside cell
- `baa+legacy-SPUA-tone1` → legacy Co tone seat ink at x≈1943

After Phase 1 (carrier + GDEF/GPOS), re-run with `--expect-green`.
