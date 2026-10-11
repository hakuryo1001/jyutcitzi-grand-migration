"""Backend interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from lab.compose.tree import BoxTree


class Backend(ABC):
    name: str

    @abstractmethod
    def render(self, tree: BoxTree, size: int = 200) -> str:
        """Return SVG string."""
