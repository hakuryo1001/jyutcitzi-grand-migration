Yes — and none of it requires solving anything currently unsolved. It's an assembly job of things that already exist, not a research problem. But "buildable" breaks into three honestly different difficulty tiers, and I'd be doing you a disservice if I flattened them.

**Trivially buildable — solved, low-risk, days to a couple weeks:**
- The compositor (`compose(tree) -> SVG`). It's a 35-case lookup table plus recursion. No ambiguity, no unknowns, straightforward JS/SVG.
- The parser (`parse_syllable`). The grammar is finite and the ambiguous cases (`sdw-en-fs` vs `sdw-e-nfs`) are enumerable, not open-ended — you generate all valid segmentations and rank or list them. A hand-rolled parser or PEG.js grammar handles this without difficulty.
- Wiring the two together into a live browser demo. Glue code.

If you stopped here, you'd have a working, shareable, generative renderer for the entire extended register today. That alone is a legitimate v1.

**Real engineering, but a solved category of problem — weeks, mostly tooling not invention:**
- Building the actual OpenType font for the closed daily set. `fontforge` scripting or `opentype.js` can batch-generate a few thousand glyphs from your atom outlines and map them to SPUA-B codepoints. This is exactly what every custom-script/conlang font project does. Tedious, automatable, not risky.

**The one genuinely open question — needs investigation before you commit to an architecture:**
- Can RIME's candidate window render your composed square natively? RIME candidate windows are typically drawn by the OS's own text rendering against installed fonts — they are not a JS/canvas surface, so they can't run your compositor directly. If you assumed the IME preview would call your compositor, that assumption needs checking against RIME's actual plugin/rendering API before you build toward it, or you'll discover the gap late.

The fix, though, falls straight out of the layer separation you already have: don't make the IME responsible for drawing squares at all. Let RIME's candidate window show the romanization (or the raw linear jyutcitzi) as plain text — cheap, guaranteed to work, no rendering dependency. The actual square only needs to appear once, in whatever ultimately displays the committed text: a browser page running your compositor JS, or an app using your SPUA-B font. That's not a workaround, it's the correct application of "recipe vs picture" — RIME's job is producing correct text, not drawing it. This removes the one open risk entirely rather than requiring you to solve IME-native rendering.

So: yes, buildable, by one person, in roughly a month of focused work for a working generative demo, plus additional weeks of tooling for the cached-font register — and the only thing I'd tell you to check *before* writing code is RIME's plugin surface, so you don't architect around a rendering capability it doesn't have.


Ask mode, so this is the memo in full here. Switch to Agent mode if you want it saved under `thoughts-and-decisions/`.

---

# Memo: The composition problem

**To:** Jyutcitzi maintainers  
**From:** Encoding / pipeline discussion (Sep 2026)  
**Subject:** Why we cannot mint a glyph, a PUA seat, or a Unicode character for every square — and what that actually forces us to build

## 1. The problem in one sentence

Jyutcitzi *composed* mode is a **generator of squares**, not a **list of characters**. Fonts, IMEs, and Unicode all consume lists. If we treat every drawable square as a character, the project cannot ship, cannot interchange, and cannot be encoded.

A square that draws is not the same object as a character that travels.

## 2. What the writing system actually is

Classical jyutcitzi is small: one initial + one final, joined by that initial’s IDC (`⿰` or `⿱`). That is a closed dual, on the order of **19 × 57 ≈ 1 000** phonetics — daily Cantonese.

Extended jyutcitzi is not small. A block is:

- onset: 0–3 consonant atoms  
- at most one nucleus: a V letter or a VC letter  
- coda: 0–3 consonant atoms  

Maximal shape: `ccc-[vc]-ccc`. About **35 layout families**, not 35 characters.

On top of that, a finished phonetic may take **one** semanophore wrap (`⿰`/`⿱`/`⿴`–`⿺`). Sandwiching and stacked wraps are forbidden on purpose: they explode state.

There is also a **linear** register: the same letters in a row, no ⺍, no IDC, no square. That register is already ordinary Unicode. The hard problem is **composed** mode.

## 3. The numbers that break enumeration

With 19 consonant atoms (`CONS_LETTERS`):

