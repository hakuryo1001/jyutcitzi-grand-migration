# Assumptions

Record every assumption made while building. Disagreements between the fresh encoder and the old oracle are resolved against the ruleset (root README), never against the old code.

## Seats

- The private-use map is `spec/encoding.json` (edition 3). Specials occupy `U+10F200`–`U+10F3FF` and do not override ordinary Unicode hanzi. `U+10F200`–`U+10F203` are reserved for 蟹, 蝦, 啲, and 豸+龍右, and those seats currently carry no glyphs.
- Letter block is `U+10F000`–`U+10F0FF`. Codepoints are frozen in `spec/letters.json`: consonants, finals, unary mark ⺍, legacy tone aliases, then the live joiner at `U+10F056`. New letters append after the joiner and are never renumbered.
- Closed-set syllable seats occupy `U+10B000`–`U+10DFFF` (see `spec/seat_indexes.json`). Ext-B mirrors occupy `U+100000`–`U+10A6DF` and do not overlap that block.
- Live IME / `to_johab` joiner is `U+10F056`. `U+200D` remains a cmap alias onto `jcz.J` (old text; johab-primary tests).

## Orthography defaults (section 10 of the architecture memo)

- **A** Remaining-axis: coda always on the right (`kis` → `⿰⿱…`, left-right `paas` → `⿲…`).
- **B** Onset stacks vertical in column templates; no-nucleus `cc` follows the leading letter's IDC.
- **C** Wrap slots derived from `data/semanophores/all.json` (11 slots).
- **D** `kw` / `gw` are whole-slot letters only (entire onset or coda); stacks spell `g`/`k` + `w`.
- **E** Clumsy initials (比, 此, 臼, 乂) tested in the lab; roles never change.
- **F** Tones are combining marks (Mn): U+0315 / U+0301 / U+0300 / U+0308 / U+030B / U+3099 / U+0304 / U+030E, plus extra circumflex U+0302 and caron U+030C. Appended after the phonetic with no joiner. The phonetic shrinks into a FIT box; the mark sits in a disjoint TONE box. Legacy SPUA tone seats remain cmap aliases. Jyutping digits 1–8 stay unchanged.
- **G** Vertical writing, bold weight, Gothic style out of scope for v1.

## Differential test log

*(Entries appended when the oracle disagrees.)*
