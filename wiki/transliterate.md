# Transliterate

CLI under [`transliterate/`](../transliterate/) converts Honzi / Latin Cantonese text into jyutcitzi.

## Modes

| `-m` | Output |
| --- | --- |
| `ids` (default) | IDS sequences |
| `johab` | The joiner spelling: SPUA-B letters plus `U+10F056`. This is what the font expands a commit into. It is not what the IME inserts. The IME commit is in [writing.md](writing.md) |

`font` (precomposed seats) and `web` (middle-dot) modes are removed.

## Setup

```bash
pip install -e ".[font]"          # jczspec
pip install -r transliterate/requirements.txt   # pycantonese, ToJyutping, …
```

## Usage

```bash
echo "喂，你好。" | python transliterate/transliterate.py -m ids
echo "baa1" | python transliterate/transliterate.py -m johab
python transliterate/transliterate.py -m ids < examples/transliterate.txt
python transliterate/tests/test_smoke.py
```

Sample corpus: [`examples/transliterate.txt`](../examples/transliterate.txt). Encoding: [`jczspec.rime_encode`](../jczspec/rime_encode.py).
