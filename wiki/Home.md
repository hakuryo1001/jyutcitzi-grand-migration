# Jyutcitzi grand migration

This wiki documents the new jyutcitzi standard and how this repository realises it.

## Goals

1. **Move seats.** Old jyutcitzi fonts packed precomposed syllables into the BMP PUA (`U+E000`) and Supplementary PUA-A (`U+F0000`). Those ranges clash with goetsu-siauzy. Jyutcitzi glyphs need a new private-use block and a reproducible old→new map.
2. **Future-proof composition.** Free semanophore pairing cannot be done by minting one PUA codepoint per `(phonetic × radical × IDC)`. Interchange should be compositional; fonts should ship atoms plus a finite classical cache, not an unbounded cartesian product.

## What this repo builds now

| Deliverable | Location |
| --- | --- |
| Encoding and layout docs | [wiki/](.) |
| New pipeline (maps, layout, glyphs, font) | [`new-jyutcitzi-code/`](../new-jyutcitzi-code/) |
| Shared syllable encoder (Jyutping → IDS / SPUA-B) | [`new-jyutcitzi-code/syllable/`](../new-jyutcitzi-code/syllable/) |
| Old→new PUA map | [`new-jyutcitzi-code/maps/`](../new-jyutcitzi-code/maps/) |
| Glyph compositor | [`new-jyutcitzi-code/layout/`](../new-jyutcitzi-code/layout/) |
| Generated SVGs | [`new-jyutcitzi-code/glyphs/`](../new-jyutcitzi-code/glyphs/) |
| New font (SPUA-B cmap) | [`new-jyutcitzi-code/fonts/`](../new-jyutcitzi-code/fonts/) |
| RIME IME (IDS + SPUA-B schemas) | [`new-jyutcitzi-RIME/`](../new-jyutcitzi-RIME/) |
| Transliterate CLI | [`new-jyutcitzi-transliterate/`](../new-jyutcitzi-transliterate/) |
| Three-way Goetsu / old JCZ / new JCZ viewer | [`new-goetsu-siauzy-jyutcitzi-differentiator/`](../new-goetsu-siauzy-jyutcitzi-differentiator/) |

Interchange is **IDS**. Display cache is **SPUA-B**. The old middle-dot (`·`) “web” orthography is **not** used.

## What is deferred

Document rewriting (`migrate-jcz`), IME semanophore attach, and a browser IDS renderer remain in [later.md](later.md).

## Reading order

1. [encoding.md](encoding.md) — classical duals, extended `ccc-[vc]-ccc`, IDS, one-semanophore rule  
2. [inventory.md](inventory.md) — letter atoms and finals  
3. [pua-migration.md](pua-migration.md) — old seats, new SPUA-B home, known map bugs  
4. [glyph-layout.md](glyph-layout.md) — how stacks and columns become SVG  
5. [build.md](build.md) — regenerate maps, glyphs, font, RIME dicts  

## Pipeline

```text
wiki pages ──► layout rules
atom SVGs  ──► layout engine ──► syllable SVGs ──► font (U+100000+)
old mapping.txt ──► maps/old-to-new.tsv ──────────┘
syllable/ ──► IDS + SPUA-B ──► RIME dicts + transliterate
```

Legacy sources stay frozen under [`old-code/`](../old-code/). `jyutcitzi-code`, `jyutcitzi-RIME`, and `jyutcitzi-transliterate` are git submodules of the existing GitHub repos.

Rebuild: see [build.md](build.md).
