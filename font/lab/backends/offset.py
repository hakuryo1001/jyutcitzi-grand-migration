"""B1: affine + outline-offset weight compensation."""
from .affine import render_affine
from lab.compose.tree import BoxTree

def render_offset(tree: BoxTree, size: int = 200, k: float = 1.0) -> str:
    return render_affine(tree, size=size, weight=k)
