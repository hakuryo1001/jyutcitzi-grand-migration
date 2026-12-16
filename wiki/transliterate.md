# Transliterate

CLI under [`transliterate/`](../transliterate/) converts Honzi / Latin Cantonese text into jyutcitzi.

## Modes

| `-m` | Output |
| --- | --- |
| `ids` (default) | IDS sequences, the interchange recipe |
| `johab` | The composed commit: a seat when the shape is closed, otherwise the first letter, one continuation selector per later letter, then the tone |
| `johab_linear` | The letters as Chinese characters, with the tone and with no selectors |

`font` (precomposed seats) and `web` (middle-dot) modes are removed.

A Latin token that `jczspec.parse` accepts is Jyutping and is encoded as written. Anything else is an English word: CMU `/r/` is the onset `wl` (禾力), and `/v/` is `f` (夫). An onset is still at most three atoms, so `br` fits as `bwl` and `str` does not.

## Setup

```bash
pip install -e ".[font]"          # jczspec
pip install -r transliterate/requirements.txt   # pycantonese, ToJyutping, …
```

## Usage

```bash
echo "喂，你好。" | python transliterate/transliterate.py -m ids
echo "baa1" | python transliterate/transliterate.py -m johab
echo "baa1" | python transliterate/transliterate.py -m johab_linear
python transliterate/transliterate.py -m ids < examples/transliterate.txt
python transliterate/tests/test_smoke.py
```

Sample corpus: [`examples/transliterate.txt`](../examples/transliterate.txt). Encoding: [`jczspec.rime_encode`](../jczspec/rime_encode.py).
