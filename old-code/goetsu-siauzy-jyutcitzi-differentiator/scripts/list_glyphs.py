#!/usr/bin/env python3
"""Write per-font inventories of every inked PUA glyph."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from goetsu_jcz_detect.paths import data_dir
from goetsu_jcz_detect.ranges import hex_cp, range_bucket


def inventory_from_occupancy(occupancy: dict) -> dict:
    glyphs = []
    for cp in occupancy["ink_codepoints"]:
        key = hex_cp(cp)
        info = occupancy["glyphs"].get(key, {})
        glyphs.append(
            {
                "codepoint": key,
                "cp": cp,
                "char": chr(cp),
                "name": info.get("name"),
                "bucket": info.get("bucket") or range_bucket(cp),
                "width": info.get("width"),
            }
        )
    return {
        "meta": {
            "label": occupancy["meta"]["label"],
            "font": occupancy["meta"]["font"],
            "count": len(glyphs),
            "by_bucket": occupancy["meta"]["ink_by_bucket"],
        },
        "glyphs": glyphs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args()
    out_dir = args.data_dir or data_dir()

    mapping = {
        "goetsu-siauzy": out_dir / "occupancy-goetsu-siauzy.json",
        "jyutcitzi": out_dir / "occupancy-jyutcitzi.json",
    }
    for label, src in mapping.items():
        occupancy = json.loads(src.read_text(encoding="utf-8"))
        inventory = inventory_from_occupancy(occupancy)
        dest = out_dir / f"glyphs-{label}.json"
        dest.write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{label}: {inventory['meta']['count']} inked PUA glyphs -> {dest}")
        print(f"  by bucket: {inventory['meta']['by_bucket']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
