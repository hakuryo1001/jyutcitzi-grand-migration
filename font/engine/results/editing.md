# Engine result: editing / atomic squares

- Date: 2026-10-12
- Fonts: rebuilt Sans / Serif / PMingLiU (`glyphs=27275`, `seats=9102`)

## Automated

| Check | Result |
| --- | --- |
| Tone-fit clearance assertion | PASS (`FIT_SCALE=0.81`, gap ≥ 4%) |
| Seat + Mn is one `\X` / CFString cluster | PASS (`test_clusters.py`) |
| Decomposed extended cluster count recorded | PASS (`sdwenfs` → 6) |
| `compose`/`decompose` round-trip | PASS (`test_johab_roundtrip.py`) |
| HarfBuzz: seat and spelling same glyphs | PASS (`baa`/`baa1`/`kis`) |
| HarfBuzz: toned dual uses `.tf` + `T.mk` | PASS |
| CoreText: `baa`/`baa1` advance 1000 | PASS (`test_coretext.py`) |
| Full shaping suite × 3 faces | PASS |

## Manual checklist (unchecked until run)

- [ ] TextEdit: Left/Right, Shift-arrow, Backspace, type after seat
- [ ] Notes (macOS)
- [ ] Safari / Chrome / Firefox with `font/samples/editor.html`
- [ ] Pages, iOS Notes, Notepad, Word

## Notes

- GSUB repack warning on Serif/PMingLiU compile; fontTools fallback succeeded; shaping OK.
- Web editor stores decomposed spelling; copy yields letters+ZWJ(+Mn), never a seat.

## Open-cluster census (2026-12-11)

A square is open when its primary parse has no algebraic seat. Counted with `parse_syllable(..., dual=False)` and `is_closed_set`. At the time of this census those commits were letters joined by `U+10F056`. The current commit is packed. The IDS dictionary twin is the same readings and was not counted twice.

| Corpus | Syllable tokens | Open tokens | Open per thousand tokens | Distinct readings | Open readings |
| --- | --- | --- | --- | --- | --- |
| `jcz_core.lettered` + `jcz_johab.lettered` + `jcz_johab.compound` + `jcz_johab.jyutcit_phrases` | 753,911 | 2 | 0.003 | 3,326 | 2 |
| `examples/johab.tsv` + `examples/all.txt` | 382 | 276 | 723 | 368 | 274 |

The two dictionary readings are `skip1` and `sjaang1`. `jcz_johab.phrase` has no entries. The examples file is a shape catalogue, not running text, so its rate is not a usage rate. Everyday dictionary syllables are seated. The sentence that used to follow — that an open cluster stays several characters under any selector spelling — was wrong, and it is how bare `ccc[v]` shipped. See the lessons below.

## Probe (2026-12-11)

Throwaway font `/tmp/jcz-probe.ttf`, renamed `Jyutcitzi Probe`, never installed, not under `font/dist`. It is the Sans face plus four selector pairs and no cmap format 14. A pair rewrites to `jcz.J` plus the radical glyph, and only as a pair. A selector left on its own is deleted. Compared with seat + tone + `U+10F056` + mirror for `baa`, `baa1`, and `paa`, radicals 亻 and 言.

MacOS 25. HarfBuzz 14.4 (`hb-shape`). XeTeX and LuaTeX from TeX Live 2026.

| Row | Variation selectors `U+E0100`+ | Tag characters `U+E0020`+ |
| --- | --- | --- |
| HarfBuzz, default and with ignorables kept | PASS. Same glyphs and advances as the legacy wrap, including `hb-shape` | PASS. Same |
| CoreText `CTLine` | PASS. Same glyphs and advances as the legacy wrap | FAIL. The tags are dropped. The result is the bare phonetic |
| Normalization NFC, NFD, NFKC, NFKD | PASS | PASS |
| Lone selector after the phonetic | PASS. Clean phonetic, no radical, on HarfBuzz and CoreText | not rechecked after the CoreText drop |
| Selector with no phonetic | PASS. No ink | not rechecked |
| AppKit `NSTextView`: one Backspace, arrow, word selection, copy | PASS. One Backspace leaves the preceding `A`. Arrow and word selection skip the square. Paste returns the same bytes | PASS for editing. Drawing still fails on CoreText |
| Legacy joiner + mirror, same AppKit checks | FAIL. One Backspace leaves the phonetic and the joiner. Word selection takes the mirror only | — |
| Chromium (Cursor browser): `Intl.Segmenter`, drawing, form value | PASS. One grapheme, the square draws, the field keeps the bytes | PASS for segmentation and drawing in Chromium |
| Chromium `execCommand("delete")` | FAIL as one-unit delete. One delete removes the last selector only. A following delete would remove the other. The segmenter still reports one grapheme | not separated |
| Chromium real Backspace key | NOT RUN. The tool's key event did not change the editor | NOT RUN |
| XeLaTeX | PASS. The page shows the wrapped square. The only missing character is the page number `1`, which this face does not contain | PASS on the same page |
| LuaLaTeX, HarfBuzz renderer | PASS. Same two squares | PASS |
| LuaLaTeX, Node renderer | FAIL. luaotfload did not load the file (`Renderer=Node`), so the page is empty. This is a loader failure, not a measured drop of the selectors | FAIL, same loader failure |
| `.docx` package round-trip (zip of XML, not Word) | PASS. Both code points are in `word/document.xml` after read-back | PASS |
| TextEdit through Squirrel, by hand | NOT RUN. The probe face was not installed, and Squirrel does not emit this spelling. AppKit above is the text view TextEdit uses | NOT RUN |
| Safari | NOT RUN. Apple events to Safari were not authorized | NOT RUN |
| Firefox | NOT RUN. Not installed | NOT RUN |
| Word, Windows, iOS, Messages | NOT RUN | NOT RUN |

