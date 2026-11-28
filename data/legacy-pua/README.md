# Legacy PUA maps

Rescued from the retired precomposed-syllable pipeline’s `maps/` directory before that tree was deleted.

| File | Role |
| --- | --- |
| `old-to-new.tsv` | Old BMP/SPUA-A codepoint → retired precomposed SPUA-B seat (`U+100000+`) plus `glyph_id` (syllable identity) |
| `conflicts.json` | Known old-map bugs / ambiguous pile-ups |

**Important:** `new_cp` in `old-to-new.tsv` is the *retired* precomposed-syllable seat block (`U+100000+`). The live johab font uses letter seats at `U+10F000+` with ZWJ composition. This table is for a future `migrate-jcz` document rewriter, not for the current font.

Columns in `old-to-new.tsv`:

```text
old_cp	new_cp	glyph_id
```
