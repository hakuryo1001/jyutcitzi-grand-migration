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
```

Writes [`spec/letters.json`](../spec/letters.json), [`spec/slots.json`](../spec/slots.json), [`spec/wrapslots.json`](../spec/wrapslots.json).

## Fonts

```bash
PYTHONPATH=font python font/build/audit_bases.py
PYTHONPATH=font python font/build/budget.py
PYTHONPATH=font python font/build/compile_real.py          # Sans + Serif + PMingLiU
PYTHONPATH=font python font/samples/build_samples.py   # → examples/johab* + samples/demo-data.json
PYTHONPATH=font python font/tests/shaping/test_full.py
PYTHONPATH=font python font/tests/roundtrip/test_johab_roundtrip.py
```

Outputs under `font/dist/<base>/JyutcitziJohab*-Regular.ttf` (gitignored). Dist names are `JyutcitziJohabSans-Regular.ttf`, `JyutcitziJohabSerif-Regular.ttf`, `JyutcitziJohabPmingliu-Regular.ttf` (not a shared `JyutcitziJohab-Regular.ttf`).

### Install on macOS (TextEdit / Squirrel)

```bash
swift font/tools/install_macos_fonts.swift font   # from repo root; copies dist → ~/Library/Fonts + registers
```

Quit/reopen TextEdit. Squirrel already lists `Jyutcitzi Johab Sans` in [`rime/squirrel.custom.yaml`](../rime/squirrel.custom.yaml) — a **font-only** change does **not** need `python rime/tools/build_dicts.py` or Deploy.

**Recovery** if Font Book says “already installed” / Replace is grey after you deleted files by hand: quit Font Book → re-run the installer (it unregisters, copies, registers) → do not keep deleting files alone. Clearing `~/Library/Caches/com.apple.FontRegistry` / `atsutil databases -removeUser` helps when ghosts remain.

Example texts: [`examples/`](../examples/). Demo page: `python3 -m http.server 8766` then open `/font/samples/` (loads TTFs from `font/dist/` — no install needed for the explorer).

## RIME dictionaries

```bash
python rime/tools/build_dicts.py
```

Writes `rime/jcz_johab_ids*.dict.yaml` and `rime/jcz_johab*.dict.yaml` (plus `jcz_core.lettered.dict.yaml`). Sources: frozen `old-code/jyutcitzi-code/rime/src` + `jczspec`. The `jcz_` prefix avoids colliding with classical `jyutcitzi_web` / `jyutcitzi_font` installs.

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

The lab edits scratch copies of `font/rules/<base>/rules.json` and `data/semanophores/layout.json` under `font/lab/scratch/<base>/`. **Build slice** compiles a tiny TTF (typically &lt;1s) and previews it via `@font-face` next to 漢. **Apply to repo** copies scratch rules into the real paths — then run the full rebuild + oracle + sheet before shipping. Scratch never rewrites `data/semanophores/all.json`.
