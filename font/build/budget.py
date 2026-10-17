#!/usr/bin/env python3
"""Glyph budget gate: fixed + inner-box sets + radical outlines; price of one class."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

RESERVE = 1500
CAP = 65535

# Measured / structural fixed costs (per face — faces do not multiply).
SEAT_GLYPHS = 9102
DUAL_CACHE = 1140  # unwrapped classical dual caches only
# Linear letters + Mn/legacy tones + joiner + specials ≈ counted at compile.


def _count_radicals(all_json: Path) -> dict:
    data = json.loads(all_json.read_text(encoding="utf-8"))
    memberships = 0
    unique: set[str] = set()
    for groups in data.get("classified", {}).values():
        for radicals in groups.values():
            for r in radicals:
                if isinstance(r, str) and r.strip() and len(r.strip()) == 1:
                    memberships += 1
                    unique.add(r.strip())
    for r in data.get("unclassified", []) or []:
        if isinstance(r, str) and r.strip() and len(r.strip()) == 1:
            unique.add(r.strip())
    return {
        "memberships": memberships,
        "unique_radicals": len(unique),
        # One outline per (radical, slot) membership + one cmap base per unique radical.
        "radical_outlines": memberships + len(unique),
    }


def _inner_class_count(layout: Path, wrapslots: Path) -> dict:
    wraps = json.loads(wrapslots.read_text(encoding="utf-8")) if wrapslots.exists() else {}
    slots = wraps.get("slots") or []
    n_defaults = 1 + len(slots)  # full + each wrap slot
    n_sub = 0
    nest_slots = 0
    corner_slots = 0
    if layout.exists():
        lay = json.loads(layout.read_text(encoding="utf-8")).get("slots", {})
        for slot, cfg in lay.items():
            n_sub += len(cfg.get("subclasses") or [])
            mode = cfg.get("tone_mode", "nest")
            if mode == "corner":
                corner_slots += 1
            else:
                nest_slots += 1
    else:
        for s in slots:
            if s.get("tone_mode") == "corner":
                corner_slots += 1
            else:
                nest_slots += 1
    # Unique (atom, box) sets: nest wraps mint a toned twin set; corner does not.
    # Empirically ~932 unique boxes for today's phonetic inventory (Sans report).
    unique_per_class = 932
    # full always nest; wrap defaults: nest → 2 sets (toneless+toned), corner → 1.
    sets = 2  # full toneless + full toned
    sets += nest_slots * 2
    sets += corner_slots * 1
    sets += n_sub * 2  # subclasses assumed nest (priced)
    return {
        "default_inner_classes": n_defaults,
        "subclasses": n_sub,
        "nest_slots": nest_slots,
        "corner_slots": corner_slots,
        "unique_per_class": unique_per_class,
        "variant_sets": sets,
        "variant_glyphs": sets * unique_per_class,
        "price_one_more_nest_class": unique_per_class * 2,
        "price_one_more_corner_class": unique_per_class,
    }


def compute_budget(*, report_path: Path | None = None) -> dict:
    all_json = REPO / "data" / "semanophores" / "all.json"
    layout = REPO / "data" / "semanophores" / "layout.json"
    wrapslots = REPO / "spec" / "wrapslots.json"
    rad = _count_radicals(all_json)
    inner = _inner_class_count(layout, wrapslots)

    linear_and_special = 200  # letters + tones + joiner + .notdef cushion
    fixed = SEAT_GLYPHS + DUAL_CACHE + linear_and_special
    G = fixed + inner["variant_glyphs"] + rad["radical_outlines"]

    measured = None
    if report_path and report_path.exists():
        rep = json.loads(report_path.read_text(encoding="utf-8"))
        measured = {
            "glyphs": rep.get("glyphs"),
            "seat_glyphs": rep.get("seat_glyphs"),
            "classical_cache_glyphs": rep.get("classical_cache_glyphs"),
        }

    headroom = CAP - RESERVE - G
    more_nest = headroom // max(inner["price_one_more_nest_class"], 1)
    return {
        "reserve": RESERVE,
        "cap": CAP,
        "fixed": {
            "seats": SEAT_GLYPHS,
            "dual_cache": DUAL_CACHE,
            "linear_special": linear_and_special,
            "total": fixed,
        },
        "inner_box": inner,
        "radicals": rad,
        "G": G,
        "G_plus_reserve": G + RESERVE,
        "headroom_to_ceiling": headroom,
        "subclasses_affordable_at_nest_price": more_nest,
        "price_one_more_nest_class": inner["price_one_more_nest_class"],
        "price_one_more_corner_class": inner["price_one_more_corner_class"],
        "pass": G + RESERVE <= CAP,
        "measured_report": measured,
    }


def main() -> int:
    report_path = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.report.json"
    b = compute_budget(report_path=report_path)
    out = PKG / "dist" / "budget_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(b, indent=2) + "\n", encoding="utf-8")
    flag = "PASS" if b["pass"] else "FAIL"
    print("=== glyph budget ===")
    print(f"fixed={b['fixed']['total']} variants={b['inner_box']['variant_glyphs']} "
          f"radicals={b['radicals']['radical_outlines']}")
    print(f"G={b['G']} G+reserve={b['G_plus_reserve']} ceiling={CAP} {flag}")
    print(f"price of one more nest class: {b['price_one_more_nest_class']} glyphs")
    print(f"price of one more corner class: {b['price_one_more_corner_class']} glyphs")
    print(f"subclass headroom (nest price): {b['subclasses_affordable_at_nest_price']}")
    if b.get("measured_report"):
        print(f"measured Sans glyphs={b['measured_report'].get('glyphs')}")
    print("wrote", out)
    return 0 if b["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
