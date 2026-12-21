# Jyutcitzi placement: two layers, one source of truth

Engineering memo, revised · 17 Oct 2026 · Supersedes "Tight ink in component slots"

## Decision

Do not build "Tight ink in component slots" as written. It fixes a lab annoyance by
changing the transform model, and that breaks two rules this face depends on:
designers only draw letters, and every member of a class shares one linear transform.

Build this instead:

1. Split placement into two layers with different owners: glyph authoring (designers)
   and johab layout (the typography team).
2. Give each atom an optional `design_box`. That is how a letter gets bigger inside
   the same slot.
3. Make the lab one tool with one toggle between two modes, one per layer. Each mode
   can write only its own store.

Existing faces are unchanged by construction, so nothing is migrated. This face will
be extended by many hands over decades, so stability outranks lab convenience: adding
or redrawing one letter must never silently move another.

## Terms

- **Atom:** one letter or radical, drawn once.
- **Design grid:** a declared rectangle per face on which every atom is drawn.
- **design_box:** the extent an atom is meant to occupy on the design grid. Default:
  the whole grid.
- **Class:** the pair (IDC slot, family), for example left-right thin. A class owns
  one region and one transform.
- **Region:** where a class's members land in the cell.
- **Detach:** a per-atom slot override. It is the exception path.

## Principles

1. Designers draw letters. They never position, never think about bounding boxes,
   never think about combinations.
2. Layout belongs to the johab class tables. Same class, same transform, applied
   identically to every member.
3. Exceptions exist, but they are explicit, counted and reported.
4. Glyph identity is (atom, box, source frame). A family override that differs
   from face-wide is a counted exception; it does not invent a second scale
   parameter. With no overrides, names and count stay identical.
5. A number the designer did not author comes from a declared constant, never from
   whatever else is in the inventory.
6. One placement spec, with every implementation tested against it.

## Code review findings (17 Oct 2026)

Verified before coding:

1. **`union_ideo_box` was recomputed on every build** from the inventory's ink plus
   a 2% UPM pad. With `cell.frame: "ideo"` it also became `cell_frame`, so adding a
   letter moved every glyph. The lab recomputed it a second time
   (`ideo_for_atoms` / `outlines.py`) over a different atom set — a second drift
   source. Freezing a declared `design_grid` in `glyphs.json` replaces both.
2. **SVG atoms already fit their own ink** (`src_box = svg_ink` in
   `compile_real.py`). That path predates the tight-ink work (11–12 Oct). For
   parity their default `design_box` is the frozen svg_ink value. A stale-box check
   (`ink_at_set`) flags a redrawn SVG that would silently stop filling its region.
3. **`font/build/` was not tracked by git** (`.gitignore` had bare `build/`). The
   two-store diff story requires the compiler under version control
   (`/build/` plus `!font/build/`).
4. **An aborted tight-ink run** left migrated `designed.json` files (parked on
   `wip/tight-ink-migration`) but the placement code was reverted. Phase 0 audits
   the three call sites and rebuilds a deterministic parity baseline before any
   further change.

## Placement pipeline

1. The atom is drawn on the design grid by a designer.
2. Its `design_box` says which extent counts as the letter. Default: the whole grid.
3. The class transform `(sx, sy, anchor)` maps `design_box` onto the class region.
   It is identical for every member of the class.
4. The region sits in the cell. The cell maps into `designed.json#cell.face`
   (font units) when that box is declared; otherwise it maps into the design
   grid. The design grid stays the source frame. Tuck and pad are the **only**
   margin inside the cell; they live in `cell_box_to_font`, not in `design_box`.
   Tones and FIT frames stay relative to the cell, so they move with the square.

The designer controls step 2 only. The typography team controls step 3 only.

## Scope (design_box)

Resolve a letter’s source frame, most specific first:

1. `atoms.<atom>.families.<family>.design_box` — this structure family
2. `atoms.<atom>.design_box` — face-wide
3. the face’s design grid

**Family id** (one per letter-shape family; D-LR and D-TB merge):

- `classical` — D-LR, D-TB
- `RA`, `U`
- `NC.c{n}`, `CO.h{n}`, `CC.o{n}c{m}` — from `structure_id_for`

Wraps, thicknesses, and tone-fit twins inherit their family’s box. LIN / sem /
tone glyphs stay face-wide. `placement_report` lists family overrides per face.

When a family frame differs from face-wide, glyph identity includes that source
frame so two families can share a placed box without sharing the wrong outline.

**Fit to ink** returns the atom's raw ink bounds with no added margin. Adding tuck
or pad into `design_box` would double-inset (the same class of error as
`old slot × letter_fracs`). After fit-to-ink, the gap between ink and region edge
equals exactly one tuck (on shared edges) plus pad.

