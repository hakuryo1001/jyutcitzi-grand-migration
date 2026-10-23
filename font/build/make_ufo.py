#!/usr/bin/env python3
"""Build a UFO from variant SVGs / outlines, then cu2qu for TrueType.

P1 slice uses compile.py (FontBuilder) directly. This module is the P3/P4 path
when real cubic outlines from Source Han are available.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("-o", type=Path, required=True)
    ap.add_argument("--from-svgs", type=Path, default=None,
                    help="Directory of per-glyph SVG files")
    args = ap.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    try:
        from defcon import Font
        from cu2qu.ufo import font_to_quadratic
    except ImportError as e:
        print("need defcon + cu2qu:", e, file=sys.stderr)
        print("For slice builds use: python3 build/compile.py --slice ...", file=sys.stderr)
        return 2

    font = Font()
    font.info.unitsPerEm = 1000
    font.info.ascender = 880
    font.info.descender = -120
    font.info.familyName = "Jyutcitzi Johab"
    font.info.styleName = "Regular"
    # Placeholder: empty glyphs for each name; real SVG import is P3 work
    for g in manifest.get("glyphs", []):
        glyph = font.newGlyph(g["name"])
        glyph.width = g.get("advance", 0)
        if g.get("cp") is not None:
            glyph.unicodes = [g["cp"]]
    args.o.parent.mkdir(parents=True, exist_ok=True)
    font_to_quadratic(font)
    font.save(str(args.o))
    print("wrote UFO", args.o, "glyphs", len(font))
    return 0


if __name__ == "__main__":
    sys.exit(main())
