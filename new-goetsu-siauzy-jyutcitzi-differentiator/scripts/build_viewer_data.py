#!/usr/bin/env python3
"""Build viewer-codepoints.json from occupancy sets + glyph-id maps.

Each row is keyed by glyph_id so collisions (same old_cp, many names) expand
to one cell per glyph. Extra SPUA-B sandwiches with no old seat are included.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from goetsu_jcz_detect.paths import data_dir, maps_dir
from goetsu_jcz_detect.ranges import (
    GOETSU_BAND,
    bucket_counts,
    hex_cp,
    is_goetsuese_grid_hole,
    range_bucket,
)


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_hex(value: str | int) -> int:
    if isinstance(value, int):
        return value
    text = str(value).strip().lower()
    if text.startswith("0x"):
        return int(text, 16)
    if text.startswith("u+"):
        return int(text[2:], 16)
    return int(text, 16)


def build_items(sets: dict, maps: Path) -> tuple[list[dict], dict]:
    both = set(int(x) for x in sets["both_ink"])
    jcz_only = set(int(x) for x in sets["jcz_only"])
    jcz_new = set(int(x) for x in sets.get("jcz_new", []))
    hole_set = {cp for cp in (both | jcz_only) if is_goetsuese_grid_hole(cp)}

    glyph_id_path = maps / "glyph-id.json"
    conflicts_path = maps / "conflicts.json"
    extra_path = maps / "extra-extended.json"

    glyph_payload = _load_json(glyph_id_path)
    glyphs = glyph_payload["glyphs"]
    conflicts = _load_json(conflicts_path) if conflicts_path.is_file() else {}
    extras = _load_json(extra_path) if extra_path.is_file() else {}

    colliding_old: set[int] = set()
    for hex_key in conflicts.get("duplicate_codepoints", {}):
        colliding_old.add(_parse_hex(hex_key))

    items: list[dict] = []
    seen_new: set[int] = set()

    for glyph_id, info in glyphs.items():
        old_cp = int(info["old_cp"])
        new_cp = int(info["new_cp"])
        seen_new.add(new_cp)
        if old_cp in both:
            status = "both"
        elif old_cp in jcz_only:
            status = "jcz"
        else:
            status = "mapped"
        bucket = range_bucket(old_cp)
        items.append(
            {
                "glyph_id": glyph_id,
                "old_cp": old_cp,
                "new_cp": new_cp,
                "status": status,
                "bucket": bucket,
                "hole": old_cp in hole_set,
                "collision": old_cp in colliding_old,
                "extra": False,
            }
        )

    for glyph_id, hex_cp_str in extras.items():
        new_cp = _parse_hex(hex_cp_str)
        if new_cp in seen_new:
            continue
        items.append(
            {
                "glyph_id": glyph_id,
                "old_cp": None,
                "new_cp": new_cp,
                "status": "extra",
                "bucket": "spua_b_extra",
                "hole": False,
                "collision": False,
                "extra": True,
            }
        )
        seen_new.add(new_cp)

    # Occupancy-only old seats with no glyph_id row (should be rare).
    covered_old = {item["old_cp"] for item in items if item["old_cp"] is not None}
    for cp in sorted(both | jcz_only):
        if cp in covered_old:
            continue
        items.append(
            {
                "glyph_id": hex_cp(cp),
                "old_cp": cp,
                "new_cp": None,
                "status": "both" if cp in both else "jcz",
                "bucket": range_bucket(cp),
                "hole": cp in hole_set,
                "collision": cp in colliding_old,
                "extra": False,
            }
        )

    items.sort(
        key=lambda it: (
            it["old_cp"] if it["old_cp"] is not None else 0x110000,
            it["new_cp"] if it["new_cp"] is not None else 0,
            it["glyph_id"],
        )
    )

    old_cps = [it["old_cp"] for it in items if it["old_cp"] is not None]
    new_cps = [it["new_cp"] for it in items if it["new_cp"] is not None]
    meta = {
        "total": len(items),
        "both": sum(1 for it in items if it["status"] == "both"),
        "jcz": sum(1 for it in items if it["status"] == "jcz"),
        "extra": sum(1 for it in items if it["extra"]),
        "collisions": sum(1 for it in items if it["collision"]),
        "holes": sum(1 for it in items if it["hole"]),
        "jcz_new_ink": len(jcz_new),
        "old_by_bucket": bucket_counts(old_cps),
        "new_by_bucket": bucket_counts(new_cps),
        "glyph_id_count": glyph_payload.get("count"),
        "base": glyph_payload.get("base"),
    }
    return items, meta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--maps-dir", type=Path, default=None)
    args = parser.parse_args()
    out_dir = args.data_dir or data_dir()
    maps = args.maps_dir or maps_dir()

    sets = _load_json(out_dir / "occupancy_sets.json")
    items, meta = build_items(sets, maps)

    # Compact payload for the browser: parallel arrays would be smaller, but
    # objects are easier to filter and the virtual scroller only pages a slice.
    payload = {"meta": meta, "items": items}
    dest = out_dir / "viewer-codepoints.json"
    dest.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Wrote {dest} ({meta['total']} rows: "
        f"{meta['both']} both, {meta['jcz']} jcz-only, "
        f"{meta['extra']} extras, {meta['collisions']} collision rows, "
        f"{meta['holes']} hole rows)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
