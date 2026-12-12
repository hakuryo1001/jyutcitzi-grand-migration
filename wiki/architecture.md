# Architecture

A johab face is a compositor. It stores one placed outline per letter per box, one placed outline per radical per slot and thickness, and OpenType `ccmp` rules that turn a typed sequence into those outlines. It does not store a glyph for each square. After those glyphs exist, [`font/build/merge_host.py`](../font/build/merge_host.py) copies the face's `hanzi_source` cmap into the same file — flattened, scaled into the johab em — except code points the johab cmap already owns. A character the donor does not contain still arrives by fallback. Host `GSUB` is not copied.

The writing system and the codepoint map are [writing.md](writing.md) and [`spec/encoding.json`](../spec/encoding.json). This page is how a face is produced. Commands and the oracle invocations are in [build.md](build.md) and [font/docs/workflow.md](../font/docs/workflow.md). The placement memo is [font/docs/placement.md](../font/docs/placement.md).

## What a later engineer is holding

One compiler, [`font/build/compile_real.py`](../font/build/compile_real.py), builds five faces. Each face is a host outline font plus a rules directory:

| Face | Rules directory | Host | Missing radicals |
| --- | --- | --- | --- |
| Jyutcitzi Johab Sans | `font/rules/source-han-sans-regular/` | Source Han Sans | none (it is the donor) |
| Jyutcitzi Johab Serif | `font/rules/source-han-serif-regular/` | Source Han Serif | `fallback_font` is Source Han Sans |
| Jyutcitzi Johab PMingLiU | `font/rules/pmingliu/` | PMingLiU | same fallback |
| Jyutcitzi Johab BabelStone | `font/rules/babelstone-han/` | installed BabelStone Han | Source Han Sans |
| Jyutcitzi Johab Kai | `font/rules/tw-kai/` | installed 全字庫正楷體 | BabelStone Han |

The inventory the compiler walks is [`font/engine/full.json`](../font/engine/full.json): consonants, finals, wrap classes, the semanophore list, the templates. That file is generated from `jczspec` and [`data/semanophores/all.json`](../data/semanophores/all.json). A radical's slot and thickness are the current row in `all.json`. An initial's axis is the `idc` in [`spec/letters.json`](../spec/letters.json). The face's JSON holds the metric boxes inside that slot.

[glyph-layout.md](glyph-layout.md) still describes `rules.json`, `data/semanophores/layout.json`, and a live joiner of U+200D. The live joiner is U+10F056, and the live geometry is the pair below. Follow the code when that page disagrees.

## Two owners, three files

Designers draw letters. They do not place them. The typography tables place every member of a class with one transform. That split is the decision the whole builder is organized around. Adding or redrawing one letter must not move another.

| File | What it holds | Who may write it |
| --- | --- | --- |
| `font/rules/<base>/default.json` | L0 floor | Nobody during ordinary work. The lab cannot write it |
| `font/rules/<base>/designed.json` | Live layout: slot boxes, gaps, tone FIT and TONE, tuck, `weightComp`, per-radical sem overrides, split chips | Lab layout mode, Save to repo |
| `font/rules/<base>/glyphs.json` | Each atom's `design_box`, per-family overrides, the declared `design_grid` | Lab glyph mode for boxes. [`font/tools/change_grid.py`](../font/tools/change_grid.py) is the only writer of the grid |

`default.json` exists so an experiment cannot become the floor by being saved. Loaders prefer `designed.json`.

The lab is one tool with one toggle ([`font/lab/server.py`](../font/lab/server.py)). Each mode is a write permission. Layout mode edits class regions; the ink is a read-only guide. Glyph mode drags the painted letter's `design_box` for the structure family on screen; the dashed slot is a preview and is not written. Scratch TTFs land under `font/lab/scratch/`. Save writes exactly one of the two stores. Generated `.fea` and `font/dist/` are build products.

## Coordinates

Every layout number is a rectangle in the unit square, origin at the top left, y downward: `[x, y, w, h]`.

`nest` and `wrap_box` in [`font/build/gen_variants.py`](../font/build/gen_variants.py) are the same function. An inner rectangle is placed inside an outer one by scaling:

```text
(ox + ix·ow, oy + iy·oh, iw·ow, ih·oh)
```

`cell_box_to_font` in `compile_real.py` is the only conversion into the font. It maps that unit square into the cell frame, flips y so font y points up, optionally tucks shared edges, then applies a pad. Host Honzi and a johab square share that frame, which is why a johab square sits on the same baseline as 漢.

