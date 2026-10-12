# Spec defects and defaults

From architecture memo section 10. Applied in jczspec / slots.

| ID | Issue | Default |
| --- | --- | --- |
| A | Remaining-axis vs leftover-axis | Follow examples: coda always right (`kis` → `⿰⿱…`, `paas` → `⿲…`). Lab E6 renders alternative. |
| B | cc leading IDC vs vertical stacks | Stacks vertical in column templates; no-nucleus `cc` follows leading letter IDC. |
| C | Wrap slot count | Derived from `data/semanophores/all.json`: **11** slots. |
| D | kw / gw | Whole-slot only (古, 夸): entire onset or coda; not stack atoms. |
| E | Clumsy initials 比 此 臼 乂 | Roles unchanged; art may change in lab. |
| F | Tones | Combining marks (Mn) after phonetic; carrier-last (`T.mk.full` adv 1000); GDEF+no-op GPOS; FIT/TONE from `rules.json`. Legacy SPUA tone seats are cmap aliases. Placement asserted by `test_geometry.py`. No Suzhou numerals. |
| G | Vertical / bold / Gothic | Out of scope for v1. |
