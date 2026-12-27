# Samples (rendition)

HTML / PNG / RTF demos for the johab fonts. **Example texts** live under
[`../../examples/`](../../examples/).

## Fonts

| Face | TTF | CSS / family |
| --- | --- | --- |
| Source Han Sans | `../dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf` | Jyutcitzi Johab Sans |
| Source Han Serif | `../dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf` | Jyutcitzi Johab Serif |
| PMingLiU | `../dist/pmingliu/JyutcitziJohabPmingliu-Regular.ttf` | Jyutcitzi Johab PMingLiU |
| Old specimen | `../dist/contrast/JyutcitziJohabOld-Regular.ttf` | Jyutcitzi Johab Old Specimen |

The old specimen is an edition of the inventory, not a fourth foundry. Its radicals are the first menu page of `x` (unchanged), `xx` (other thickness), and `xxx` (moved to the bottom). The `xxxx` page is missing. `python font/contrast/build.py` writes the font and `contrast.json`. [editions.html](editions.html) sets one commit in that file and in shipping Sans, and lists one radical from each of those pages. The macOS installer does not register it.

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
| `specials.html` | The four reserved specials seats at `U+10F200`–`U+10F203` on all four faces |
| `specials-scratch.html` | Throwaway scratch fonts for iterating those four drawings. Rebuild with `PYTHONPATH=font python font/tools/build_specials_scratch.py` |
| `editions.html` | One IME commit in the old specimen and in shipping Sans |
| `demo-data.json` | Explorer payload (inventory + curated cases) |
| `cmp-three-faces.png` | Sans / Serif / PMingLiU strip |
| `rendition-hbview.png` | HarfBuzz Sans render |
| `*.rtf`, `_cmp_*`, `_hb*` | TextEdit / scratch comparisons |
