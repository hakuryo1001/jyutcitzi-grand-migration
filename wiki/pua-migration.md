# PUA migration

## Why move

Old jyutcitzi fonts assigned:

| Range | Role |
| --- | --- |
| `U+E000`–`U+F8FF` (BMP PUA) | Untoned (and some toned) precomposed syllables |
| `U+F0000`–… (SPUA-A) | Tone variants and overflow |

Those ranges collide with goetsu-siauzy private-use glyphs. Jyutcitzi must relocate.

## New home

Default allocation: **Supplementary PUA-B starting at `U+100000`**.

If goetsu-siauzy later claims the same window, slide the base and rewrite [`new-jyutcitzi-code/maps/old-to-new.tsv`](../new-jyutcitzi-code/maps/old-to-new.tsv); keep **glyph_id** as the long-term key in [`new-jyutcitzi-code/maps/glyph-id.json`](../new-jyutcitzi-code/maps/glyph-id.json).

Allocation order (packed):

1. Untoned classical / productive syllables (document-heavy)
2. Tone variants
3. Rare clusters and specials

Syllabic **m** = **五**, syllabic **ng** = **乂** (composed `⿱⺍…`). Legacy BMP/SPUA seats for `m\`` / `ng\`` / `爻…` remain as font-lookup aliases; identity for new text is the letter glyphs, not `𠄡`.

## Source of truth for the old map

[`old-code/jyutcitzi-code/font/fonts/mapping.txt`](../old-code/jyutcitzi-code/font/fonts/mapping.txt) (~35 668 rows).

Identity is the **glyph name** on each line (`比\``, `比乍`, `厶大禾円夫厶¯`, …), not the old codepoint.

## Known bugs in the old map (handled when canonicalising)

1. **`0xe015` collision** — both `ng_m` and `乍\`` claim the same BMP seat. Canonical inventory keeps one primary assignment and records the conflict; `乍\`` gets a distinct new seat by glyph_id.
2. **`hex_val` vs `hex_val_extend`** — in [`make_font_fonts.py`](../old-code/jyutcitzi-code/font/make_font_fonts.py), some late clusters (e.g. `zhw`/`chw`) wrote `hex_val` into the map while placing outlines at `hex_val_extend`. Result: **`0xf828` lists ~112 distinct names**. Canonicalisation treats each **name** as a unique glyph_id; colliding old codepoints are not trusted as identity.
3. **Duplicate name `止\``** — appears at both `0xe008` and `0xf5ec`. Prefer the BMP seat for the untoned atom; drop or alias the duplicate.

## Artifacts this phase

| File | Contents |
| --- | --- |
| `new-jyutcitzi-code/maps/glyph-id.json` | glyph_id → `{old_cp, letters, tone, new_cp}` |
| `new-jyutcitzi-code/maps/old-to-new.tsv` | `old_cp <tab> new_cp <tab> glyph_id` (one row per reliable old→new pair; collisions noted) |

A full document rewriter (`migrate-jcz`) is **deferred** — see [later.md](later.md). The map exists so the new font cmap is reproducible.
