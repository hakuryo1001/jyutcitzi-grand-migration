"""B2: KAGE stroke-level backend (optional placeholder)."""

from __future__ import annotations

from lab.compose.tree import BoxTree
from lab.backends.affine import render_affine


def render_kage(tree: BoxTree, size: int = 200) -> str:
    """Fall back to affine preview if KAGE glue is not wired for this tree."""
    # Full KAGE rendering is wired when E1 runs; placeholder shares affine geometry.
    svg = render_affine(tree, size=size, weight=0.0)
    return svg.replace("#1a3c8a", "#333")  # visual distinction for B2 arm