The cell frame defaults to `ideo`: the declared design grid, not a box recomputed from whatever letters happen to be in the inventory. Recomputing that union used to move every glyph when one letter was added. `em` is the other mode (typo ascender to descender, full UPM wide) and is selected by `designed.json` → `cell.frame`.

Tuck (`cell.tuck`, default 0.015) pulls inward any edge that is not on the cell boundary, so two letters that share an edge do not touch. Pad (`PAD`, 0.005 of the target box) is applied in `cell_box_to_font`. Both live only in that mapping. Putting either into `design_box` insets twice.

## How one letter becomes ink

1. The designer drew the atom on the design grid. `resolve_outline` finds it, in order: the unary mark prefers its SVG (`chars/<atom>.svg`, then `special/three_dots.svg`); otherwise the host cmap; otherwise an SVG; otherwise the peer face; otherwise the fallback font. 𢛳, 𦰩, 𥫗, 龷, 𠫓, 𡗗, and 龹 use only the compiling face's cmap; a miss skips the SVG, the peer, and the Sans fallback and is drawn from BabelStone Han. A semanophore that is still missing is drawn from a declared host composition in `font/rules/composed.json` when every part is in this face's cmap, and otherwise from the installed BabelStone Han, scaled into the host em and fitted on that face's design grid. A radical none of those can draw does not ship. Experimental radicals live in [`data/semanophores/experimental.json`](../data/semanophores/experimental.json) and are off unless a lab flag asks for them. A thickness family whose radicals all lack outlines is dropped and reported, so the face does not ship an empty class.
2. `resolve_design_box` picks the source rectangle the outline is fitted from, most specific first: `atoms.<atom>.families.<family>.design_box`, then the face-wide `design_box`, then `design_grid.font` or `design_grid.font_fb`. SVG atoms use `design_grid.svg` or the frozen SVG ink. `fit_to_ink` stores raw ink with no margin. `ink_at_set` records the ink at the time the box was written; a later redraw that moves the ink is printed as a stale box and does not silently stop filling its region.
3. The class region is where that source rectangle lands. A class is a slot plus a family (`left` + `thin`, and so on). Every member gets the same `(sx, sy, anchor)`. The letter gets bigger or smaller inside the class only by changing its own `design_box`.
4. `place_from_draw` applies one linear transform from the source box onto the target. Scale may differ in x and y. Distortion is reported, not clamped. `weightComp` (`k` and `stem` in `designed.json`) is the one exception: when the target is taller than it is wide, the outline is thickened in x by a union with a shifted copy, so a horizontally squashed radical does not become a hairline. Tone marks do not use this path.

Family ids, from `family_id_for`: D-LR and D-TB share `classical`. RA and U are themselves. CO, NC, and CC key on the structure (`CO.h2`, `NC.c3`, `CC.o2c3`). LIN and T stay face-wide, so a tone and a linear letter never pick up a structure override.

## What variants exist

`variants_for_inventory` walks the inventory once and emits a row per placed atom. The templates are the 35 orthographic shapes, grouped:

| Template | What it is | Default split |
| --- | --- | --- |
| U | ⺍ over one letter | mark on top, letter below; both skip tuck |
| D-TB / D-LR | Classical dual, chosen by the onset's IDC | halves, top-bottom or left-right |
| RA | `c[v]c`. TB nests the dual in the left two thirds plus a coda column. LR is three equal columns | coda is the carrier |
| CO | Consonant stacks of height 2 and 3 | last consonant is the carrier |
| NC | Nucleus, then a coda stack of 1–3 | last coda consonant is the carrier |
| CC | Onset stack, nucleus, coda stack, for the arities in `CC_ARITIES` | last piece is the carrier; a lone onset keeps `_tb` / `_lr` so top-bottom and left-right initials do not share a glyph name |

A wrap is not a new template. The same phonetic slots are placed again inside the phonetic's inner box beside the radical, once per thickness the slot actually uses. Thickness is thin, medium, thick. Side wraps (`s-left`, `s-right`, `s-top`, `s-bottom`) start from a ratio of semanophore to phonetic, stored in [`font/rules/splits.json`](../font/rules/splits.json): thin 1:3, medium 1:2, thick 1:1. The two regions abut and tile the cell. A lab chip writes `layout.slots.<wrap>.split.<thickness>`. An explicit `classes` or `inners` box replaces the chip. Enclosure wraps (`s-cap`, `s-top-left-cover`, `s-top-right-cover`, `s-bottom-left-support`) ship one inner box per thickness. A structure-keyed inner (`inners.thin` as a dict of structure ids) multiplies the phonetic variants by the number of structures, and [`font/build/budget.py`](../font/build/budget.py) prints a warning because a lab Save can put that blow-up back.

