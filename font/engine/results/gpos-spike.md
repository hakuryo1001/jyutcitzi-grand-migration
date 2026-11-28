# GPOS spike results

Isolated face at `font/engine/spike_gpos/JCZSpikeGPOS.ttf`.
Shipping `ot_tables.py` and dist faces were not changed by this experiment.

## Counts

- spike `numGlyphs`: **26370**
- shipping Sans `numGlyphs`: **55982**
- spike GSUB bytes: 141048
- spike GPOS bytes: 54704
- shipping GSUB bytes: 315356
- shipping GPOS bytes: 110

GPOS lookups hang on **kern**, **dist**, and **mark** (same placement body).

## HarfBuzz ink vs shipping (1 unit)

- `baa`: DIFF (kern/dist/mark off boxes=[])
- `baa2`: DIFF (kern/dist/mark off boxes=[(2000, 702, 2155, 864)])
- `paa`: DIFF (kern/dist/mark off boxes=[])
- `kis`: DIFF (kern/dist/mark off boxes=[])
- `aa`: DIFF (kern/dist/mark off boxes=[])
- `sdw`: DIFF (kern/dist/mark off boxes=[])
- `ei`: DIFF (kern/dist/mark off boxes=[])

HarfBuzz mismatches: 7/7

## Other engines

- CoreText: harness imported; see test_coretext.py for wrap sweep
- Chrome / Safari `font-kerning: none` and `font-feature-settings: "kern" 0`: manual — if placement is on `kern`, letters collapse to the origin box.
- Word / Notepad (Windows): not available in this environment.

## Decision

Single-pos GPOS assigns one offset per size glyph (last writer).
Shared sizes used in more than one slot therefore cannot all match.
Contextual wrap lookahead was not enough to separate two slots of the same wrap that share a size. Adopt only if a later spike proves per-chain contextual GPOS matches HarfBuzz, CoreText, Chrome, and DirectWrite with the feature on, and the feature-off fallback is acceptable.

**Keep the positioning approach out of the shipping build.**

