# Joiner evidence

- Prototype: U+200D (ZWJ), constant `JCZ_JOINER`
- Reserved dedicated seat: see `letters.json` entry `jcz.J.dedicated`
- HarfBuzz: joiner survives GSUB; overlay advance 1000 — PASS (`engine/results/harfbuzz.md`)
- CoreText / DirectWrite / Word: pending user hardware matrix
