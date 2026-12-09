# Samples (rendition)

HTML / PNG / RTF demos for the johab fonts. **Example texts** live under
[`../../examples/`](../../examples/).

## Fonts

| Face | TTF | CSS / family |
| --- | --- | --- |
| Source Han Sans | `../dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf` | Jyutcitzi Johab Sans |
| Source Han Serif | `../dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf` | Jyutcitzi Johab Serif |
| PMingLiU | `../dist/pmingliu/JyutcitziJohabPmingliu-Regular.ttf` | Jyutcitzi Johab PMingLiU |

## Preview

```bash
# from repo root
python3 -m http.server 8766
# http://127.0.0.1:8766/font/samples/
```

Regenerate example texts + `demo-data.json`:

```bash
PYTHONPATH=font python font/samples/build_samples.py
```

## Files here

| File | Role |
| --- | --- |
| `index.html` | Lab pick column (slots, letters, wrap, radicals); cells are the dist font |
| `demo-data.json` | Explorer payload (inventory + curated cases) |
| `cmp-three-faces.png` | Sans / Serif / PMingLiU strip |
| `rendition-hbview.png` | HarfBuzz Sans render |
| `*.rtf`, `_cmp_*`, `_hb*` | TextEdit / scratch comparisons |
