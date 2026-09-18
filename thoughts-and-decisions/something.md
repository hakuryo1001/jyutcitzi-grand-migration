# How to tread carefully

The aesthetic argument can be set aside. The part that still binds us is this: **a square that draws is not the same thing as a character that travels**. jkwchui is worried about identity, interchange, and what happens when our font or our app is not in the room.

This repo already splits that correctly. Keep treating it as three layers, and do not let them collapse into one.

| Layer | What it is | What it is for |
| --- | --- | --- |
| **Recipe** | IDS (`⿲⿳厶大禾円⿱夫厶`, then one wrap) | The real “character.” Survives without our font. |
| **Picture** | `layout/` SVG, later OpenType / canvas | Makes the recipe look like one CJK square. |
| **Seat** | SPUA-B (`U+100000+`) | A **cache** of frequent pictures, not the generator. |

Tread carefully by never promoting a picture or a seat into the recipe.

## What he is actually worried about

**IRG / Unicode.** They encode a finite list. Each proposed sign needs its own evidence pack. `ccc-[vc]-ccc` plus every radical in `all.json` is a generator, not a list. We will not get codepoints for “all of these.” That is fine if we stop wanting them.

**OpenType.** A font can glue pieces at draw time (ligatures, contextual subs, mark positioning — the `x` + `̐` idea). That can look like one glyph while the file still stores many codepoints. It only works in apps whose shaper understands those features **and** has *our* font. Copy, search, fallback, and “how long is this character?” all see the underlying sequence, not the square.

**Usability of that trick.** Not “it looks ugly.” It means: IME candidate windows, browsers, Word, iMessage, and Android will each fail differently if the stored form is a private trick instead of a documented recipe.

The careful default is already chosen: **IDS in, compositor out, PUA only for a finite cache.** Semanophore attach and runtime rendering are still in [later.md](../wiki/later.md). That is the right order.

## How to tread

**1. Freeze the stored form before you freeze the drawings.**  
Input should emit IDS (or Jyutping that the encoder turns into IDS). Do not emit a new PUA codepoint every time someone types `sdwenfs` + 艹. The font schema (`jyutcitzi_font`) is for classical / productive syllables that already have seats. Free wraps do not get seats.

**2. Treat “renderable” as a product requirement with a fallback, not as “the TTF contains it.”**  
For the infinite set we need *a* compositor everywhere we promise a square: IME candidates, this repo’s glyph viewer, a browser/app path that parses IDS and calls the same `layout/` rules. If the compositor is missing, showing raw IDS is correct. Showing tofu, or a different square from an old PUA font, is not.

**3. Use OpenType as an accelerator, not as the source of truth.**  
jkwchui’s `|` / `_` / `sdw-en-fs` feature plan is the same engine as `layout/`, moved into the font. Do it later, and only if:

- the trigger spelling is exactly the IDS (or a lossless map to it),
- we test HarfBuzz, Core Text, DirectWrite, and the browsers we care about,
- unshaped text still round-trips as the recipe.

Do not invent a second orthography (`厶_大_禾`) unless it compiles 1:1 to IDS. The old middle-dot web encoding is the cautionary tale; do not add another private delimiter language.

**4. Keep the one-wrap cap for engineering, not taste.**  
Sandwiching and stacked semanophores explode IME state, lookup tables, and “what is one block?” rules. `all.json` is a menu of atoms + IDC slots. It is not a promise to nest.

**5. Bound what the shipped font contains.**  
Ship letter atoms, classical duals, and a *named* productive extended set. Generate wraps in the compositor library (`⿰`/`⿱` first; `⿴`–`⿺` are the hard ones — holes and anchors). Growing the `.ttf` toward “every cluster we can type” is how we re-create the PUA collision problem we are migrating off.

**6. Specify the boring text behaviors now**, because that is the real usability risk:

- Copy from a composed square → paste IDS (or Jyutping), never a one-off PUA.
- Search matches the recipe or the romanization, not “the ink.”
- Two parses (`sdw-en-fs` vs `sdw-e-nfs`) stay two candidates; a wrap attaches to one of them, not to both silently.
- Foreign environments: IDS garbage is acceptable; silent wrong glyphs from leftover BMP/SPUA-A fonts are not.

**7. Do not talk about Unicode until the atom set is closed.**  
If we ever go to IRG, take letters (and maybe a frozen classical dual list). Never take “Jyutcitzi + 艹.” PUA is a local display cache, not interchange.

## Practical stance

We are not asking the world to admire the squares. We are asking that **any well-formed recipe draws**, in *our* font and IME stack, without minting a codepoint per drawing.

That is doable. It is also exactly why we should not wait on Unicode, should not prebake the cartesian product, and should not make OpenType the interchange format. Draw with the compositor we already have; input IDS; cache only what we must. OpenType composition is optional sugar once the recipe is stable and the same picture comes out of `layout/` in the IME and on the page.
