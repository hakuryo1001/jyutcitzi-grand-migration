Classical Jyutcitzi 

| b比⿱ | p并⿰ | m文⿱ | f夫⿰ |
| --- | --- | --- | --- |
| d大⿱ | t天⿱ | n乃⿰ | l力⿰ |
| z止⿰ | c此⿱ | s厶⿱ | j央⿱ |
| g丩⿰ | k臼⿱ | h亾⿰ | ng〤⿱ |
| gw古⿰ | kw夸⿰ | w禾⿱ |  |
| m𠄡 |  |  |  |

## **韻母**

|  | **#** | **i** | **u** | **m** | **n** | **ng** | **p** | **t** | **k** |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **/aa/** | aa乍 | aai介 | aau丂 | aam彡 | aan万 | aang生 | aap甲 | aat压 | aak百 |
| **/a/** |  | ai兮 | au久 | am今 | an云 | ang亙 | ap十 | at乜 | ak仄 |
| **/e/** | e旡 | ei丌 | eu了 | em壬 | en円 | eng正 | ep夾 | et叐 | ek尺 |
| **/i/** | i子 |  | iu么 | im欠 | in千 | ing丁 | ip頁 | it必 | ik夕 |
| **/o/** | o个 | oi丐 | ou冇 |  | on干 | ong王 |  | ot匃 | ok乇 |
| **/u/** | u乎 | ui会 |  |  | un本 | ung工 |  | ut末 | uk玉 |
| **/oe/** | oe*居 |  |  |  |  | oeng丈 |  |  | oek勺 |
| **/eo/** |  | eoi句 |  |  | eon卂 |  |  | oet𥘅 |  |
| **/yu/** | yu仒 |  |  |  | yun元 |  |  | yut乙 |  |

Classical jyutcitzi is the two dual combination of the the initial and final letters. 

Here, we discuss the ruleset for non-classical, extended jyutcitzi - used to write foreign loanwords with more complicated phonology. 

Here, we must make a further division of the finals into two sets, those with endings and those without. Or rather, those with endings are vowel-consonant combinations, highlighted in green, and those without endings are pure consonants, highlighted in blue.

let’s call the finals with endings vc glyphs. And those with no vowels just a v glyph. 

The jyutcitzi block can only admit one final glyph. It cannot have two final glyphs mushed into one block. a vowel following a previous vowel must start with a new block. 

A jyutcitzi glyph may have consonant clusters of up to three stacked glyphs in the end or in the tail. Like “structs” - sdwaks - sdw/a/ks

The maximal fitting of a jyutcitzi glyph is a ccc-[vc]-ccc structure, where the [vc] is final with an ending, like aam彡am今em壬im欠. Although seemingly inelegant this prevents us from introducing an irregularity or an ad hoc restriction. The jyutcitzi system is an abugida, but build in an environment with extremely strong pressure to degenerate into an alphabet. it is likely that the ccc-[vc]-ccc will eventually give way and die out. 

For a jyutcitzi word that can be spelt with either ccc-[vc]-cc or ccc-[v]-ccc, both are valid. This degree of freedom will deepen our orthography. 

So for example, “strengths” - sdwenfs - can be written as “sdw-en-fs” 厶大禾 / 円 /夫厶 or “sdw-e-nfs”.

in 厶大禾 / 円 /夫厶, 厶大禾  are vertically stacked, and so are 夫厶, sandwiching 円.

In  厶大禾/旡/乃夫厶, the 厶大禾 and 乃夫厶 are vertically composed into a stack, sandwiching 旡. 

in glyphs of the form ccc-v-ccc, it will be a tripartite structure. the logic goes like this: consonant clusters form the first column, then the vowel occupies its own column. if there is another consonant cluster to follow, it occupies its own column. 

For semanophore composition with the phonetic jyutcitzi glyphs, a well composed phonetic jyutcitzi may be further modified by semanophores of the following types:

⿰ s-left / s-right 

⿱ s-top / s-bottom

⿴ s-surrounding

⿵ s-cap

⿶ s-cup

⿷ s-left-parentheses

⿸ s-top-left-cover

⿹ s-top-right-cover

⿺ s-bottom-left-support 

realistically, a phonetic jyutcitzi can only be paired with one semanophore. sandwiching semanophores like 街，辯 are not admitted. Double or tripple semanophore stacking are not allowed either (though it would be mathematically elegant, and philosophically interesting)


What to build
(1) to migrate documents written in the old jyutcitzi standard to the new standard so that (1) we do not clash with the goetsu-siauzy glyphs in the unicode PUA area, jyutcitzi will need "move seats. In other words, jyutcitzi glyphs will have to translate to a new block. This needs a mapping. We need to build that mapping. 
(2) to realise full free semanorphore composition, displayable as glyphs, we need to build the glyphs and the fonts and the input method. We need to future proof this. How?

## Docs and build

Architecture and encoding live in the in-repo wiki: **[wiki/Home.md](wiki/Home.md)**.

The new pipeline lives under **[new-jyutcitzi-code/](new-jyutcitzi-code/)** (`maps/`, `layout/`, `glyphs/`, `fonts/`, `syllable/`).

IME: **[new-jyutcitzi-RIME/](new-jyutcitzi-RIME/)** (IDS + SPUA-B). Transliterate: **[new-jyutcitzi-transliterate/](new-jyutcitzi-transliterate/)**. Three-way Goetsu / old JCZ / new JCZ glyph viewer: **[new-goetsu-siauzy-jyutcitzi-differentiator/](new-goetsu-siauzy-jyutcitzi-differentiator/)**. Document rewriting and IME semanophore attach remain deferred — see [wiki/later.md](wiki/later.md). Middle-dot web orthography is retired.

Clone with `--recurse-submodules` (or run `git submodule update --init` after clone) so the frozen `old-code/jyutcitzi-*` trees are present.

```bash
cd new-jyutcitzi-code
python3 tools/build_maps.py && python3 tools/generate_glyphs.py && python3 tools/build_font.py
cd ../new-jyutcitzi-RIME && python3 tools/build_dicts.py
```
