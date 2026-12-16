# font — Jyutcitzi johab builder

TrueType Jyutcitzi fonts: SPUA-B letters, slot variants, semanophore variants, and OpenType `ccmp` composition. Each face also embeds the cmap of its `hanzi_source`, so a character that donor contains is drawn by this family. Characters the donor lacks still come from the application fallback. Host `GSUB` (`vert`, `locl`) is not merged — see [docs/later.md](docs/later.md).

Shared encoder: [`../jczspec/`](../jczspec/). Encoding contract: [`../spec/`](../spec/).

## Gate status

| Gate | Phase | Status |
| --- | --- | --- |
| G0 | P0 budget / GSUB dry-run | **PASS** (see dist/budget_report.json) |
| G1 | P1a spike engines | **PASS** HarfBuzz; other engines pending (`engine/results/`) |
| G2 | P2 lab holdout | pending |
| G3 | P3/P4 glyph + WOFF2 | **PASS** full phonetic (~4592 glyphs) × Sans / Serif / PMingLiU |
| G5 | P5 verification | pending |

## Layout

| Path | Role |
| --- | --- |
| `bases/` | Per-family source registry / audit |
| `rules/` | Per-base affine / overrides |
| `engine/spike/` | Phase-1 spike |
| `engine/full.json` | Full phonetic inventory + narrow 亻/艹 wraps |
| `lab/` | Compose backends, review UI, E1–E8 experiments |
| `build/` | Variant generation, FEA, compile |
| `dist/<family>/` | TTF (+ report / FEA) |
| `tests/` | Shaping, roundtrip, render |
| `docs/` | assumptions, limitations, later, unicode |

## Setup

From the **repo root**:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[font]"
```

## Run order

```bash
python -m jczspec.cli write-letters
python -m jczspec.cli enumerate-slots
python -m jczspec.cli enumerate-wraps
PYTHONPATH=font python font/build/audit_bases.py
PYTHONPATH=font python font/build/budget.py
PYTHONPATH=font python font/build/compile_real.py
PYTHONPATH=font python font/samples/build_samples.py
PYTHONPATH=font python font/tests/shaping/test_full.py
```

## Fonts (full phonetic)

| Face | Path | Family name |
| --- | --- | --- |
| Source Han Sans | `dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf` | Jyutcitzi Johab Sans |
| Source Han Serif | `dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf` | Jyutcitzi Johab Serif |
| PMingLiU | `dist/pmingliu/JyutcitziJohabPmingliu-Regular.ttf` | Jyutcitzi Johab PMingLiU |

Templates: U, D-LR/D-TB, nested RA, NC, CO, CC. Semanophores: 亻 / 艹 only.

## Example texts and demo page

Example corpora live under [`../examples/`](../examples/) (`johab.txt`, `johab-paste.txt`, `johab.tsv`, `all.txt`).

| File | What |
| --- | --- |
| [samples/index.html](samples/index.html) | Live demo (Sans / Serif / PMingLiU) |
| [samples/demo-data.json](samples/demo-data.json) | Generated demo payload |

```bash
PYTHONPATH=font python font/samples/build_samples.py   # refresh examples/ + demo-data.json
python3 -m http.server 8766
# open http://127.0.0.1:8766/font/samples/
```

Private-use collision with goetsu-siauzy: `PYTHONPATH=font python font/tools/pua_collision.py` then open `http://127.0.0.1:8767/`.

## What still needs you

- Open `engine/test.html` in Chrome / Firefox / Safari; install a face in TextEdit / Pages / LibreOffice; record under `engine/results/`.
- Lab E1–E6 human ranking (`PYTHONPATH=font python font/lab/server.py`).
- Full RIME tables: `python rime/tools/build_dicts.py`.
