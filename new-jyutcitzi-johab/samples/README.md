# Samples

## What you are looking at

`JyutcitziJohab-Regular.ttf` is an L0 composition proof: Source Han Sans letter
outlines, anisotropic em squash (same geometry as old `merge_two`). Not a finished
typeface.

### vs old fonts

`cmp-three-way.png` — **OLD PMingLiU** | **OLD Source Han Sans** | **NEW johab**.

| Compare to | Expectation |
| --- | --- |
| Old Source Han Sans duals | Same 50/50 layout; should be close |
| Old PMingLiU / GlyphWiki | Sans L0 stays thinner/worse until `pmingliu-kage` or lab stroke work |

Earlier johab builds used uniform fit-to-tight-bounds (both axes shrunk). That made
them look much worse than the old Sans duals; placement now matches old `scale_xy`.

### Ruleset

| Syllable | IDS | Layout |
| --- | --- | --- |
| baa / baai | ⿱比乍 / ⿱比介 | top–bottom |
| paa / paai | ⿰并乍 / ⿰并介 | left–right |

### Files

| File | Role |
| --- | --- |
| `cmp-three-way.png` | Old PMing / old Sans / new johab |
| `sample-johab-paste.txt` | One syllable per line |
| `rendition-hbview.png` | HarfBuzz render |
| `index.html` | Live demo |
