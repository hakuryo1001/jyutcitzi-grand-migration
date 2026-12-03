# GPOS spike — rejected

Pieces stay pre-drawn in their rectangles. The shaper does not place them. `GDEF` plus a no-op GPOS remain the shipping tables. See [font/docs/workflow.md](../../docs/workflow.md).

The isolated `dist` experiment is gone. There is no face, no installer, and no rebuild path.

## What was measured

Shipping `ot_tables.py` and dist faces were never changed.

| face | numGlyphs | GSUB bytes | GPOS bytes |
| --- | ---: | ---: | ---: |
| Spike Sans | 38874 | 267940 | 342174 |
| Spike Serif | 38894 | 268002 | 341476 |
| Spike PMingLiU | 38894 | 268002 | 341476 |
| shipping Sans | 55982 | 315356 | 110 |

HarfBuzz ink boxes on 1580 strings, spike Sans versus shipping: 0 mismatches with `dist` on. CoreText wrap sweeps on macOS matched HarfBuzz ink glyph IDs (880/880 per face).

That method assembled squares. It is not the architecture.
