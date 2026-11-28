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

- **Closed-set seats** (classical duals, `c[v]c`, unary, nucleus+one coda): the IME commits one SPUA-B seat plus an optional Mn tone mark. That is one grapheme cluster in unmodified apps (TextEdit, Notes, browsers).
- **Extended and wrapped** squares stay letters + ZWJ (+ Mn). Cursor and backspace still step letter by letter in apps we do not control.
- Our web editor ([`samples/editor.html`](../samples/editor.html)) treats every square as one atomic unit and stores/copies the **decomposed** spelling.
- Live joiner is ZWJ (`U+200D`). Tone carriers are combining marks (`U+0315` etc.), not ASCII `'` / `"`.
- Selection rectangles can look off on overlay chains (zero-advance glyphs). Accept and document.

## Size

Minimum recommended point size for depth-2 nesting (phonetic inside wrap) is set by lab E3.
