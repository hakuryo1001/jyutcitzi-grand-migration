"""Semanophore:phonetic split presets for the four side wraps.

Ratio is sem:phonetic. Regions abut and tile the cell (no gap).
Stored choice: layout.slots.<wrap>.split.<thickness> = "1:3"|"1:2"|"1:1".
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PKG = Path(__file__).resolve().parents[1]
SPLITS_PATH = PKG / "rules" / "splits.json"

SPLIT_WRAPS = frozenset({"s-left", "s-right", "s-top", "s-bottom"})
PRESET_LABELS = ("1:3", "1:2", "1:1")

_CACHE: dict[str, Any] | None = None


def load_splits() -> dict[str, Any]:
    global _CACHE
    if _CACHE is None:
        _CACHE = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    return _CACHE


def reload_splits() -> dict[str, Any]:
    global _CACHE
    _CACHE = None
    return load_splits()


def starting_ratio(thickness: str) -> str:
    data = load_splits()
    return str((data.get("starting") or {}).get(thickness) or "1:2")


def preset_parts(ratio: str) -> tuple[int, int]:
    data = load_splits()
    presets = data.get("presets") or {}
    parts = presets.get(ratio)
    if isinstance(parts, (list, tuple)) and len(parts) == 2:
        return int(parts[0]), int(parts[1])
    if ":" in ratio:
        a, b = ratio.split(":", 1)
        return int(a), int(b)
    return 1, 2


def stored_ratio(layout: dict | None, wrap: str, thickness: str) -> str | None:
    """Explicit chip choice, or None when unset / custom drag."""
    if not layout or wrap not in SPLIT_WRAPS or not thickness:
        return None
    slot = (layout.get("slots") or {}).get(wrap) or {}
    split = slot.get("split") or {}
    val = split.get(thickness)
    if isinstance(val, str) and val in (load_splits().get("presets") or {}):
        return val
    return None


def effective_ratio(layout: dict | None, wrap: str, thickness: str) -> str:
    """Stored chip, else starting assignment for thickness."""
    return stored_ratio(layout, wrap, thickness) or starting_ratio(thickness)


def set_split(layout: dict, wrap: str, thickness: str, ratio: str) -> None:
    if wrap not in SPLIT_WRAPS:
        raise ValueError(f"split chips only for {sorted(SPLIT_WRAPS)}")
    if ratio not in (load_splits().get("presets") or {}):
        raise ValueError(f"unknown split ratio {ratio!r}")
    slot = layout.setdefault("slots", {}).setdefault(wrap, {})
    slot.setdefault("split", {})[thickness] = ratio
    # Clear explicit boxes so the family follows the chip.
    classes = slot.get("classes")
    if isinstance(classes, dict):
        classes.pop(thickness, None)
    inners = slot.get("inners")
    if isinstance(inners, dict):
        inners.pop(thickness, None)
    phon = slot.get("phonetic")
    if isinstance(phon, dict):
        phon.pop(thickness, None)


def clear_split(layout: dict, wrap: str, thickness: str) -> None:
    slot = (layout.get("slots") or {}).get(wrap)
    if not isinstance(slot, dict):
        return
    split = slot.get("split")
    if isinstance(split, dict):
        split.pop(thickness, None)
    classes = slot.get("classes")
    if isinstance(classes, dict):
        classes.pop(thickness, None)
    inners = slot.get("inners")
    if isinstance(inners, dict):
        inners.pop(thickness, None)
    phon = slot.get("phonetic")
    if isinstance(phon, dict):
        phon.pop(thickness, None)


def boxes_for_ratio(
    wrap: str, ratio: str
) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float]]:
    """Return (sem_box, phonetic_inner) for wrap + ratio label."""
    sem_n, phon_n = preset_parts(ratio)
    total = float(sem_n + phon_n)
    sem_share = sem_n / total
    phon_share = phon_n / total
    if wrap == "s-left":
        return (0.0, 0.0, sem_share, 1.0), (sem_share, 0.0, phon_share, 1.0)
    if wrap == "s-right":
        return (phon_share, 0.0, sem_share, 1.0), (0.0, 0.0, phon_share, 1.0)
    if wrap == "s-top":
        return (0.0, 0.0, 1.0, sem_share), (0.0, sem_share, 1.0, phon_share)
    if wrap == "s-bottom":
        return (0.0, phon_share, 1.0, sem_share), (0.0, 0.0, 1.0, phon_share)
    raise ValueError(f"not a split wrap: {wrap}")


def sem_box_for(
    layout: dict | None, wrap: str, thickness: str
) -> tuple[float, float, float, float]:
    return boxes_for_ratio(wrap, effective_ratio(layout, wrap, thickness))[0]


def inner_box_for(
    layout: dict | None, wrap: str, thickness: str
) -> tuple[float, float, float, float]:
    return boxes_for_ratio(wrap, effective_ratio(layout, wrap, thickness))[1]


def match_preset(
    wrap: str,
    sem: tuple[float, float, float, float] | list[float],
    *,
    tol: float = 1e-3,
) -> str | None:
    """Return preset label if sem matches a preset for this wrap, else None."""
    sx, sy, sw, sh = (float(x) for x in sem)
    for label in PRESET_LABELS:
        expect, _ = boxes_for_ratio(wrap, label)
        if (
            abs(sx - expect[0]) < tol
            and abs(sy - expect[1]) < tol
            and abs(sw - expect[2]) < tol
            and abs(sh - expect[3]) < tol
        ):
            return label
    return None
