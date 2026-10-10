"""B1K: B1 applied to KAGE-rendered outlines (control for E1)."""
from lab.compose.tree import BoxTree
from .kage import render_kage
from .offset import render_offset

def render_b1k(tree: BoxTree, size: int = 200, k: float = 1.0) -> str:
    # Placeholder: offset styling on KAGE-coloured affine
    return render_offset(tree, size=size, k=k).replace("#1a3c8a", "#334433")
