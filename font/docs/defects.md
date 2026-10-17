# Spec defects and defaults

From architecture memo section 10. Applied in jczspec / slots.

| ID | Issue | Default |
| --- | --- | --- |
| A | Remaining-axis vs leftover-axis | Follow examples: coda always right (`kis` → `⿰⿱…`, `paas` → `⿲…`). Lab E6 renders alternative. |
| B | cc leading IDC vs vertical stacks | Stacks vertical in column templates; no-nucleus `cc` follows leading letter IDC. |
| C | Wrap slot count | Derived from `data/semanophores/all.json`: **11** slots. |
| D | kw / gw | Whole-slot only (古, 夸): entire onset or coda; not stack atoms. |
| E | Clumsy initials 比 此 臼 乂 | Roles unchanged; art may change in lab. |
| F | Tones | Combining marks (Mn) after phonetic; carrier-last (`T.mk.full` adv 1000); GDEF+no-op GPOS; FIT/TONE from `rules.json`. Legacy SPUA tone seats are cmap aliases. Placement asserted by `test_geometry.py`. No Suzhou numerals. |
| G | Vertical / bold / Gothic | Out of scope for v1. |
| H | Floating vs Honzi | Letters used `unit_box_to_font` → y 0..1000 while host Honzi sit in the measured ideo box (Sans ≈ −104..865; PMing ≈ −191..816). Tones already used the ideo frame, so marks looked spatially off relative to letters. Fix: one `cell_box_to_font` for letters/tones/wraps (`rules.json#cell.frame=ideo`). Oracle: ink-in-frame + ascender + host-parity on single full-cell carriers. Contact sheet draws 漢 neighbour + baseline. |
| I | Union-box drift | `union_ideo_box` recomputed the source/cell frame from the inventory on every build; the lab recomputed it again over a different atom set. Adding a letter moved every glyph. Fix: declared `design_grid` in `font/rules/<base>/glyphs.json` (versioned; only `change_grid.py` may widen it). Containment check fails the build if any ink falls outside. See [placement.md](placement.md). |