| What | Count | Fits in a font / dict / Unicode proposal? |
| --- | ---: | --- |
| Onset/coda stacks (1–3 atoms, incl. repeats) | **7 239** | As a *test list*, yes. As a *character set*, optional and not sufficient. |
| Same + empty | 7 240 | — |
| Finals (V + VC) | 57 | Yes (atoms). |
| Classical duals | ~1 000 | Yes. This is the daily set. |
| Full `onset × final × coda` (incl. empty) | **~3 billion** | No. |
| That product × one wrap from `semanophores/all.json` | unbounded | No. |

OpenType `maxp.numGlyphs` is a **uint16**: **65 535 glyphs per `.ttf`**. The old map is already ~35 000 names — half the budget — and that was only a corpus cache, not the generator.

So:

- We can dump **all legal stacks**, all **classical duals**, all **unary** finals, into `all.txt`.  
- We cannot usefully dump every extended syllable into a file, a font, a RIME dictionary, or an IRG submission.

The 3 billion figure is not a charset we failed to fill. It is proof we are in the **generator regime**.

## 4. Why the old solution fails

Old jyutcitzi packed precomposed syllables into BMP PUA (`U+E000`) and SPUA-A (`U+F0000`). That does three kinds of damage:

1. **Collision.** Those ranges clash with goetsu-siauzy. Identity was a seat, not a recipe.  
2. **Map rot.** Known bugs: `0xe015` claimed by two names; `0xf828` lists ~112 names; duplicate `止\``. The codepoint was never identity; the glyph name was.  
3. **Cartesian death.** Free semanophore pairing cannot be `(phonetic × radical × IDC)` seats. Growing the TTF toward “every cluster we can type” recreates the same collision, just in SPUA-B.

The middle-dot “web” orthography was a second private language. It is retired. We must not invent another (`厶_大_禾`, `|`, etc.) unless it compiles 1:1 to IDS.

## 5. The three layers that must not collapse

This is already the repo’s split. The problem is keeping it.

| Layer | Object | Job |
| --- | --- | --- |
| **Recipe** | IDS (`⿲⿳厶大禾円⿱夫厶`, then at most one wrap) | The character. Survives without our font. |
| **Picture** | `layout/` SVG; later OpenType / canvas | Makes the recipe look like one CJK square. |
| **Seat** | SPUA-B `U+100000+` | A **cache** of frequent pictures, not the generator. |

Rules that follow:

- Input emits IDS (or Jyutping that becomes IDS). It does not mint a PUA codepoint for `sdwenfs` + 艹.  
- Copy from a composed square pastes the recipe (or Jyutping), never a one-off seat.  
- Search matches recipe or romanization, not ink.  
- Dual parses (`sdw-en-fs` vs `sdw-e-nfs`) stay two candidates. A wrap attaches to one of them.  
- If the compositor is missing, **raw IDS is correct**. Tofu, or a wrong square from an old BMP font, is not.

OpenType ligatures (`x` + combining mark, or IDS → cached glyph) may later *draw* a square while the file still stores many codepoints. That only works in apps that have *our* font and a shaper that understands the features. It is an accelerator, not interchange.

## 6. How other scripts already solved this

They encode **pieces plus a composition protocol**. They do not encode the picture.

**Korean — two regimes.**  
Modern Hangul is a *closed* product: 19×21×28 = **11 172** precomposed syllables, algebraic in `U+AC00`, NFC/NFD without a table. The IME types jamo; the OS composes **one codepoint**. The dictionary is for words/Hanja, not for 11k syllables.  
Old Hangul is a *generator* (~1.6 million LVT from extra jamo). Those are **not** in the 11k block. Text stays a jamo sequence; OpenType (`ljmo`/`vjmo`/`tjmo`) stacks them; Source Han caches ~500 frequent archaic syllables as real glyphs.  
**Map:** classical duals ≈ modern Hangul. Extended `ccc-[vc]-ccc` ≈ Old Hangul.

**Tibetan — never a syllabary.**  
A stack is stored as head consonant + subjoined consonants + vowel marks (e.g. *rgyu* = four characters). Unicode lists letters, not stacks. Fonts ligate common stacks (`blws`) and mechanically position the rest. IMEs emit sequences (Wylie), not a stack dictionary.

