#!/usr/bin/env python3
"""Advisory placement reports: distortion, exceptions, stale boxes, crude weight.

Never a silent skip. Distortion baseline count is recorded in
``font/engine/results/placement_baseline.json``. Weight v1 is crude and labelled
advisory — do not extend it in this plan.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.compile_real import glyph_bounds  # noqa: E402
from build.design_box import resolve_design_box, stale_design_boxes  # noqa: E402
from build.gen_variants import variants_for_inventory  # noqa: E402
from build.geometry_docs import (  # noqa: E402
    cell_face_for,
    design_grid_for,
    load_glyphs_doc,
    load_rules_layout,
)
from fontTools.ttLib import TTFont  # noqa: E402

DISTORTION_K = 1.25
BASELINE_PATH = PKG / "engine" / "results" / "placement_baseline.json"


def _sx_sy(
    design_box: tuple[float, float, float, float],
    region: tuple[float, float, float, float],
) -> tuple[float, float]:
    """Scale from design_box (font units) onto a unit-square region of the cell.

    Approximate: region is in unit square; map through a 1000-unit cell frame.
    """
    sx0, sy0, sx1, sy1 = design_box
    sw = max(sx1 - sx0, 1e-9)
    sh = max(sy1 - sy0, 1e-9)
    # Region width/height in unit square → treat cell as 1000u for comparison.
    rw, rh = region[2] * 1000.0, region[3] * 1000.0
    return rw / sw, rh / sh


def crude_weight(ink: tuple[float, float, float, float]) -> float:
    """Advisory v1: mean stroke width ≈ 2 × area / perimeter of the ink box.

    This is a bounding-box proxy, not a real stem measurement.
    """
    x0, y0, x1, y1 = ink
    w, h = max(x1 - x0, 1e-9), max(y1 - y0, 1e-9)
    area = w * h
    peri = 2 * (w + h)
    return 2.0 * area / peri


def collect_class_members(base: str) -> list[dict]:
    """One row per (atom, template, slot, box) variant."""
    man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    meta = variants_for_inventory(man, base=base)
    rows = []
    for g in meta:
        if g.get("kind") != "variant":
            continue
        atom = g.get("atom")
        if not atom:
            continue
        box = g.get("box") or [0, 0, 1, 1]
        rows.append(
            {
                "atom": atom,
                "template": g.get("template"),
                "slot": g.get("slot"),
                "wrap": g.get("wrap"),
                "box": list(box),
                "name": g.get("name"),
                "family": g.get("family"),
            }
        )
    return rows


def family_overrides(base: str, doc: dict | None = None) -> list[dict]:
    """Per-face list of ``atoms.<atom>.families.<family>.design_box``."""
    data = doc if doc is not None else load_glyphs_doc(base)
    out: list[dict] = []
    for atom, entry in (data.get("atoms") or {}).items():
        if not isinstance(entry, dict):
            continue
        fams = entry.get("families") or {}
        if not isinstance(fams, dict):
            continue
        for fam, fe in fams.items():
            if not isinstance(fe, dict):
                continue
            box = fe.get("design_box")
            if isinstance(box, (list, tuple)) and len(box) == 4:
                out.append(
                    {
                        "atom": atom,
                        "family": fam,
                        "design_box": [float(x) for x in box],
                    }
                )
    return out


def exception_counts(base: str) -> dict[str, int]:
    rules, _layout = load_rules_layout(base)
    out: dict[str, int] = {}
    for tmpl, cfg in (rules.get("templates") or {}).items():
        if not isinstance(cfg, dict):
            continue
        for slot, atoms in (cfg.get("atoms") or {}).items():
            if isinstance(atoms, dict):
                out[f"{tmpl}.{slot}"] = len(atoms)
    return out


@lru_cache(maxsize=4)
def report_for_base(base: str) -> dict:
    grid = design_grid_for(base)
    members = collect_class_members(base)
    cfg = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))["bases"][base]
    src = TTFont(str(REPO / cfg["letter_source"]))
    gs = src.getGlyphSet()
    cmap = src.getBestCmap() or {}

    current_ink: dict[str, tuple[float, float, float, float]] = {}
    distortion: list[dict] = []
    weights: dict[str, list[float]] = {}

    for m in members:
        atom = m["atom"]
        try:
            dbox = resolve_design_box(
                base, atom, source="font", family=m.get("family")
            )
        except Exception:
            dbox = grid["font"]
        sx, sy = _sx_sy(dbox, tuple(m["box"]))
        ratio = max(sx / sy, sy / sx) if sx > 0 and sy > 0 else 999.0
        flagged = ratio > DISTORTION_K or sx > DISTORTION_K or sy > DISTORTION_K or sx < 1 / DISTORTION_K or sy < 1 / DISTORTION_K
        if flagged:
            distortion.append(
                {
                    "atom": atom,
                    "template": m["template"],
                    "slot": m["slot"],
                    "sx": sx,
                    "sy": sy,
                    "ratio": ratio,
                }
            )
        cp = ord(atom)
        if cp in cmap:
            b = glyph_bounds(gs, cmap[cp])
            if b is not None:
                ink = tuple(float(x) for x in b)
                current_ink[atom] = ink
                key = f"{m['template']}.{m['slot']}"
                weights.setdefault(key, []).append(crude_weight(ink) * min(sx, sy))

    weight_outliers: list[dict] = []
    for key, vals in weights.items():
        if len(vals) < 3:
            continue
        med = sorted(vals)[len(vals) // 2]
        if med <= 0:
            continue
        for i, v in enumerate(vals):
            if abs(v - med) / med > 0.35:
                weight_outliers.append(
                    {"class": key, "weight": v, "median": med, "index": i}
                )

    stale = stale_design_boxes(base, current_ink)
    fam_over = family_overrides(base)
    return {
        "base": base,
        "design_grid_version": grid["version"],
        "cell_face": [round(v, 2) for v in cell_face_for(base)],
        "member_count": len(members),
        "distortion_k": DISTORTION_K,
        "distortion_count": len(distortion),
        "distortion_sample": distortion[:40],
        "exceptions": exception_counts(base),
        "exception_total": sum(exception_counts(base).values()),
        "family_overrides": fam_over,
        "family_override_count": len(fam_over),
        "stale_design_boxes": stale,
        "weight_outliers_advisory": weight_outliers[:40],
        "weight_note": "crude bbox proxy (2*area/perimeter)*scale; advisory only",
    }


def lab_warnings_for_atom(base: str, atom: str, template: str, slot: str) -> dict:
    """Compact payload the lab glyph mode can call."""
    rep = report_for_base(base)
    dist = [
        d
        for d in rep["distortion_sample"]
        if d["atom"] == atom and d.get("template") == template and d.get("slot") == slot
    ]
    class_key = f"{template}.{slot}"
    return {
        "atom": atom,
        "distortion": dist[0] if dist else None,
        "exceptions_in_class": rep["exceptions"].get(class_key, 0),
        "family_overrides": [
            f for f in rep.get("family_overrides") or [] if f.get("atom") == atom
        ],
        "family_override_count": sum(
            1 for f in (rep.get("family_overrides") or []) if f.get("atom") == atom
        ),
        "stale": any(s["atom"] == atom for s in rep["stale_design_boxes"]),
        "weight_note": rep["weight_note"],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default=None)
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()
    bases = (
        [args.base]
        if args.base
        else ["source-han-sans-regular", "source-han-serif-regular", "pmingliu"]
    )
    reports = [report_for_base(b) for b in bases]
    if args.write_baseline:
        BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            b["base"]: {
                "distortion_count": b["distortion_count"],
                "exception_total": b["exception_total"],
                "distortion_k": b["distortion_k"],
            }
            for b in reports
        }
        BASELINE_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote {BASELINE_PATH}")
    out = {"reports": reports}
    if args.json:
        args.json.write_text(
            json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    for r in reports:
        print(
            f"{r['base']}: members={r['member_count']} "
            f"distortion={r['distortion_count']} "
            f"exceptions={r['exception_total']} "
            f"family_overrides={r.get('family_override_count', 0)} "
            f"stale={len(r['stale_design_boxes'])} "
            f"weight_outliers(advisory)={len(r['weight_outliers_advisory'])}"
        )


if __name__ == "__main__":
    main()
