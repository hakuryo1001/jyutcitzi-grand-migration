# Writing system

This is the writing system and the input method: what a composed Jyutcitzi square is, and what text the input method commits. How a font turns that text into one square — the composition decisions, the tradeoffs, and what they cost a later fontmaker — is [architecture.md](architecture.md).

The orthography itself, including the spatial cases, lives in the root [README](../README.md) and in [encoding.md](encoding.md). The private-use numbers live in [`spec/encoding.json`](../spec/encoding.json), edition 3.

## The writing system

Jyutcitzi has one letter inventory and three registers that share it.

| Register | What a reader sees | What is stored |
| --- | --- | --- |
| Honzi | Ordinary Chinese characters | Those characters |
| Linear | The letters in a row, like kana. One full radical may sit before the whole string or after it | The hanzi letters themselves, that radical's real character when there is one, plus a combining tone when there is one |
| Composed | Letters fused into a CJK square, optionally with one semantic radical (a semanophore) | Johab text, described below |

A composed square is a generator, not an entry in a list. Classical Cantonese is a closed dual, one initial plus one final, on the order of a thousand syllables. Extended Jyutcitzi adds consonant clusters up to `ccc-[vc]-ccc`, and any finished phonetic may take one semanophore. Enumerating every drawable square as its own character cannot fit in a font, a dictionary, or a Unicode proposal.

The identity of a square is its phonetic plus, at most, one semanophore. The spatial rules are orthography, on the same terms as Hangul jamo slots and Tibetan stacking. An initial has one axis. A radical has one slot and one thickness at a time, recorded in [`data/semanophores/all.json`](../data/semanophores/all.json). That placement may be edited there. A face may change ink and metrics inside the current placement. It may not invent a second slot for the same radical, reclassify 比 as left–right, or draw 言 on the top while the inventory still puts it on the left. Sandwich wraps (as in 街) and stacked wraps are refused, so the number of shapes stays finite.

## Three layers

| Layer | What it is | What it is for |
| --- | --- | --- |
| **Recipe** | The phonetic plus the semanophore. An IDS string is how the frozen rules rendered that recipe | The identity. IDS survives in any editor. The structure character (⿰, ⿱, …) is that rendering, and `import_ids` strips it. The rules live in the standard, not in the string |
| **Johab text** | What the IME commits and the font shapes | A closed-set seat, or a packed unseated phonetic, a combining tone, and two variation selectors when there is a radical |
| **Picture** | OpenType `ccmp` glyphs in [`font/dist/`](../font/dist/) | Makes the johab sequence look like one square |

A picture and a private-use seat are not the recipe. Copying text out of the system goes through `to_canonical` (mirrors become the real hanzi) or through IDS.

## What this design solves

**The cartesian product.** A seat per phonetic, per radical, per position does not fit. Daily syllables are an algebraic table, the same idea as Hangul's precomposed syllables: 9,102 seats at `U+10B000`, computed from the letter indexes in [`spec/seat_indexes.json`](../spec/seat_indexes.json), and decomposed back to letters. The other 27 shapes have no seat. They are packed into continuation selectors so one Backspace deletes them, and `ccmp` draws the square. The font ships letter atoms, slot variants, and one outline per radical per thickness, not one glyph per pair.

**The clash with goetsu-siauzy.** Older Jyutcitzi fonts filled the BMP private-use area and `U+F0000` upward, which is where goetsu-siauzy draws. The live map uses none of the BMP private-use area (`U+E000`–`U+F8FF`). `U+F0000`–`U+F732A` is left empty so a later migrator can still read old documents. Occupancy tables are in [`data/goetsu/`](../data/goetsu/).

**Host fonts stealing the radical.** If the committed radical is the real hanzi, PingFang (or any other CJK face in the cascade) draws it at full size and the cluster splits into two runs, so the johab `ccmp` rules never see it. The IME therefore does not commit the hanzi. It also does not commit the display mirror for a new square: the mirror is a second character, and Backspace deletes it first. A new wrap is two ideographic variation selectors after the phonetic. They are not a CJK character, so the cascade does not split them off, and they extend the phonetic, so Backspace deletes the square. The mirror (`亻` → `U+F73E6`) remains for text already stored that way, and for the joiner spelling the font expands to inside `ccmp`. `to_canonical` and the linear and IDS exports turn a mirror back into the real character.

## How a square is committed

`jczspec` parses a Jyutping syllable into onset, one nucleus, and coda, then classifies it into a layout family. The families and the 35 shapes are in [encoding.md](encoding.md).

