# Glyph layout (johab)

The live compositor is **OpenType `ccmp`**, not the retired SVG layout engine.

**Numbers live in generated [geometry.md](geometry.md)** (`python -m jczspec.cli write-geometry`). This page is prose only.

## How composition works

1. [`jczspec`](../jczspec/) picks a template / family for a parse (35 shapes).
2. [`font/build/gen_variants.py`](../font/build/gen_variants.py) emits `(atom, box)` glyphs via `BoxRegistry`.
3. [`font/build/make_fea.py`](../font/build/make_fea.py) substitutes joiner-joined letter sequences (+ optional Mn tone + radical) into those overlays. That sequence is what a seat or a packed commit expands to. The IME does not insert it. See [writing.md](writing.md).
4. [`font/build/compile_real.py`](../font/build/compile_real.py) pulls host outlines, installs GDEF/GPOS, writes `font/dist/<base>/`.

Exactly one glyph has advance 1000. Unwrapped, that is the last phonetic, and a tone may follow it at advance 0. Wrapped, the semanophore is last. Geometry knobs: `font/rules/<base>/rules.json` (tone FIT/TONE) and `data/semanophores/layout.json` (wrap sem/gap/tone_mode). Workflow: [font/docs/workflow.md](../font/docs/workflow.md).

## Templates (families)

| Case | Layout | Template |
| --- | --- | --- |
| Unary | unary mark over the letter | U |
| Classical dual | half/half by onset’s preferred IDC | D-LR / D-TB |
| Remaining-axis `c[v]c` | classical dual, then always left-right with coda | RA |
| Nucleus then coda | always horizontal | NC |
| Consonant-only | vertical stacks | CO |
| Cluster columns | onset stack / nucleus / coda stack | CC |

## Ordinary hanzi

Stand-alone johab fonts contain Jyutcitzi only. Ordinary hanzi come from another font by fallback. See [later.md](later.md).