## Decision

Variation selectors are the block that passes. Tag characters are out: CoreText drops them, so a wrapped square would lose its radical in TextEdit, Safari, and any other CoreText app.

HarfBuzz and CoreText both deliver a variation-selector pair to the font rules, and the square matches today's spelling glyph for glyph. One Backspace in AppKit deletes the whole square. A lone selector does not glue the next syllable on, and it does not draw a radical.

Two measured limits, and the rows that were not run:

- Chromium's editing delete removes one code point. The first delete takes the last selector. The radical would disappear and the phonetic would remain, without a leftover joiner. AppKit does not behave this way.
- TextEdit was not driven through Squirrel. Windows, Word's own Backspace, Safari, Firefox, iOS, and chat paste were not run.

The input method now commits a wrap as the phonetic plus the selector pair. Squirrel was redeployed on 2026-12-11. Squares already stored with the joiner and the mirror still delete the radical first.

The three faces rewrite a variation-selector pair into the joiner plus the radical glyph. On PMingLiU, HarfBuzz and CoreText draw `baa1` plus 亻 the same way for both spellings. AppKit deletes the selector spelling in one Backspace and still deletes only the mirror from the joiner spelling. A selector with nothing before it draws nothing.

The sample document now stores 33 seated squares as the seat plus the selector pair. Eleven letter-stacks with no seat stay in the joiner spelling, because a selector pair would extend only the last letter. The first square on the first line is one of those.

## Lessons (2026-12-11)

A picture of one square is not one character. `ccmp` drew the joiner spelling of `bbba` (`ccc[v]`) as one carrier of advance 1000. The text was seven graphemes. Backspace removed one letter, and the leftover joiner could swallow the next syllable (row M). Private-use bases do not join. The test that only counts carriers, or only counts glyph names, stays green while the typist is still deleting pieces. The test that matters is AppKit's composed-character range, on the bytes the Lua encoder inserts.

Packing lived only on the wrap path. `wrap_johab` turned later letters into continuation selectors. `to_johab_commit` still returned letters plus `U+10F056` when there was no seat. The bare row in the menu was the one that fell apart, including when a semanophore was also offered, because that bare row was still there. The 124,740-square matrix never asked Lua for a bare `cc[v]c` or `ccc[v]ccc`. `font/tests/editing/run_unseated.py` does: all 27 unseated shapes, tones 0–8, with no radical and with every radical. Result that day: 96,471 cases, 0 failures, 80 seconds ([editing-unseated.md](editing-unseated.md)). Rows N and O in [defects.md](../../docs/defects.md).

Two other traps from the same stretch of work:

- The radical's low selector and a letter's continuation are the same code points from `U+E0102` up. Replacing the first selector with two glyphs pushes the second selector out of the rule, and the letter lookup draws it. Both replacements have to be one glyph to one glyph.
- A file can hold the right code points and still look dissolved. `examples/editing-matrix.rtf` stores a seat plus a selector pair. A preview that does not run the johab substitutions draws 比 beside the radical. TextEdit and Squirrel keep the font they loaded at launch; a face installed after that still draws the previous rules until the app is quit.

What this spelling does not fix: text already stored as joiner plus mirror still deletes the radical first. Chromium's `execCommand("delete")` removes one code point even when the segmenter reports one grapheme. Windows and Word, if they delete one code point per Backspace, are in the same class. Those rows above were not re-run after the pack.
