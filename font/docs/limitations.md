# Limitations (v1 stand-alone johab font)

## Hanzi from other fonts

This font contains **no ordinary hanzi** beyond the semanophore base glyphs (radicals
at their Unicode codepoints). Mixed Cantonese text depends on the application's
font fallback for 漢字.

Vertical metrics are copied from the letter host so JCZ and Honzi share one
ideographic line box. Use a **matched** fallback (same family class as the johab
face):

| Johab face | Matched Honzi fallback |
| --- | --- |
| Jyutcitzi Johab Sans | Source Han Sans (HK/TC) |
| Jyutcitzi Johab Serif | Source Han Serif TC |
| Jyutcitzi Johab PMingLiU | PMingLiU |

A mismatched stack (e.g. Sans johab + Serif Honzi) still works but can look uneven.

## Semanophore base glyphs

Because the font embeds base glyphs for radical codepoints used as wraps, those
characters will prefer this font wherever it is selected. That is required so
letter + joiner + Han radical stay in one shaping run.

## Applications

| Environment | Notes |
| --- | --- |
| Apps with OpenType shaping + font pick | Expected to work (Chrome, Firefox, Safari, Word*, Pages*, LibreOffice, Xe/LuaLaTeX) |
| Word | Needs real test with the joiner |
| pdfLaTeX | Fails — no OpenType shaping |
| Terminals / Google Docs / apps that skip shaping | Falls back to side-by-side letters |
| PDF export | Squares embedded as drawn; copy-out may not round-trip |

## Editing

- Cursor and backspace step **letter by letter** until Unicode defines block segmentation.
- Selection rectangles look off (zero-advance overlay overhang). Accept and document.
- Live text uses the dedicated SPUA joiner; ZWJ-stripping editors no longer break new commits. Old ZWJ text still shapes via cmap alias.

## Size

Minimum recommended point size for depth-2 nesting (phonetic inside wrap) is set by lab E3.
