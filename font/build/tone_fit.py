"""Tone-fit geometry loader: FIT box for the phonetic, TONE box for the mark.

Unit square origin is top-left, y down. Boxes load from
``font/rules/<base>/designed.json`` (key ``tone``), with legacy fallback to
``rules.json``; otherwise defaults apply (horizontal squish: phonetic width
0.80, tone top-right).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent

# Horizontal squish (legacy tone_settings scale_xy(0.8, 1)).
DEFAULT_FIT = (0.0, 0.0, 0.80, 1.0)
DEFAULT_TONE = (0.84, 0.0, 0.16, 0.30)
DEFAULT_GAP = 0.04
MIN_STROKE_RATIO = 0.75

# Module-level aliases (updated by apply_config / load for active base).
FIT_SCALE = 0.80
FIT_BOX = DEFAULT_FIT
MIN_CLEARANCE = DEFAULT_GAP
TONE_BOX = DEFAULT_TONE


def nest(
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    return (ox + ix * ow, oy + iy * oh, iw * ow, ih * oh)


def box_clearance(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    """Minimum gap between two axis-aligned boxes; 0 if they touch or overlap."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ax1, ay1 = ax + aw, ay + ah
    bx1, by1 = bx + bw, by + bh
    if ax1 <= bx:
        gap_x = bx - ax1
    elif bx1 <= ax:
        gap_x = ax - bx1
    else:
        gap_x = 0.0
    if ay1 <= by:
        gap_y = by - ay1
    elif by1 <= ay:
        gap_y = ay - by1
    else:
        gap_y = 0.0
    if gap_x == 0.0 and gap_y == 0.0:
        return 0.0
    if gap_x > 0 and gap_y > 0:
        return (gap_x**2 + gap_y**2) ** 0.5
    return max(gap_x, gap_y)


def _as_box(v: Any) -> tuple[float, float, float, float]:
    if not isinstance(v, (list, tuple)) or len(v) != 4:
        raise ValueError(f"box must be [x,y,w,h], got {v!r}")
    return (float(v[0]), float(v[1]), float(v[2]), float(v[3]))


DEFAULT_CELL_FRAME = "ideo"  # ideo = host ink union; em = typo ascender..descender


def load_tone_config(base: str | None = None, path: Path | None = None) -> dict:
    """Load tone geometry for a face.

    Returns dict with keys: fit, box (TONE), gap, marks, cell_frame, source.
    """
    cfg: dict[str, Any] = {
        "fit": DEFAULT_FIT,
        "box": DEFAULT_TONE,
        "gap": DEFAULT_GAP,
        "marks": {},
        "cell_frame": DEFAULT_CELL_FRAME,
        "source": "defaults",
    }
    data: dict[str, Any] = {}
    source_path: Path | None = path
    if source_path is None and base:
        from build.geometry_docs import designed_path, legacy_rules_path, load_designed_doc

        designed = designed_path(base)
        legacy = legacy_rules_path(base)
        if designed.exists() or legacy.exists():
            data = load_designed_doc(base)
            source_path = designed if designed.exists() else legacy
    elif source_path and source_path.exists():
        data = json.loads(source_path.read_text(encoding="utf-8"))

    if data:
        cell = data.get("cell") or {}
        if isinstance(cell, dict) and cell.get("frame") in ("ideo", "em"):
            cfg["cell_frame"] = cell["frame"]
        tone = data.get("tone")
        if tone:
            if "fit" in tone:
                cfg["fit"] = _as_box(tone["fit"])
            if "box" in tone:
                cfg["box"] = _as_box(tone["box"])
            if "gap" in tone:
                cfg["gap"] = float(tone["gap"])
            if "marks" in tone and isinstance(tone["marks"], dict):
                cfg["marks"] = tone["marks"]
            if source_path is not None:
                try:
                    cfg["source"] = str(source_path.relative_to(REPO))
                except ValueError:
                    cfg["source"] = str(source_path)
    return cfg


def apply_config(cfg: dict) -> None:
    """Publish fit/tone into module-level aliases used by gen_variants."""
    global FIT_BOX, TONE_BOX, MIN_CLEARANCE, FIT_SCALE
    FIT_BOX = cfg["fit"]
    TONE_BOX = cfg["box"]
    MIN_CLEARANCE = cfg["gap"]
    FIT_SCALE = min(FIT_BOX[2], FIT_BOX[3])


def assert_tone_fit(
    *,
    fit: tuple[float, float, float, float] | None = None,
    tone: tuple[float, float, float, float] | None = None,
    scale: float | None = None,
    gap: float | None = None,
) -> None:
    """Fail the build if a shrinking FIT would collide with TONE or thin strokes.

    When FIT is the identity (the square is unshrunk), TONE is a modifier
    beside the square and the clearance check does not apply.
    """
    fit = fit or FIT_BOX
    tone = tone or TONE_BOX
    gap_min = gap if gap is not None else MIN_CLEARANCE
    if scale is None:
        scale = min(fit[2], fit[3])
    shrinking = min(fit[2], fit[3]) + 1e-9 < 1.0
    if shrinking:
        clearance = box_clearance(fit, tone)
        if clearance + 1e-9 < gap_min:
            raise AssertionError(
                f"tone-fit clearance {clearance:.4f} < {gap_min} "
                f"(FIT={fit} TONE={tone})"
            )
        if scale + 1e-9 < MIN_STROKE_RATIO:
            raise AssertionError(
                f"tone-fit scale {scale:.4f} < stroke floor {MIN_STROKE_RATIO}"
            )


apply_config(load_tone_config())
assert_tone_fit()
