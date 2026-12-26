# Encoding

## Classical jyutcitzi

Classical syllables are **duals**: one initial letter + one final letter.

Initials carry a preferred composition operator (left-right or top-bottom IDC) used when stacking with a final. See [inventory.md](inventory.md).

Short `/a/` is **下**; `/aa/` remains **乍**.

## Extended jyutcitzi

Foreign / loanword phonology needs consonant clusters. Finals split into:

- **V glyphs** — pure vowel nuclei (e.g. `aa` 乍, `a` 下, `e` 旡, `i` 子)
- **VC glyphs** — vowel+ending nuclei that stay **one** atom (e.g. `aam` 彡, `en` 円, `im` 欠)

Rules:

1. A block admits **only one** final glyph. A vowel after a previous vowel starts a **new** block.
2. Onset and coda may each stack up to **three** consonant letters. **`gw` / `kw`** (古 / 夸) count as whole-slot letters only — never as stack atoms — so `sgw` is 厶丩禾, not 厶古.
3. Maximal shape: `ccc-[vc]-ccc` (or `ccc-[v]-ccc`).
4. Where both `ccc-[vc]-cc` and `ccc-[v]-ccc` parse, **both are valid**.

Example — English *strengths* → `sdwenfs`:

| Parse | Columns | Letters |
| --- | --- | --- |
| `sdw-en-fs` | onset / VC / coda | 厶大禾 / 円 / 夫厶 |
| `sdw-e-nfs` | onset / V / coda | 厶大禾 / 旡 / 乃夫厶 |

## Surfaces

| Surface | Mode | Form for `baa1` |
| --- | --- | --- |
| IDS (interchange) | `ids` | IDC sequence for 比+乍, plus Unicode tone mark |
| Johab decomposed | `johab` spelling | SPUA-B(比) + dedicated joiner + SPUA-B(乍) + Mn(tone 1) |
| Johab IME commit | `johab` spelling | Closed-set: algebraic seat (`U+10B000+`, `to_johab_commit`) + Mn(tone). An unseated syllable is the first letter, one continuation selector per later letter, then the tone, then the radical pair when there is one. The joiner spelling and the display mirror (`亻` → `U+F73E6`) still shape when they are already in the text. `U+200D` remains a cmap alias. Seats expand under `ccmp`/`liga`/`rlig` then the same wrap chains — see [rime.md](rime.md) |
| Linear letters | (bare) | Hanzi letters + Mn tone (no joiner, no `⺍`) |

Decomposed johab is interchange (export, search, tokenizer input). Closed-set seats are a local alias under `compose` / `decompose` ([`spec/seat_indexes.json`](../spec/seat_indexes.json)); copy out of our web surface yields the decomposed form. Extended and wrapped squares are never seated.

Live tones are eight combining marks (Mn), not ASCII `'` / `"` and not SPUA tone seats. Digits 1–8 map to U+0315, U+0301, U+0300, U+0308, U+030B, U+3099, U+0304, U+030E. Suzhou numerals 〡–〦 are not used.

**Do not** use the legacy middle-dot “web” orthography.

## Composed IDS

| Structure | IDS pattern | Notes |
| --- | --- | --- |
| Unary `[v]` / `[vc]` / `[c]` | unary mark over letter | always top-bottom; length-1 composed only |
| Classical C+V / C+[vc] | onset’s preferred IDC | |
| `c[v]c` remaining-axis | tb: nest dual then `⿰` with coda; lr: three equal columns `⿲` | **only** one onset + **V** nucleus + one coda letter |
| `[v]c` / `[vc]c` | always left-right | nucleus then coda; no unary mark |
| `cc` / `ccc` | leading IDC / three-stack | |
| Cluster + nucleus (+ coda) | onset ≥ `cc`: columns; lone onset keeps its IDC with the nucleus, coda stack on the right | tb → `⿰(⿱c v, coda…)`; lr → `⿲ c v coda…` |

A lone onset always keeps its own IDC with the nucleus; only an onset cluster, or an lr initial, uses equal columns. Remaining-axis examples: `kis` → `⿰⿱臼子厶`; `paas` → `⿲并乍厶`.

Encoder: [`jczspec`](../jczspec/) (`parse_syllable`, `to_ids`, `to_johab`).

## Semanophores

A finished phonetic may take **one** radical. The committed text names that radical and nothing else. Which slot it sits in, and whether it is thin, medium, or thick, are the radical's current rule in [`data/semanophores/all.json`](../data/semanophores/all.json). The writing-system statement is [writing.md](writing.md). An initial's axis is the `idc` field of [`spec/letters.json`](../spec/letters.json): 比 is top–bottom, 并 is left–right. Unary stays ⺍ on top, nucleus-plus-coda stays side by side, consonant stacks stay vertical, and a remaining-axis coda stays the right column.

