# Limitations (v1 stand-alone johab font)

## Hanzi in the same face

`font/build/merge_host.py` copies the `hanzi_source` cmap into the johab TTF
after the johab glyphs exist. Outlines are flattened, scaled into the 1000-unit
em, and named `hz.uXXXX`. Code points the johab cmap already owns are not
overwritten: radical scalars, display mirrors, letters, the joiner, seats,
tones, and space.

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

Radical code points stay the johab semanophore glyph, including when the donor
also has that character. That is required so letter + joiner + radical stay in
one shaping run. Typed as plain text, those few radicals are the johab base,
not the donor's original outline.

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
