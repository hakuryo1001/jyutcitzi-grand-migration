"""Per-atom design_box resolution and fit-to-ink (glyph-store layer).

Margin lives only in the region mapping (``cell_box_to_font`` tuck + pad).
``fit_to_ink`` returns raw ink bounds with no added margin — adding pad here
would double-inset (same class of error as ``old slot × letter_fracs``).
"""

from __future__ import annotations

from typing import Literal

from build.geometry_docs import (
    atom_design_box,
    atom_ink_at_set,
    design_grid_for,
    load_glyphs_doc,
    write_glyphs_doc,
)

SourceKind = Literal["font", "font_fb", "svg"]


def fit_to_ink(ink: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Raw ink bounds → design_box. No margin."""
    x0, y0, x1, y1 = (float(v) for v in ink)
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"degenerate ink {ink}")
    return (x0, y0, x1, y1)


def resolve_design_box(
    base: str,
    atom: str,
    *,
    source: SourceKind = "font",
    svg_ink: tuple[float, float, float, float] | None = None,
) -> tuple[float, float, float, float]:
    """Return the src_box for placement.

    Explicit ``atoms.<atom>.design_box`` wins. Otherwise:
    - font / font_fb → declared design_grid
    - svg → frozen svg_ink (must be provided or pre-seeded)
    """
    explicit = atom_design_box(base, atom, source=source)
    if explicit is not None:
        return explicit
    grid = design_grid_for(base)
    if source == "font":
        return grid["font"]
    if source == "font_fb":
        return grid["font_fb"]
    # svg default: caller must pass today's ink (or it was seeded into glyphs.json)
    if svg_ink is not None:
        return tuple(float(x) for x in svg_ink)
    # Last resort: full font grid (should not happen after seeding)
    return grid["font"]


def stale_design_boxes(
    base: str,
    current_ink: dict[str, tuple[float, float, float, float]],
    *,
    tol: float = 0.5,
) -> list[dict]:
    """Atoms whose ink diverged from ``ink_at_set`` since the design_box was written."""
    out: list[dict] = []
    doc = load_glyphs_doc(base)
    atoms = doc.get("atoms") or {}
    for atom, entry in atoms.items():
        if not isinstance(entry, dict):
            continue
        recorded = entry.get("ink_at_set")
        if not (isinstance(recorded, (list, tuple)) and len(recorded) == 4):
            continue
        cur = current_ink.get(atom)
        if cur is None:
            continue
        rec = tuple(float(x) for x in recorded)
        if any(abs(rec[i] - cur[i]) > tol for i in range(4)):
            out.append(
                {
                    "atom": atom,
                    "ink_at_set": list(rec),
                    "current_ink": list(cur),
                    "design_box": entry.get("design_box"),
                }
            )
    return out


def set_atom_design_box(
    base: str,
    atom: str,
    design_box: tuple[float, float, float, float],
    *,
    ink_at_set: tuple[float, float, float, float] | None = None,
) -> None:
    """Write one atom's design_box (+ optional ink_at_set) into glyphs.json."""
    doc = load_glyphs_doc(base)
    atoms = doc.setdefault("atoms", {})
    entry = dict(atoms.get(atom) or {})
    entry["design_box"] = [float(x) for x in design_box]
    if ink_at_set is not None:
        entry["ink_at_set"] = [float(x) for x in ink_at_set]
    atoms[atom] = entry
    write_glyphs_doc(base, doc)


def seed_svg_design_boxes(
    base: str,
    svg_atoms: dict[str, tuple[float, float, float, float]],
) -> int:
    """Freeze each SVG atom's current ink as its design_box + ink_at_set.

    Skips atoms that already have an explicit design_box. Returns count written.
    """
    doc = load_glyphs_doc(base)
    atoms = doc.setdefault("atoms", {})
    n = 0
    for atom, ink in svg_atoms.items():
        entry = atoms.get(atom)
        if isinstance(entry, dict) and entry.get("design_box"):
            continue
        box = list(fit_to_ink(ink))
        atoms[atom] = {"design_box": box, "ink_at_set": box, "source": "svg"}
        n += 1
    if n:
        write_glyphs_doc(base, doc)
    return n
