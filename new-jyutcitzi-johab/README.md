# new-jyutcitzi-johab

Stand-alone TrueType Jyutcitzi fonts: SPUA-B letters, slot variants, semanophore variants, and OpenType `ccmp` composition. Ordinary hanzi come from another font by fallback. Integrated hanzi-plus-Jyutcitzi fonts are deferred — see [docs/later.md](docs/later.md).

## Gate status

| Gate | Phase | Status |
| --- | --- | --- |
| G0 | P0 budget / GSUB dry-run | **PASS** (k=1..3; see dist/budget_report.json) |
| G1 | P1a spike engines | **PASS** HarfBuzz; other engines pending (`engine/results/`) |
| G2 | P2 lab holdout | pending |
| G3 | P3/P4 glyph + WOFF2 | **PASS** full phonetic (~4592 glyphs) × Sans / Serif / PMingLiU |
| G5 | P5 verification | pending |

## Layout

| Path | Role |
| --- | --- |
| `jczspec/` | Fresh parser / IDS / johab encoder (ruleset as source of truth) |
| `spec/` | letters, slots, wrapslots, bases, defects |
| `engine/spike/` | Delivered Phase-1 spike (day-one G1) |
| `engine/full.json` | Full phonetic inventory + narrow 亻/艹 wraps |
| `engine/slice.json` | Small smoke restriction (P1) |
| `lab/` | Compose, backends, review UI server |
| `build/` | Variant generation, FEA, UFO, compile |
| `dist/<family>-<weight>/` | TTF + WOFF2 + manifest |
| `tests/` | Differential, shaping, render, roundtrip |
| `docs/` | assumptions, licensing, limitations, later, unicode |

## Setup

```bash
cd new-jyutcitzi-johab
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Prefer a Python 3.12 venv if 3.14 wheels misbehave.

## Run order

```bash
# P0
python3 -m jczspec.cli write-letters
python3 -m jczspec.cli enumerate-slots
python3 -m jczspec.cli enumerate-wraps
python3 build/audit_bases.py
python3 build/budget.py

# P1a (local engines)
cd engine/spike && python3 build_spike.py && python3 test_shaping.py

# P1 slice after G1
python3 build/compile.py --slice engine/slice.json --base source-han-sans-regular

# P2 lab
python3 lab/server.py
```

## Fonts (full phonetic)

| Face | Path | Family name |
| --- | --- | --- |
| Source Han Sans | `dist/source-han-sans-regular/JyutcitziJohab-Regular.ttf` | Jyutcitzi Johab Sans |
| Source Han Serif | `dist/source-han-serif-regular/JyutcitziJohab-Regular.ttf` | Jyutcitzi Johab Serif |
| PMingLiU | `dist/pmingliu/JyutcitziJohab-Regular.ttf` | Jyutcitzi Johab PMingLiU |

Templates: U, D-LR/D-TB (`INITIAL_MODE`), nested RA, NC, CO, CC. Semanophores: 亻 / 艹 only.

## Sample text and demo page

| File | What |
| --- | --- |
| [samples/sample-johab.txt](samples/sample-johab.txt) | Annotated weird-case corpus |
| [samples/sample-johab-paste.txt](samples/sample-johab-paste.txt) | Paste-only johab lines |
| [samples/examples.tsv](samples/examples.tsv) | roman / IDS / johab / family |
| [samples/index.html](samples/index.html) | Live demo (Sans / Serif / PMingLiU) |
| [samples/cmp-three-faces.png](samples/cmp-three-faces.png) | Three-face strip |

```bash
cd new-jyutcitzi-johab
source .venv/bin/activate
PYTHONPATH=. python3 build/compile_real.py          # all three faces
PYTHONPATH=. python3 samples/build_samples.py
PYTHONPATH=. python3 tests/shaping/test_full.py
python3 -m http.server 8766
# open http://127.0.0.1:8766/samples/
```

## What still needs you

- Open `engine/test.html` in Chrome / Firefox / Safari; install the spike in TextEdit / Pages / LibreOffice; record under `engine/results/`.
- Windows (DirectWrite, Word), iPhone Safari, Android Chrome for the rest of G1.
- Lab E1–E6 human ranking (`python3 lab/server.py`, then `lab/experiments/E1/run.py`).
- Full RIME tables: `cd ../new-jyutcitzi-RIME && python3 tools/build_dicts.py` (now includes johab).
- Retire `jyutcitzi_font` / `jyutcitzi_ids` commit modes only after G5.
