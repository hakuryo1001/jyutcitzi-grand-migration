#!/usr/bin/env python3
"""Dump PUA occupancy (cmap + ink) for Goetsusioji, old Jyutcitzi, and new SPUA-B fonts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from goetsu_jcz_detect.occupancy import extract_occupancy, occupancy_summary
from goetsu_jcz_detect.paths import (
    data_dir,
    goetsusioji_font,
    jyutcitzi_font,
    jyutcitzi_spuab_font,
)


def dump_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goetsu-font", type=Path, default=None)
    parser.add_argument("--jcz-font", type=Path, default=None)
    parser.add_argument("--jcz-new-font", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument(
        "--skip-legacy",
        action="store_true",
        help="Only scan the new SPUA-B font (reuse existing goetsu/old dumps)",
    )
    args = parser.parse_args()

    out_dir = args.out_dir or data_dir()

    if not args.skip_legacy:
        goetsu_path = args.goetsu_font or goetsusioji_font()
        jcz_path = args.jcz_font or jyutcitzi_font()

        print(f"Scanning {goetsu_path} ...")
        goetsu = extract_occupancy(goetsu_path, label="goetsuese")
        goetsu_out = out_dir / "occupancy-goetsusioji.json"
        dump_json(goetsu_out, goetsu)
        print(occupancy_summary(goetsu))
        print(f"Wrote {goetsu_out}")

        print(f"Scanning {jcz_path} ...")
        jcz = extract_occupancy(jcz_path, label="jyutcitzi-old")
        jcz_out = out_dir / "occupancy-jyutcitzi.json"
        dump_json(jcz_out, jcz)
        print(occupancy_summary(jcz))
        print(f"Wrote {jcz_out}")

    jcz_new_path = args.jcz_new_font or jyutcitzi_spuab_font()
    print(f"Scanning {jcz_new_path} ...")
    jcz_new = extract_occupancy(jcz_new_path, label="jyutcitzi-spuab")
    jcz_new_out = out_dir / "occupancy-jyutcitzi-spuab.json"
    dump_json(jcz_new_out, jcz_new)
    print(occupancy_summary(jcz_new))
    print(f"Wrote {jcz_new_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
