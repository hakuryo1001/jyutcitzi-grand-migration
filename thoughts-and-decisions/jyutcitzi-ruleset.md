# Jyutcitzi ruleset

## Classical letters

Classical jyutcitzi is a dual: one initial letter composed with one final letter. The IDC on each initial (`⿰` or `⿱`) is how that letter joins a final.


| b比⿱  | p并⿰  | m文⿱ | f夫⿰  |
| ---- | ---- | --- | ---- |
| d大⿱  | t天⿱  | n乃⿰ | l力⿰  |
| z止⿰  | c此⿱  | s厶⿱ | j央⿱  |
| g丩⿰  | k臼⿱  | h亾⿰ | ng乂⿱ |
| gw古⿰ | kw夸⿰ | w禾⿱ |      |
| m五⿱  |      |     |      |


### 韻母


|          | **#** | **i** | **u** | **m** | **n** | **ng** | **p** | **t** | **k** |
| -------- | ----- | ----- | ----- | ----- | ----- | ------ | ----- | ----- | ----- |
| **/aa/** | aa乍   | aai介  | aau丂  | aam彡  | aan万  | aang生  | aap甲  | aat压  | aak百  |
| **/a/**  | a下    | ai兮   | au久   | am今   | an云   | ang亙   | ap十   | at乜   | ak仄   |
| **/e/**  | e旡    | ei丌   | eu了   | em壬   | en円   | eng正   | ep夾   | et叐   | ek尺   |
| **/i/**  | i子    |       | iu么   | im欠   | in千   | ing丁   | ip頁   | it必   | ik夕   |
| **/o/**  | o个    | oi丐   | ou冇   |       | on干   | ong王   |       | ot匃   | ok乇   |
| **/u/**  | u乎    | ui会   |       |       | un本   | ung工   |       | ut末   | uk玉   |
| **/oe/** | oe*居  |       |       |       |       | oeng丈  |       |       | oek勺  |
| **/eo/** |       | eoi句  |       |       | eon卂  |        |       | oet𥘅 |       |
| **/yu/** | yu仒   |       |       |       | yun元  |        |       | yut乙  |       |


## Modes

Jyutcitzi has two modes. They are the same letters; they are not the same writing system.

**Uncomposed (linear).** Letters sit next to each other, like kana or an alphabet. Horizontal lines and vertical lines are both intended. No ⺍, no IDC, no square. A word is a string of atoms. This is the mundane register.

**Composed.** Letters fuse into CJK squares by the spatial cases below. The stored form of a square is an IDS recipe, not a private-use seat. Composed mode has two sub-modes that share that phonetic recipe:

1. **Without semanophores** — the square is the phonetic block alone.
2. **With semanophores** — that finished phonetic takes one wrap. The wrap does not rewrite the phonetic, and it does not add ⺍ to a dual or a cluster.

The same word can appear on all three surfaces. "AI" (ei + aai → 丌介):


| Surface         | Form        |
| --------------- | ----------- |
| linear          | 丌介          |
| composed        | ⿱⺍丌 ⿱⺍介     |
| composed + wrap | ⿰亻⿱⺍丌 ⿰矢⿱⺍介 |


A length-1 composed phonetic must take ⺍, or it is read as linear (see Unary mark). Duals and clusters are already squares; they do not need ⺍ to count as composed. Honzi can mix with either mode. The long-run register split (honzi / composed squares / linear letters) is the same three-way, stated as history, under Registers below.

## Extended jyutcitzi

Non-classical, extended jyutcitzi writes foreign loanwords whose phonology does not fit a simple dual. For that, the finals split into two sets:

- **VC glyphs** — finals with an ending (vowel–consonant atoms such as 彡 *aam*, 今 *am*, 壬 *em*, 欠 *im*).
- **V glyphs** — finals with no ending (pure vowel nuclei such as 乍 *aa*, 旡 *e*, 子 *i*).

A block admits only one final glyph. Two finals cannot be mashed into one square; a vowel that follows a previous vowel starts a new block.

Onset and coda may each be a consonant cluster of up to three stacked letters (as in *structs* → `sdwaks` → `sdw / a / ks`). The maximal shape is therefore `ccc-[vc]-ccc`. That is inelegant, but it avoids an ad hoc extra restriction. The system is an abugida under strong pressure to decay into an alphabet; `ccc-[vc]-ccc` may well give way in the long run.

Where a word can be spelled either `ccc-[vc]-cc` or `ccc-[v]-ccc`, both parses are valid. That freedom is meant to deepen the orthography.

English *strengths* (`sdwenfs`) is the usual example:

- `sdw-en-fs` → 厶大禾 / 円 / 夫厶 — 厶大禾 stacked, 夫厶 stacked, sandwiching 円
- `sdw-e-nfs` → 厶大禾 / 旡 / 乃夫厶 — the two consonant stacks sandwich 旡

A `ccc-v-ccc` glyph is tripartite. The onset cluster is the first column, the vowel its own column, and a following cluster a third column.

## Spatial cases

**cv** and **c[vc]** follow the IDC of the leading consonant.

**c[v]c** is for syllables such as *kiss* (`kis1`) or *pass* (`paas1`), where the table has no natural `[vc]` atom. Compose `c[v]` with the leading consonant’s IDC, then attach the final `c` on the remaining axis:

- `kis1` → `⿰(⿱(臼子)厶)` (k is 臼⿱, so 臼 and 子 stack, then 厶 stands in a last column)
- `pass` → `⿱(⿰(并乍)厶)` (p is 并⿰, so 并 and 乍 sit side by side, then 厶 sits underneath)

**[v]c** that is not already a natural jyutcitzi dual is a horizontal pair.

**vv** is two standalone jyutcitzi glyphs, not one block.

**cc** follows the IDC of the leading consonant.

**ccc** is a vertical stack.

## Syllabic m (五) and ng (乂)

In the old ruleset, m and ng are written as 𠄡 with handakuten dots — if on the upper right then it's m, if on the lower right then it's ng. That will be completely abandoned.

On most platforms without specialist fonts, neither 𠄡 nor 𫝀 can be rendered without special support. Therefore, we will use 五 for m instead. In the future, calligraphic fonts can replace it with 𠄡 or 𫝀 by themselves. Note that in the traditional honzi universe, 𠄡, 乂, and 𫝀 are all variants of 五.

The m and ng in jyutping were isolated out because of their special characteristic of not being paired with vowels. In jyutping, m corresponds to the word 唔, the negator in Cantonese. "ng" corresponds to words like 吳, 午, 五, 梧.

Here we introduce an asymmetry. m will keep its own glyph, 五, and will be composable. In the old ruleset, 五 is uncomposable; henceforth, 五 will be fully composable just like any other consonant. Why? This is to entertain fused words like 唔會 → mwui 五禾会, 可唔可以 → ho mo ji 亾个五个央子, 死唔死得啊你話 → smsei aa nei waa 厶五厶丌大仄乍乃丌禾乍. Composition rules will be entirely identical to the rest of the world. Essentially, m 五 will be semantically significant in jyutcitzi. It will also be legal to write ⺍五, and 五.

Standalone "ng" will no longer have its own glyph. It will simply be written with ⺍乂 in composed mode, 乂 in uncomposed mode.


|        | Linear | Composed             |
| ------ | ------ | -------------------- |
| **m**  | 五      | 五 (or ⺍五 when unary) |
| **ng** | 乂      | ⺍乂                   |


## Short a (下)

The short a "uh" will be represented with 下.

## Unary mark ⺍

In composed mode a lone letter is illegal as a square until it is headed by ⺍. That is a **completeness rule for blocks**, not a null phoneme.

⺍ applies only to **length-1** composed phonetics: standalone **[v]** (个 *o*, 乍 *aa*, 旡 *e*, 丌 *ei*), **[vc]** (夕 *ik*, 乜 *at*, 必 *it*), and **[c]** (厶 *s*, 亾 *h*, 臼 *k*). Classical **cv**, **c[vc]**, **c[v]c**, **cc**, and **ccc** are already blocks; they do not take ⺍. If a letter does not carry ⺍, it is in linear (uncomposed) mode.

The older name “zero onset” fits 乍 / 夕: ⿱⺍乍 is /aa/, a dummy initial plus a final. It does not fit 厶. There 厶 *is* the onset; ⺍ only means “this letter is a composed square.” One mark, two phonological stories — so ⺍ is a head on a unary block, not an onset letter.

⺍ does not follow spatial-case rules. It is always ⿱, sitting on top of the unary letter (like dakuten), never joining via the letter’s own IDC (比⿱ / 并⿰).

A semanophore wrap does not by itself add ⺍. Wrapped text is composed, but ⺍ is only for unary phonetics. ⿰言⿱比乍 is already a dual; it must not grow a ⺍. ⿰言乍 is unary 乍 wrapped, so it must be ⿰言⿱⺍乍 — otherwise it is indistinguishable from 詐.

Without the mark, 亞吱亞唑 would be written

```text
⿰(言乍)
⿱⿰(止子)言
⿰(言乍)
⿱⿰(止个)言
```

and `⿰(言乍)` would be indistinguishable from 詐.

So, for the word "AI", 丌介:

```text
⿱⺍丌⿱⺍介 - composed mode, no semanophores
⿰亻⿱⺍丌⿰矢⿱⺍介 - composed mode, with semanophores
丌介 - uncomposed mode
```

In the linear orthography, letters such as 乍 stand alone with no ⺍. The unary mark is a composed-jyutcitzi device, not a requirement of the linear register.

## Semanophores

A finished phonetic may take one further wrap, of these types:


| IDC | Slot                  |
| --- | --------------------- |
| ⿰   | s-left / s-right      |
| ⿱   | s-top / s-bottom      |
| ⿴   | s-surrounding         |
| ⿵   | s-cap                 |
| ⿶   | s-cup                 |
| ⿷   | s-left-parentheses    |
| ⿸   | s-top-left-cover      |
| ⿹   | s-top-right-cover     |
| ⿺   | s-bottom-left-support |


One phonetic pairs with one semanophore. Sandwiching wraps (as in 街, 辯) are not admitted, nor are double or triple semanophore stacks — elegant on paper, but not in this orthography.

To fully support semanophores, a full list will have to be put together.  

## What to build

1. **Move seats.** Old jyutcitzi documents live in PUA ranges that clash with goetsu-siauzy. New jyutcitzi needs a new block and a mapping from the old seats to it.
2. **Free semanophore composition.** Glyphs, fonts, and the input method have to display an arbitrary well-formed phonetic plus one wrap, without minting a codepoint for every pair. That is the future-proofing problem.

## Registers in the long run

This is the same three-way as Modes, read as history. Jyutcitzi is expected to linearize the way kana did. Composed squares would remain for high literature, philosophy, and domain jargon — a deep orthography — while mundane writing would use linearized letters. Cantonese would then work with:

1. honzi
2. composed jyutcitzi, (a) without semanophores and (b) with them
3. linear jyutcitzi, like Japanese kana

## Other changes

- **ng** is written 乂, and not some rotated version of 爻.
- Legacy Mandarin extras (ㄖ, 圭, 亇, ㄦ, 止 as *-i*) will be abandoned; deleted from the inventory.

## Open questions

- Clumsy initials that may need simplified consonant forms: b比⿱, c此⿱, k臼⿱, ng乂⿱.
- How **kw** and **gw** should be treated.

