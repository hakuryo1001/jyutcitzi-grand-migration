# PUA migration (legacy)

## Why move

Old jyutcitzi fonts assigned:

| Range | Role |
| --- | --- |
| `U+E000`–`U+F8FF` (BMP PUA) | Untoned (and some toned) precomposed syllables |
| `U+F0000`–… (SPUA-A) | Tone variants and overflow |

Those ranges collide with goetsu-siauzy private-use glyphs. Jyutcitzi must relocate.

## What the live system uses

| Range | Role |
| --- | --- |
| `U+10F000`–`U+10F056` | Johab letter atoms, unary mark, and the live joiner (`U+10F056`). `U+200D` is a cmap alias of that joiner. See [`spec/letters.json`](../spec/letters.json) |
| `U+10F057`– | Spill pool for semanophore mirrors that cannot use a formula address ([`spec/mirror_spill.json`](../spec/mirror_spill.json)) |
| `U+F732B`– | Formula display mirrors for the nine frozen CJK blocks in [`jczspec/wrap_encode.py`](../jczspec/wrap_encode.py). `亻` is `U+F73E6` |
| `U+F0000`–`U+F732A` | Legacy jyutcitzi. Reserved for document migration. Not reused for mirrors |

Precomposed syllable seats at `U+100000+` from the retired SVG pipeline are **not** used by the johab font or RIME.

## Frozen maps (for a future migrator)

Rescued under [`data/legacy-pua/`](../data/legacy-pua/):

| File | Role |
| --- | --- |
| `old-to-new.tsv` | `old_cp → new_cp → glyph_id` where `new_cp` is the **retired** precomposed `U+100000+` seat |
| `conflicts.json` | Known old-map bugs / ambiguous pile-ups |

`glyph_id` is the long-term syllable identity (e.g. letter string + tone). A future `migrate-jcz` tool should rewrite old documents via this table (or via glyph_id → johab/IDS), not by assuming `new_cp` is still in the font.

Goetsu occupancy tables for clash analysis: [`data/goetsu/`](../data/goetsu/).

## Document migration status

Still deferred — see [later.md](later.md).