| Piece | How it is written | Why |
| --- | --- | --- |
| Closed-set phonetic | One seat at `U+10B000+` (`to_johab_commit`) | Eight shapes: `c`, `[v]`, `[vc]`, `c[v]`, `c[vc]`, `c[v]c`, `[v]c`, `[vc]c`. Backspace deletes the syllable in one keypress. The seat expands under `ccmp` to letters plus the joiner |
| Unseated phonetic | The first letter, then one continuation selector per later letter (`U+E0102`–`U+E014F`), then the tone | The other 27 shapes, including `cc`, `ccc[v]`, `cc[v]c`, `cc[v]cc`, `ccc[v]ccc`. Letters joined by `U+10F056` draw one square and delete one letter at a time, because a private-use base does not join a grapheme. The selectors extend the first letter. `U+200D` stays a cmap alias of the joiner for text that already contains it |
| Tone | A Unicode combining mark after the phonetic and before a radical pair | Eight Cantonese marks, digits 1–8, plus circumflex `U+0302` and caron `U+030C`. Tone does not multiply the seat table. The marks sit after the variation selectors, which are combining class 0, so normalization does not pull the tone forward |
| Semanophore | Two ideographic variation selectors after the phonetic ([`spec/radical_selectors.json`](../spec/radical_selectors.json)) | The pair names the radical. Its slot and thickness stay the rule in [`data/semanophores/all.json`](../data/semanophores/all.json). Encoding a different slot is refused. The font rewrites the pair to the joiner plus the radical glyph |
| Linear candidate | The hanzi letters and a combining tone, with no joiner, no ⺍, and no mirror. One radical, the real character, at the front or the end of the whole string | The mundane register. It is ordinary Unicode. The side is character order, from the radical's slot |

Unary squares (a lone vowel, a lone final, or a lone consonant) are headed by ⺍ so they are not read as linear text. A dual or a cluster is already a square and does not take ⺍. A wrap does not add ⺍ by itself.

The lesson from shipping the joiner spelling: a font can draw one square while the text is still several characters. Backspace, selection, and the next key follow graphemes, and a private-use letter is its own grapheme. Continuation selectors and the radical pair are what make the unseated shapes and their wraps one character on macOS. The two failures that produced the current spelling — a green test that never committed a bare `ccc[v]`, and a radical pair that also drew a letter — are rows N and O in [font/docs/defects.md](../font/docs/defects.md).

## Semanophores

The shipping list is [`data/semanophores/all.json`](../data/semanophores/all.json). It is the only inventory: add a radical, move its slot or thickness, or remove it by editing that file. A removed radical leaves the input method and the next font. An initial's axis stays the `idc` field of [`spec/letters.json`](../spec/letters.json) and does not move with a font revision. This page is the contract. [encoding.md](encoding.md) restates it for the byte layout. The forger's walkthrough, with the live census and the live rectangles, is [forgers.md](forgers.md).

The axes that are code, and stay code, are these. Unary is always ⺍ on top. A classical dual uses the initial's own axis: 比 is top–bottom, 并 is left–right, from `INITIAL_MODE` and the `idc` field of [`spec/letters.json`](../spec/letters.json). Nucleus-plus-coda is always side by side. Consonant stacks are always vertical. A remaining-axis coda is always the right column. Those choices select the template (`U`, `D-TB`, `D-LR`, `NC`, `CO`, `RA`, `CC`). They are not numbers in a face's `designed.json`.

| What the authority does | What happens to old documents |
| --- | --- |
| Add a radical | Append it to `all.json` with one slot and one thickness. Its mirror comes from the formula, or from the next spill address |
| Move one | Change its slot or thickness in `all.json`. The next font and the next dictionaries draw the new placement. Documents already committed keep the same mirror; they shape in the new slot |
| Remove one | Delete it from `all.json`. The input method stops offering it. The next font stops drawing it. Old documents that used that mirror no longer form that square |

Changing an existing initial's axis is an edition break. It is not a font revision. Moving a radical's slot or thickness is an inventory edit. A face still decides ink and metrics: `design_box`, tuck, the numeric split of a thickness class, and weight, in [`font/rules/<base>/designed.json`](../font/rules/source-han-sans-regular/designed.json). Thin, medium, and thick stay the structural classes (1:3, 1:2, 1:1).

A radical whose NFKC form is a different character is not admitted, because search engines and identifiers fold it into that other character. ⺟ is the case that came up: NFKC makes it 母. It is recorded in [`data/semanophores/rejected.json`](../data/semanophores/rejected.json) and is not in `all.json`.

The x-ladder only grows at the end. Inserting a family in the middle would change what N presses of `x` select. There is no variation-selector pin for a slot. A stray selector is not part of the square.

## Edition 1 of the private-use map

[`spec/encoding.json`](../spec/encoding.json) is the allocation. Code loads it. The numbers are not constants scattered through Python.

