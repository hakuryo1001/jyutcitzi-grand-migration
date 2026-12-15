# Forgers

How a later foundry adds, moves, or drops a radical, what that does to text already written, and which rectangle a new face is drawn inside. The procedures are the stack as it is. The block under this paragraph is refilled from that stack when the reader is rebuilt ([build.md](build.md)). The same reading, with the squares, is the architecture book: the chapters that follow "What a change reaches".

<!-- generated:forgers:start -->

Refilled from `data/semanophores/all.json`, the encoder, and each face's `glyphs.json` and `designed.json`.

**394** radicals, **394** placements, **9** slots. The experimental queue holds **19** more, and they are not drawn.

Starting shares, before a face stores its own chip: thin 1:3, medium 1:2, thick 1:1.

| Slot | Operator | thin | medium | thick |
| --- | --- | ---: | ---: | ---: |
| s-left | ⿰ | 16 | 82 | 85 |
| s-right | ⿰ | 2 | 19 | 63 |
| s-top | ⿱ | 6 | 10 | 15 |
| s-bottom | ⿱ | 11 | 1 | 74 |
| s-surrounding | ⿴ | 1 (one list) |  |  |
| s-cap | ⿵ | 1 | 0 | 2 |
| s-top-left-cover | ⿸ | 2 | 1 | 0 |
| s-top-right-cover | ⿹ | 0 | 0 | 1 |
| s-bottom-left-support | ⿺ | 1 | 0 | 1 |

### 言

言 is s-left, medium, under ⿰. Mirror `U+FAF2B`. The commit for `baa` is `U+10B000 U+E0101 U+E0149`. The reader draws `U+10F000 U+10F056 U+10F014 U+10F056 U+FAF2B`, the joiner spelling, because XeTeX consumes the variation selectors before the pair rule runs.

IDS export: `⿰言⿱比乍`. Import strips the structure characters and leaves `言比乍`.

### Design grids

Rectangles are font units, y up: `x0, y0, x1, y1`.

| Face | `design_grid.font` | Source rectangle for 言 | Family source frames |
| --- | --- | --- | --- |
| Sans | `[13, -104, 993, 865]` | design grid | none |
| Serif | `[11, -104, 997, 867]` | design grid | 丩, 并 |
| PMingLiU | `[-13.48, -191.48, 1036.48, 816.48]` | design grid | none |
| BabelStone | `[7.62, -113.71, 1014.2, 894.81]` | design grid | none |

Serif `design_grid.font_fb` is `[-284, -104, 993, 891]`.
PMingLiU `design_grid.font_fb` is `[13, -104, 993, 865]`.
BabelStone `design_grid.font_fb` is `[13, -104, 993, 865]`.

### Class regions for 言

Unit square, origin at the top left, y downward: `x, y, w, h`. Live shares: Sans: thin 1:3, medium 1:2, thick 1:1; Serif: thin 1:3, medium 1:2, thick 1:1; PMingLiU: thin 1:3, medium 1:2, thick 1:1; BabelStone: thin 1:3, medium 1:2, thick 1:1.

| Face | thin | medium | thick |
| --- | --- | --- | --- |
| Sans | `0, 0, 0.25, 1` (1:3) | `0, 0, 0.333333, 1` (1:2) | `0, 0, 0.5, 1` (1:1) |
| Serif | `0, 0, 0.25, 1` (1:3) | `0, 0, 0.333333, 1` (1:2) | `0, 0, 0.5, 1` (1:1) |
| PMingLiU | `0, 0, 0.25, 1` (1:3) | `0, 0, 0.333333, 1` (1:2) | `0, 0, 0.5, 1` (1:1) |
| BabelStone | `0, 0, 0.25, 1` (1:3) | `0, 0, 0.333333, 1` (1:2) | `0, 0, 0.5, 1` (1:1) |

<!-- generated:forgers:end -->

## Adding, moving, and deleting

The inventory is [`data/semanophores/all.json`](../data/semanophores/all.json). Every face built from this stack reads it. The lab does not write it. A rectangle in a face's `designed.json` can change how much of the cell a class takes on that face. It cannot give a radical a second slot.

The contract, in short, is [writing.md](writing.md). The byte layout is [encoding.md](encoding.md).

**Add.** Append the radical under one slot and one thickness. Its mirror comes from the formula in [`spec/encoding.json`](../spec/encoding.json), or from the next address in the spill pool at [`spec/mirror_spill.json`](../spec/mirror_spill.json). The pool is append-only. Then:

```bash
python -m jczspec.cli check-semanophores
python -m jczspec.cli enumerate-wraps
PYTHONPATH=font python font/build/compile_real.py
python rime/tools/build_dicts.py
```

