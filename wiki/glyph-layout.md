# Glyph layout (johab)

The live compositor is **OpenType `ccmp`**, not the retired SVG layout engine.

## Geometry

Composed phonetics follow the spatial cases in the ruleset / [encoding.md](encoding.md):

| Case | Layout | Template |
| --- | --- | --- |
| Unary | unary mark over the letter | U |
| Classical dual | half/half by onset’s preferred IDC | D-LR / D-TB |
| Remaining-axis `c[v]c` | classical dual, then always left-right with coda | RA |
| Nucleus then coda | always horizontal | NC |
| Consonant-only | vertical stacks | CO |
| Cluster columns | onset stack / nucleus / coda stack; lone tb onset nests dual in left 2/3 | CC |

Examples: `kis` and `paas` use RA; `sdwenfs` uses CC; lone tb `c[v]ccc` is `⿰(⿱…, ⿳…)` not a plain `⿲`.

## How the font draws

1. [`jczspec`](../jczspec/) decides the template / family for a parse.
2. [`font/build/gen_variants.py`](../font/build/gen_variants.py) enumerates slot-variant glyphs (letter × template × slot × wrap).
3. [`font/build/make_fea.py`](../font/build/make_fea.py) emits `ccmp` lookups that substitute ZWJ-joined letter sequences into those variants (and a cell glyph).
4. [`font/build/compile_real.py`](../font/build/compile_real.py) pulls outlines from host OTF/TTF + SVG specials, writes [`font/dist/<base>/JyutcitziJohab*-Regular.ttf`](../font/dist/).

Per-base affine / override rules: [`font/rules/<base>/`](../font/rules/).

Lab backends under [`font/lab/`](../font/lab/) (affine, offset, kage placeholder, and so on) are for experiment and ranking — not the shipped font.

## Ordinary hanzi

Stand-alone johab fonts contain Jyutcitzi only. Ordinary hanzi come from another font by fallback. Integrated host+Jyutcitzi fonts are deferred — see [later.md](later.md) and [`font/docs/later.md`](../font/docs/later.md).