```text
Plane 15
  U+F0000–U+F732A   legacy documents, kept free for a migrator
  U+F732B–U+FE28A   formula mirrors: unified, Ext-A, radicals
                    supplement, Kangxi, compatibility, CJK symbols
  U+FE28B–U+FFFFD   free, for formula rows of later Unicode blocks

Plane 16
  U+100000–U+10A6DF Ext-B formula mirrors
  U+10B000–U+10DFFF syllable seats (9,102 used; the rest is headroom)
  U+10E000–U+10EFFF spill pool, append-only. Edition 1 started empty. 𬀷 is U+10E000, 𮥶 is U+10E001, and 𫧇 is U+10E002
  U+10F000–U+10F0FF letters, unary mark, legacy tone aliases, joiner
  U+10F100–U+10F1FF reserved controls, nothing emits them
  U+10F200–U+10F3FF specials, specially designed characters
  U+10F400–U+10FFFD unassigned
```

A mirror is `base + (codepoint − block start)` for the radical's Unicode block. `亻` is `U+F73E6`. A radical from a block with no row, or whose formula address falls in a reserved span, takes the next codepoint in the spill pool. The pool is there so Ext-C and later blocks remain admissible without inventing a second numbering scheme after the fact.

Seats sit at `U+10B000` so the Ext-B row can occupy `U+100000`–`U+10A6DF` with nothing else in it. An earlier precomposed-syllable font used `U+100000`–`U+108B52` for whole syllables. That range is dead. The `new_cp` column of [`data/legacy-pua/old-to-new.tsv`](../data/legacy-pua/old-to-new.tsv) is not a font codepoint. A migrator rewrites old documents through `glyph_id` to johab or IDS. See [pua-migration.md](pua-migration.md).

Letter codepoints are frozen in [`spec/letters.json`](../spec/letters.json), read by `jczspec.johab` rather than computed from dictionary order. Reordering the inventory used to renumber every later letter. A new letter is appended after the joiner `U+10F056`, inside `U+10F000`–`U+10F0FF`. Renumbering a letter would invalidate every document already written.

`U+10F100`–`U+10F1FF` is reserved for a word-scope and compound-semanophore grammar (a radical attached to a whole word, or a semanophore built from several atoms). Edition 1 does not define those marks. Reserving the block now means the spill pool and the letter block cannot grow into them.

`U+10F200`–`U+10F3FF` holds specially designed characters. Assignments are append-only in [`spec/specials.json`](../spec/specials.json). A special never overrides an ordinary Unicode hanzi: 蟹, 蝦, 啲, 豸, and 龍 keep their host drawings. `U+10F200`–`U+10F203` stay reserved for those four characters and currently ship with no glyphs.

## Input

Two RIME schemas, built by [`rime/tools/build_dicts.py`](../rime/tools/build_dicts.py) from `jczspec`:

| Schema | Commits |
| --- | --- |
| `jcz_johab` | A seat when one exists, otherwise the packed spelling (first letter, one continuation per later letter, then the tone). A wrap is the radical's selector pair after that. A linear candidate is the letters as Chinese characters |
| `jcz_johab_ids` | The same keystrokes as linear text: the letters themselves, plus the real radical on that family's side. No ideographic description character |

`v` selects tones: N presses of `v` offers tones N through 8. `x` selects a wrap family: N presses picks family N of the ladder in [`spec/encoding.json`](../spec/encoding.json). Within a family, radicals run thin, then medium, then thick, in file order. The menu comment is the family name. It is not an IDS recipe, because the johab face has no codepoint for ⿰ and that used to draw as a missing-glyph box. Menu order and the key rules are in [rime.md](rime.md).

The typed syllable is the syllable. There is no prefix completion. Phrases and the lettered tables commit seats only.

[`transliterate/`](../transliterate/) is the batch surface: Honzi or Latin in. `-m johab` writes the composed commit, `-m johab_linear` writes the letters as Chinese characters, and `-m ids` writes the description sequence. All three go through the same encoder.

## Rendition

The decisions behind the face, and what they cost a later fontmaker, are in [architecture.md](architecture.md). What the writing system requires of that face is this.

The shaper does not move glyphs. GDEF marks every glyph as a base, and the `mark`, `mkmk`, and `kern` features are no-ops, so a shaper does not fallback-position the combining tone. Exactly one glyph in a cluster has advance 1000: the last phonetic when the square is unwrapped, the semanophore when it is wrapped. An unwrapped tone follows that phonetic with advance 0, its outline drawn one em to the left. The phonetic and the radical keep the boxes they have in the toneless square. The tone sits in its own box, outside that ink and inside the line box.

Geometry is data. Layout boxes live in [`font/rules/<base>/`](../font/rules/). Code nests a box inside a box; it does not invent a new mechanism when the fix is a number in `designed.json`. Letter outlines come from the host CJK fonts named in [`font/engine/full.json`](../font/engine/full.json). Three faces are built: Sans, Serif, and PMingLiU. Serif and PMingLiU borrow Source Han Sans outlines for radicals their own hosts lack.