## Two stores

| Store | Holds | Written by | Location |
| --- | --- | --- | --- |
| Layout store | Class tables, tone and FIT frames, detach overrides | Layout mode | `designed.json` |
| Glyph store | Face-wide + per-family `design_box`, declared `design_grid` | Glyph mode (grid is typography-only via `change_grid.py`) | `glyphs.json` |

## Grid change procedure

The design grid is versioned. Neither lab mode can write it. The only writer is:

```bash
PYTHONPATH=font python font/tools/change_grid.py --base <face> --box x0,y0,x1,y1 --reason "…"
```

That bumps `design_grid.version`, rebuilds the face, emits the full-face diff,
regenerates the parity and distortion baselines, and appends an entry to
`font/docs/defects.md`. It is a typography-team-only, full-face change.

## Lab: one tool, two modes

One toolbar toggle. Each mode is a write permission. The save path derives the
target store from the endpoint and payload, then compares it with the claimed mode.

- **Layout mode:** edits class regions; ink bounds are a thin read-only guide;
  class contact sheet; detach + exception counts.
- **Glyph mode:** edits `design_box` by dragging corners of the painted letter
  (out enlarges, in shrinks; fit to ink; re-fit for stale boxes); slot previews
  are dashed and read-only.

### How to edit at glyph level

Glyph mode does **not** move layout slots. It writes `design_box` for the
**structure family you are viewing** (e.g. classical dual, including its wraps
and toned twins). Other families keep the face-wide size. WRAP / slot
checkboxes only pick which combination you are looking at; they do not write
glyph data. **Use face-wide size** drops this family’s override.

1. **Stay on Glyph** — Confirm the Glyph tab (status “Mode: glyph”). Layout
   writes the wrong store.
2. **Open a combination** — Click a cell in the bottom family grid. That loads
   the stage scene; it does not choose which store you write.
3. **Select the letter** — Click the ink of the atom you want. You need a
   selected component with an `atom`. Until then the UI says “Select a letter
   to edit its design_box.”
4. **Read the two boxes**
   - **Solid** outline + **corner handles** sit on the painted letter (what you
     drag). Out enlarges the letter; in shrinks it.
   - **Dashed** rectangle: layout slot preview only — drag does nothing to it
     here.
5. **Edit**
   - Drag a **corner handle** on the letter (default Aspect lock on).
     Drag an **edge** to scale only horizontally or only vertically
     (Aspect lock does not apply to edges). Uncheck Aspect lock if a
     corner should also scale non-uniformly. The saved `design_box` is
     the source frame that produces that paint.
   - **Fit to ink**: set `design_box` to that letter’s raw ink (no tuck/pad;
     margin stays in the layout pipeline). The letter fills the slot.
   - **Re-fit**: same refresh when the letter was redrawn and the box is
     flagged stale.
   - Body-drag does **not** move the letter in Glyph mode (selection only).
6. **Persist** — Scratch updates as you edit. Use Review changes, then Save to
   repo to write `font/rules/<face>/glyphs.json`.

Fit-to-ink is the usual first move for a sparse letter.

Do not resize hoping to change WRAP / left-right regions (use Layout). Do not
use detach / “Edit this letter only” in Glyph mode. Do not change the design
grid in the lab — only `font/tools/change_grid.py`.

After a glyph edit, flip a few family cells **in the same structure family**:
those should show the new fill; RA / CC / other families should not. Then
Review → Save when the scratch diff looks right.

## Phonetic region vs sem box

On partition wraps (`s-left`, `s-right`, `s-top`, `s-bottom`, `s-cap`, `s-cup`),
layout stores an optional phonetic region that may overlap the sem band. The sem
box itself is unchanged. Layout mode edits the shared edge only. Glyph mode does
not write it.

Thickness is the subtype: edits while viewing `s-left` + thin write
`classes.thin`, `inners.thin`, and `phonetic.thin.<Template.slot>` — not medium
or thick, and not the shared face-wide template slots.

## What we are not doing

- Not fitting every letter to its own ink by default.
- Not migrating `designed.json`.
- Not clamping or letterboxing scale. Distortion is reported, not blocked.
- Not adding a second scale parameter to glyph identity.
- Not changing tones, FIT, or the johab square.
- Not building two tools or two switches.
- Not letting either mode write the other's store.

## Designer contract

A future designer works only in glyph mode and learns one rule: draw the letter at
the size you intend, on the design grid, with the weight you intend. If it reads
too small in its class, use "fit to ink" or drag a corner of the painted letter
outward. Layout mode, and
with it every slot, belongs to the typography team.
