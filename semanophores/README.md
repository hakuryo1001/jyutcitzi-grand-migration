# Semanophores — warnings and advice

Memo of a review by **jkwchui** (with a holding note from jotmatgau) on encoding and rendering **free composition**: extended phonetic blocks such as `厶大禾 / 円 / 夫厶`, then wrapping those blocks with radicals.

The review is not only about `all.json`. It is about the same unbounded cartesian product this folder is meant to serve: every well-formed phonetic × one IDC × one radical. See also [wiki/encoding.md](../wiki/encoding.md) (one-semanophore rule) and [wiki/later.md](../wiki/later.md) (IME attach and runtime rendering still deferred).

## What was being asked

The example on the table was the extended parse of English *strengths* (`sdw-en-fs`):

- vertical stacks `⿱厶⿱大禾` and `⿱夫厶` sandwiching the nucleus `円`
- equivalently `⿲⿳厶大禾円⿱夫厶`

jkwchui’s first reaction: it is unclear what a *Unicode proposal* for that object would even be. The rest of the thread is why treating each such picture as “a character” is the wrong target.

## Warnings

### 1. Unicode / IRG will not carry this

Getting Jyutcitzi **codepoints** through IRG/Unicode is already very hard in general. IRG documentation is **per codepoint**. A proposal that is “every stack we can draw” is not a character set; it is an open generator.

Dropping the old **CVC(t)** bound (classical dual, or a short closed syllable) is what made the set **practically infinite**. Extended `ccc-[vc]-ccc` phonetics are already unbounded in practice. Pairing each of those with every radical in `all.json` under every admitted IDC (`⿰` `⿱` `⿴` `⿵` `⿶` `⿷` `⿸` `⿹` `⿺`) is a second infinity on top.

**Do not plan a codepoint per composite.** That matches this repo’s existing rule: atoms and a finite classical cache go in the font; `(phonetic × radical × IDC)` does not ([wiki/inventory.md](../wiki/inventory.md)).

### 2. Runtime composition is possible; usability is not a given

OpenType can assemble components at runtime, in the same family of tricks as combining marks (`x` + `̐` → `x̐`). jkwchui notes at least three ways to stretch the format to do this. That is an implementation path, not an endorsement.

Usability of the resulting text — input, copy-paste, search, fallback fonts, line-breaking, “what is one character?” — remains **questionable**.

### 3. Readability: these are not 漢字 gestalts

This is the strongest design warning.

Regular 漢字 are read as **chunked shapes**. After learning, readers match a gestalt; they do not parse IDS in the head.

Jyutcitzi code-mix blocks (English-style clusters packed into a CJK square, then a semanophore hung on the side or top) **do** have to be parsed. In a `ccc-[vc]-ccc` square, a letter can occupy as little as **1/9 of the em**. In running text that is mixed font-size 12 next to font-size 4.

A semanophore wrap shrinks the phonetic even further: the already-tiny letters share the square with 亻, 艹, 門, etc.

jkwchui composed the example next to ordinary CJK + Latin and found the result **very hard to read**. The sentence was cut off in the source (“they are really hard to…”); the intended close is readability / mixed-script setting, not encoding theory.

**Ill-advised as a default reading form**, even if the engine can draw it.

## Advice

### Prefer a compositional syntax over minted glyphs

What this is starting to look like is **Mayan glyph-blocks**: a small set of signs arranged in a square by explicit spatial operators, not a huge repertoire of precomposed “characters.”

A concrete proposal from that work:

| Operator | Means | IDS analogue |
| --- | --- | --- |
| `\|` | side by side | `⿰` / column join |
| `_` | stacked | `⿱` / vertical join |

Examples:

- `厶_大_禾` → vertical stack (onset of *strengths*)
- `厶|大|禾` → three letters in a row
- full block: something like `厶_大_禾|円|夫_厶`

This repo already chose **Unicode IDS** (`⿰` `⿱` `⿲` `⿳` …) for interchange, not ASCII `|` / `_`. The point of the advice is the same: **encode the recipe, not the picture.** ASCII operators are a possible input or OpenType trigger spelling; they are not a second official orthography unless someone designs one.

Even a Jyutping-like string (`sdw-en-fs`) could be the trigger, if features are written to recognise it.

### How to build it in a font (if we go that way)

Same family of technique used to generate the current JCZ outlines:

1. Draw letter (and radical) outlines at **1/2, 1/3, … 1/9** of the em, at the ratios the layout engine already uses.
2. Design a **syntax** that names a composition (IDS, `sdw-en-fs`, or `|` / `_`).
3. Write **OpenType features** so that when that syntax is seen, the font substitutes the correctly sized outlines and **places** them.

That is the desktop analogue of this repo’s planned “parse IDS → same `layout/` rules → SVG/canvas,” and of the optional HarfBuzz/Graphite path in [later.md](../wiki/later.md). Prebaking every cluster into the `.ttf` is the thing this folder exists to **avoid**.

jotmatgau’s note: the OpenType / Mayan-syntax idea needs more study before it is an implementation decision. Treat it as a candidate for runtime rendering, not as a substitute for the one-semanophore orthographic cap already in the README.

### Keep the orthographic cap

This folder’s radicals are a **menu of one wrap**, not a licence to nest:

- one phonetic + **one** IDC + **one** radical
- no sandwiching (街, 辯)
- no double/triple semanophore stacks

That cap does not make the set finite enough for Unicode. It only keeps the *language* from exploding a second time. The phonetic side (`ccc-[vc]-ccc`) is already the infinite part jkwchui flagged.

## Practical consequences for this folder

| Do | Do not |
| --- | --- |
| Keep `all.json` as an inventory of **atoms** (radicals + IDC slots) | Treat each row as a future IRG character |
| Attach at most one wrap in IME / docs | Precompose phonetic × radical into SPUA-B |
| Render wraps in the compositor / OpenType / browser IDS path | Submit “all possible JCZ + 艹” as a codepoint list |
| Test wraps in mixed CJK + Latin at body size | Assume 漢字-like glance reading will save 1/9-em letters |

If a future Unicode strategy exists, it is for a **finite atom set** (letters, maybe a closed classical dual cache), with composition left to IDS + shaping — not for the contents of this folder multiplied by the phonetic generator.
