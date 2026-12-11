# Agent guidance — Jyutcitzi johab

## Read first

1. [README.md](README.md) — orthography ruleset
2. [wiki/Home.md](wiki/Home.md) — layers, pipeline, packages
3. [wiki/build.md](wiki/build.md) — setup, build, and test commands (single source of truth)
4. [font/docs/workflow.md](font/docs/workflow.md) — invariants and recipes
5. [wiki/geometry.md](wiki/geometry.md) — combination geometry reference (generated)

## Build and verify

Follow [wiki/build.md](wiki/build.md). After a font change, also run:

```bash
PYTHONPATH=font python font/tests/shaping/test_geometry.py
PYTHONPATH=font python font/tools/contact_sheet.py
PYTHONPATH=font python font/build/budget.py
```

### macOS: install faces for TextEdit / Squirrel

After a rebuild, do **not** rely on Font Book’s Install/Replace alone:

```bash
swift font/tools/install_macos_fonts.swift font   # from repo root
```

Then quit/reopen TextEdit (and Squirrel if open). A **font-only** rebuild does not need `build_dicts` or RIME Deploy.

### macOS: sync johab RIME beside classical schemas

When schemas, dicts, or Lua wrap data change (not for a font-only rebuild):

```bash
python rime/tools/build_dicts.py                  # only when tables / wrap inventory changed
python rime/tools/install_macos_rime.py           # copy jcz_* + lua; merge customs; Deploy
```

Does **not** overwrite `jyutcitzi_*`, `installation.yaml`, `user.yaml`, or replace `default.custom.yaml` / `squirrel.custom.yaml` wholesale.

## Invariants

1. **One carrier.** Exactly one glyph in a composed cluster has advance 1000. Toneless unwrapped: the last phonetic, and it is last. Toned unwrapped: that same phonetic; the tone follows with advance 0 and its outline drawn one em to the left. Wrapped: the semanophore, and it is last.
2. **The square stays unshrunk; the tone sits outside its ink.** Phonetic and radical keep their toneless boxes and stay inside the cell. The tone sits in the TONE box, outside the square's ink, and inside the line box (`hhea` / `usWin`).
3. **The engine moves nothing.** GDEF marks all glyphs as base; GPOS has a no-op under `mark`/`mkmk`/`kern` so shapers do not fallback-position Mn tones.
4. **Geometry is data.** Layout boxes live in `font/rules/<base>/{default,designed}.json`. Per-atom `design_box` and the declared `design_grid` live in `font/rules/<base>/glyphs.json`. Code only nests. See [font/docs/placement.md](font/docs/placement.md).
5. **Glyph identity is (atom, box, source frame).** Variants dedupe by geometry, not by template/slot name. Most specific `design_box` wins: family override, then face-wide, then the design grid. The source frame is part of the key only when a family override differs from face-wide; with no overrides, names and count stay identical.
6. **Nothing ships without the oracle and the sheet.** Position oracle green + contact sheet regenerated and inspected + budget report.

## Definition of done

- Geometry oracle green on HarfBuzz (and CoreText on macOS) **with shaped positions**, not glyph names alone.
- Contact sheet regenerated under `font/dist/<base>/sheet.png` and eyeballed.
- Budget report attached / printed.
- Never report PASS from a test you did not run in this session.
- Glyph-name shaping tests alone are **not** done.

## Do not

- Rewrite `data/semanophores/all.json` in place (`check-semanophores --fix` writes a copy).
- Change tone/seat **encoding** (`jczspec`, `spec/seat_indexes.json`, RIME dicts) to fix a **rendering** problem.
- Add a new mechanism when the fix is a number in `designed.json` (or `default.json` for L0).
- Edit generated FEA or `font/dist/` by hand.
- Copy constants between modules — load from JSON / `tone_fit` loader.
- Delete TTFs from `~/Library/Fonts/` without unregistering / re-running the swift installer (creates Font Book ghosts; Replace greys out).
- Point install scripts at stale `JyutcitziJohab-Regular.ttf` — dist faces are `*Sans*`, `*Serif*`, `*Pmingliu*`.
- Treat Font Book “Install” as the only install path; after a rebuild use the swift installer and verify families resolve.
- Redeploy RIME dicts to pick up a **font** rebuild (encoding unchanged; reinstall the TTF + relaunch apps).
- Commit the joiner spelling when a syllable has no seat. The IME uses **`to_johab_commit`**: a seat plus the tone when the shape is closed-set; otherwise the first letter, one continuation selector per later letter, then the tone. A radical is the selector pair after that. N `x`s pick wrap family N. Menu order: [wiki/rime.md](wiki/rime.md). The failures that produced this are rows N and O in [font/docs/defects.md](font/docs/defects.md).

## History (two lines)

Tones failed across four sessions because placement was never tested after shaping, and a carrier-advance fix was lost in a refactor. Unseated squares failed the same way: `ccmp` drew one carrier while Backspace deleted letters, and a wrap-only matrix stayed green. A one-to-two selector substitution also drew a letter the user had not typed, because letter marks and radical selectors share code points. Findings belong in `font/docs/defects.md` and `font/engine/results/`. Font Book ghosts + wrong install paths made “installed” fonts invisible to TextEdit — use `font/tools/install_macos_fonts.swift`, then quit the app that is still drawing the old face.
