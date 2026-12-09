# Licensing

Release gate (change memo section 11): no distribution until this file is complete for the base.

## Per base

| Base | Letter source | Licence | Redistributable |
| --- | --- | --- | --- |
| source-han-sans-regular | SourceHanSansHWHC-Regular.otf | SIL OFL 1.1 | Yes |
| source-han-sans-bold | SourceHanSansHWHC-Bold.otf | SIL OFL 1.1 | Yes |
| source-han-serif-regular | SourceHanSerifTW-Regular.otf (interim) | SIL OFL 1.1 | Yes |
| pmingliu-kage | GlyphWiki via KAGE | **GlyphWiki terms — verify before release** | TBD |

## Tooling

| Component | Licence | Role |
| --- | --- | --- |
| `@kurgm/kage-engine` 0.7.0 | GPL-3.0 | Build-time B2 backend only |
| fonttools / ufo2ft / uharfbuzz | MIT | Build and test |

## BabelStone Han

Outlines exported from BabelStone Han (`BabelStoneHan.ttf`), when Sans, Serif, and PMingLiU lack the radical or only Sans has a sparse copy: 𠂢, 𦚏, 𮥶, 𬀷, 𤰇, 𡵂, 𠬝, 𠂤, 龸, 𠆢, 龶, 𦍌, 𤇾, 𦥯, 𫧇. The font file is not vendored. BabelStone Han is published by Andrew West under a free licence; confirm that licence before a public release of faces that embed these outlines. 𣥄 is composed from the face's own 正 (`font/rules/composed.json`) and is not a BabelStone outline. 𢛳, 𦰩, 𥫗, 龷, 𠫓, 𡗗, and 龹 are drawn from Source Han Sans on the Sans face. Serif and PMingLiU lack them, so those two faces embed BabelStone Han for those seven.

## GlyphWiki

Status: **to verify before any KAGE-derived font is published**.
Check GlyphWiki licence page and record the result here.
PMingLiU-style builds use GlyphWiki data only (no proprietary PMingLiU outlines).
