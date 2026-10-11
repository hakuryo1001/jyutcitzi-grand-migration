# Engine result: HarfBuzz (uharfbuzz)

- Date: 2026-10-11
- Font: `engine/spike/JCZSpike.ttf` (letters at U+10F000+)
- Command: `python3 build_spike.py && python3 test_shaping.py`

## G1 checklist

| Check | Result |
| --- | --- |
| (a) Joiner survives; overlay advance 1000 | **PASS** (11/11 cases, DFLT + Hani) |
| (b) Letter + J + Han semanophore one run | **PASS** (wrap cases) |
| (c) One-to-two (variant + jcz.cell) | **PASS** on HarfBuzz; CoreText/DirectWrite pending |
| (d) Ill-formed degrades | Partial composition (no crash); documented |

## Notes

Ill-formed `C J F J C J C` greedily matches RA then leaves a stray letter. Accept for G1(d) with documentation; ignore-rule planned in `build/make_fea.py`.
