# Samples

Full phonetic johab corpus (oracle / E1 / examples weird cases) shaped by three L0 faces.

## Fonts

| Face | TTF | CSS / family |
| --- | --- | --- |
| Source Han Sans | `../dist/source-han-sans-regular/JyutcitziJohab-Regular.ttf` | Jyutcitzi Johab Sans |
| Source Han Serif | `../dist/source-han-serif-regular/JyutcitziJohab-Regular.ttf` | Jyutcitzi Johab Serif |
| PMingLiU | `../dist/pmingliu/JyutcitziJohab-Regular.ttf` | Jyutcitzi Johab PMingLiU |

## Preview

```bash
cd .. && python3 -m http.server 8766
# http://127.0.0.1:8766/samples/
```

Regenerate text: `PYTHONPATH=. python3 samples/build_samples.py`

## Files

| File | Role |
| --- | --- |
| `sample-johab-paste.txt` | One johab line per case (incl. sdwenfs + alt, wraps) |
| `examples.tsv` | Catalogue |
| `demo-data.json` | Demo payload |
| `index.html` | Face switcher + family sections |
| `cmp-three-faces.png` | Sans / Serif / PMingLiU strip |
| `rendition-hbview.png` | HarfBuzz Sans render of paste file |
