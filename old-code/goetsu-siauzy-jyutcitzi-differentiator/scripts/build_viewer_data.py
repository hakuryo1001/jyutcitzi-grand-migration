#!/usr/bin/env python3
"""Build compact viewer-codepoints.json from occupancy_sets.json."""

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
from goetsu_jcz_detect.ranges import bucket_counts, is_goetsuese_grid_hole


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args()
    out_dir = args.data_dir or data_dir()
    sets = json.loads((out_dir / "occupancy_sets.json").read_text(encoding="utf-8"))

    both = sorted(int(x) for x in sets["both_ink"])
    jcz = sorted(int(x) for x in sets["jcz_only"])
    holes = [cp for cp in jcz if is_goetsuese_grid_hole(cp)]
    payload = {
        "meta": {
            "total": len(both) + len(jcz),
            "both": len(both),
            "jcz": len(jcz),
            "holes": len(holes),
            "both_by_bucket": bucket_counts(both),
            "jcz_by_bucket": bucket_counts(jcz),
        },
        "both": both,
        "jcz": jcz,
        "holes": holes,
    }
    dest = out_dir / "viewer-codepoints.json"
    dest.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    print(
        f"Wrote {dest} ({payload['meta']['total']} cps: "
        f"{payload['meta']['both']} both, {payload['meta']['jcz']} jcz-only, "
        f"{payload['meta']['holes']} band holes)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