The phonetic box inside a wrap resolves most specific first: `layout.slots.<wrap>.phonetic.<thickness>.<Template.slot>`, then `designed.json` `templates.<tmpl>.atoms.<slot>.<atom>`, then `templates.<tmpl>.slots.<slot>`, then the equal-split default. The radical's own box resolves as a per-radical `radicals` override, then `classes.<thickness>`, then the slot's `sem`.

## Glyph identity

[`font/build/box_registry.py`](../font/build/box_registry.py) dedupes. The key is the placed box rounded to one font unit (0.001 of the unit square). The name is `jcz.v.uXXXX.bNNNN`, plus `.sNNNN` only when a family's source frame differs from the face-wide frame. With no overrides, names and counts are identical across faces.

Two extra bits exist because a shared outline is not always a shared glyph:

- `.car` when the glyph is the advance-1000 carrier. A wrapped use of the same box has advance 0. Sharing one glyph made `max(advance)` steal the em, and the wrapped cluster drew at width 2000.
- A `.tf` logical name for a toneful chain. It aliases the same physical glyph as the toneless name, including the `.car` glyph when that slot carries. The square is not squashed to make room for the tone, and no advance-0 twin is minted so the tone can carry the em.

The carrier rule, applied in `add_var` and repeated by the shaper tests: exactly one glyph in the cluster has advance 1000. Toneless and unwrapped, that is the last phonetic. Toned and unwrapped, it is still the last phonetic; `T.mk.full` follows with advance 0 and its outline shifted −1000. Wrapped, every phonetic and the tone have advance 0, and `jcz.s.<cp>.<wrap>.k0` carries. Wrapped tones share one physical glyph per tone (`T.mk.wrap`) because the box and the advance are the same for every wrap, and they are drawn before the carrier so they are not shifted.

## Tones

Tones are the eight Mn marks. They are placed glyphs, not marks the shaper attaches. Unwrapped, `T.mk.full` has advance 0 and the outline is translated −1000, so after the letter's advance the ink sits in the TONE box. Wrapped tones are drawn at the cluster origin, before the radical, and are not shifted.

[`font/build/tone_fit.py`](../font/build/tone_fit.py) loads `designed.json` → `tone`. `fit` is the rectangle the phonetic would shrink into. `box` is the TONE rectangle. `gap` is the minimum clearance. The current design leaves `fit` as the full square, so the phonetic and the radical keep the boxes they have with no tone, and the tone sits outside that ink. `assert_tone_fit` only checks clearance and the 0.75 stroke floor when `fit` is actually smaller than the cell. A shrinking fit that collides with the tone fails the build.

`place_tone_draw` fits a tone with uniform scale, aligned to the top right of the TONE box. Letters may distort; tones may not. After the glyf table exists, ascent and `usWinAscent` are raised if a tone's ink still sticks out of the host line box, by `TONE_ASC_MARGIN` (8 font units). `USE_TYPO_METRICS` is set, so applications take the typo line box, copied from the host `hhea` and then lifted. That is how the square stays unshrunk and the tone stays inside the line.

## What the OpenType does

[`font/build/make_fea.py`](../font/build/make_fea.py) emits the same rules three times, under `ccmp`, `liga`, and `rlig`, because applications do not agree on which of those they run for this kind of sequence.

Inside each feature the order is the sequence of bugs the rules were written to prevent:

1. `SEAT_EXPAND_TONED`, then `SEAT_EXPAND`. A closed-set seat is an empty glyph, advance 1000, cmap'd at U+10B000 plus the index (`jcz.seat.XXXXX`, 9,102 of them). The first lookup expands it to the linear letter glyphs plus `jcz.J` only when a tone follows, so the tone is not eaten. The second expands a toneless seat. After that, a seat and a letter spelling are the same sequence.
2. Extended and wrapped chains, toneful before toneless, longer arities before shorter (CC, then CO height 3 before 2, NC the same, then RA, U, then wrapped duals). Each atom is a contextual substitution: the input glyph is replaced in place by the variant for its slot. The trailing radical is replaced by its `jcz.s.*` variant, which carries the advance. Tone, when present, follows the last letter with no joiner and is replaced by `T.mk.*`.
3. The linear letter-plus-tone rules. These have no joiner. They come last on purpose. HarfBuzz treats ZWJ as default-ignorable and will match a letter and a tone straight across a joiner, so an earlier linear rule used to consume `U J L T J SEM` as if it were `U L T`. Ignore rules now refuse a linear match when `jcz.J` and a radical follow.
4. The classical-dual liga, with its own ignore rules. A bare toneless dual `C J F` becomes one precomposed glyph, `jcz.pre.D-TB.…` or `jcz.pre.D-LR.…`, whose contours are the onset variant and the nucleus variant concatenated (`merge_glyphs` in `compile_real`). That is the Hangul-syllable cache: one glyph, one advance, for the pairs people type all day. The ignore rules stop that liga from taking the prefix of a toneful dual, a remaining-axis form, or a wrap. Wrapped dual caches used to exist and were removed once the registry made them share geometry with the overlay glyphs. Toneful duals stay an overlay. A baked pair could be followed by the zero-width tone, but the liga is not extended to them.

