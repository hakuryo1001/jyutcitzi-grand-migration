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

Outputs under `font/dist/<base>/JyutcitziJohab*-Regular.ttf` (gitignored).

Example texts: [`examples/`](../examples/). Demo page: `python3 -m http.server 8766` then open `/font/samples/`.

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
PYTHONPATH=font python font/lab/server.py
```
