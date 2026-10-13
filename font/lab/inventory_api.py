"""Lab inventory payload: letters, tones, wraps, semanophores for the explorer UI."""

from __future__ import annotations

import json
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
FULL = PKG / "engine" / "full.json"
LAYOUT = REPO / "data" / "semanophores" / "layout.json"


def lab_inventory() -> dict:
    """Explorer letter inventory plus wrap slots and semanophore atoms."""
    from samples.build_samples import inventory_payload

    inv = inventory_payload()
    full = json.loads(FULL.read_text(encoding="utf-8")) if FULL.exists() else {}
    layout = json.loads(LAYOUT.read_text(encoding="utf-8")) if LAYOUT.exists() else {}

    wraps = list(full.get("wrap_classes") or ["full"])
    if "full" not in wraps:
        wraps = ["full", *wraps]
    wrap_meta = []
    for w in wraps:
        cfg = (layout.get("slots") or {}).get(w) or {}
        wrap_meta.append(
            {
                "id": w,
                "sem": cfg.get("sem"),
                "gap": cfg.get("gap"),
                "tone_mode": cfg.get("tone_mode"),
            }
        )

    by_wrap: dict[str, list[dict]] = {}
    seen: set[tuple[str, str]] = set()
    for s in full.get("semanophores") or []:
        char = s.get("char")
        wrap = s.get("wrap") or "s-left"
        if not char or not wrap:
            continue
        key = (char, wrap)
        if key in seen:
            continue
        seen.add(key)
        by_wrap.setdefault(wrap, []).append(
            {
                "char": char,
                "cp": s.get("cp"),
                "wrap": wrap,
                "is_default": bool(s.get("is_default", True)),
            }
        )
    for w, rows in by_wrap.items():
        defaults = [r for r in rows if r["is_default"]]
        alts = [r for r in rows if not r["is_default"]]
        by_wrap[w] = (defaults + alts)[:80]

    inv["wraps"] = wrap_meta
    inv["semanophores_by_wrap"] = by_wrap
    inv["page_size"] = 200
    return inv
