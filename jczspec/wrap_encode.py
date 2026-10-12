"""Semanophore wrap encoding: default codepoint + VS for alternate slots.

Each radical has a default wrap (first slot it appears in, wrapslots order).
Alternate slots append a Variation Selector (U+FE00 = VS1, …).
"""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC = REPO / "spec"

# Unicode VS1..VS16
VS_BASE = 0xFE00

# Stable wrap order for VS assignment when a radical appears in multiple slots.
WRAP_ORDER = [
    "s-left",
    "s-right",
    "s-top",
    "s-bottom",
    "s-surrounding",
    "s-cap",
    "s-cup",
    "s-left-parentheses",
    "s-top-left-cover",
    "s-top-right-cover",
    "s-bottom-left-support",
]


def load_wrapslots() -> dict:
    path = SPEC / "wrapslots.json"
    if not path.exists():
        return {"slots": []}
    return json.loads(path.read_text(encoding="utf-8"))


def radical_slot_map(wrapslots: dict | None = None) -> dict[str, list[str]]:
    """radical → ordered list of wraps it participates in."""
    wrapslots = wrapslots or load_wrapslots()
    by_rad: dict[str, list[str]] = {}
    # Prefer WRAP_ORDER, then any remaining slots in file order.
    slot_rows = {s["slot"]: s for s in wrapslots.get("slots") or []}
    ordered_slots = [s for s in WRAP_ORDER if s in slot_rows] + [
        s["slot"] for s in wrapslots.get("slots") or [] if s["slot"] not in WRAP_ORDER
    ]
    for slot in ordered_slots:
        for rad in slot_rows[slot].get("radicals") or []:
            ch = rad.strip()
            if len(ch) != 1:
                continue
            by_rad.setdefault(ch, [])
            if slot not in by_rad[ch]:
                by_rad[ch].append(slot)
    return by_rad


def default_wrap(char: str, wrapslots: dict | None = None) -> str | None:
    slots = radical_slot_map(wrapslots).get(char) or []
    return slots[0] if slots else None


def vs_for_wrap(char: str, wrap: str, wrapslots: dict | None = None) -> str | None:
    """Return VS char for (char, wrap), or None if wrap is the default (bare cp)."""
    slots = radical_slot_map(wrapslots).get(char) or []
    if not slots or wrap not in slots:
        return None
    idx = slots.index(wrap)
    if idx == 0:
        return None
    return chr(VS_BASE + (idx - 1))  # VS1 for second slot


def encode_semanophore(char: str, wrap: str | None = None, wrapslots: dict | None = None) -> str:
    """Text form of a wrapped radical: bare char, or char+VS for alternate slots."""
    wrapslots = wrapslots or load_wrapslots()
    if wrap is None:
        wrap = default_wrap(char, wrapslots) or "s-left"
    vs = vs_for_wrap(char, wrap, wrapslots)
    return char if vs is None else char + vs


def all_semanophore_rows(wrapslots: dict | None = None) -> list[dict]:
    """Flat list of {char, cp, wrap, vs, is_default} for the font / RIME."""
    wrapslots = wrapslots or load_wrapslots()
    rows: list[dict] = []
    by_rad = radical_slot_map(wrapslots)
    for char, wraps in sorted(by_rad.items(), key=lambda kv: ord(kv[0])):
        for i, wrap in enumerate(wraps):
            vs = None if i == 0 else chr(VS_BASE + (i - 1))
            rows.append(
                {
                    "char": char,
                    "cp": ord(char),
                    "wrap": wrap,
                    "vs": vs,
                    "vs_cp": ord(vs) if vs else None,
                    "is_default": i == 0,
                }
            )
    return rows


def wrapslots_with_vs(wrapslots: dict | None = None) -> dict:
    """Annotate wrapslots.json payload with per-slot VS index (1-based; 0 = default bare)."""
    wrapslots = wrapslots or load_wrapslots()
    by_rad = radical_slot_map(wrapslots)
    # Global slot → preferred VS index among multi-slot radicals (documentation).
    slot_vs: dict[str, int] = {}
    for wraps in by_rad.values():
        for i, w in enumerate(wraps):
            slot_vs.setdefault(w, i)
    out = dict(wrapslots)
    out["vs_base"] = hex(VS_BASE)
    out["wrap_vs_index"] = {w: slot_vs.get(w, 0) for w in WRAP_ORDER}
    out["note_vs"] = (
        "Per radical: first wrap in WRAP_ORDER is bare codepoint; "
        "later wraps append VS1, VS2, … (U+FE00+). RIME lists every (radical, wrap)."
    )
    return out
