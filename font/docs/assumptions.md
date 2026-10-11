# Assumptions

Record every assumption made while building. Disagreements between the fresh encoder and the old oracle are resolved against the ruleset (root README), never against the old code.

## Seats

- Letter block starts at `U+10F000`. Consonants C, finals F, unary mark ⺍, eight tone marks (role T), then a reserved dedicated-joiner seat.
- Live joiner is ZWJ (`JCZ_JOINER` / `U+200D`). The reserved dedicated SPUA-B seat remains a cmap alias only.

## Orthography defaults (section 10 of the architecture memo)

- **A** Remaining-axis: coda always on the right (`kis` → `⿰⿱…`, left-right `paas` → `⿲…`).
- **B** Onset stacks vertical in column templates; no-nucleus `cc` follows the leading letter's IDC.
- **C** Wrap slots derived from `data/semanophores/all.json` (11 slots).
- **D** `kw` / `gw` are whole-slot letters only (entire onset or coda); stacks spell `g`/`k` + `w`.
- **E** Clumsy initials (比, 此, 臼, 乂) tested in the lab; roles never change.
- **F** Tones are johab components (role T): SPUA-B seats, ZWJ-joined after the phonetic letters, composed into a top-right slot. Default digits 1/4 map to `'/`"`; digits 7/8 select ¯/⁼. Suzhou numerals 〡–〦 are not used.
- **G** Vertical writing, bold weight, Gothic style out of scope for v1.

## Differential test log

*(Entries appended when the oracle disagrees.)*
