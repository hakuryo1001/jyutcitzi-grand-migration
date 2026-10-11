# Deferred: integrated fonts (Japanese model)

Not deleted — parked here when the product was narrowed to stand-alone Jyutcitzi fonts.

## Phases and gates

- **P1b / G1b** — merge the engine slice into a subset of a host CJK font; prove host features intact and Jyutcitzi `ccmp` first under DFLT and hani.
- **P8 / G8** — full integrated build per base: profile-subset host + stand-alone intermediate; Word/Pages with one font and no fallback.

## Code and data

- `build/subset_host.py`, `build/merge_host.py`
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

## Product definition (deferred)

One complete font per base: host hanzi (profile-subset), host Latin/punctuation/kana/symbols, Jyutcitzi letters and variants, and the `ccmp` rules. Prototype of vendors shipping Jyutcitzi next to kana once letters are encoded.

## Measured host facts (for that day)

| Host | Flavor | Glyphs | Notes |
| --- | --- | --- | --- |
| SourceHanSerifTW-Regular.otf | CID CFF | 16,328 | regional; no HKSCS |
| SourceHanSansHK-Regular.otf | CID CFF | 20,940 | HKSCS present |
| SourceHanSansHWHC-Regular.otf | CID CFF | 65,535 | already at ceiling |
| PMingLiU-Regular.ttf | glyf | 28,977 | proprietary |

Old merged products were glyf via `otf2ttf.py`. Native CFF output for stand-alone fonts is an optional later phase.
