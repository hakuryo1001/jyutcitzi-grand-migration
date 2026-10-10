# new-jyutcitzi-johab

Stand-alone TrueType Jyutcitzi fonts: SPUA-B letters, slot variants, semanophore variants, and OpenType `ccmp` composition. Ordinary hanzi come from another font by fallback. Integrated hanzi-plus-Jyutcitzi fonts are deferred — see [docs/later.md](docs/later.md).

## Gate status

| Gate | Phase | Status |
| --- | --- | --- |
| G0 | P0 budget / GSUB dry-run | **PASS** (k=1..3; see dist/budget_report.json) |
| G1 | P1a spike engines | **PASS** HarfBuzz; other engines pending (`engine/results/`) |
| G2 | P2 lab holdout | pending |
| G3 | P3/P4 glyph + WOFF2 | slice built (65 glyphs); full variants pending lab |
| G5 | P5 verification | pending |

## Layout

| Path | Role |
| --- | --- |
| `jczspec/` | Fresh parser / IDS / johab encoder (ruleset as source of truth) |
| `spec/` | letters, slots, wrapslots, bases, defects |
| `engine/spike/` | Delivered Phase-1 spike (day-one G1) |
| `engine/slice.json` | Restriction of the real pipeline for P1 |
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

## Reference base

Source Han Sans Regular — letter outlines from the full pan-CJK `SourceHanSansHWHC-Regular.otf`.

## Sample text and demo page

| File | What |
| --- | --- |
| [samples/sample-johab.txt](samples/sample-johab.txt) | Annotated johab UTF-8 examples |
| [samples/sample-johab-paste.txt](samples/sample-johab-paste.txt) | Paste-only lines (no comments) |
| [samples/examples.tsv](samples/examples.tsv) | roman / IDS / johab / codepoints |
| [samples/index.html](samples/index.html) | Live rendition (slice + spike fonts) |

```bash
cd new-jyutcitzi-johab
source .venv/bin/activate
PYTHONPATH=. python3 build/compile_real.py   # Source Han outlines → JyutcitziJohab-Regular.ttf
python3 -m http.server 8766
# open http://127.0.0.1:8766/samples/
# static previews: samples/rendition-real.png , samples/rendition-hbview.png
```

Slice-safe line that composes today: **baa paa baai paai** (比乍 并乍 比介 并介). Other syllables need the full font.

## What still needs you

- Open `engine/test.html` in Chrome / Firefox / Safari; install the spike in TextEdit / Pages / LibreOffice; record under `engine/results/`.
- Windows (DirectWrite, Word), iPhone Safari, Android Chrome for the rest of G1.
- Lab E1–E6 human ranking (`python3 lab/server.py`, then `lab/experiments/E1/run.py`).
- Full RIME tables: `cd ../new-jyutcitzi-RIME && python3 tools/build_dicts.py` (now includes johab).
- Retire `jyutcitzi_font` / `jyutcitzi_ids` commit modes only after G5.
