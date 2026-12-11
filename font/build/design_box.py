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

SourceKind = Literal["font", "font_fb", "font_peer", "svg"]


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
    family: str | None = None,
    doc: dict | None = None,
    peer_grid: tuple[float, float, float, float] | None = None,
) -> tuple[float, float, float, float]:
    """Return the src_box for placement.

    Most specific first: family override, then face-wide ``design_box``.
    Otherwise:
    - font → this face's design_grid
    - font_peer → the other traditional face's design_grid (``peer_grid``)
    - font_fb → Sans design_grid, used only after the peer misses
    - svg → design_grid.svg if declared, else frozen svg_ink
    """
    explicit = atom_design_box(base, atom, source=source, family=family, doc=doc)
    if explicit is not None:
        return explicit
    grid = design_grid_for(base) if doc is None else _grid_from_doc(doc, base)
    if source == "font":
        return grid["font"]
    if source == "font_peer" and peer_grid is not None:
        return tuple(float(x) for x in peer_grid)
    if source == "font_fb":
        return grid["font_fb"]
    if source == "svg" and grid.get("svg") is not None:
        return grid["svg"]
    if svg_ink is not None:
        return tuple(float(x) for x in svg_ink)
    return grid["font"]


def _grid_from_doc(doc: dict, base: str) -> dict:
    grid = doc.get("design_grid") if isinstance(doc.get("design_grid"), dict) else None
    if grid and isinstance(grid.get("font"), (list, tuple)) and len(grid["font"]) == 4:
        font = tuple(float(x) for x in grid["font"])
        fb = grid.get("font_fb")
        if not (isinstance(fb, (list, tuple)) and len(fb) == 4):
            fb = font
        out = {"font": font, "font_fb": tuple(float(x) for x in fb)}
        svg = grid.get("svg")
        if isinstance(svg, (list, tuple)) and len(svg) == 4:
            out["svg"] = tuple(float(x) for x in svg)
        return out
    return design_grid_for(base)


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
        cur = current_ink.get(atom)
        if cur is None:
            continue
        recorded = entry.get("ink_at_set")
        if isinstance(recorded, (list, tuple)) and len(recorded) == 4:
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
        fams = entry.get("families") or {}
        if not isinstance(fams, dict):
            continue
        for fam, fe in fams.items():
            if not isinstance(fe, dict):
                continue
            recorded_f = fe.get("ink_at_set")
            if not (isinstance(recorded_f, (list, tuple)) and len(recorded_f) == 4):
                continue
            rec_f = tuple(float(x) for x in recorded_f)
            if any(abs(rec_f[i] - cur[i]) > tol for i in range(4)):
                out.append(
                    {
                        "atom": atom,
                        "family": fam,
                        "ink_at_set": list(rec_f),
                        "current_ink": list(cur),
                        "design_box": fe.get("design_box"),
                    }
                )
    return out


def set_atom_design_box(
    base: str,
    atom: str,
    design_box: tuple[float, float, float, float],
    *,
    ink_at_set: tuple[float, float, float, float] | None = None,
    family: str | None = None,
) -> None:
    """Write one atom's design_box (+ optional ink_at_set) into glyphs.json."""
    doc = load_glyphs_doc(base)
    atoms = doc.setdefault("atoms", {})
    entry = dict(atoms.get(atom) or {})
    box = [float(x) for x in design_box]
    if family:
        fams = dict(entry.get("families") or {})
        fe = dict(fams.get(family) or {})
        fe["design_box"] = box
        if ink_at_set is not None:
            fe["ink_at_set"] = [float(x) for x in ink_at_set]
        fams[family] = fe
        entry["families"] = fams
    else:
        entry["design_box"] = box
        if ink_at_set is not None:
            entry["ink_at_set"] = [float(x) for x in ink_at_set]
    atoms[atom] = entry
    write_glyphs_doc(base, doc)


def delete_family_design_box(base: str, atom: str, family: str) -> None:
    """Drop one structure-family override. Leaves the face-wide box."""
    doc = load_glyphs_doc(base)
    atoms = doc.get("atoms") or {}
    entry = atoms.get(atom)
    if not isinstance(entry, dict):
        return
    fams = entry.get("families")
    if not isinstance(fams, dict) or family not in fams:
        return
    del fams[family]
    if not fams:
        entry.pop("families", None)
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
