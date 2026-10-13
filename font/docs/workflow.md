# Johab workflow

## Invariants

1. **One chain, one carrier, and it is last.** Overlay GSUB glyphs; exactly one glyph (the last) has advance 1000. Toneless unwrapped → last phonetic. Toned → tone. Wrapped → semanophore.
2. **All ink stays in the cell.** Phonetic ⊂ FIT/inner; tone ⊂ TONE; sem ⊂ sem box; pairwise clearance ≥ gap.
3. **The engine moves nothing.** GDEF (all glyphs class 1) + no-op GPOS under `mark`/`mkmk`/`kern` so Mn fallback never runs.
4. **Geometry is data.** Boxes live in `font/rules/<base>/{default,designed}.json` (phonetic rules + wrap `layout` together). `default.json` is absolute L0; Lab **Save to repo** writes only `designed.json`. Code only nests. See generated `wiki/geometry.md`.
5. **Glyph identity is (atom, box).** `BoxRegistry` dedupes variants; names are logical → physical.
6. **Nothing ships without the oracle and the sheet.** Position oracle green + contact sheet inspected + budget report.

## Recipes

### Add a radical

1. Edit `data/semanophores/all.json` (membership only).
2. `python -m jczspec.cli check-semanophores` (and `--fix` to a copy if cleaning).
3. `python -m jczspec.cli enumerate-wraps`
4. Rebuild the face(s); run `test_geometry.py --expect-green`; regenerate the contact sheet; commit.

### Tune a look

Fast loop: `PYTHONPATH=font python font/lab/server.py` → edit FIT/TONE/cell in the browser → **Build slice** (scratch TTF under `font/lab/scratch/`) → eyeball against 漢 → **Apply to repo** when happy.

Then change lands in `font/rules/<base>/designed.json` — never FEA or glyph-drawing code. Regenerate `wiki/geometry.md` via `python -m jczspec.cli write-geometry` and run the full rebuild + oracle + sheet.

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
2. From repo root: `swift font/tools/install_macos_fonts.swift font` (command SSoT: [wiki/build.md](../../wiki/build.md)).
3. Confirm the installer prints three family → `~/Library/Fonts/…` lines; quit/reopen TextEdit / Squirrel.
4. If Font Book shows a ghost (“already installed”, grey Replace) after a manual delete: quit Font Book and re-run the installer — do not delete-only.

A font rebuild does **not** require RIME `build_dicts` or Deploy.

To see what any combination does now, read `wiki/geometry.md`. To change it, follow the annotation to the JSON key.

## Gates

| When | Gate |
| --- | --- |
| Every commit | Oracle green (hb + CoreText on macOS); `budget.py` PASS; contact sheet eyeballed |
| Release | Manual Word / Notepad / DirectWrite checklist in `font/engine/results/` |

Build commands: [wiki/build.md](../../wiki/build.md). Agent rules: [AGENTS.md](../../AGENTS.md).
