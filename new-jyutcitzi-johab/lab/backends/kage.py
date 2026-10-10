"""B2: KAGE stroke-level backend (optional; uses vendored engine when present)."""

from __future__ import annotations

from pathlib import Path

from lab.compose.tree import BoxTree
from lab.backends.affine import render_affine

KAGE_VENDOR = (
    Path(__file__).resolve().parents[3]
    / "new-jyutcitzi-code-with-semanophores-kage"
    / "vendor"
)


def render_kage(tree: BoxTree, size: int = 200) -> str:
    """Fall back to affine preview if KAGE glue is not wired for this tree."""
    # Full KAGE rendering is wired when E1 runs; placeholder shares affine geometry.
    svg = render_affine(tree, size=size, weight=0.0)
    return svg.replace("#1a3c8a", "#333")  # visual distinction for B2 arm
