# Johab workflow

## Invariants

1. **One chain, one carrier.** Overlay GSUB glyphs; exactly one glyph has advance 1000. Toneless unwrapped → last phonetic, and it is last. Toned unwrapped → that same phonetic; the tone follows at advance 0 with ink shifted one em left. Wrapped → semanophore, and it is last.
2. **The square stays unshrunk; the tone sits outside its ink.** Phonetic and radical keep their toneless boxes inside the cell. The tone sits in the TONE box, above the square, inside the line box.
3. **The engine moves nothing.** GDEF (all glyphs class 1) + no-op GPOS under `mark`/`mkmk`/`kern` so Mn fallback never runs.
4. **Geometry is data.** Layout boxes live in `font/rules/<base>/{default,designed}.json`. Per-atom `design_box` and the declared `design_grid` live in `font/rules/<base>/glyphs.json`. `default.json` is absolute L0; Lab **Save to repo** writes only `designed.json` (layout mode) or `glyphs.json` (glyph mode). The design grid is typography-only via `font/tools/change_grid.py`. Code only nests. See [placement.md](placement.md) (including **How to edit at glyph level**) and generated `wiki/geometry.md`.
5. **Glyph identity is (atom, box, source frame).** `BoxRegistry` dedupes variants; names are logical → physical. Most specific `design_box` wins (family, then face-wide, then the design grid). The source frame is keyed only when a family override differs from face-wide; with no overrides, names and count stay identical.
6. **Nothing ships without the oracle and the sheet.** Position oracle green + contact sheet inspected + budget report.

## Recipes

### Add a radical

1. Edit `data/semanophores/all.json` (add, move slot or thickness, or remove).
2. `python -m jczspec.cli check-semanophores` (and `--fix` to a copy if cleaning).
3. `python -m jczspec.cli enumerate-wraps`
4. Rebuild the face(s); run `test_geometry.py --expect-green`; regenerate the contact sheet; commit.

### Hand-drawn slot override

Stem compensation restores stroke weight after a slot squeeze. When a particular atom in a particular slot still looks wrong, draw it:

`font/rules/<base>/overrides/<atom>@<template>.<slot>.svg`

Example: `口@D-LR.on.svg`. The same filename is also picked up from the host `chars/` or `special/` directory. That drawing is fitted into the slot as drawn. It is not run through stem compensation. Rebuild the face after adding or removing the file.

### Tune a look

Fast loop: `PYTHONPATH=font python font/lab/server.py` → edit FIT/TONE/cell in the browser → **Build slice** (scratch TTF under `font/lab/scratch/`) → eyeball against 漢 → **Apply to repo** when happy.

Then change lands in `font/rules/<base>/designed.json` — never FEA or glyph-drawing code. Regenerate `wiki/geometry.md` via `python -m jczspec.cli write-geometry` and run the full rebuild + oracle + sheet.

### Change the design grid (typography only)

Widening the grid moves every default atom. Neither lab mode can write it.

```bash
PYTHONPATH=font python font/tools/change_grid.py \
  --base source-han-sans-regular \
  --box 13,-104,993,865 \
  --reason "widen for new radical X"
```

This bumps `design_grid.version`, rebuilds the face, refreshes `_parity_baseline`, and appends a row to `font/docs/defects.md`. See [placement.md](placement.md).

### Add an inner sub-class

1. Name it under `designed.json` → `layout.slots.<slot>.subclasses[]` (changes the derived inner box).
2. Read `font/dist/budget_report.json` — `price_one_more_nest_class` / `subclasses_affordable_at_nest_price`.
3. Rebuild → oracle → sheet. Keep sub-classes rare.

### Escalation ladder (per radical)

1. Slot default (`designed.json` layout.sem/gap).
2. Free per-radical `sem` override (`slots.<slot>.radicals`) — one glyph, no new variant set.
3. Priced named sub-class only if the phonetic needs a different inner box.

### Install rebuilt faces on macOS

1. Rebuild → oracle green → sheet (above).
2. From repo root: `swift font/tools/install_macos_fonts.swift font` (command SSoT: [wiki/build.md](../../wiki/build.md)). That registers the user scope so Font Book → User lists the families.
3. Confirm the installer prints three family → `~/Library/Fonts/…` lines; quit/reopen TextEdit / Squirrel.
4. To remove: `swift font/tools/install_macos_fonts.swift font --uninstall`. If Font Book shows a ghost (“already installed”, grey Replace) after a manual delete: quit Font Book and re-run uninstall or install — do not delete-only.

A font rebuild does **not** require RIME `build_dicts` or Deploy. When schemas, dictionaries, or the wrap filter change, run `python rime/tools/build_dicts.py` (if tables changed) then `python rime/tools/install_macos_rime.py` — that syncs `jcz_*` into `~/Library/Rime` beside classical schemas (see [wiki/build.md](../../wiki/build.md)).

To see what any combination does now, read `wiki/geometry.md`. To change it, follow the annotation to the JSON key.

## Gates

| When | Gate |
| --- | --- |
| Every commit | Oracle green (hb + CoreText on macOS); `budget.py` PASS; contact sheet eyeballed |
| Release | Manual Word / Notepad / DirectWrite checklist in `font/engine/results/` |

Build commands: [wiki/build.md](../../wiki/build.md). Agent rules: [AGENTS.md](../../AGENTS.md).