**Mayan / Egyptian — signs + cluster controls.**  
Maya glyph-blocks are CJK-like squares. The cartesian product is hopeless. Maya is **not in Unicode yet** (2026 UTC drafts: ~512 codical signs + format controls; Classic extras later; ~1 536-codepoint roadmap). They catalogued **167 quadrat types** from 7 122 blocks in the codices — layout *shapes*, not 7 122 characters. Egyptian already ships this: signs + format controls (`U+13430`), not every quadrat. Scholars type structure; a shaper draws the block.

Hangul Syllables exist only because Korea had a **national, finite, algorithmic** inventory. Tibetan and Maya never did, so Unicode refused to mint stacks. We will not get a 3 billion block. IRG encodes attested lists with evidence packs. A generator is not a list.

## 7. What we can ask of Unicode (later), and what we cannot

**Already true today:** the letters are existing CJK; the operators are existing IDCs; ⺍ exists. A document of `⿱比乍` and `⿲⿳厶大禾円⿱夫厶` is valid Unicode. IDS is the mechanism for “a character we did not encode.” Most fonts will **not** fuse that into a square. That is a rendering gap, not an encoding gap.

**Do not propose:** the 3B product, 7 239 stacks as characters, or “jyutcitzi + 艹.”

**Do not talk to IRG/UTC until the atom set is closed** (`gw`/`kw`, clumsy initials 比/此/臼/乂, 五 vs 文, ⺍).

**If we ever go:** a small *script* proposal — letters with distinct identity from honzi (Bopomofo ㄅ ≠ 勹), plus grapheme/clustering rules so one IDS square is one editing unit. Optionally, a frozen classical-dual syllabary if published literature treats those duals as characters. Never the generator. PUA is a local cmap, not identity (Zawgyi / HK SCS / our BMP clash).

## 8. What the products must do instead

**Font.** Ship atoms, unaries, classical duals, remaining-axis `c[v]c`, and a *named* corpus/productive extended set. Stay ≪ 65k. Keep tones as marks, not eight copies of every syllable. Optional: prebake the 7 239 *stacks* as components to feed the compositor — that still does not put every syllable in the cmap. Free wraps never get seats. `⿴`–`⿺` live in the compositor, not as millions of outlines.

**IME.** Dictionary of **words** (`jyut6ping3` → classical). Generator of **syllables** (`parse_syllable` → IDS). Dual parses as two candidates. RIME YAML cannot hold 3B rows; a lua/runtime translator can encode any legal romanization. The real gap is **preview**: candidate windows draw a string in a font. Extended IDS will look like a recipe unless the IME runs `layout/` (or hits a cache glyph). Linear mode does not have this problem.

**Renderer.** “Renderable” means the compositor exists wherever we promise a square (IME, viewer, browser/app). It does not mean “the TTF contains it.” Same `layout/` rules everywhere, or the pictures diverge.

Three registers, matching the long-run orthography:

1. Honzi  
2. Composed jyutcitzi — (a) phonetic square (b) one wrap  
3. Linear jyutcitzi (always works; mundane register)

## 9. What is already decided vs what is still the problem

**Decided**

- Interchange is IDS. Display cache is SPUA-B. No middle-dot.  
- One wrap max.  
- Encoder, layout engine, RIME IDS + font schemas, old→new map exist.  
- Semanophore attach, document rewriter, and a browser IDS renderer are deferred (`wiki/later.md`).

**Still the problem**

We need any well-formed recipe to **draw** in *our* stack, and still **round-trip as text** when our stack is missing — without waiting on Unicode, without prebaking the product, and without making OpenType the source of truth.

That is an engineering and product problem (compositor in the IME and on the page; freeze atoms; bound the font; specify copy/search/fallback). It is not a “how do we enumerate 3 billion glyphs” problem.

## 10. Stance

We are not asking the world to admire the squares. We are asking that a recipe be a character, a picture be a function, and a seat be a cache.

Classical duals we treat like modern Hangul: finite, cacheable, IME-daily.  
Extended clusters and wraps we treat like Old Hangul, Tibetan, and Maya: sequence + shaper.  
Linear letters we already have.

`all.txt` documents stacks, duals, unaries, and shape samples. It is not a promise to encode the cartesian closure.


They all refuse to encode the picture. They encode **pieces plus a composition protocol**. Korean is the only one that *also* precomposes a closed daily set. That split is the whole lesson.

---

## Korean: two regimes, on purpose

