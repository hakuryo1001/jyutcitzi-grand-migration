# Limitations (v1 stand-alone johab font)

## Hanzi in the same face

`font/build/merge_host.py` copies the `hanzi_source` cmap into the johab TTF
after the johab glyphs exist. Outlines are flattened, scaled into the 1000-unit
em, and named `hz.uXXXX`. Code points the johab cmap already owns are not
overwritten: display mirrors, the joiner, private letter seats, tones, and
space. The Unicode scalars of phonetic letters and of radicals are left free
for this donor outline, which is what linear text draws.

| Johab face | Hanzi donor | Coverage |
| --- | --- | --- |
| Jyutcitzi Johab Sans | Source Han Sans HK | HKSCS. Letters still come from the HWHC file |
| Jyutcitzi Johab Serif | Source Han Serif TW | Traditional Chinese; no HKSCS |
| Jyutcitzi Johab PMingLiU | PMingLiU | Big5. Proprietary; the built face is not redistributable |
| BabelStone / Kai | the installed host | merged only when the donor fits under the glyph ceiling |

A character the donor does not contain still uses the application cascade.
Squirrel keeps a matched fallback list for that remainder. Vertical metrics
are copied from the letter host, so donor hanzi and johab squares share one
ideographic line. Host `GSUB` is not copied: vertical forms and `locl` still
come from the cascade.

## Semanophore base glyphs

A radical typed as plain text, and a phonetic letter typed as plain text, is
the donor kanji (`hz.uXXXX`). The fitted semanophore stays on the display
mirror, and the fitted letter stays on its private seat. Composed squares
reach those glyphs through the mirror and the seats. A character the donor
does not contain stays unmapped, and the application cascade draws it.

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
- Our web editor ([`samples/editor.html`](../samples/editor.html)) treats every square as one atomic unit. Copy writes the spelling stored in the document. A johab commit (seat or packed selectors) and older joiner text both count as one square.
- The live joiner inside the font, and in old text, is `U+10F056`. `U+200D` is a cmap alias. Tone marks are combining characters (`U+0315` and the rest), not ASCII `'` / `"`.
- A running app keeps the font it loaded. After a rebuild, install with `swift font/tools/install_macos_fonts.swift font` and quit TextEdit and Squirrel.
- Selection rectangles can look off on overlay chains (zero-advance glyphs). Accept and document.

## Known face limits

- On Sans and Serif the unary mark ⺍ sits high on tall single letters. 丩 and 亾 are the worst, and every composed unary is ⿱⺍ over that letter.
- On Kai the 廴 stroke can cut through the phonetic.
- Side-by-side squares are clear. These are ink limits, not a second encoding.

## Size

Minimum recommended point size for depth-2 nesting (phonetic inside wrap) is set by lab E3.
