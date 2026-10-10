# Limitations (v1 stand-alone johab font)

## Hanzi from other fonts

This font contains **no ordinary hanzi** beyond the semanophore base glyphs (radicals
at their Unicode codepoints). Mixed Cantonese text depends on the application's
font fallback for 漢字. Appearance of mixed lines therefore varies by OS and app.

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
- Systems that strip ZWJ break composed text; dedicated-joiner switch exists (D3).

## Size

Minimum recommended point size for depth-2 nesting (phonetic inside wrap) is set by lab E3.
