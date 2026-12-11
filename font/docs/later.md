# Deferred: host GSUB on integrated fonts

[`build/merge_host.py`](../build/merge_host.py) copies each face's `hanzi_source` outlines and cmap into the johab TTF. Code points the johab face already owns stay johab glyphs. Host `GSUB` is not copied.

## Still deferred

- **P1b / G1b** — prove host features (`vert`, `locl`, compatibility `ccmp`) stay intact, and that Jyutcitzi `ccmp` runs first under DFLT and hani.
- **P8 / G8** — profile-subset donors (Big5 + HKSCS) instead of "the whole donor cmap, or skip". Word/Pages with one font and no fallback for characters the current donors lack.

## Code and data still unwritten

- `build/subset_host.py`
- `spec/profiles/` (e.g. Big5 + HKSCS coverage)
- `tests/features/` (host feature/lookup diffs)

## Base registry fields (when revived)

- host file + sha256
- coverage profile
- merge allowed

## Budget / tooling

- Host glyph count **H** in `H + G + reserve ≤ 65,535`
- AFDKO (`mergefonts`, `tx`, `makeotf`) for CID-keyed CFF hosts
- Host-flavor rule: CFF for Source Han hosts, glyf for PMingLiU; language-system work for host GSUB

## Product definition

The face now holds host hanzi (whatever cmap the donor has, scaled into glyf), the johab letters and variants, and the johab `ccmp` rules. Still deferred: host `GSUB`, a coverage profile smaller than the whole donor, and keeping Source Han as CFF instead of flattening it to glyf.

## Measured host facts (for that day)

| Host | Flavor | Glyphs | Notes |
| --- | --- | --- | --- |
| SourceHanSerifTW-Regular.otf | CID CFF | 16,328 | regional; no HKSCS |
| SourceHanSansHK-Regular.otf | CID CFF | 20,940 | HKSCS present |
| SourceHanSansHWHC-Regular.otf | CID CFF | 65,535 | already at ceiling |
| PMingLiU-Regular.ttf | glyf | 28,977 | proprietary |

Old merged products were glyf via `otf2ttf.py`. Native CFF output for stand-alone fonts is an optional later phase.
