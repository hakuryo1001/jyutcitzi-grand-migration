# Assumptions

Record every assumption made while building. Disagreements between the fresh encoder and the old oracle are resolved against the ruleset (root README), never against the old code.

## Seats

- Letter block starts at `U+10F000`. Consonants C then finals F then unary mark ⺍, then a reserved dedicated-joiner seat.
- Prototype joiner is `U+200D` (ZWJ), isolated as `JCZ_JOINER`. Dedicated SPUA-B joiner is a build switch if G1 fails.

## Orthography defaults (section 10 of the architecture memo)

- **A** Remaining-axis: coda always on the right (`kis` → `⿰⿱…`, left-right `paas` → `⿲…`).
- **B** Onset stacks vertical in column templates; no-nucleus `cc` follows the leading letter's IDC.
- **C** Wrap slots derived from `data/semanophores/all.json` (11 slots).
- **D** `kw` / `gw` treated as ordinary initials.
- **E** Clumsy initials (比, 此, 臼, 乂) tested in the lab; roles never change.
- **F** Tones are marks, out of scope for v1 composition.
- **G** Vertical writing, bold weight, Gothic style out of scope for v1.

## Differential test log

*(Entries appended when the oracle disagrees.)*
