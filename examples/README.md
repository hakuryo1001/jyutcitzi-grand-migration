# Examples

Human-facing text corpora for seeing how Jyutcitzi behaves. HTML / PNG / RTF
rendition demos stay next to the font tooling under [`font/samples/`](../font/samples/).

| File | What |
| --- | --- |
| [`johab.txt`](johab.txt) | Annotated johab weird-case corpus (roman, family, template, IDS + johab line) |
| [`johab-paste.txt`](johab-paste.txt) | Paste-only johab lines (one case per line) |
| [`johab.tsv`](johab.tsv) | Catalogue: roman / letters / family / template / IDS / johab / codepoints |
| [`all.txt`](all.txt) | Shape-matrix pack (35 layout families + stacks / duals / unaries) |
| [`transliterate.txt`](transliterate.txt) | Honzi sample for the transliterate CLI |

## Regenerate johab texts

From the repo root (with `jczspec` installed):

```bash
PYTHONPATH=font python font/samples/build_samples.py
```

Writes the three `johab*` files here and refreshes `font/samples/demo-data.json` for the live demo page.

## Preview with the font

```bash
python3 -m http.server 8766
# http://127.0.0.1:8766/font/samples/
```

## Transliterate

```bash
python transliterate/transliterate.py -m ids < examples/transliterate.txt
python transliterate/transliterate.py -m johab < examples/transliterate.txt
```
