# PUA migration (legacy)

## Why move

Old jyutcitzi fonts assigned:

| Range | Role |
| --- | --- |
| `U+E000`–`U+F8FF` (BMP PUA) | Untoned (and some toned) precomposed syllables |
| `U+F0000`–… (SPUA-A) | Tone variants and overflow |

Those ranges collide with goetsu-siauzy private-use glyphs. Jyutcitzi must relocate.

## What the live system uses

The map is [`spec/encoding.json`](../spec/encoding.json), edition 2. Nothing is allocated in BMP private use, so goetsu-siauzy (`U+F021`–`U+F545`) is untouched.

| Range | Role |
| --- | --- |
| `U+F0000`–`U+F732A` | Legacy jyutcitzi. Reserved for document migration. Not reused for mirrors |
| `U+F732B`–`U+FE28A` | Formula mirrors for unified, Ext-A, the radicals supplement, Kangxi, compatibility, and CJK symbols. `亻` is `U+F73E6` |
| `U+FE28B`–`U+FFFFD` | Free, for formula rows of later Unicode blocks |
| `U+100000`–`U+10A6DF` | Ext-B formula mirrors |
| `U+10B000`–`U+10DFFF` | Closed-set syllable seats. 9102 used from the base; the rest is headroom |
| `U+10E000`–`U+10EFFF` | Spill pool for radicals with no usable formula address ([`spec/mirror_spill.json`](../spec/mirror_spill.json)) |
| `U+10F000`–`U+10F0FF` | Letters, unary mark, legacy tone aliases, and the live joiner `U+10F056`. New letters append after the joiner. See [`spec/letters.json`](../spec/letters.json) |
| `U+10F100`–`U+10F1FF` | Reserved controls. Nothing emits them |
| `U+E0100`–`U+E01EF` | Not private use. `U+E0100` and `U+E0101` start a radical pair ([`spec/radical_selectors.json`](../spec/radical_selectors.json)). `U+E0102`–`U+E014F` are letter continuations ([`spec/letter_continuations.json`](../spec/letter_continuations.json)) and are also used as the low half of a radical pair. Do not renumber either table. The joiner plus mirror still shapes |

`U+100000`–`U+108B52` used to be the retired precomposed-syllable seats. That range is dead: Ext-B mirrors now occupy it. A migrator rewrites old documents through `glyph_id` to johab or IDS. It must not target the `new_cp` column of `old-to-new.tsv`.

## Frozen maps (for a future migrator)

Rescued under [`data/legacy-pua/`](../data/legacy-pua/):

| File | Role |
| --- | --- |
| `old-to-new.tsv` | `old_cp → new_cp → glyph_id` where `new_cp` is the **retired** precomposed `U+100000+` seat |
| `conflicts.json` | Known old-map bugs / ambiguous pile-ups |

`glyph_id` is the long-term syllable identity (e.g. letter string + tone). A future `migrate-jcz` tool should rewrite old documents via `glyph_id` to johab or IDS. The `new_cp` column is a retired seat in the dead `U+100000`–`U+108B52` range and is not a font codepoint.

Goetsu occupancy tables for clash analysis: [`data/goetsu/`](../data/goetsu/).

## Document migration status

Still deferred — see [later.md](later.md).
