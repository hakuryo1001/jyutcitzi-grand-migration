# new-jyutcitzi-transliterate

Transliterate Hong Kong Cantonese Honzi/Latin text into **new** jyutcitzi.

| Mode (`-m`) | Output |
| --- | --- |
| `ids` (default) | Ideographic Description Sequences — interchange |
| `font` | SPUA-B codepoints — needs `JyutcitziSPUAB-Regular` |

There is **no** legacy `web` mode and **no** middle-dot (`·`) syllable delimiters.

Encoding is done by [`../new-jyutcitzi-code/syllable/`](../new-jyutcitzi-code/syllable/).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

(`setuptools<81` is required: newer setuptools removed `pkg_resources`, which `wordseg` still needs.)

## Usage

```bash
# IDS (default)
python3 transliterate.py -r wl -t vertical --use_repeat_char true < sample.txt

# SPUA-B font codepoints
python3 transliterate.py -m font -s jcz_only < sample.txt

# Fully jyutcitzi (no Honzi kept except punctuation)
python3 transliterate.py -s jcz_only -r wl -t vertical --use_repeat_char true
```

Flags match the old tool (`-s`, `-r`, `-v`, `-t`, `--use_repeat_char`, `--use_schwa_char`, `-a`, `-x`) except `-m web` is rejected.

LaTeX ruby helper:

```bash
python3 generate_ruby_latex.py sample.txt out.txt
```

## Tests

```bash
python3 tests/test_smoke.py
python3 ../new-jyutcitzi-code/tools/test_syllable.py
```