`jcz.J` is an empty glyph, advance 0, cmap'd at U+10F056 and at U+200D. The feature source still writes `jcz.J`. Old text that contains ZWJ and new text that contains the dedicated joiner hit the same glyph, which matters because a host font itemizes a new run at ZWJ and would otherwise split the cluster before `ccmp` runs.

`install_gdef_gpos` runs after feaLib, because feaLib drops GDEF and GPOS that were installed earlier. Every glyph except `.notdef` is GDEF class 1, a base. `mark`, `mkmk`, and `kern` each contain one zero-advance single positioning of `space`. That no-op is the point: engines that fallback-position an Mn mark only when no `mark` feature exists will now leave the pre-placed tone where the compiler put it. The generated FEA is forbidden to contain `lookupflag`. IgnoreMarks would skip the tone the moment every glyph is a base, and the chain would not see it.

The cmap maps each radical's display mirror onto the fitted semanophore glyph, and each phonetic letter's private seat onto the fitted letter. It does not map a variation selector. The radical's Unicode scalar and the letters' Unicode scalars carry the donor kanji, which is what linear text draws. A composed square reaches the fitted glyphs through the mirror and the seats, so the cluster stays in this face.

OS/2 Unicode-range bits for CJK Symbols and CJK Unified Ideographs are cleared after `recalcUnicodeRanges`. The face does contain a few radical scalars, and leaving those bits set makes Font Book paint a system 字 that looks identical on all three families. The specimen string is name ID 19, a real johab sample.

## Budget

`budget.py` measures `numGlyphs` on the built TTFs. The ceiling is 65,535. The pass line keeps a reserve of 1,500. The last full build of each shipping face was 28,723 glyphs.

Most of that count is phonetic variants, then the 9,102 empty seats, then one semanophore variant per radical per slot. Seats are cheap in outline size and expensive in count. A new radical in an existing slot adds a handful of glyphs and no new chain shape. A new inner subclass multiplies every phonetic variant that uses that inner box. What prices that change is the report itself: headroom, the per-wrap glyph table, and the structure-keyed warning. [font/docs/workflow.md](../font/docs/workflow.md) still names `price_one_more_nest_class` and `subclasses_affordable_at_nest_price`; the current `budget.py` does not emit them.

## Decisions, and what they cost later

**Compose with `ccmp` instead of storing squares.** A new radical in a slot that already exists inherits the class transform and needs no new lookup shape. The square exists only in shapers that run `ccmp`, `liga`, or `rlig`. Terminals, Google Docs, and pdfLaTeX draw the atoms in a row. PDF export embeds the drawn square, and copying out of it may not round-trip. A new layout family is a new branch in `variants_for_inventory` and a new chain in `generate_fea`, and it has to be inserted at the right point in the longest-first order or a shorter rule will steal its prefix. That is the expensive extension. Read the ignore rules before adding it.

**One class, one linear transform.** Redrawing 比 does not move 乍. The cost is that one awkward radical cannot be nudged on its own. The ladder is: change the slot default, then a per-radical `sem` override (one glyph, no new phonetic variants), then a named subclass, which the budget prices. A second scale parameter on glyph identity was rejected. Non-linear fits have nowhere to live. If a future look is not a nest of rectangles, it is a new mechanism and it has to earn that against this rule.

**Geometry is data.** A bad gap is a number in `designed.json`. The grid is the exception: widening it moves every default atom, so only `change_grid.py` writes it, and it bumps `design_grid.version`, rebuilds, and appends [`font/docs/defects.md`](../font/docs/defects.md). The lab cannot write `default.json` either. Hand-editing a `.fea` or a TTF under `font/dist/` is lost on the next build.

