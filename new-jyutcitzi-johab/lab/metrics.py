"""M1–M4 metrics on rasterized composites."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Metrics:
    min_stroke_px: float
    min_gap_px: float
    ink_variance: float
    collision_delta: int
    legibility: float


def measure_placeholder(size: int = 48) -> Metrics:
    """Stub until Pillow raster path is wired to backend SVGs in E2."""
    return Metrics(
        min_stroke_px=1.0 * size / 48,
        min_gap_px=1.0 * size / 48,
        ink_variance=0.0,
        collision_delta=0,
        legibility=1.0,
    )
