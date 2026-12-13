#!/usr/bin/env python3
"""Typography-team-only writer for the declared design_grid.

Neither lab mode may write design_grid. Widening the grid moves every default
atom in the face — treat it as a full-face diff with a new parity baseline.

Usage:
  PYTHONPATH=font python font/tools/change_grid.py \\
      --base source-han-sans-regular \\
      --box 13,-104,993,865 \\
      --reason "widen for new radical X"
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.geometry_docs import design_grid_for, load_glyphs_doc, write_glyphs_doc

FACES = {
    "source-han-sans-regular": "JyutcitziJohabSans-Regular.ttf",
    "source-han-serif-regular": "JyutcitziJohabSerif-Regular.ttf",
    "pmingliu": "JyutcitziJohabPmingliu-Regular.ttf",
    "babelstone-han": "JyutcitziJohabBabelstone-Regular.ttf",
    "tw-kai": "JyutcitziJohabKai-Regular.ttf",
}


def _parse_box(s: str) -> list[float]:
    parts = [p.strip() for p in s.replace(" ", "").split(",")]
    if len(parts) != 4:
        raise SystemExit("--box must be x0,y0,x1,y1")
    return [float(p) for p in parts]


def _append_defects(base: str, version: int, box: list[float], reason: str) -> None:
    path = PKG / "docs" / "defects.md"
    entry = (
        f"\n| GRID-{base}-v{version} | Declared design_grid changed | "
        f"`{box}` — {reason} ({date.today().isoformat()}) |\n"
    )
    text = path.read_text(encoding="utf-8") if path.exists() else "# Spec defects\n"
    if f"GRID-{base}-v{version}" in text:
        return
    path.write_text(text.rstrip() + "\n" + entry, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, choices=sorted(FACES))
    ap.add_argument("--box", required=True, help="x0,y0,x1,y1 for design_grid.font")
    ap.add_argument("--box-fb", default=None, help="optional font_fb box; default = --box")
    ap.add_argument("--reason", required=True)
    ap.add_argument("--skip-rebuild", action="store_true")
    args = ap.parse_args()

    box = _parse_box(args.box)
    box_fb = _parse_box(args.box_fb) if args.box_fb else list(box)

    doc = load_glyphs_doc(args.base)
    if not doc:
        raise SystemExit(f"missing glyphs.json for {args.base}")
    old = design_grid_for(args.base)
    new_version = int(old["version"]) + 1
    doc["design_grid"] = {
        "version": new_version,
        "font": box,
        "font_fb": box_fb,
        "reason": args.reason,
        "prev": {
            "version": old["version"],
            "font": list(old["font"]),
            "font_fb": list(old["font_fb"]),
            "reason": old["reason"],
        },
    }
    write_glyphs_doc(args.base, doc)
    print(f"wrote {args.base}/glyphs.json design_grid v{new_version}: {box}")

    _append_defects(args.base, new_version, box, args.reason)

    if args.skip_rebuild:
        print("skip rebuild; run compile_real + refresh _parity_baseline yourself")
        return

    env = {**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": "font"}
    subprocess.check_call(
        [sys.executable, str(PKG / "build" / "compile_real.py"), "--base", args.base],
        cwd=str(REPO),
        env=env,
    )
    ttf_name = FACES[args.base]
    src = PKG / "dist" / args.base / ttf_name
    dst_dir = PKG / "dist" / "_parity_baseline"
    dst_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst_dir / ttf_name)
    print(f"refreshed parity baseline {dst_dir / ttf_name}")

    # Distortion baseline is refreshed by placement_report when present.
    report = PKG / "tools" / "placement_report.py"
    if report.exists():
        subprocess.check_call(
            [sys.executable, str(report), "--base", args.base, "--write-baseline"],
            cwd=str(REPO),
            env=env,
        )


if __name__ == "__main__":
    main()
