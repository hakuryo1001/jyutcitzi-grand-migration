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

- **Closed-set seats** (the eight shapes `c`, `[v]`, `[vc]`, `c[v]`, `c[vc]`, `c[v]c`, `[v]c`, `[vc]c`): the IME commits one seat plus an optional Mn tone. AppKit deletes that in one Backspace.
- **Unseated composites** (the other 27 shapes): the IME commits the first letter, one continuation selector per later letter, the tone, and a radical pair when there is one. AppKit deletes that in one Backspace. The joiner spelling of the same syllable draws one square and deletes one letter at a time.
- **Text already stored** as letters plus `U+10F056` plus a display mirror still loses the radical on the first Backspace.
- **One code point per delete** is outside what an IME spelling can fix. Chromium's `execCommand("delete")` does this. Windows and Word were not re-measured after the pack.
- Our web editor ([`samples/editor.html`](../samples/editor.html)) treats every square as one atomic unit and stores/copies the **decomposed** spelling.
- The live joiner inside the font, and in old text, is `U+10F056`. `U+200D` is a cmap alias. Tone marks are combining characters (`U+0315` and the rest), not ASCII `'` / `"`.
- A running app keeps the font it loaded. After a rebuild, install with `swift font/tools/install_macos_fonts.swift font` and quit TextEdit and Squirrel.
- Selection rectangles can look off on overlay chains (zero-advance glyphs). Accept and document.

## Size

Minimum recommended point size for depth-2 nesting (phonetic inside wrap) is set by lab E3.