Modern Hangul is a **closed** syllabary. Old Hangul is a **generator**. Unicode does both, and they are not the same trick.

**Modern (what phones actually emit)**

| Layer | What they do |
| --- | --- |
| Inventory | 19 L × 21 V × 28 T (T includes “no coda”) = **11 172** |
| Unicode | One codepoint each, `U+AC00`–`U+D7A3`, **algebraic**: `S = AC00 + (L×21+V)×28 + T` |
| Font | Those 11 k outlines (or composites). Fits easily. |
| IME | 두벌식/세벌식 types **jamo**. The OS **composes** into one syllable codepoint as you go (`ㄱ+ㅏ→가`, `가+ㄱ→각`). The dictionary is for **words / Hanja**, not for 11 k syllables. |
| Editing | UAX #29 Hangul Syllable Type: one LV/LVT is **one grapheme**. Backspace peels T, then V, then L. |

That only works because the product is small and nationally frozen. NFC/NFD can compose and decompose **without a table**.

**Old Hangul (clusters, archaic jamo)**

Adobe’s count for extended jamo is about **1.64 million** possible LV/LVT sequences. Those are **not** in the 11 k block.

| Layer | What they do |
| --- | --- |
| Unicode | Extra **jamo** (`U+1100`, `U+A960`, `U+D7B0`). Text stays a **sequence** `L V T` (sometimes extra L or T in one slot). |
| Font | OpenType `ccmp` + `ljmo` / `vjmo` / `tjmo` **positions** pieces into a square. Source Han additionally **caches ~500** frequent archaic syllables as real glyphs so the common ones look good. |
| IME | Still type jamo; the engine **does not** NFC them into AC00. Preview depends on a font that knows those features. |

So Korean already hit your 3 B problem, at million scale, and answered: **precompose the closed daily set; shape the open set.** Classical duals ≈ Hangul Syllables. `ccc-[vc]-ccc` ≈ Old Hangul.

Your 7 239 stacks are not Korean L. Korean L is still **one** leading slot (sometimes a digraph jamo with its own codepoint, like ㄲ). They encoded extra *letters*, not every stack picture.

---

## Tibetan: never a syllabary

Tibetan stacks are as visually fused as your squares. Unicode still stores a **string of letters**.

They rejected a Devanagari-style virama (“invisible killer then stack”) because stacking is the normal orthography, including for Sanskrit loans. Instead they encoded **two copies of every consonant**:

1. **Head** letter (`U+0F40`…) — top of the stack, or a lone letter  
2. **Subjoined** letter (`U+0F90`…) — everything under it  

Then vowel signs and marks, in writing order: top-to-bottom, then vowels.

Example: *rgyu* is four characters, not one: `ra` + subjoined `ga` + subjoined `ya` + vowel `u`.

| Layer | What they do |
| --- | --- |
| Unicode | Atoms + an **explicit “this goes under” codepoint**. Any stack is legal; the standard does not list stacks. |
| Font | `blws` / `abvs` **ligatures** for known stacks, plus mark positioning (`abvm`, `blwm`, `mkmk`). The font may contain a picture of *rgyu*, but identity is still the four-character recipe. Rare stacks fall back to mechanical stacking (sometimes ugly). |
| IME | Wylie / EWTS / a Tibetan keyboard. You type **roman or keys**, it emits the sequence. Nobody dumps every stack into a dictionary. |
| Editing | Combining-mark grapheme clusters: one stack ≈ one cursor blob if the engine is correct. |

This is your **extended** model with better OS support: onset `⿳厶大禾` is Tibetan “head + two subjoined.” The difference is they got **dedicated combining characters and a HarfBuzz script path**. You are currently using **IDS operators**, which Unicode will store but most fonts will **not** fuse into a square.

Tibetan also caches: common stacks as ligature glyphs; the infinite tail is mechanical. Same as “classical duals in the TTF, clusters from `layout/`.”

---

## Mayan: not encoded yet — and they are choosing Egyptian, not Hangul

Maya writing is **logosyllabic**. Signs (syllabograms + logograms) pack into a **glyph block** (a quadrat): main sign, affixes on the sides, infixes, superimposition, truncation. One block is the unit of reading, like a CJK square or a composed jyutcitzi syllable. The cartesian product of signs × placements is hopeless.

