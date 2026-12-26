# PUA migration (legacy)

## Why move

Old jyutcitzi fonts assigned:

| Range | Role |
| --- | --- |
| `U+E000`–`U+F8FF` (BMP PUA) | Untoned (and some toned) precomposed syllables |
| `U+F0000`–… (SPUA-A) | Tone variants and overflow |

Those ranges collide with goetsu-siauzy private-use glyphs. Jyutcitzi must relocate.

## What the live system uses

The map is [`spec/encoding.json`](../spec/encoding.json), edition 3. Nothing is allocated in BMP private use, so goetsu-siauzy (`U+F021`–`U+F545`) is untouched.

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
| `U+10F200`–`U+10F3FF` | Specially designed characters. Append-only. Does not override ordinary Unicode hanzi. Assignments live in [`spec/specials.json`](../spec/specials.json) |
| `U+10F400`–`U+10FFFD` | Unassigned |
| `U+E0100`–`U+E01EF` | Not private use. `U+E0100` and `U+E0101` start a radical pair ([`spec/radical_selectors.json`](../spec/radical_selectors.json)). `U+E0102`–`U+E014F` are letter continuations ([`spec/letter_continuations.json`](../spec/letter_continuations.json)) and are also used as the low half of a radical pair. Do not renumber either table. The joiner plus mirror still shapes |

`U+100000`–`U+108B52` used to be the retired precomposed-syllable seats. That range is dead: Ext-B mirrors now occupy it. A migrator rewrites old documents through `glyph_id` to johab or IDS. It must not target the `new_cp` column of `old-to-new.tsv`.

## Frozen maps

Rescued under [`data/legacy-pua/`](../data/legacy-pua/):

| File | Role |
| --- | --- |
| `old-to-new.tsv` | `old_cp → new_cp → glyph_id` where `new_cp` is the **retired** precomposed `U+100000+` seat |
| `conflicts.json` | Known old-map bugs / ambiguous pile-ups |

`glyph_id` is the long-term syllable identity (letter string, a backtick on a unary or syllabic form, then the tone mark). `python -m jczspec.cli migrate` rewrites a legacy code point through that identity to the johab commit, or to IDS with `--ids`. The `new_cp` column is a retired seat in the dead `U+100000`–`U+108B52` range and is not a font codepoint, so the rewriter never emits it.

A code point listed under more than one `glyph_id` in `conflicts.json` is left unchanged. So is a `glyph_id` whose letters are no longer in the inventory (ㄖ, 圭, 亇, ㄦ, and the rest). Both are named in the report. 爻 and 𠄡 are the two aliases that do rewrite, to 乂 and 五.

Goetsu occupancy tables for clash analysis: [`data/goetsu/`](../data/goetsu/).

## Document migration status

The rewriter is `python -m jczspec.cli migrate`. External corpora and a choice among ambiguous code points are still open — see [later.md](later.md).
