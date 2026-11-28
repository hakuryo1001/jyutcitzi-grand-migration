#!/usr/bin/env python3
"""Coverage / size report for a built TTF."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from fontTools.ttLib import TTFont


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ttf", type=Path)
    ap.add_argument("-o", type=Path, default=None)
    args = ap.parse_args()
    font = TTFont(args.ttf)
    report = {
        "path": str(args.ttf),
        "numGlyphs": font["maxp"].numGlyphs,
        "cmap": len(font.getBestCmap() or {}),
        "has_GSUB": "GSUB" in font,
        "file_bytes": args.ttf.stat().st_size,
    }
    if "GSUB" in font:
        report["gsub_bytes"] = len(font["GSUB"].compile(font))
        report["lookups"] = len(font["GSUB"].table.LookupList.Lookup)
    out = args.o or args.ttf.with_suffix(".report.json")
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