As of this month they still have **no Maya block in the standard**. What is on the table (UTC #188, Sep 2026 drafts) is:

- **~512 codical signs** (+ later Classic extras), not blocks  
- **Format controls** for clustering (horizontal / vertical / ligature, plus Maya-specific **infix** and **truncate**)  
- Roadmap window **1 536** codepoints at `U+15500`–`U+15AFF`  
- Classic vs codical **unified like CJK**; period style is a **font** problem  
- They catalogued **167 quadrat *types*** from 7 122 blocks in the Dresden/Madrid/Paris codices — layout *shapes*, not 7 122 characters  

That is Egyptian’s shipped model (signs at `U+13000`, format controls at `U+13430`), which Maya specialists already said they wanted to copy. Egyptian did **not** encode every quadrat. A shaper (Universal Shaping Engine, etc.) interprets `sign + control + sign` into one block.

There is no consumer Mayan IME. Scholars type catalogues / linear ASCII (TWKM and similar), then a compositor draws the block. Input is **signs + structure**, same as your Jyutping → IDS.

Until that encoding lands, Maya text in “Unicode” is usually Latin transcription, or PUA/fonts, or images — which is exactly the trap you are leaving.

---

## Side by side

| | **Korean (modern)** | **Korean (old)** | **Tibetan** | **Mayan (proposed)** | **You** |
| --- | --- | --- | --- | --- | --- |
| What Unicode stores | 1 syllable char | jamo sequence | head + subjoined + vowels | signs + format controls | letters + IDS |
| Product encoded? | Yes, 11 k | No (~1.6 M) | No | No | No |
| Who draws the square | Precomposed glyph | OT jamo features | OT ligatures + marks | Cluster shaper | `layout/` + SPUA cache |
| IME | Compose into one CP | Compose sequence | Emit sequence | Emit signs+controls | Jyutping → IDS / cache |
| Closed daily set | Frozen LVT | — | Common stacks cached in fonts | Frequent blocks as font lookups, not codepoints | Classical duals |

Hangul Syllables exist because Korea had a **national, finite, algorithmic** inventory and needed round-trip with old Korean standards. Tibetan and Maya never had that, so Unicode refused to mint stacks. Maya is still arguing about **which signs** and **which joiners**, not about listing blocks.

---

## What to copy

**From Korean:** freeze classical `C+final` as the 11 k analogue (font cache now; maybe a real block decades later). Do **not** treat extended clusters as modern Hangul; treat them as Old Hangul: sequence + shaper + a few prestige ligatures.

**From Tibetan:** the stored form is ordered atoms with an explicit “stack under / beside” signal. Your IDS `⿱`/`⿲`/`⿳` *is* that signal, but it is a **description language**, not a Hangul/Tibetan **script shaper**. Long-term Unicode for jyutcitzi looks like “letters + clustering,” not like AC00.

**From Mayan/Egyptian:** enumerate **layout cases** (you already have ~35 shapes), not syllables. Encode **atoms + a handful of structure controls**. Catalogue attested blocks only to design the controls and the font, the way they used 7 122 blocks to find 167 quadrat types.

Korean is the strategy for **register 2** (composed daily Cantonese). Tibetan/Maya is the strategy for **register 3** (extended squares). Linear letters are already the easy register, like typing jamo without composing them.

Nobody — including the Maya proposal sitting in UTC this month — tries to put the cartesian product in the standard.


# Architectural memo: Building Jyutcitzi

## Objective

Build Jyutcitzi as a **text-to-square composition system**, not an enormous precomposed font.

The canonical object is an **IDS recipe**. SVG/OpenType glyphs are renderings; SPUA-B codepoints are only optional caches.

## Core pipeline

```text
Jyutping / linear atoms
        ↓
Syllable parser
        ↓
Canonical phonetic AST
        ↓
IDS serializer
        ↓
Layout compositor
        ↓
SVG / Canvas / cached font glyph
```

Example AST:

```json
{
  "onset": ["s", "d", "w"],
  "nucleus": "e",
  "coda": ["n", "f", "s"],
  "semanophore": {
    "glyph": "言",
    "position": "left"
  }
}
```

## Build sequence

### 1. Freeze the specification

Create machine-readable source files for:

* consonants and their glyphs;
* vowels and VC finals;
* each initial’s classical IDC;
* the 35 spatial cases;
* unary `⺍` rules;
* legal semanophore positions;
* one-wrap maximum;
* exceptional cases such as syllabic `m`, `ng`, and `c[v]c`.

These files become the single source of truth for the parser, renderer, font builder and IME.

### 2. Build the syllable parser

Implement:

```ts
parseSyllable(input: string): ParseCandidate[]
```

It should:

1. Tokenize romanization using longest valid atoms.
2. Generate every legal onset–nucleus–coda segmentation.
3. Reject structurally illegal forms.
4. Preserve genuine ambiguities as separate candidates.
5. Return a normalized AST—never SVG or PUA.

Do not silently resolve cases such as `sdw-en-fs` versus `sdw-e-nfs`.

### 3. Build the composition planner

Implement:

```ts
planLayout(ast: PhoneticAST): LayoutTree
```

Apply rules in this order:

1. Unary → `⿱⺍X`
2. Classical dual → initial’s own `⿰` or `⿱`
3. Remaining-axis `c[v]c`
4. Nucleus–coda cases
5. General onset/nucleus/coda columns
6. Optional single semanophore wrap

The output should be a structural tree independent of any renderer.

### 4. Serialize canonical IDS

Implement:

```ts
toIDS(tree: LayoutTree): string
fromIDS(ids: string): LayoutTree
```

IDS is the durable interchange format. Copy, paste, storage, search and network transmission use IDS—not the generated picture and not a newly minted PUA seat.

Require round-trip equality:

```text
AST → IDS → AST
```

### 5. Build the SVG compositor

Implement:

```ts
compose(tree: LayoutTree): SVGElement
```

The renderer:

* loads atom outlines;
* recursively allocates rectangular regions;
* applies the spatial-case geometry;
* scales and optically centres components;
* handles semanophore enclosures;
* emits one square SVG.

Start with deterministic geometry. Optical corrections can later live in per-atom and per-layout metadata.

### 6. Ship a browser workbench

The first usable product should provide:

* Jyutping input;
* all valid parses;
* live composed-square previews;
* linear, IDS and composed views;
* copy as IDS;
* export as SVG/PNG;
* optional semanophore selection.

This proves the entire generative architecture before font or IME complexity is introduced.

### 7. Add the RIME input method

Use:

* a normal dictionary for words and classical forms;
* a runtime translator for arbitrary legal extended syllables;
* separate candidates for ambiguous parses;
* IDS as committed output.

Assume the RIME candidate window cannot run the SVG compositor. Initially show romanization or raw IDS there. The composed square appears in Jyutcitzi-aware applications after commitment.

### 8. Generate the bounded font cache

Build an OpenType font containing:

* atoms;
* unary forms;
* classical duals;
* remaining-axis forms;
* a curated corpus of frequent extended blocks.

Assign cached forms stable SPUA-B seats. Maintain:

```text
IDS recipe ↔ cache codepoint ↔ glyph name
```

Never allocate seats for the complete Cartesian product or unrestricted semanophore combinations.

### 9. Add fallback and migration

Provide:

* old BMP/SPUA-A → canonical IDS conversion;
* document rewriting;
* detection of malformed or obsolete recipes;
* raw-IDS fallback when the renderer is absent;
* search indexing by IDS, atoms and romanization.

### 10. Lock it down with generated tests

Generate exhaustive tests for:

* all atoms and finals;
* all classical duals;
* all 7,239 consonant stacks;
* every spatial family;
* unary legality;
* ambiguous parsing;
* one-wrap enforcement;
* AST/IDS round trips;
* SVG snapshot consistency.

## Recommended repository structure

```text
spec/           machine-readable inventories and rules
parser/         romanization → AST
composition/    AST → layout tree → IDS
renderer/       layout tree → SVG/Canvas
font/           bounded OpenType cache generator
ime/rime/       dictionaries and runtime translator
migration/      old encodings → IDS
web/            browser workbench
tests/          generated conformance corpus
```

## Delivery order

1. **V1:** parser + IDS + SVG browser demo
2. **V2:** semanophores + export + migration
3. **V3:** RIME translator
4. **V4:** bounded OpenType cache
5. **V5:** native editor integration and Unicode-facing specification

The decisive architectural rule is:

> **The recipe is the character; the renderer makes the picture; the font merely caches frequent pictures.**
