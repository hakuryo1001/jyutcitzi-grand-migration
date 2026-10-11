# Engine result: HarfBuzz (uharfbuzz)

- Date: 2026-10-11
- Font: full johab + spike (`engine/spike/JCZSpike.ttf`)
- Command: `python3 build_spike.py && python3 test_shaping.py`; `PYTHONPATH=font python font/tests/shaping/test_full.py`

## G1 checklist

| Check | Result |
| --- | --- |
| (a) Joiner survives; overlay advance 1000 | **PASS** (dedicated joiner + ZWJ alias) |
| (b) Letter + J + Han semanophore one run | **PASS** (wrap cases) |
| (c) Last-slot advance (no one-to-two `jcz.cell`) | **PASS** on HarfBuzz |
| (d) Classical dual single-glyph cache | **PASS** (`jcz.pre.*` via ccmp/liga/rlig) |
| (e) Ill-formed degrades | Partial composition (no crash); documented |

## Notes

Live text uses ZWJ (`U+200D`). The reserved dedicated SPUA joiner seat remains a cmap alias onto `jcz.J`.

Toneful full chains: last phonetic uses `*.zt` (advance 0); `T.mk.full` carries advance 1000 so the mark sits in the top-right of the same em square. Default tone digits 1/4 map to `'/"`.
