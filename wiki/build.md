# Build

## Setup

```bash
git submodule update --init   # old-code trees
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[font]"
# optional NLP deps for full transliterate:
# pip install -r transliterate/requirements.txt
```

Prefer Python 3.12 if 3.14 wheels misbehave.

## Spec contract

```bash
python -m jczspec.cli write-letters
python -m jczspec.cli enumerate-slots
python -m jczspec.cli enumerate-wraps
python -m jczspec.cli analytics-semanophores
```

Writes [`spec/letters.json`](../spec/letters.json), [`spec/slots.json`](../spec/slots.json), [`spec/wrapslots.json`](../spec/wrapslots.json), and refreshes [`data/semanophores/analytics.json`](../data/semanophores/analytics.json) from `all.json` (stroke averages need `data/semanophores/unihan_strokes.json`).

## Fonts

```bash
PYTHONPATH=font python font/build/audit_bases.py
PYTHONPATH=font python font/build/budget.py
PYTHONPATH=font python font/build/compile_real.py          # Sans, Serif, PMingLiU, BabelStone
PYTHONPATH=font python font/build/stems.py --write      # remeasure stroke stems after a host change
PYTHONPATH=font python font/samples/build_samples.py   # → examples/johab* + samples/demo-data.json
PYTHONPATH=font python font/tests/shaping/test_full.py
PYTHONPATH=font python font/tests/roundtrip/test_johab_roundtrip.py
```

Outputs under `font/dist/<base>/`. The four shipping TTFs are tracked: `JyutcitziJohabSans-Regular.ttf`, `JyutcitziJohabSerif-Regular.ttf`, `JyutcitziJohabPmingliu-Regular.ttf`, and `JyutcitziJohabBabelstone-Regular.ttf`. Reports, FEA, sheets, and lab dumps stay gitignored.

BabelStone Han is not in the repo. Install `BabelStoneHan.ttf` in `~/Library/Fonts` (the compiler resolves `$BABELSTONE`). A missing file is skipped, not invented.

### Install on macOS (TextEdit / Squirrel)

```bash
swift font/tools/install_macos_fonts.swift font   # from repo root; copies dist → ~/Library/Fonts + registers (user scope → Font Book User)
swift font/tools/install_macos_fonts.swift font --uninstall   # unregister + delete; prefer this over hand-delete
```

Quit/reopen TextEdit. Squirrel already lists `Jyutcitzi Johab Sans` in [`rime/squirrel.custom.yaml`](../rime/squirrel.custom.yaml) — a **font-only** change does **not** need `python rime/tools/build_dicts.py` or Deploy.

The installer registers the **user** (and persistent) scope so the four families show under Font Book → User, not only as a session-only registration. **Recovery** if Font Book says “already installed” / Replace is grey after you deleted files by hand: quit Font Book → re-run the installer (or `--uninstall` then install) → do not keep deleting files alone. Clearing `~/Library/Caches/com.apple.FontRegistry` / `atsutil databases -removeUser` helps when ghosts remain.

Example texts: [`examples/`](../examples/). Demo page: `python3 -m http.server 8766` then open `/font/samples/` (loads TTFs from `font/dist/` — no install needed for the explorer). Specials: `/font/samples/specials.html`. Scratch specials: `PYTHONPATH=font python font/tools/build_specials_scratch.py` then `/font/samples/specials-scratch.html`.

### PUA collision viewer

Goetsu-siauzy against the four Johab faces. The page is side by side: a red row is a shared private-use seat. BabelStone Han, the donor, is a separate column and is off until you turn it on.

```bash
PYTHONPATH=font python font/tools/pua_collision.py
# http://127.0.0.1:8767/
PYTHONPATH=font python font/tools/pua_collision.py --no-serve   # report only
```

An inventory or geometry change should be followed by the [architecture reader](#architecture-reader) below, so [forgers.md](forgers.md) and the forger chapters stay on the stack that was just built. A font rebuild does not run XeTeX. Version axes for a later tag are in [release.md](release.md).

## Architecture reader

The book is [`latex-architecture/jyutcitzi-architecture.tex`](../latex-architecture/jyutcitzi-architecture.tex). The forger chapters and the marked block in [forgers.md](forgers.md) are filled from `all.json`, the encoder, and each face's `glyphs.json` and `designed.json`. The fork table also reads [`font/samples/contrast.json`](../font/samples/contrast.json), which the old-edition specimen writes. That specimen is not a shipping face and is not registered by the macOS installer.

```bash
python font/contrast/build.py                     # old edition from the first four menu pages; writes contrast.json
python latex-architecture/tools/emit_specimens.py   # clusters; also refreshes geometry.tex
python latex-architecture/tools/emit_geometry.py    # layout-only; emit_specimens calls this too
python latex-architecture/tools/emit_forgers.py     # census, 言, grids, class regions, specimen pairs
cd latex-architecture
xelatex -output-directory=out jyutcitzi-architecture.tex
xelatex -output-directory=out jyutcitzi-architecture.tex
```

`emit_forgers.py` writes `latex-architecture/generated/forgers.tex` and replaces the marked block in `wiki/forgers.md`. The font compiler stays a font compiler.

## RIME dictionaries

```bash
python rime/tools/build_dicts.py
python rime/tools/install_macos_rime.py   # macOS: copy jcz_* + lua into ~/Library/Rime, merge customs, Deploy
# python rime/tools/install_macos_rime.py --dry-run
# python rime/tools/install_macos_rime.py --no-deploy
```

Writes `rime/jcz_johab_ids*.dict.yaml` and `rime/jcz_johab*.dict.yaml` (plus `jcz_core.lettered.dict.yaml`). Sources: frozen `old-code/jyutcitzi-code/rime/src` + `jczspec`. The `jcz_` prefix avoids colliding with classical `jyutcitzi_web` / `jyutcitzi_font` installs. The installer never overwrites classical files or replaces an existing `default.custom.yaml` / `squirrel.custom.yaml` wholesale — it merges the johab schema ids and prepends `Jyutcitzi Johab Sans`. If `jyut6ping3*.yaml` is absent from the user folder, it copies them from Squirrel SharedSupport (johab dicts import Cantonese); Deploy failure exits non-zero. Font rebuilds still use only the Swift installer above; they do not need this step.

## Encoder tests

```bash
python jczspec/tests/test_legacy_oracle.py
python transliterate/tests/test_smoke.py
```

## Lab / spike (optional)

```bash
cd font/engine/spike && python build_spike.py && python test_shaping.py
PYTHONPATH=font python font/lab/server.py   # http://127.0.0.1:8765/
```

The lab edits a scratch `designed.json` under `font/lab/scratch/<base>/` (phonetic + wrap layout in one file). **Check against font** compiles a tiny TTF for onion-skin. **Save to repo** merges into `font/rules/<base>/designed.json` only (JSON; no TTF rebuild). Sibling `default.json` is absolute L0 and is never overwritten by Save. Scratch never rewrites `data/semanophores/all.json`. The Semanophores tab previews phonetic-free compounds, including lab-local enclosure insets, and does not write scratch or `all.json`.
