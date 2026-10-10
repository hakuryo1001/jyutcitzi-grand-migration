# new-jyutcitzi-code-with-semanophores-kage

Fork of the semanophore pipeline with **pure KAGE** composition (GlyphWiki-style mincho via `@kurgm/kage-engine`). Outline affine / Source Han wrap paint is not used for composed mode.

Interchange stays **IDS** (`⿱⺍丌`, `⿰亻⿱⺍丌`). KAGE names (`jcz-L-*` / `jcz-P-*` / `jcz-W-*`) are an internal display cache, like SPUA-B seats.

Composed-mode IDS follows [`../README.md`](../README.md) (unary ⺍, remaining-axis **only** exact `c[v]c`, short `/a/` = 下, syllabic **m**=五 / **ng**=乂). Wrap: one phonetic × one IDC × one radical; wrap never adds ⺍. Linear mode stays plain Unicode letters (no KAGE).

## Layout

| Path | Role |
| --- | --- |
| `syllable/` | Jyutping → IDS / glyph_id / SPUA-B (unchanged rules) |
| `kage/` | Buhin DB, `boxes.json`, `recipe.py`, `render.py`, `LETTERS.md` |
| `kage/buhin/` | `letters.json`, `radicals.json`, `generated.json` |
| `vendor/` | Pinned `@kurgm/kage-engine` 0.7.0 + Node render CLIs |
| `tools/` | GlyphWiki import, author check, KAGE glyphs, gallery, font |
| `glyphs/kage/` | Batch SVG output |
| `fonts/` | Optional TTF from KAGE SVGs (SPUA-B seats) |

## Build

```bash
cd new-jyutcitzi-code-with-semanophores-kage

# 1) Seed letter + radical buhin from GlyphWiki dump (downloads once)
python3 tools/build_kage_db.py
python3 tools/author_check.py

# 2) Phonetic recipes → SVG (matrix 350 + classical/extended packs)
python3 tools/generate_matrix_samples.py
python3 tools/generate_glyphs.py   # optional fuller pack

# 3) Live KAGE gallery (Juggle / Randomize)
python3 tools/generate_semanophore_gallery.py
python3 -m http.server
# open http://localhost:8000/glyphs/semanophore-gallery.html

# 4) Optional font pack (FontForge); IDS / maps unchanged
python3 tools/build_maps.py
python3 tools/build_font.py
python3 tools/test_syllable.py
```

Needs: Python 3, Node.js, `fonttools`; FontForge CLI for TTF. Use **pnpm** for any JS deps (`minimumReleaseAge: 1440`); this package vendors the engine as a packed copy under `vendor/kage-engine/`.

Authoring: edit strokes in [kurgm/kage-editor](https://github.com/kurgm/kage-editor); checklist in `kage/LETTERS.md`.

## Naming

| Kind | Pattern | Example |
| --- | --- | --- |
| Letter atom | `jcz-L-{glyph}` | `jcz-L-比` |
| Phonetic | `jcz-P-{letters}` | `jcz-P-臼子厶` |
| Wrap | `jcz-W-{idc}-{rad}-{letters}` | `jcz-W-⿰-亻-比乍` |
| Radical | GlyphWiki id / `jcz-R-{char}` | `u4ebb-01` |

## Gallery

Client loads `kage.min.js` + slim buhin JSON and rebuilds wrap `99:` recipes on juggle/randomize (no affine SVG merge).
