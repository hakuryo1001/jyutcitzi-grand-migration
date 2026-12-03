# Semanophores

The glyphs chosen here are not the "philosophical" ideals, but the visual glyphs chosen. Therefore, for s-left ⿰ glyphs, it's "亻" not 人. We are picking out the ones that get combined. Not their values.

| File | Role |
| --- | --- |
| `all.json` | Shipping inventory (font, IME, lab default). Slot and thickness are font data. Committed text names the radical only. See [wiki/encoding.md](../../wiki/encoding.md) |
| `analytics.json` | Generated inventory report (counts, stroke averages by class/wrap, font glyph counts). Regenerate: `python -m jczspec.cli analytics-semanophores` |
| `unihan_strokes.json` | Cached Unihan `kTotalStrokes` for chars in `all.json` (stroke averages) |
| `experimental.json` | Lab-optional queue; not shipped. Holds radicals no shipping face can draw yet |
| `rejected.json` | Culled from recent git history; not consumed. `from_experimental` is the experimental/unclassified queue drops; the rest are other inventory culls (e.g. one-placement). |

Duplicates across different categories are never ever to be eliminated. A radical has one slot and one thickness, and those are orthography, not a choice a later face makes. Version 1 of the list is the radicals in `all.json`. Adding appends to `all.json`. Deleting after version 1 retires it in `spec/semanophore_ledger.json` (the font still draws it, in the slot it had). Pre-v1 culls are in `rejected.json` under `pre_v1` and are not drawn. Replacing sets `superseded_by`. Changing an existing slot or thickness is an edition break: the ledger refuses it. The contract is [wiki/writing.md](../../wiki/writing.md).

## Some thoughts and decisions

1. It should be the semanophore that determines where itself should be placed, not the phonetic jyutcitzi. So, for example 黹夫子黹禾今 (theorem), where 黹 carries the spatial rule ⿰, should be composed as ⿰黹⿰夫子⿰黹⿱禾今, not ⿱黹⿰夫子⿰黹⿱禾今 like how natural sinoglyph aesthetic logic might suggest. Naturally this means we will eventually reach 4-column characters, but since we have characters like 瀡 operating, I think we can handle it.
2. Glyphs that are shapewise different but meaningwise synonymous per the sinoglyph tradition, such as 心忄㣺 are to be treated as different glyphs, and not variants of each other. Indeed, the concept of variants will not be admitted. These glyphs will be deemed to be independent, self-standing glyphs, which maybe imbued or interpreted with their own semantic meanings. In fact that is what I expect and encourage to be developed. Perhaps each of 心忄㣺 could evolve to carry its own semantic meaning. Maybe 心 could be pertained to matters of love, 忄 may be pertained to matters of emotion, and 㣺 be pertained to intuition. Let it evolve. Once we have this convention in the jyutcitzi system, we should be ready to embrace the emergence of a siumatgwoon different from that of the Chinese.
3. We should NOT have duplicate positionings for the same glyph. 言⿰ and ⿱言 are both valid and legal constructions in Chinese characters. In jyutcitzi, we should not admit them. Only one positioning rule per identical glyph may be admitted. But why? If we are intellectually maganmious and flexible enough to embrace rule 2 for semanophores that in the Chinese character unvierse graphical variants of the same semantic carrier, why not extend that to Chinese characters that are not graphical variants but positional variants of the same semantic carrier? Well, it's just a question of identifiability and elegance of convention. Why bother? A slightly more sophisticated argument would perhaps be this. The semantic encoding of a jyutcitzi should rely entirely on the semantic component. The spatial positioning of the semanophore should encode NO semantic information. it's just easier. Moreover, if one insists on spatial positioning to encode semantic information (via convention fo some kind), then for semantic glyphs which do not readily admit all manners of spatial encoding, will engender serious questions of inelegance. Why should only 言⿰ and ⿱言 exist but not some X⿰ and ⿱X? The spatial rule is determined by aesthetic considerations. It does not encode any information. I can't stop people from abusing it to encode information, for sure (it most certainly will arise) But I'm not supporting it in its design. It's also not clear how I can support it if i want it to be algebraically complete. Furthermore, for some of the semanophores that overlap with the phonetic letters, their positioning is already used to encode the fact that they are a semanophore. We dont' want to overload that with anymore information.
4. Semanophores with inconvenient and awkward spatial rules are not to be admitted. Particularly those that require glyph shape deformation. We don't need to accommodate and copy all semanophores that exist in the classical Chinese characters. We will have our own refined set.
5. In terms of design philosophy, the semanophore-ful jyutcitzi should not be thought as a backwards compatible extension of the Chinese character, but an idealized, refined, intelligently designed writing system inspired by Chinese characters. It is a Sinoglyphic wirting system that would have evolved into being if the Chinese characters were forced to evolve and purge itself of its exceptions, simplify and elegantize its internal logic.

