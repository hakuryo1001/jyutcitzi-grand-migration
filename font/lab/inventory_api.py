"""Lab inventory payload: letters, tones, wraps, semanophores for the explorer UI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jczspec.semanophores import load_classified_inventory
from jczspec.wrap_encode import MissingMirror, encode_semanophore
from lab.semanophore_compose import EXPERIMENTAL_JSON

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent

# Match jczspec.cli enumerate-wraps DEFAULT_SEM when designed.json lacks a slot.
DEFAULT_SEM = {
    "s-left": [0.0, 0.0, 0.33, 1.0],
    "s-right": [0.67, 0.0, 0.33, 1.0],
    "s-top": [0.0, 0.0, 1.0, 0.33],
    "s-bottom": [0.0, 0.67, 1.0, 0.33],
    "s-surrounding": [0.0, 0.0, 1.0, 1.0],
    "s-cap": [0.0, 0.0, 1.0, 0.33],
    "s-cup": [0.0, 0.67, 1.0, 0.33],
    "s-left-parentheses": [0.0, 0.0, 0.28, 1.0],
    "s-top-left-cover": [0.0, 0.0, 1.0, 1.0],
    "s-top-right-cover": [0.0, 0.0, 1.0, 1.0],
    "s-bottom-left-support": [0.0, 0.0, 1.0, 1.0],
}


def _mirror_for(char: str, wrap: str) -> str | None:
    """Display mirror the dist font shapes, or None when it must not be committed."""
    try:
        return encode_semanophore(char, wrap)
    except (MissingMirror, ValueError):
        return None


def _by_wrap_from_classified(classified: dict[str, Any]) -> dict[str, list[dict]]:
    by_wrap: dict[str, list[dict]] = {}
    for row in classified.get("slots") or []:
        slot = row["slot"]
        records = row.get("records") or [
            {"char": ch, "thickness": None} for ch in row["radicals"]
        ]
        by_wrap[slot] = [
            {
                "char": rec["char"],
                "cp": ord(rec["char"]),
                "wrap": slot,
                "thickness": rec.get("thickness"),
                "is_default": True,
                "mirror": _mirror_for(rec["char"], slot),
            }
            for rec in records
        ]
    return by_wrap


def lab_inventory() -> dict:
    """Explorer letter inventory plus wrap slots and semanophore atoms from all.json."""
    from build.geometry_docs import load_layout_for_base
    from samples.build_samples import inventory_payload

    inv = inventory_payload()
    layout = load_layout_for_base("source-han-sans-regular")
    classified = load_classified_inventory()

    wrap_meta = [{"id": "full", "sem": None, "gap": None, "tone_mode": None}]
    by_wrap = _by_wrap_from_classified(classified)
    for row in classified["slots"]:
        slot = row["slot"]
        cfg = (layout.get("slots") or {}).get(slot) or {}
        wrap_meta.append(
            {
                "id": slot,
                "sem": cfg.get("sem", DEFAULT_SEM.get(slot)),
                "gap": cfg.get("gap", 0.02),
                "tone_mode": cfg.get("tone_mode", "nest"),
                "by_class": row.get("by_class"),
            }
        )

    inv["wraps"] = wrap_meta
    inv["semanophores_by_wrap"] = by_wrap
    inv["experimental_by_wrap"] = (
        _by_wrap_from_classified(load_classified_inventory(EXPERIMENTAL_JSON))
        if EXPERIMENTAL_JSON.is_file()
        else {}
    )
    inv["unclassified"] = list(classified["unclassified"])
    inv["page_size"] = 200
    return inv