`ccmp` (with `liga` and `rlig`) does two jobs. A seat expands to its letters. A letter sequence, then the joiner and the mirror, substitutes into slot-variant glyphs: one variant of each letter for the phonetic's family, and one variant of the radical for its slot and thickness.

| Template | Family | Example |
| --- | --- | --- |
| U | Unary | `ei` → ⺍+丌 |
| D-TB / D-LR | Classical dual | `baa` / `paa` |
| RA | Remaining-axis `c[v]c` | `kis`, `paas` |
| NC | Nucleus ‖ coda | `as`, `ams` |
| CO | Consonant-only stack | `sm`, `zzz` |
| CC | Cluster columns | `sdaa`, `sdwenfs` |

A build is done when the geometry oracle is green on HarfBuzz and on CoreText with shaped positions, the contact sheet under `font/dist/<base>/sheet.png` has been looked at, and the budget report has been printed. Glyph names alone are not enough. Commands are in [build.md](build.md).

## Left open

- **Old documents.** `python -m jczspec.cli migrate` rewrites a legacy private-use character through its `glyph_id` to the live johab commit, or to IDS with `--ids`. A code point with more than one `glyph_id`, and a letter the inventory no longer has, stay in the text and are named in the report. The retired `new_cp` seat is never written. See [pua-migration.md](pua-migration.md).
- **Compound and word-scope semanophores.** The control block `U+10F100`–`U+10F1FF` stays unused. Linear text places one full radical before or after a whole string; that side is the character's position, recorded as `linear_side` in [`spec/encoding.json`](../spec/encoding.json). A semanophore built from several atoms is not specified.
- **A Unicode encoding.** Private-use text means nothing outside these fonts. The portable forms are IDS and `to_canonical`. The mirrors are a display device a proposal can drop. The letter table, `all.json`, and the rule that each initial and each radical has one spatial rule at a time are what would have to survive.

## Packages

```text
jczspec/          shared core: tokenize, parse, ids, johab, inventory, families, rime_encode, cli
spec/             encoding.json (the map), letters, seats, slots, wrapslots, spill
font/             johab font builder (bases, rules, build, engine, lab, samples, dist)
rime/             schemas + generated dicts (johab, ids)
transliterate/    Honzi/Latin → jyutcitzi CLI
data/
  semanophores/   combining radical lists
  legacy-pua/     old→retired-seat map (document migration)
  goetsu/         goetsu-siauzy PUA occupancy (clash analysis)
wiki/             this documentation
old-code/         frozen predecessors (git submodules)
```

Install the shared core once at the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[font]"
```

## Data flow

```text
README ruleset ──► jczspec.inventory / parse / ids / johab
data/semanophores/all.json ──► jczspec.cli enumerate-wraps ──► spec/wrapslots.json
jczspec.cli write-letters / enumerate-slots ──► spec/letters.json, slots.json
spec/encoding.json ──► jczspec (mirrors, seats, letters, spill, ladder)
spec/ + font/bases/*.json + font/rules/<base>/ ──► font/build/*.py
font/build/compile_real.py ──► font/dist/<base>/JyutcitziJohab*-Regular.ttf
jczspec.rime_encode ──► rime/tools/build_dicts.py ──► rime/jcz_{johab,johab_ids}*.yaml
jczspec ──► transliterate
```

## Johab text, in one example

`baa1` with the person radical commits as the seat for 比+乍, the combining tone, and the two variation selectors for 亻. The same syllable with no wrap is the seat plus the tone. The bare linear candidate is 比乍 plus the tone. With `x`, the toneless linear rows place that family's radicals as full glyphs: 亻 before 比乍, 刂 after it. Digits 7 and 8 select the alternate tone marks.

## Gates (font)

| Gate | Phase | Status |
| --- | --- | --- |
| G0 | Budget / GSUB dry-run | PASS |
| G1 | Spike engines (HarfBuzz) | PASS (other engines pending) |
| G2 | Lab holdout | pending |
| G3 | Full phonetic × Sans / Serif / PMingLiU | PASS (29,111 glyphs) |
| G5 | Verification | pending |

Lab experiments (`font/lab/`, `font/engine/spike/`) stay for refinement; they are not deleted.

## What was retired

- Precomposed-syllable SVG pipeline and its seat cache at `U+100000+` (that range is now the Ext-B mirror row)
- Semanophore / KAGE experiment forks
- Goetsu three-way viewer of the old precomposed font (occupancy tables kept in `data/goetsu/`). The four Johab faces are checked with `python font/tools/pua_collision.py`
- RIME precomposed-seat schema (replaced by johab + ids)
- Middle-dot (`·`) spelling
