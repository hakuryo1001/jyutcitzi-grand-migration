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
| Johab IME commit | `johab` spelling | Closed-set: algebraic seat (`U+10B000+`, `to_johab_commit`) + Mn(tone). Open clusters: SPUA-B letters + dedicated SPUA joiner (`U+10F056`) + Mn. A wrap appends that joiner and the **display** radical (block-offset mirror, `亻` → `U+F73E6`). `U+200D` remains a cmap alias. Seats expand under `ccmp`/`liga`/`rlig` then the same wrap chains — see [rime.md](rime.md) |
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

A finished phonetic may take **one** radical. The committed text names that radical and nothing else. Which slot it sits in, and whether it is thin, medium, or thick, live in [`data/semanophores/all.json`](../data/semanophores/all.json) and are read when the font is built.

**Contract.**

- **Add.** Append the radical to `all.json`. It takes the next spill mirror only when its formula address is reserved or its Unicode block has no formula row.
- **Delete.** Remove it from `all.json`. [`spec/semanophore_ledger.json`](../spec/semanophore_ledger.json) marks it `retired`. The input method stops offering it. Every face keeps drawing it. A retired radical with no recorded thickness joins a thickness that slot already draws. A slot the published ladder does not offer is drawn in the nearest published slot (`s-left-parentheses` as `s-left`, `s-cup` as `s-bottom`). Edition 1 is the shipping inventory at that cut. Drafts removed before edition 1 are listed in [`data/semanophores/rejected.json`](../data/semanophores/rejected.json) under `pre_v1` and are not drawn. A radical whose NFKC form is a different character is not admitted.
- **Replace.** Set `superseded_by` on the ledger row. The old mirror draws the replacement's outline, and a migration tool may rewrite old text.
- **Move or reclass.** Edit the slot or the thickness in `all.json`. Documents already written keep the same bytes and redraw in the new place under the new font.

Two costs are accepted. An old document redraws with the current table; the old look is recoverable by rebuilding the font recorded in that build's `all.json` hash and git commit. Every face carries every radical retired after version 1. Pre-v1 culls are not carried.

**Display vs canonical.** The IME commits a display mirror so PingFang (and any other CJK face) cannot steal the radical and split the GSUB run. The allocation is [`spec/encoding.json`](../spec/encoding.json) (edition 1). `mirror = base + (cp − block_start)` for the formula rows in that file: unified, Ext-A, the radicals supplement, Kangxi, compatibility, CJK symbols, and Ext-B. `亻` (`U+4EBB`) is `U+F73E6`. Ext-B mirrors occupy `U+100000`–`U+10A6DF`. A formula address that lands in a reserved span (legacy `U+F0000`–`U+F732A`, seats `U+10B000`–`U+10DFFF`, letters `U+10F000`–`U+10F0FF`, controls `U+10F100`–`U+10F1FF`) is not used. Radicals from a block with no formula row take the next codepoint in the spill pool at `U+10E000`–`U+10EFFF` ([`spec/mirror_spill.json`](../spec/mirror_spill.json)). The pool is append-only. `encode_semanophore` refuses a radical with no mirror rather than committing the raw hanzi.

**Letters and seats.** Letter codepoints are frozen in [`spec/letters.json`](../spec/letters.json). The live joiner is `U+10F056`; new letters append after it, inside `U+10F000`–`U+10F0FF`, and nothing is renumbered. Closed-set seats start at `U+10B000`. `U+10F100`–`U+10F1FF` is reserved for a future word-scope and compound-semanophore grammar and is not emitted. The x-ladder only grows at the end.

**Pins.** VS1–VS9 (`U+FE00`–`U+FE08`) are reserved, one per published slot, in `x`-ladder order. Nothing emits them: not the IME, not `to_johab`, and not IDS import. The font maps a mirror plus any reserved pin to the bare radical, so a stray selector still draws one square. Later slot families take VS10–VS14 and then `U+E0100`. VS15 and VS16 (`U+FE0E` / `U+FE0F`) are text and emoji presentation selectors and are never pins. `to_canonical` strips pins. Honouring a pin, or baking one font's placements into pins, is a later font change. The font's version string records the `all.json` hash that would be baked.

**IDS.** `to_ids` writes the structure character from the current table. That is a snapshot of placement, not the identity. `import_ids` always strips structure characters, so the same IDS string imports to the same text in every version.

**Fallback face.** With Sans, Serif, and PMingLiU all installed, CoreText may pick more than one johab face for a line of mirrors. A document set in `Jyutcitzi Johab Sans` still shapes from that file. Serif and PMingLiU borrow Source Han Sans outlines for radicals their own hosts lack. A radical no shipping face can draw stays in [`data/semanophores/experimental.json`](../data/semanophores/experimental.json) and is not committed.
