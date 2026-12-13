# Later work

RIME (johab + IDS) and the transliterate CLI are implemented under [`rime/`](../rime/) and [`transliterate/`](../transliterate/). Items below are still out of scope.

## Document migration

`python -m jczspec.cli migrate` rewrites UTF-8 through [`data/legacy-pua/old-to-new.tsv`](../data/legacy-pua/old-to-new.tsv): `glyph_id` becomes the johab commit, or IDS with `--ids`. The retired `new_cp` seat is not emitted. Ambiguous code points and abandoned letters are left unchanged and reported.

Still open:

- Round-trip tests on external corpora
- Heuristics or an override list for the ambiguous code points the rewriter currently leaves alone

## Input method (phase 2)

- Semanophore attach: one IDC + radical after a phonetic; reject sandwich / double wrap
- Richer productive cluster coverage beyond the regenerated monosyllable / compound tables

## Integrated fonts

Stand-alone johab fonts are the product. Merging into a host CJK font (Japanese model) is parked in [`font/docs/later.md`](../font/docs/later.md) (P1b/G1b, P8/G8).

## Runtime IDS shaper

A browser / app compositor that draws IDS without the johab font remains deferred. Interchange stays IDS; display today is the johab TTF.
