"""Host-drawn semanophores: stack or flip a face's own outlines.

Recipes live in ``font/rules/composed.json``. The drawing stays in the face
design grid; ``place_from_draw`` maps that grid into the wrap slot.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

RULES = Path(__file__).resolve().parents[1] / "rules" / "composed.json"


@lru_cache(maxsize=1)
def load_composed(path: str | None = None) -> dict:
    """Character → recipe. Missing file yields an empty book."""
    p = Path(path) if path else RULES
    if not p.is_file():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def recipe_for(atom: str, recipes: dict | None = None) -> dict | None:
    if not atom or len(atom) != 1:
        return None
    book = load_composed() if recipes is None else recipes
    row = book.get(atom)
    return row if isinstance(row, dict) else None


def recipe_parts(recipe: dict) -> list[str] | None:
    """Encoded host characters the op draws, or None when the recipe is unusable."""
    op = recipe.get("op")
    if op == "stack":
        parts = recipe.get("parts")
        if (
            isinstance(parts, list)
            and len(parts) == 2
            and all(isinstance(p, str) and len(p) == 1 for p in parts)
        ):
            return list(parts)
        return None
    if op == "flip-x":
        part = recipe.get("part")
        if isinstance(part, str) and len(part) == 1:
            return [part]
        return None
    return None


def _glyph_name(cmap, gs, ch: str) -> str | None:
    name = cmap.get(ord(ch)) if cmap else None
    if not name or name not in gs:
        return None
    return name


def _ink(gs, name: str):
    pen = BoundsPen(gs)
    gs[name].draw(pen)
    return pen.bounds


def _fit_uniform(ink, half) -> Transform | None:
    """Uniform scale of *ink* into *half*, centered. Shape is preserved."""
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    hx0, hy0, hx1, hy1 = (float(v) for v in half)
    iw, ih = ix1 - ix0, iy1 - iy0
    hw, hh = hx1 - hx0, hy1 - hy0
    if iw <= 1e-6 or ih <= 1e-6 or hw <= 1e-6 or hh <= 1e-6:
        return None
    s = min(hw / iw, hh / ih)
    ox = hx0 + (hw - iw * s) / 2.0 - ix0 * s
    oy = hy0 + (hh - ih * s) / 2.0 - iy0 * s
    return Transform(s, 0, 0, s, ox, oy)


def compose_draw(atom: str, gs, cmap, grid, recipes: dict | None = None):
    """Return ``(draw_fn, tag)`` in design-grid space, or None.

    ``stack`` puts the first part in the upper half (font y grows up) and the
    second in the lower half. ``flip-x`` mirrors one part across the grid's
    vertical center. Parts must be in this face's cmap.
    """
    recipe = recipe_for(atom, recipes)
    if recipe is None:
        return None
    parts = recipe_parts(recipe)
    if not parts:
        return None
    names = []
    for part in parts:
        name = _glyph_name(cmap, gs, part)
        if name is None or _ink(gs, name) is None:
            return None
        names.append(name)
    x0, y0, x1, y1 = (float(v) for v in grid)
    op = recipe.get("op")
    if op == "flip-x":
        name = names[0]
        mirror = Transform(-1, 0, 0, 1, x0 + x1, 0)

        def draw_flip(pen, _gs=gs, _name=name, _t=mirror):
            _gs[_name].draw(TransformPen(pen, _t))

        return draw_flip, "compose:flip-x"
    if op == "stack":
        mid = (y0 + y1) / 2.0
        halves = ((x0, mid, x1, y1), (x0, y0, x1, mid))
        placed = []
        for name, half in zip(names, halves):
            ink = _ink(gs, name)
            transform = _fit_uniform(ink, half)
            if transform is None:
                return None
            placed.append((name, transform))
        frozen = tuple(placed)

        def draw_stack(pen, _gs=gs, _parts=frozen):
            for name, transform in _parts:
                _gs[name].draw(TransformPen(pen, transform))

        return draw_stack, "compose:stack"
    return None
