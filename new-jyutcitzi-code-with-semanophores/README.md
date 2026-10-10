# new-jyutcitzi-code-with-semanophores

Fork of the new jyutcitzi pipeline with **semanophore wrap** layout and a live gallery.

Composed-mode IDS follows [`../README.md`](../README.md) (unary ⺍, remaining-axis **only** exact `c[v]c`, short `/a/` = 下, syllabic **m**=五 / **ng**=乂). Wrap rules: one phonetic × one IDC × one radical from [`../semanophores/all.json`](../semanophores/all.json) classified slots; wrap never adds ⺍.

## Layout

| Path | Role |
| --- | --- |
| `layout/` | Phonetic compositor + `wrap_one()` (⿰–⿺; surround geometry is first-cut) |
| `syllable/` | Jyutping → composed IDS / glyph_id / SPUA-B |
| `tools/` | maps, glyphs, font, matrix samples, **semanophore gallery** |
| `glyphs/` | atoms, syllables, wrap-atoms, gallery HTML/JSON |
| `fonts/` | `JyutcitziSPUAB-Regular.ttf` (phonetics only; no wrap seats) |

## Semanophore gallery

Does **not** prebake phonetic × radical. The 350 matrix samples (`all.txt`) are wrapped live in the browser against every classified slot.

```bash
cd new-jyutcitzi-code-with-semanophores
python3 tools/generate_semanophore_gallery.py
python3 -m http.server
# open http://localhost:8000/glyphs/semanophore-gallery.html
```

- **Juggle** — advance every card to the next wrap (shared index).
- **Randomize** — independent random wrap per card.
- IDC / slot filters limit which wraps juggle/randomize over.
- Missing rare radicals show a “no outline” tile (do not invent strokes).

## Build (phonetic pipeline)

```bash
cd new-jyutcitzi-code-with-semanophores
python3 tools/build_maps.py
python3 tools/generate_glyphs.py
python3 tools/build_font.py
python3 tools/test_syllable.py
```

Needs: Python 3, `fonttools`, FontForge CLI.