**The shaper moves nothing.** Mark attachment and kerning are unavailable, on purpose. A new diacritic has to be placed at compile time, as a base glyph. The unwrapped tone is the one glyph allowed after the carrier: advance 0, outline drawn one em to the left, so it lands in the TONE box. Leaving it as a Unicode mark for the shaper reintroduces the fallback that the no-op GPOS exists to stop. Anything else after the carrier adds a second advance and the cursor splits the square.

**The square is not shrunk for the tone.** Phonetic geometry is independent of tone, so the toneless and toned squares match and the tone variants can share outlines. The cost is line-box headroom: the tone lives outside the square's ink and inside `hhea` / `usWin`, and a face whose host has no headroom must have its metrics lifted at the end of compile. Going back to a shrinking FIT is legal — `assert_tone_fit` already guards it — and it would change every toned box.

**Host outlines, five faces, one compiler.** A new face is a host file, a `fallback_font` for radicals the host lacks, and a rules directory. It is not a new composer. Borrowed outlines make Serif and PMingLiU disagree with their own host on those radicals; that is accepted so a radical can ship before every host has drawn it. 𢛳, 𦰩, 𥫗, 龷, 𠫓, 𡗗, and 龹 use only the compiling face's cmap and, when that cmap misses, BabelStone, rather than an SVG or the Sans fallback. A semanophore still missing after the peer and the Sans fallback is drawn from a declared host composition when this face has the parts, and otherwise from installed BabelStone Han. A radical none of those sources can draw does not ship. Vertical metrics are copied from the letter host, and the donor cmap is embedded in the same face: Sans hanzi from Source Han Sans HK (the HWHC letter file is already at the glyph ceiling), Serif from Source Han Serif TW, PMingLiU from PMingLiU. A character the donor lacks still uses the cascade, and a matched fallback (Sans with Source Han Sans, Serif with Source Han Serif, PMingLiU with PMingLiU) shares the ideographic line. A mismatched fallback still shapes and looks uneven. BabelStone and Kai use the same merge and skip it when the donor does not fit.

**Mirrors in the cmap, seats as empty expanders.** The johab cmap grows by the radicals in use, not by the ~58k addresses the formula reserves, and then by the donor cmap entries those radicals did not already claim. Those addresses are an allocation in `spec/encoding.json`, not glyphs. The cost is that every shipped radical must have a mirror or `MissingMirror` fails the build, and a document that contains the real hanzi instead of the mirror will be torn apart by the cascade. Seats buy one character for the eight closed shapes and cost 9,102 glyph IDs whether or not anyone types them. The other 27 shapes are packed into continuation selectors for the same reason a seat exists: the joiner spelling is one picture and several characters. An app that deletes one code point per keypress still splits a selector sequence. Renumbering a letter, or moving the seat base, invalidates documents. A font rebuild does not rebuild the RIME dictionaries; a seat-base change does.

**Bare duals are precomposed, everything else is an overlay.** The cache is one glyph per classical pair and makes the common case a single advance with no chain. It cannot represent a tone or a wrap, so those stay overlays, and the liga is wrapped in ignore rules so it does not eat them. Growing the cache to cover wraps was tried and removed. Growing it to cover the extended templates would approach one glyph per square, which is the cartesian product this builder exists to avoid.

**The inventory is `all.json`.** Adding, moving, or removing a radical is an edit to that file, then `enumerate-wraps` and a rebuild. A removed radical leaves the input method and the next font. Old documents that committed its mirror no longer form that square. Glyph count follows the live list. The forger's reading of that edit, of old text under a later inventory, and of the rectangle a foundry draws in, is [forgers.md](forgers.md). The architecture book carries the same three chapters, refilled when the reader is rebuilt.

## What is done

A face is finished when three things are true, and glyph names alone are not one of them.

- [`font/tests/shaping/test_geometry.py`](../font/tests/shaping/test_geometry.py) is green on HarfBuzz, and on macOS [`font/tests/shaping/test_coretext.py`](../font/tests/shaping/test_coretext.py) is green, both on shaped positions.
- The contact sheet at `font/dist/<base>/sheet.png` has been looked at.
- `budget.py` reports every shipping face under the ceiling with the reserve intact.

`hb.repack` may warn `Don't know how to split GSUB lookup type 1` on every face. The compile still writes the TTF; that warning is not a failed build.

A font-only rebuild is installed with `swift font/tools/install_macos_fonts.swift font` and does not Deploy RIME.