Compound semanophores

To fully realise the potential of jyutcitzi not just as phonetic script but a complete two-dimensional phonosemantic script, where there phonetics is one dimension and semantics the other dimension, I have come to realise that the following should guide us. 

1. we should aim to build a fully combinatorial semanophore system - a compound ideograph system.
2. we should give names to the semantic letters like "nang" or "nang-jau" for"䏍".
3. the compound semanophore system should have an ultimate limit of 4 (myabe up to 6) semanophores.
4. Semanophoric jyutcitzi glyphs could only have 1 accompanying semanophore per letter. Beyond that, the semanophores dissolve into their own glyph - a cpound ideograph.
5. It should be possible that in the future, when have spaces, we no longer adhere to a Chinese-character-centric aesthetic logic where semanophores attach by syllable and not word (which is what the Assyrians and Egyptians did). Consider the word "party" 并乍天子, which is written as 亻并乍亻天子 in a syllable-centric asethetic. we should technologically enable the possibility of writing this word as 亻并乍天子, where the 亻is attached to 并乍天子 as a whole word. The phonetic letters might be organized into syllables, no problem. But the semanophore should be able to detatch. In the ultimate, the top and left semanophores are to be grouped and placed on the left, and the bottom and right semanophores are to be grouped and placed ont he right - like two pieces of bread sandwiching the spelled out word in the middle. For example "artificial intellgience": 亻乍天子夫必厶亾冇量 黹䏍千天旡力子止云厶.

Another method for these compoud semanophores is to incorporate them in the fashion of okurigana, where they replace the first letter, so for example, "party" 并乍天子 could be spelled [tb(lr(女乐), 灬)]天子.

Indeed, in the long run, i think it might be worthwhile to conceptualise this writing system as a fully evolved and systematised sinoglyph system that renders Chinese characters irrelevant and maybe even intellectually unsuitable. 



It seems to me that the semanophores must be atoms. Pure atoms. It must not admit compound ideographs. Everything must be interpretable as an atom, even though it might have been used as a phonogram. This in turn more or less requires us to accept using them as standalone characters. 

1. Pictograph - literally a picture of something
2. Ideograph - they represent ideas
3. Pure symbols - with empty meaning

A character which might 

This rules out all 加一點指事字s, in the style of blissymbolics, or the characters created by Paul Lance New Jr - 加一點指事字s are NOT admittable unless we are confident we can reinterpret them as atomic. For example, these are definitely not admissable, given the logic allowing for the derivation of the meaning from the "arrow" and the background glyph is still compelling and alive: 本 末 **刃 𡚦**



But these, **亦 母， 凶 引**

## Basic classification taxonomy

```json
{
  "classified": {
    "⿰": {
      "s-left": [],
      "s-right": []
    },
    "⿱": {
      "s-top": [],
      "s-bottom": []
    },
    "⿴": {
      "s-surrounding": []
    },
    "⿵": {
      "s-cap": []
    },
    "⿸": {
      "s-top-left-cover": []
    },
    "⿹": {
      "s-top-right-cover": []
    },
    "⿺": {
      "s-bottom-left-support": []
    }
  },
  "unclassified": []
}
```
