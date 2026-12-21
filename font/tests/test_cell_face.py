#!/usr/bin/env python3
"""cell.face loader: declared box, else the design grid (compile parity)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from build.geometry_docs import cell_face_for, design_grid_for, load_designed_doc


FACES = (
    "source-han-sans-regular",
    "source-han-serif-regular",
    "pmingliu",
    "babelstone-han",
)


def test_fallback_is_design_grid() -> None:
    for base in FACES:
        cell = (load_designed_doc(base).get("cell") or {})
        face = cell.get("face") if isinstance(cell, dict) else None
        got = cell_face_for(base)
        grid = design_grid_for(base)["font"]
        if isinstance(face, (list, tuple)) and len(face) == 4:
            assert got == tuple(float(x) for x in face), (base, got, face)
        else:
            assert got == grid, (base, got, grid)


def test_face_box_is_inside_or_on_em_when_declared() -> None:
    for base in FACES:
        cell = load_designed_doc(base).get("cell") or {}
        if not (isinstance(cell, dict) and cell.get("face")):
            continue
        x0, y0, x1, y1 = cell_face_for(base)
        assert x1 > x0 and y1 > y0
        # Side bearings: the square must not spill past the em.
        assert x0 >= 0.0 - 1e-6, (base, x0)
        assert x1 <= 1000.0 + 1e-6, (base, x1)


def main() -> int:
    fails = 0
    for fn in (test_fallback_is_design_grid, test_face_box_is_inside_or_on_em_when_declared):
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
            fails += 1
    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
