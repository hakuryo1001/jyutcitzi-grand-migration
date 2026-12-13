# transliterate

Transliterate Honzi / Latin Cantonese text into jyutcitzi (**IDS** or **johab**).

No middle-dot delimiters.

## Modes

| `-m` | Output |
| --- | --- |
| `ids` (default) | Ideographic Description Sequences, the interchange recipe |
| `johab` | The composed commit: a seat, or the packed spelling (first letter, one continuation per later letter, then the tone) |
| `johab_linear` | The letters as Chinese characters |

## Setup

```bash
# from repo root
pip install -e .
pip install -r transliterate/requirements.txt
```

Encoding is done by [`../jczspec/`](../jczspec/).

## Usage

```bash
echo "喂，你好。" | python transliterate/transliterate.py -m ids
echo "baa1" | python transliterate/transliterate.py -m johab
echo "baa1" | python transliterate/transliterate.py -m johab_linear
python transliterate/transliterate.py -m ids < ../examples/transliterate.txt
python transliterate/tests/test_smoke.py
```

Sample Honzi corpus: [`../examples/transliterate.txt`](../examples/transliterate.txt).

See [wiki/transliterate.md](../wiki/transliterate.md).
