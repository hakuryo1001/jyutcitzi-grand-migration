#!/usr/bin/env python3
"""E1: render calibration set with B0/B1/B2/B1K; write contact sheet SVGs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable
from lab.compose.tree import compose
from lab.backends.affine import render_affine
from lab.backends.offset import render_offset
from lab.backends.kage import render_kage
from lab.backends.b1k import render_b1k

OUT = Path(__file__).resolve().parent / "results"
CALIB = ["baa", "paa", "kis", "paas", "ei", "sdwenfs", "mwui", "sm", "as"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    arms = {
        "B0": lambda t: render_affine(t, weight=0),
        "B1": lambda t: render_offset(t, k=1),
        "B2": lambda t: render_kage(t),
        "B1K": lambda t: render_b1k(t, k=1),
    }
    index = []
    for syl in CALIB:
        parses = parse_syllable(syl)
        if not parses:
            continue
        tree = compose(parses[0])
        for name, fn in arms.items():
            svg = fn(tree)
            path = OUT / f"{syl}_{name}.svg"
            path.write_text(svg, encoding="utf-8")
            index.append({"syl": syl, "arm": name, "path": str(path.name)})
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(index)} SVGs -> {OUT}")


if __name__ == "__main__":
    main()
