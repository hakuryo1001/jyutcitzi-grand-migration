# Jyutcitzi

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
| **/oe/** | oe居   |       |       |       |       | oeng丈  |       |       | oek勺  |
| **/eo/** |       | eoi句  |       |       | eon卂  |        |       | oet朮  |       |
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

Onset and coda may each be a consonant cluster of up to three stacked letters (as in *structs* → `sdwaks` → `sdw / a / ks`). The maximal shape is therefore `ccc-[vc]-ccc`. That is inelegant, but it avoids an ad hoc extra restriction. The system is an abugida under strong pressure to decay into an alphabet; `ccc-[vc]-ccc` may well give way in the long run. `**gw` / `kw`** (古 / 夸) are whole-slot letters only — the entire onset or the entire coda — never stack atoms beside other consonants (`sgw` → 厶丩禾).

Where a word can be spelled either `ccc-[vc]-cc` or `ccc-[v]-ccc`, both parses are valid. That freedom is meant to deepen the orthography.

English *strengths* (`sdwenfs`) is the usual example:

- `sdw-en-fs` → 厶大禾 / 円 / 夫厶 — 厶大禾 stacked, 夫厶 stacked, sandwiching 円
- `sdw-e-nfs` → 厶大禾 / 旡 / 乃夫厶 — the two consonant stacks sandwich 旡

A `ccc-v-ccc` glyph is tripartite. The onset cluster is the first column, the vowel its own column, and a following cluster a third column.

## Spatial cases

One block = **onset** (0–3 × `c`) + **at most one nucleus** (`[v]` or `[vc]` or none) + **coda** (0–3 × `c`). That is **3 + 2×4×4 = 35** shapes (3 consonant-only + 32 with a nucleus).

Excluded: `vv` (two standalone glyphs, not one block), empty, two finals in one square, onset or coda longer than three.

### Composition rules (five families)

| Family              | Shapes                                                         | Rule                                              | Sketch          |
| ------------------- | -------------------------------------------------------------- | ------------------------------------------------- | --------------- |
| **Unary**           | `[v]`, `[vc]`, `[c]`                                           | always `⿱⺍X`                                      | `⺍` over letter |
| **Classical dual**  | `c[v]`, `c[vc]` (no coda)                                      | leading consonant’s IDC                           | `⿰` or `⿱`      |
| **Remaining-axis**  | **only** `c[v]c`                                               | compose `c[v]` by IDC; tb nests then `⿰` with coda; lr uses `⿲` | `kis` → `⿰⿱臼子厶`; `paas` → `⿲并乍厶` |
| **Nucleus ‖ coda**  | `[v]c…`, `[vc]c…` (empty onset)                                | always horizontal; coda may be a vertical stack   | `⿰` / `⿰(核⿱…)`  |
| **Cluster columns** | onset ≥ `cc`, or onset+nucleus+coda that is not remaining-axis | onset cluster → columns; lone onset keeps its IDC with the nucleus, coda stack on the right | tb `⿰(⿱c v, ⿳…)`; lr `⿲…` |

`cc` uses the leading IDC; `ccc` is `⿳`. Semanophore wrap is orthogonal: one wrap after any finished phonetic. A lone onset always keeps its own IDC with the nucleus; only an onset cluster, or an lr initial, uses equal columns.

**c[v]c** examples (*kiss* `kis1`, *pass* `paas1`), where the table has no natural `[vc]` atom:

- `kis1` → `⿰(⿱(臼子)厶)` (k is 臼⿱, so 臼 and 子 stack, then 厶 stands in a last column)
- `paas` → `⿲并乍厶` (p is 并⿰, so three equal columns)

**Lone-onset clusters** (e.g. `c[v]ccc`): tb initial → `⿰⿱文乍⿳文文文`; lr initial → `⿲并乍⿳并并并`.

### Full matrix (onset × coda)

**With** `[v]`

| onset \ coda | ∅        | c                        | cc         | ccc         |
| ------------ | -------- | ------------------------ | ---------- | ----------- |
| ∅            | `[v]`    | `[v]c`                   | `[v]cc`    | `[v]ccc`    |
| c            | `c[v]`   | `c[v]c` *remaining-axis* | `c[v]cc`   | `c[v]ccc`   |
| cc           | `cc[v]`  | `cc[v]c`                 | `cc[v]cc`  | `cc[v]ccc`  |
| ccc          | `ccc[v]` | `ccc[v]c`                | `ccc[v]cc` | `ccc[v]ccc` |

**With** `[vc]`

| onset \ coda | ∅         | c          | cc          | ccc          |
| ------------ | --------- | ---------- | ----------- | ------------ |
| ∅            | `[vc]`    | `[vc]c`    | `[vc]cc`    | `[vc]ccc`    |
| c            | `c[vc]`   | `c[vc]c`   | `c[vc]cc`   | `c[vc]ccc`   |
| cc           | `cc[vc]`  | `cc[vc]c`  | `cc[vc]cc`  | `cc[vc]ccc`  |
| ccc          | `ccc[vc]` | `ccc[vc]c` | `ccc[vc]cc` | `ccc[vc]ccc` |

**No nucleus:** `[c]`, `cc`, `ccc` only.

### Visual layout of a block

```text
┌─────────┬──────────┬─────────┐
│  onset  │ nucleus  │  coda   │
│  stack  │  [v]/[vc]│  stack  │
│ ⿱/⿳    │  1 atom  │ ⿱/⿳    │
└─────────┴──────────┴─────────┘
         ⿰ or ⿲ across columns
```

Special cases peel off before that picture: unary `⺍`, classical dual (no third column), remaining-axis `c[v]c`, and lone tb onset + coda stack (`⿰` of a nested dual, not a plain `⿲`).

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

## Docs and build

The writing system and the input method are **[wiki/writing.md](wiki/writing.md)**. How a font is composed — the decisions, the tradeoffs, and what they cost a later fontmaker — is **[wiki/architecture.md](wiki/architecture.md)**. The rest of the wiki starts at **[wiki/Home.md](wiki/Home.md)**.

| Package | Role |
| --- | --- |
| [`jczspec/`](jczspec/) | Shared Jyutping → IDS / johab encoder |
| [`spec/`](spec/) | Edition-1 codepoint map, letters, seats, slots, wrapslots |
| [`font/`](font/) | Johab OpenType fonts (Sans / Serif / PMingLiU) |
| [`rime/`](rime/) | IME schemas (composed johab commit, and linear Chinese characters) |
| [`transliterate/`](transliterate/) | Honzi/Latin → johab commit, linear characters, or IDS |
| [`examples/`](examples/) | Human-facing sample texts (johab, transliterate, shape matrix) |
| [`data/semanophores/`](data/semanophores/) | Combining radical lists |
| [`data/legacy-pua/`](data/legacy-pua/) | Old→retired-seat map for a future migrator |
| [`old-code/`](old-code/) | Frozen predecessors — see [old-code/README.md](old-code/README.md) |

Document rewriting and IME semanophore attach remain deferred — see [wiki/later.md](wiki/later.md). Middle-dot web orthography is retired. Precomposed-syllable seats and the old SVG pipeline are gone.

Clone with `--recurse-submodules` (or run `git submodule update --init` after clone) so the frozen `old-code/jyutcitzi-*` **submodules** are present (layout details: [old-code/README.md](old-code/README.md)).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[font]"
python3 -m jczspec.cli write-letters
PYTHONPATH=font python3 font/build/compile_real.py
python3 rime/tools/build_dicts.py
```

Full setup, tests, and recovery notes: [wiki/build.md](wiki/build.md).

## macOS: rebuild, install fonts, sync RIME

From the repo root (venv activated). Full command SSoT: [wiki/build.md](wiki/build.md).

```bash
# 1. Generate the johab faces (Sans + Serif + PMingLiU) → font/dist/
PYTHONPATH=font python3 font/build/compile_real.py

# 2. Install those faces into ~/Library/Fonts (Font Book User + TextEdit / Squirrel)
swift font/tools/install_macos_fonts.swift font

# 3. Copy johab RIME schemas/dicts/Lua into ~/Library/Rime beside classical jyutcitzi_*
#    (run build_dicts first only when encoder / semanophore tables changed)
python3 rime/tools/build_dicts.py          # optional if dicts already current
python3 rime/tools/install_macos_rime.py
```

Font-only changes need steps 1–2 (quit/reopen TextEdit / Squirrel). Schema or dictionary changes need step 3. The RIME installer does not overwrite classical `jyutcitzi_*` or replace your `default.custom.yaml` / `squirrel.custom.yaml` wholesale. If `jyut6ping3*.yaml` is missing from the user folder, it copies those tables from Squirrel SharedSupport (needed because johab dicts import Cantonese); a failed Deploy exits non-zero.

To turn on the lab, from the repo root (venv activated):

```bash
PYTHONPATH=font python3 font/lab/server.py
```

Then open http://127.0.0.1:8765/ . Layout edits stay in scratch until you save them; details are in [wiki/build.md](wiki/build.md).

