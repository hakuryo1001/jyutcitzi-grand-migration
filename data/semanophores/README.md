# Semanophores

The glyphs chosen here are not the "philosophical" ideals, but the visual glyphs chosen. Therefore, for s-left ⿰ glyphs, it's "亻" not 人. We are picking out the ones that get combined. Not their values.

Duplicates across different categories are never ever to be eliminated.

## Some thoughts and decisions

1. It should be the semanophore that determines where itself should be placed, not the phonetic jyutcitzi. So, for example 黹夫子黹禾今 (theorem), where 黹 carries the spatial rule ⿰, should be composed as ⿰黹⿰夫子⿰黹⿱禾今, not ⿱黹⿰夫子⿰黹⿱禾今 like how natural sinoglyph aesthetic logic might suggest. Naturally this means we will eventually reach 4-column characters, but since we have characters like 瀡 operating, I think we can handle it.

2. Glyphs that are shapewise different but meaningwise synonymous per the sinoglyph tradition, such as 心忄㣺 are to be treated as different glyphs, and not variants of each other. Indeed, the concept of variants will not be admitted. These glyphs will be deemed to be independent, self-standing glyphs, which maybe imbued or interpreted with their own semantic meanings. In fact that is what I expect and encourage to be developed. Perhaps each of 心忄㣺 could evolve to carry its own semantic meaning. Maybe 心 could be pertained to matters of love, 忄 may be pertained to matters of emotion, and 㣺 be pertained to intuition. Let it evolve. Once we have this convention in the jyutcitzi system, we should be ready to embrace the emergence of a siumatgwoon different from that of the Chinese.

3. We should NOT have duplicate positionings for the same glyph. 言⿰ and ⿱言 are both valid and legal constructions in Chinese characters. In jyutcitzi, we should not admit them. Only one positioning rule per identical glyph may be admitted. But why? If we are intellectually maganmious and flexible enough to embrace rule 2 for semanophores that in the Chinese character unvierse graphical variants of the same semantic carrier, why not extend that to Chinese characters that are not graphical variants but positional variants of the same semantic carrier? Well, it's just a question of identifiability and elegance of convention. Why bother? A slightly more sophisticated argument would perhaps be this. The semantic encoding of a jyutcitzi should rely entirely on the semantic component. The spatial positioning of the semanophore should encode NO semantic information. it's just easier. Moreover, if one insists on spatial positioning to encode semantic information (via convention fo some kind), then for semantic glyphs which do not readily admit all manners of spatial encoding, will engender serious questions of inelegance. Why should only 言⿰ and ⿱言 exist but not some X⿰ and ⿱X? The spatial rule is determined by aesthetic considerations. It does not encode any information. I can't stop people from abusing it to encode information, for sure (it most certainly will arise) But I'm not supporting it in its design. It's also not clear how I can support it if i want it to be algebraically complete. Furthermore, for some of the semanophores that overlap with the phonetic letters, their positioning is already used to encode the fact that they are a semanophore. We dont' want to overload that with anymore information.

4. Semanophores with inconvenient and awkward spatial rules are not to be admitted. Particularly those that require glyph shape deformation. We don't need to accommodate and copy all semanophores that exist in the classical Chinese characters. We will have our own refined set.

5. In terms of design philosophy, the semanophore-ful jyutcitzi should not be thought as a backwards compatible extension of the Chinese character, but an idealized, refined, intelligently designed writing system inspired by Chinese characters. It is a Sinoglyphic wirting system that would have evolved into being if the Chinese characters were forced to evolve and purge itself of its exceptions, simplify and elegantize its internal logic.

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