**Contract.**

- **Add.** Append the radical to `all.json` with one slot and one thickness. It takes the next spill mirror only when its formula address is reserved or its Unicode block has no formula row.
- **Move.** Change its slot or thickness in `all.json`. The next font and the next dictionaries use that placement. A radical may not occupy two slots at once: `check_semanophores` reports a cross-slot duplicate.
- **Delete.** Remove it from `all.json`. The input method stops offering it and the next font stops drawing it. Culls kept for the record live in [`data/semanophores/rejected.json`](../data/semanophores/rejected.json) and are not drawn. A radical whose NFKC form is a different character is not admitted.

Changing an existing initial's axis is an edition break. Moving a radical's slot or thickness is an inventory edit, then a rebuild. A face may still change the numeric split of a thickness class in its own `designed.json`.

**Display vs canonical.** The IME commits a display mirror so PingFang (and any other CJK face) cannot steal the radical and split the GSUB run. The allocation is [`spec/encoding.json`](../spec/encoding.json) (edition 3). `mirror = base + (cp − block_start)` for the formula rows in that file: unified, Ext-A, the radicals supplement, Kangxi, compatibility, CJK symbols, and Ext-B. `亻` (`U+4EBB`) is `U+F73E6`. Ext-B mirrors occupy `U+100000`–`U+10A6DF`. A formula address that lands in a reserved span (legacy `U+F0000`–`U+F732A`, seats `U+10B000`–`U+10DFFF`, letters `U+10F000`–`U+10F0FF`, controls `U+10F100`–`U+10F1FF`, specials `U+10F200`–`U+10F3FF`) is not used. Radicals from a block with no formula row take the next codepoint in the spill pool at `U+10E000`–`U+10EFFF` ([`spec/mirror_spill.json`](../spec/mirror_spill.json)). The pool is append-only. `encode_semanophore` refuses a radical with no mirror rather than committing the raw hanzi.

**Letters and seats.** Letter codepoints and each initial's `idc` are frozen in [`spec/letters.json`](../spec/letters.json). The live joiner is `U+10F056`; new letters append after it, inside `U+10F000`–`U+10F0FF`, and nothing is renumbered. Closed-set seats start at `U+10B000`. `U+10F100`–`U+10F1FF` is reserved for a future word-scope and compound-semanophore grammar and is not emitted. `U+10F200`–`U+10F3FF` holds specially designed characters and never overrides ordinary hanzi. `U+10F200`–`U+10F203` are reserved and currently unmapped. Live tones are the eight Cantonese marks plus circumflex `U+0302` and caron `U+030C`. The x-ladder only grows at the end. A slot is not chosen by a variation selector.

A square that should delete as one character is one base plus only extending characters. A closed phonetic is a seat. An unseated phonetic is the first letter and one continuation selector per later letter ([`spec/letter_continuations.json`](../spec/letter_continuations.json), `U+E0102`–`U+E014F`). The tone follows those selectors. A radical is two more selectors from the same block ([`spec/radical_selectors.json`](../spec/radical_selectors.json)). The index is append-only, one pair per radical, and it does not record the slot or the thickness. `U+E0100` and `U+E0101` start radical pairs and are not letter marks. The low selector of a pair reuses code points that are also letter marks, so the font's pair rule has to replace each selector with exactly one glyph; a one-to-two replacement leaves the second selector to be drawn as a letter. The font rewrites the pair into the joiner plus the radical glyph, then the existing wrap rules run. A selector left on its own draws nothing. Text that still uses the joiner and the display mirror keeps shaping, and Backspace still deletes that mirror first. Attaching the radical pair only to the last letter of an unpacked cluster does the same: one Backspace takes the last letter and the radical and leaves the joiner.

**IDS.** `to_ids` writes the structure character from the frozen rules. `import_ids` strips those characters. The same IDS string imports to the same text because the rules do not depend on which face draws it.

**Fallback face.** With Sans, Serif, and PMingLiU all installed, CoreText may pick more than one johab face for a line of mirrors. A document set in `Jyutcitzi Johab Sans` still shapes from that file. Serif and PMingLiU borrow Source Han Sans outlines for radicals their own hosts lack. A radical no shipping face can draw stays in [`data/semanophores/experimental.json`](../data/semanophores/experimental.json) and is not committed.
