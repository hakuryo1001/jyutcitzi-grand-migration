#!/usr/bin/env python3
"""Suggest ``designed.json#cell.face`` from host Hanzi ink and composed squares.

Read-only. Prints the host left-right Hanzi ink box, composed outer-ink
percentiles, the gap between neighbouring squares, the gap inside a
left-right square, and a uniform-scale face box. Numbers are copied into
JSON by hand; this tool never writes rules.

Usage:
  PYTHONPATH=font python font/tools/face_box.py
  PYTHONPATH=font python font/tools/face_box.py --base pmingliu
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from build.geometry_docs import cell_face_for, design_grid_for  # noqa: E402
from build.sources import resolve_letter_source  # noqa: E402
from jczspec import parse_syllable  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from tools.gutter_report import measure_glyph, measure_shaped_groups  # noqa: E402

# Left-right Hanzi: the face a composed square has to sit beside.
HAN_LR = list("好明地妹路說機轉做漢體語林村情性")
# Composed left-right / remaining-axis / nucleus+coda squares.
JOHAB_LR = ("zik", "paa", "gaau", "faa", "naa", "kis", "bat", "as", "am")

DIST_FONTS = {
    "source-han-sans-regular": PKG
    / "dist"
    / "source-han-sans-regular"
    / "JyutcitziJohabSans-Regular.ttf",
    "source-han-serif-regular": PKG
    / "dist"
    / "source-han-serif-regular"
    / "JyutcitziJohabSerif-Regular.ttf",
    "pmingliu": PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
    "babelstone-han": PKG
    / "dist"
    / "babelstone-han"
    / "JyutcitziJohabBabelstone-Regular.ttf",
}


def _percentile(xs: list[float], p: float) -> float:
    if not xs:
        raise ValueError("empty percentile")
    ys = sorted(xs)
    if len(ys) == 1:
        return ys[0]
    k = (len(ys) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(ys) - 1)
    frac = k - lo
    return ys[lo] * (1.0 - frac) + ys[hi] * frac


def _bounds(gs, name: str) -> tuple[float, float, float, float] | None:
    bp = BoundsPen(gs)
    try:
        gs[name].draw(bp)
    except Exception:
        return None
    if bp.bounds is None:
        return None
    x0, y0, x1, y1 = (float(v) for v in bp.bounds)
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def _host_path(base: str) -> Path:
    man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    cfg = (man.get("bases") or {}).get(base) or {}
    rel = cfg.get("hanzi_source") or cfg.get("letter_source")
    path = resolve_letter_source(rel) if rel else None
    if path is None or not path.exists():
        raise SystemExit(f"{base}: host font not found ({rel})")
    return path


def _johab_path(base: str) -> Path:
    named = DIST_FONTS.get(base)
    if named is not None and named.exists():
        return named
    hits = sorted((PKG / "dist" / base).glob("JyutcitziJohab*.ttf"))
    if not hits:
        raise SystemExit(f"{base}: no built johab face")
    return hits[0]


def host_lr_ink(path: Path) -> dict:
    font = TTFont(str(path))
    gs = font.getGlyphSet()
    cmap = font.getBestCmap() or {}
    upm = float(font["head"].unitsPerEm)
    scale = 1000.0 / upm
    boxes = []
    for ch in HAN_LR:
        name = cmap.get(ord(ch))
        if not name:
            continue
        b = _bounds(gs, name)
        if b is None:
            continue
        boxes.append(tuple(v * scale for v in b))
    if not boxes:
        raise SystemExit(f"{path}: no left-right Hanzi ink")
    x0 = statistics.mean(b[0] for b in boxes)
    y0 = statistics.mean(b[1] for b in boxes)
    x1 = statistics.mean(b[2] for b in boxes)
    y1 = statistics.mean(b[3] for b in boxes)
    return {
        "n": len(boxes),
        "box": [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)],
        "width": round(x1 - x0, 2),
        "height": round(y1 - y0, 2),
        "cx": round((x0 + x1) / 2.0, 2),
        "cy": round((y0 + y1) / 2.0, 2),
    }


def _shape(font_path: Path, text: str):
    """Shaped glyphs with contour boxes in pen space (needed to split a seat)."""
    from tools.gutter_report import _shape as gutter_shape

    shaped, _gs = gutter_shape(font_path, text)
    return shaped


def _ink_boxes(shaped) -> list[tuple[float, float, float, float]]:
    boxes = []
    for _name, _adv, contours in shaped:
        for b in contours:
            if b[0] > -200:
                boxes.append(b)
    return boxes


def _cluster_ink(shaped) -> tuple[float, float, float, float] | None:
    boxes = _ink_boxes(shaped)
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _lr_inner_gap(font_path: Path, shaped) -> float | None:
    """Gap between the two halves. Seat glyphs split on contour centres."""
    inked = [(name, boxes) for name, _adv, boxes in shaped if boxes]
    if len(inked) == 1:
        gs = TTFont(str(font_path)).getGlyphSet()
        m = measure_glyph(gs, inked[0][0], "x")
        return None if m is None else float(m["gutter"])
    groups = [boxes for _name, boxes in inked]
    m = measure_shaped_groups(groups, "x")
    return None if m is None else float(m["gutter"])


def composed_stats(johab: Path) -> dict:
    font = TTFont(str(johab))
    gs = font.getGlyphSet()
    hm = font["hmtx"]
    lefts: list[float] = []
    rights: list[float] = []
    bottoms: list[float] = []
    tops: list[float] = []
    for g in font.getGlyphOrder():
        if not (g.startswith("jcz.v.") or g.startswith("jcz.sem.") or g.startswith("jcz.s.")):
            continue
        if ".T.mk." in g:
            continue
        b = _bounds(gs, g)
        if b is None or b[0] < -100:
            continue
        if b[0] < 150:
            lefts.append(b[0])
        if b[2] > 850:
            rights.append(b[2])
        if b[1] < 50:
            bottoms.append(b[1])
        if b[3] > 700:
            tops.append(b[3])

    pair_gaps: list[float] = []
    inner_gaps: list[float] = []
    cluster_boxes: list[tuple[float, float, float, float]] = []
    for syl in JOHAB_LR:
        parses = parse_syllable(syl)
        if not parses:
            continue
        p = parses[0]
        text = to_johab_commit(p)
        shaped = _shape(johab, text)
        ink = _cluster_ink(shaped)
        if ink:
            cluster_boxes.append(ink)
        gap = _lr_inner_gap(johab, shaped)
        if gap is not None:
            inner_gaps.append(gap)
        pair = _shape(johab, text + text)
        first: list = []
        second: list = []
        seen_carrier = False
        for _name, adv, contours in pair:
            bucket = second if seen_carrier else first
            bucket.extend(contours)
            if not seen_carrier and abs(adv - 1000.0) < 1.0:
                seen_carrier = True
        if first and second:
            pair_gaps.append(min(b[0] for b in second) - max(b[2] for b in first))

    def pct(xs: list[float]) -> dict | None:
        if not xs:
            return None
        return {
            "n": len(xs),
            "p10": round(_percentile(xs, 0.10), 2),
            "p50": round(_percentile(xs, 0.50), 2),
            "p90": round(_percentile(xs, 0.90), 2),
        }

    return {
        "left_edge": pct(lefts),
        "right_edge": pct(rights),
        "bottom_edge": pct(bottoms),
        "top_edge": pct(tops),
        "cluster_x0_p50": round(statistics.median(b[0] for b in cluster_boxes), 2)
        if cluster_boxes
        else None,
        "cluster_x1_p50": round(statistics.median(b[2] for b in cluster_boxes), 2)
        if cluster_boxes
        else None,
        "cluster_y0_p50": round(statistics.median(b[1] for b in cluster_boxes), 2)
        if cluster_boxes
        else None,
        "cluster_y1_p50": round(statistics.median(b[3] for b in cluster_boxes), 2)
        if cluster_boxes
        else None,
        "inter_square_gap_p50": round(statistics.median(pair_gaps), 2) if pair_gaps else None,
        "intra_square_gap_p50": round(statistics.median(inner_gaps), 2) if inner_gaps else None,
        "right_past_em": sum(1 for r in rights if r > 1000.0),
        "right_n": len(rights),
        "advances_ok": all(hm[g][0] in (0, 1000) for g in font.getGlyphOrder() if g.startswith("jcz.")),
    }


def suggest_face(
    grid: tuple[float, float, float, float],
    composed: dict,
    host: dict,
) -> dict:
    """Uniform scale about the current cell centre so outer ink matches Hanzi."""
    gx0, gy0, gx1, gy1 = grid
    gw, gh = gx1 - gx0, gy1 - gy0
    gcx, gcy = (gx0 + gx1) / 2.0, (gy0 + gy1) / 2.0

    # Current composed outer ink (p10 left / p90 right, p10 bottom / p90 top).
    left = composed["left_edge"]["p10"] if composed.get("left_edge") else gx0
    right = composed["right_edge"]["p90"] if composed.get("right_edge") else gx1
    bot = composed["bottom_edge"]["p10"] if composed.get("bottom_edge") else gy0
    top = composed["top_edge"]["p90"] if composed.get("top_edge") else gy1
    cw = max(right - left, 1.0)
    ch = max(top - bot, 1.0)
    hx0, hy0, hx1, hy1 = host["box"]
    hw, hh = hx1 - hx0, hy1 - hy0
    sx = hw / cw
    sy = hh / ch
    s = min(sx, sy)  # stay inside the Hanzi face on both axes
    # Scale the current cell (design grid, or the declared face) about its centre,
    # then recentre on the Hanzi face centre.
    nw, nh = gw * s, gh * s
    hcx, hcy = host["cx"], host["cy"]
    face = [
        round(hcx - nw / 2.0, 2),
        round(hcy - nh / 2.0, 2),
        round(hcx + nw / 2.0, 2),
        round(hcy + nh / 2.0, 2),
    ]
    return {
        "scale": round(s, 4),
        "scale_x": round(sx, 4),
        "scale_y": round(sy, 4),
        "composed_outer": [round(left, 2), round(bot, 2), round(right, 2), round(top, 2)],
        "face": face,
        "cell_centre": [round(gcx, 2), round(gcy, 2)],
    }


def report_base(base: str) -> dict:
    grid = design_grid_for(base)["font"]
    face = cell_face_for(base)
    host = host_lr_ink(_host_path(base))
    johab = _johab_path(base)
    composed = composed_stats(johab)
    suggested = suggest_face(tuple(face), composed, host)
    return {
        "base": base,
        "design_grid": [round(v, 2) for v in grid],
        "cell_face": [round(v, 2) for v in face],
        "host_lr": host,
        "composed": composed,
        "suggested": suggested,
    }


def _print(rep: dict) -> None:
    print(f"=== {rep['base']} ===")
    print(f"design_grid {rep['design_grid']}")
    print(f"cell.face   {rep['cell_face']}")
    h = rep["host_lr"]
    print(
        f"host LR ink n={h['n']} box={h['box']} "
        f"w={h['width']} h={h['height']} centre=({h['cx']},{h['cy']})"
    )
    c = rep["composed"]
    print(f"composed left  {c['left_edge']}")
    print(f"composed right {c['right_edge']} past_em={c['right_past_em']}/{c['right_n']}")
    print(f"composed bot   {c['bottom_edge']}")
    print(f"composed top   {c['top_edge']}")
    print(
        f"cluster median x {c['cluster_x0_p50']}..{c['cluster_x1_p50']} "
        f"y {c['cluster_y0_p50']}..{c['cluster_y1_p50']}"
    )
    print(
        f"gap intra p50={c['intra_square_gap_p50']}  "
        f"inter p50={c['inter_square_gap_p50']}"
    )
    s = rep["suggested"]
    print(
        f"suggested scale={s['scale']} (sx={s['scale_x']} sy={s['scale_y']}) "
        f"face={s['face']}"
    )
    print()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default=None, help="one face; default: every shipping face")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = ap.parse_args()
    bases = [args.base] if args.base else list(DIST_FONTS)
    reports = []
    for base in bases:
        try:
            reports.append(report_base(base))
        except SystemExit as e:
            print(f"SKIP {base}: {e}")
    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for rep in reports:
            _print(rep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
