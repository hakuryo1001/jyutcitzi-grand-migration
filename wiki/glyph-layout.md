# Glyph layout

## Geometry

Composed phonetics follow the spatial cases in the ruleset / [encoding.md](encoding.md):

| Case | Layout |
| --- | --- |
| Classical dual | 50/50 `⿰` or `⿱` per onset initial |
| Unary | `⿱` head (𭕄 picture for IDS ⺍) over the letter |
| `c[v]c` | **remaining-axis** (`compose_remaining_axis`): classical dual by onset IDC, then always `⿰` with coda (`kis` → `⿰⿱…`; `paas` → `⿰⿰…`) |
| `[v]c` | always horizontal `⿰` |
| `cc` / `ccc` | leading IDC / vertical stack |
| Cluster + nucleus (+ coda) | equal-width columns (`⿲`) with vertical stacks on the sides |

Classical C+V uses the **onset** initial’s preferred `⿰` or `⿱` (see [inventory.md](inventory.md)).

Zero-onset **`[v]-c` / `[vc]-c`** always use **`⿰`**. Never apply the coda’s classical `⿱` preference; that was a legacy bug in old `vows_cons` generation.

## Relation to the old compositor

[`old-code/jyutcitzi-code/font/make_chars.py`](../old-code/jyutcitzi-code/font/make_chars.py) and `make_chars_fonts.py` already:

- `merge_two(..., 'lr'|'tb')` — 50/50 splits for classical duals
- `merge_three(..., 'tbr'|'lrb')` — remaining-axis CVC
- `merge_three_cons_vow` — three consonants beside a vowel

The new layout engine in [`new-jyutcitzi-code/layout/`](../new-jyutcitzi-code/layout/) generalises that into:

- `stack_vertical(parts)` — equal-height bands for onset/coda
- `compose_classical(initial, final, mode)` — old `⿰`/`⿱` duals
- `compose_remaining_axis(initial, nucleus, coda, mode)` — `c[v]c`
- `compose_extended_v2(onset, nucleus, coda)` — cluster columns only
- `compose_unary(mark, letter)` — ⿱⺍X

Atom outlines are sourced from

`old-code/jyutcitzi-code/font/fonts/SourceHanSerifTC/Regular/chars/*.svg`

(and copied under `new-jyutcitzi-code/glyphs/atoms/` during generation). Short-*a* **下** is extracted from Source Han Serif into `glyphs/atoms/下.svg`.

## Determinism

Same structure (same ordered letter list + layout kind) → same SVG. Filenames use glyph_id so the font packer and the map stay aligned.

## Semanophore wraps

Library helpers `wrap_lr` / `wrap_tb` exist but are **not** mass-exported. See [later.md](later.md).
