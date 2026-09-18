# Later work

IME (IDS + SPUA-B) and the transliterate CLI are **implemented** under [`new-jyutcitzi-RIME/`](../new-jyutcitzi-RIME/) and [`new-jyutcitzi-transliterate/`](../new-jyutcitzi-transliterate/). Items below are still out of scope.

## Document migration

- CLI `tools/migrate-jcz` that rewrites UTF-8 text via `maps/old-to-new.tsv`
- Round-trip tests on external corpora
- Handling of ambiguous old codepoints (`0xe015`, `0xf828` pile-ups) with heuristics or manual override lists

## Input method (phase 2)

- Semanophore attach: one IDC + radical after a phonetic; reject sandwich / double wrap
- Richer productive cluster coverage beyond the regenerated monosyllable / compound tables

The old middle-dot (`·`) web encoding is **retired** — do not revive it.

## Runtime rendering

- Browser / app path: parse IDS → call the same layout rules as `layout/` → SVG or canvas
- Optional HarfBuzz/Graphite shaping for desktop without prebaking every cluster

## Font expansion

- Additional Source Han weights (ExtraLight … Heavy)
- Broader productive extended cluster set beyond the README examples
- Incremental surround-type polish for `⿴`–`⿺` in the compositor library only
