"""B0/B1: affine transform of letter outlines (placeholder rectangles for now)."""

from __future__ import annotations

from lab.compose.tree import BoxTree


def render_affine(tree: BoxTree, size: int = 200, weight: float = 0.0) -> str:
    """Render box tree as SVG. weight>0 approximates B1 outline offset (stroke)."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 1 1">']
    parts.append('<rect width="1" height="1" fill="#fafafa" stroke="#ccc" stroke-width="0.01"/>')
    if tree.wrap_inner and tree.wrap and tree.wrap != "full":
        x, y, w, h = tree.wrap_inner
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="#88a" stroke-width="0.01"/>')
    sw = 0.02 + 0.01 * weight
    for n in tree.nodes:
        x, y, w, h = n.box
        # map into wrap_inner if present
        if tree.wrap_inner and tree.wrap and tree.wrap != "full":
            ix, iy, iw, ih = tree.wrap_inner
            x, y, w, h = ix + x * iw, iy + y * ih, w * iw, h * ih
        label = n.atom or n.role
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" '
            f'stroke="#1a3c8a" stroke-width="{sw}"/>'
            f'<text x="{x + w/2}" y="{y + h/2}" font-size="{min(w,h)*0.4}" '
            f'text-anchor="middle" dominant-baseline="middle">{label}</text>'
        )
    if tree.semanophore:
        parts.append(
            f'<text x="0.05" y="0.1" font-size="0.12">{tree.semanophore}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)