`check-semanophores` refuses a second slot for the same radical, and it refuses a radical whose compatibility decomposition is a different character. A radical that joins a class the compiler already knows inherits that class transform. The lookup shape stays as it is. A new radical in an existing slot adds a handful of glyphs. A new inner box multiplies phonetic variants; [`font/build/budget.py`](../font/build/budget.py) is the price.

**Move.** Change its slot or its thickness in `all.json`. The mirror stays. Run the same four commands. Documents already committed keep the mirror, and the next font draws them in the new place. A thickness move stays under the same operator and changes the class region. The input-method menu, within a family, runs thin, then medium, then thick, so a thickness move also changes where the radical sits in the menu. A slot move changes the operator. Thin, medium, and thick start at the shares in the block above. A face may store a different chip for one class in `font/rules/<base>/designed.json`. That chip is that face's metric. It is not a new section.

**Remove.** Delete it from `all.json`. The next input method stops offering it. The next font stops drawing it. A document that still contains the mirror no longer forms that square. A cull kept for the record goes in [`data/semanophores/rejected.json`](../data/semanophores/rejected.json) and is not drawn. A radical no shipping face can draw stays in [`data/semanophores/experimental.json`](../data/semanophores/experimental.json).

Changing an existing initial's axis is an edition break. That axis is the `idc` field of [`spec/letters.json`](../spec/letters.json). It is a different edit from moving a radical.

## Old passages

A face built from this stack has no radical map of its own. The map is the inventory. Sans, Serif, and PMingLiU compile the same `all.json`, so a passage set in any of them keeps the worked radical in the section the block above records. What changes from face to face is the ink, and the metric boxes that face stored inside the section.

The contrast is a separate edition, not a fourth foundry. [`font/contrast/old_inventory.json`](../font/contrast/old_inventory.json) is that specimen. `python font/contrast/build.py` rebuilds it from the first menu page of each of the first four wrap families: `x` unchanged, `xx` the same side at the other thickness, `xxx` moved from the top to the bottom, and `xxxx` missing. Radicals past those pages are left out. It compiles to `font/dist/contrast/JyutcitziJohabOld-Regular.ttf` and writes [`font/samples/contrast.json`](../font/samples/contrast.json). [font/samples/editions.html](../font/samples/editions.html) sets one radical from each of those pages, and whatever the input method inserts, in the old specimen and in shipping Sans. The architecture book sets the same pairs in the fork section. The macOS installer does not register this file.

A later font whose inventory has moved that radical compiles a new substitution for the same mirror. The passage is unchanged. The square follows the font that is selected. Selecting the font that was current when the passage was written keeps that picture.

IDS export writes the structure character from the rules at export time. `import_ids` strips those characters. The next export writes the operator the inventory has then. An old IDS string does not pin the old section.

Hangul stores the box in the text. A precomposed syllable packs the leading consonant, the vowel, and the trailing consonant into one scalar. Conjoining jamo use a different scalar for each role: U+1100 is leading ㄱ, and U+11A8 is trailing ㄱ. The vowel's class, vertical or horizontal or both, selects the template, and that class belongs to the vowel in the standard. A foundry draws ㄱ inside the leading box. Putting ㄱ in the trailing box means writing the other scalar.

How much of the em that box takes can still differ by foundry. That is the freedom a chip in `designed.json` already has. The radical stays in its section.

An initial works the same way as a Hangul jamo. 比 stays top–bottom because [`spec/letters.json`](../spec/letters.json) says so, and changing it is an edition break. A radical's section is the inventory's to change. The section carries no meaning, so old documents keep their mirrors and take the new section from the font. A CJK font that draws one codepoint with a different component structure is the same kind of change, one character at a time. Here the move covers every square that uses the radical.

## What a foundry draws

The foundry draws each atom once, on that face's design grid (`design_grid.font` in `font/rules/<base>/glyphs.json`). The source rectangle is the atom's `design_box` when the atom has one, and the whole grid when it does not. The compiler maps that rectangle onto the class region: the slot and the thickness in `all.json`, turned into boxes by that face's `designed.json`.

A left-thin master and a left-thick master are the same drawing. The three thicknesses in the block above are three destinations, not three outlines. The squares in the architecture book draw the worked radical in the thickness it occupies, and leave the other thicknesses of that slot empty, so the destination boxes are visible.

A second source rectangle is a family `design_box`, and only when that structure needs its own frame. The block above names any that exist. The tone, the joiner, and the placed slot variants are the compiler's.

The three shipping faces are three foundries on one inventory. Their grids differ. Their section for a radical does not. PMingLiU records a separate `font_fb` grid because it borrows Sans outlines for radicals its host lacks; the block above prints that rectangle when it differs from the face's own grid.
