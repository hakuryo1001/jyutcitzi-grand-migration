# Geometry oracle — Phase 1+ green

- Date: 2026-10-12
- Command: `PYTHONPATH=font:. python font/tests/shaping/test_geometry.py --expect-green`
- Glyphs per face (11 wrap slots, BoxRegistry dedupe): **23 583** (was ~27 353 pre-dedupe / 2 wraps)

## Result

**GREEN** on all three faces: Sans, Serif, PMingLiU — 98 cases each, 0 failures.

Carrier-last holds; tone ink ⊂ TONE; phonetic ⊂ FIT; GDEF+GPOS keep Mn engines from fallback-positioning.

Contact sheets: `font/dist/<base>/sheet.png` (tones + 11 wrap samples).

Budget: `font/dist/budget_report.json` — PASS; nest-class price 1864; ~18 subclass headroom.
