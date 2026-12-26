# Goetsu-siauzy PUA occupancy

Rescued from the retired three-way goetsu / old-JCZ / new-JCZ differentiator’s `data/` directory before that tree was deleted.

Old jyutcitzi fonts packed precomposed syllables into BMP PUA (`U+E000`) and SPUA-A (`U+F0000`), which clash with goetsu-siauzy. These frozen occupancy tables record which private-use codepoints each system inks.

## Findings (three fonts)

| | Goetsu Siauzy | Old Jyutcitzi | New Jyutcitzi (precomposed SPUA-B) |
|---|---|---|---|
| Inked PUA | 1085 | 35667 | ~35559 |
| `U+F021–U+F545` | 1085 ink, **232 empty** | **1317/1317 filled** | **0** (band left free) |
| Exclusive vs Goetsu | **0** | 34582 | all SPUA-B |
| BMP PUA / SPUA-A ink | band only | yes | **0** (`seat_move_ok`) |

## Files

| File | Role |
| --- | --- |
| `occupancy-goetsu-siauzy.json` | Inked PUA set for goetsu-siauzy |
| `occupancy_sets.json` | Compared sets including `jcz_new` |
| `occupancy-comparison.json` | Summary comparison |

The live johab orthography no longer uses the precomposed `U+100000+` seats; letter atoms live at `U+10F000+`. Keep these tables for clash analysis and document migration.