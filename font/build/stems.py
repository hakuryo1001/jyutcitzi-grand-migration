#!/usr/bin/env python3
"""Measure vertical and horizontal stem widths from host outlines.

Scanlines cross the ink. The short runs are stroke thicknesses; their mode is
the stem. Interior gaps between those runs are the counters. Results are
written to ``font/bases/<base>.json`` (``measured_profile``) and
``font/rules/<base>/glyphs.json`` (``stems``). Code reads those files; it does
not keep a copy of the numbers.

Usage:
  PYTHONPATH=font python font/build/stems.py --write
  PYTHONPATH=font python font/build/stems.py --write --base source-han-sans-regular
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent

# Probe characters. Vertical samples carry a stem; horizontal samples carry a bar.
# 一 二 三 only inform the horizontal stem. 川 山 only inform the vertical.
HOST_V_SAMPLE = "十工王川山木口土日中"
HOST_H_SAMPLE = "一二三十工王木口土日"
SCANLINES = 36
# A run longer than this fraction of the glyph's long side is the whole ink, not a stroke.
MAX_RUN_FRAC = 0.35
# Serif caps sit in the outer bands; stems are measured through the middle.
BAND = (0.16, 0.84)


def _flat_quad(p0, p1, p2, tol: float) -> list[tuple[float, float]]:
    dx, dy = p2[0] - p0[0], p2[1] - p0[1]
    length = math.hypot(dx, dy) or 1.0
    dist = abs((p1[0] - p0[0]) * dy - (p1[1] - p0[1]) * dx) / length
    if dist <= tol:
        return [p0, p2]
    mid01 = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    mid12 = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    mid = ((mid01[0] + mid12[0]) / 2, (mid01[1] + mid12[1]) / 2)
    left = _flat_quad(p0, mid01, mid, tol)
    right = _flat_quad(mid, mid12, p2, tol)
    return left[:-1] + right


def _flat_cubic(p0, p1, p2, p3, tol: float) -> list[tuple[float, float]]:
    dx, dy = p3[0] - p0[0], p3[1] - p0[1]
    length = math.hypot(dx, dy) or 1.0
    d1 = abs((p1[0] - p0[0]) * dy - (p1[1] - p0[1]) * dx) / length
    d2 = abs((p2[0] - p0[0]) * dy - (p2[1] - p0[1]) * dx) / length
    if max(d1, d2) <= tol:
        return [p0, p3]
    def mid(a, b):
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    a = mid(p0, p1)
    b = mid(p1, p2)
    c = mid(p2, p3)
    d = mid(a, b)
    e = mid(b, c)
    f = mid(d, e)
    left = _flat_cubic(p0, a, d, f, tol)
    right = _flat_cubic(f, e, c, p3, tol)
    return left[:-1] + right


def glyph_polygons(glyph, tol: float = 0.7) -> list[list[tuple[float, float]]]:
    """Flatten a glyph draw into closed polygons (font units)."""
    rec = RecordingPen()
    try:
        glyph.draw(rec, None)
    except TypeError:
        glyph.draw(rec)
    except Exception:
        return []
    polys: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    cx = cy = None

    def flush() -> None:
        nonlocal cur
        if len(cur) >= 3:
            polys.append(cur)
        cur = []

    for op, args in rec.value:
        if op == "moveTo":
            flush()
            cur = [tuple(args[0])]
            cx, cy = cur[0]
        elif op == "lineTo":
            cur.append(tuple(args[0]))
            cx, cy = cur[-1]
        elif op == "qCurveTo":
            pts = [tuple(p) for p in args]
            if cx is None or not pts:
                continue
            on = pts[-1]
            offs = pts[:-1]
            start = (cx, cy)
            if not offs:
                cur.append(on)
            else:
                p0 = start
                i = 0
                while i < len(offs) - 1:
                    off = offs[i]
                    nxt = offs[i + 1]
                    implied = ((off[0] + nxt[0]) / 2, (off[1] + nxt[1]) / 2)
                    cur.extend(_flat_quad(p0, off, implied, tol)[1:])
                    p0 = implied
                    i += 1
                cur.extend(_flat_quad(p0, offs[-1], on, tol)[1:])
            cx, cy = on
        elif op == "curveTo":
            if cx is None or len(args) < 3:
                continue
            p1, p2, p3 = (tuple(args[0]), tuple(args[1]), tuple(args[2]))
            cur.extend(_flat_cubic((cx, cy), p1, p2, p3, tol)[1:])
            cx, cy = p3
        elif op in ("closePath", "endPath"):
            flush()
            cx = cy = None
    flush()
    return polys


def _rotate(polys, degrees: float):
    rad = math.radians(degrees)
    co, si = math.cos(rad), math.sin(rad)
    out = []
    for poly in polys:
        out.append([(x * co - y * si, x * si + y * co) for x, y in poly])
    return out


def _principal_angle(polys) -> float:
    """Dominant undirected stroke angle in degrees, folded into 0..90."""
    buckets = [0.0] * 18
    for poly in polys:
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            dx, dy = x1 - x0, y1 - y0
            length = math.hypot(dx, dy)
            if length < 1.5:
                continue
            ang = abs(math.atan2(dy, dx)) % math.pi
            if ang > math.pi / 2:
                ang = math.pi - ang
            idx = min(17, int(ang / (math.pi / 2) * 18))
            buckets[idx] += length
    peak = max(range(18), key=lambda i: buckets[i])
    return peak * 5.0  # 0..85; 90 is the same axis as 0 after a swap


def _h_crossings(polys, y: float) -> list[float]:
    xs: list[float] = []
    for poly in polys:
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            if y0 == y1:
                continue
            # Half-open so a vertex is counted once.
            if (y0 < y) == (y1 < y):
                continue
            t = (y - y0) / (y1 - y0)
            xs.append(x0 + t * (x1 - x0))
    xs.sort()
    if len(xs) % 2 == 1 and len(xs) >= 2:
        xs = xs[:-1]
    return xs


def _scan(polys, *, horizontal: bool) -> tuple[list[float], list[float]]:
    """Return (stroke run lengths, interior gaps) along one axis.

    ``horizontal`` scanlines (constant y) measure vertical-stroke thickness.
    """
    if not polys:
        return [], []
    pts = [p for poly in polys for p in poly]
    if not pts:
        return [], []
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    if horizontal:
        lo, hi = y0, y1
    else:
        lo, hi = x0, x1
    span = hi - lo
    if span < 1.0:
        return [], []
    a, b = BAND
    runs: list[float] = []
    gaps: list[float] = []
    # Cap against the long side so a lone stroke (一, 丨) still counts, while a
    # run that crosses the whole character (the top of 口) does not.
    cap = MAX_RUN_FRAC * max(x1 - x0, y1 - y0, 1.0)
    for i in range(SCANLINES):
        t = a + (b - a) * (i + 0.5) / SCANLINES
        pos = lo + t * span
        if horizontal:
            cuts = _h_crossings(polys, pos)
        else:
            swapped = [[(y, x) for x, y in poly] for poly in polys]
            cuts = _h_crossings(swapped, pos)
        if len(cuts) < 2:
            continue
        for j in range(0, len(cuts) - 1, 2):
            width = cuts[j + 1] - cuts[j]
            if 0.4 < width <= cap:
                runs.append(width)
            if j + 2 < len(cuts):
                gap = cuts[j + 2] - cuts[j + 1]
                if gap > 0.4:
                    gaps.append(gap)
    return runs, gaps


def _mode(lengths: list[float], bin_w: float) -> float | None:
    if len(lengths) < 4:
        return None
    kept = [x for x in lengths if x >= bin_w * 0.6]
    if len(kept) < 4:
        return None
    bins: dict[int, list[float]] = {}
    for x in kept:
        bins.setdefault(int(x / bin_w), []).append(x)
    ranked = sorted(bins.items(), key=lambda kv: (len(kv[1]), -kv[0]), reverse=True)
    center = ranked[0][0]
    members: list[float] = []
    for key in (center - 1, center, center + 1):
        members.extend(bins.get(key, []))
    if not members:
        return None
    return float(statistics.fmean(members))


def _gap_stat(gaps: list[float], stem: float | None) -> float | None:
    if stem is None or stem <= 0:
        return None
    real = [g for g in gaps if g >= stem * 0.75]
    if len(real) < 3:
        return None
    real.sort()
    idx = max(0, int(round((len(real) - 1) * 0.20)))
    return float(real[idx])


def measure_polygons(polys, *, upm: float, principal: bool = False) -> dict:
    """Stem widths and counter gaps for one outline. Missing axes are omitted."""
    if principal and polys:
        ang = _principal_angle(polys)
        # A strongly slanted outline: also scan perpendicular to that stroke
        # and keep the thinner reading, so a diagonal chord is not stored as a stem.
        tilted = _rotate(polys, -ang) if ang >= 8.0 else None
    else:
        tilted = None
    bin_w = max(2.0, float(upm) / 400.0)
    out: dict[str, float] = {}
    for key, horizontal in (("v", True), ("h", False)):
        runs, gaps = _scan(polys, horizontal=horizontal)
        stem = _mode(runs, bin_w)
        if tilted is not None:
            runs_t, gaps_t = _scan(tilted, horizontal=horizontal)
            stem_t = _mode(runs_t, bin_w)
            if stem_t is not None and (stem is None or stem_t < stem * 0.72):
                stem = stem_t
                gaps = gaps_t
        if stem is None:
            continue
        out[key] = round(stem, 2)
        gap = _gap_stat(gaps, stem)
        if gap is not None:
            out["gap_" + key] = round(gap, 2)
    return out


def _load_glyph(font: TTFont, ch: str):
    cmap = font.getBestCmap() or {}
    name = cmap.get(ord(ch))
    if not name:
        return None
    gs = font.getGlyphSet()
    if name not in gs:
        return None
    pen = TTGlyphPen(None)
    try:
        gs[name].draw(pen)
    except Exception:
        return None
    glyph = pen.glyph()
    if glyph is None or getattr(glyph, "numberOfContours", 0) == 0:
        return None
    return glyph


def measure_char(font: TTFont, ch: str, *, principal: bool = False) -> dict:
    glyph = _load_glyph(font, ch)
    if glyph is None:
        return {}
    upm = float(font["head"].unitsPerEm)
    return measure_polygons(glyph_polygons(glyph), upm=upm, principal=principal)


def measure_host(font: TTFont, *, principal: bool = False) -> dict[str, float | None]:
    """Face stems: median of the probe characters that have that axis."""
    vert: list[float] = []
    horiz: list[float] = []
    for ch in HOST_V_SAMPLE:
        got = measure_char(font, ch, principal=principal)
        if "v" in got:
            vert.append(float(got["v"]))
    for ch in HOST_H_SAMPLE:
        got = measure_char(font, ch, principal=principal)
        if "h" in got:
            horiz.append(float(got["h"]))
    def med(vals: list[float]) -> float | None:
        if len(vals) < 2:
            return None
        return round(float(statistics.median(vals)), 2)
    return {"v": med(vert), "h": med(horiz), "n_v": len(vert), "n_h": len(horiz)}


def _atoms_for(manifest: dict) -> list[str]:
    seen: list[str] = []
    bag: set[str] = set()
    for key in ("consonants", "finals"):
        for ch in manifest.get(key) or []:
            if isinstance(ch, str) and len(ch) == 1 and ch not in bag:
                bag.add(ch)
                seen.append(ch)
    mark = manifest.get("unary_mark")
    if isinstance(mark, str) and len(mark) == 1 and mark not in bag:
        bag.add(mark)
        seen.append(mark)
    for row in manifest.get("semanophores") or []:
        ch = row.get("char") if isinstance(row, dict) else None
        if isinstance(ch, str) and len(ch) == 1 and ch not in bag:
            bag.add(ch)
            seen.append(ch)
    return seen


def _open_face(letter_source: Path) -> TTFont:
    return TTFont(str(letter_source))


def write_face(base: str, *, principal: bool = False) -> dict:
    """Measure one face and store host + per-atom stems. Returns the host record."""
    from build.geometry_docs import glyphs_path, load_glyphs_doc, write_glyphs_doc
    from build.sources import resolve_letter_source

    base_path = PKG / "bases" / f"{base}.json"
    if not base_path.exists():
        raise SystemExit(f"no base file {base_path}")
    cfg = json.loads(base_path.read_text(encoding="utf-8"))
    if cfg.get("stem_scan") == "principal":
        principal = True
    src = resolve_letter_source(cfg.get("letter_source"))
    if src is None:
        man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
        spec = ((man.get("bases") or {}).get(base) or {}).get("letter_source") or cfg.get("letter_source")
        src = resolve_letter_source(spec)
    if src is None:
        raise SystemExit(f"{base}: letter source not found ({cfg.get('letter_source')})")
    font = _open_face(src)
    host = measure_host(font, principal=principal)
    if host["v"] is None or host["h"] is None:
        raise SystemExit(f"{base}: host stem measurement failed {host}")

    manifest = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    atoms: dict[str, dict] = {}
    for ch in _atoms_for(manifest):
        got = measure_char(font, ch, principal=principal)
        if not got:
            continue
        # A reading far from the face stem is a diagonal or a serif, not a stem.
        # Drop it so placement falls back to the host stem instead of "correcting" it.
        hv, hh = float(host["v"]), float(host["h"])
        for axis, href in (("v", hv), ("h", hh)):
            if axis not in got or href <= 0:
                continue
            if not (0.55 * href <= float(got[axis]) <= 1.45 * href):
                got.pop(axis, None)
                got.pop("gap_" + axis, None)
        if got:
            atoms[ch] = got

    doc = load_glyphs_doc(base)
    stems = {
        "sample_v": HOST_V_SAMPLE,
        "sample_h": HOST_H_SAMPLE,
        "scan": "principal" if principal else "axis",
        "host": {"v": host["v"], "h": host["h"]},
        "atoms": atoms,
    }
    ordered = {}
    if "design_grid" in doc:
        ordered["design_grid"] = doc["design_grid"]
    ordered["stems"] = stems
    for key, val in doc.items():
        if key in ("design_grid", "stems"):
            continue
        ordered[key] = val
    write_glyphs_doc(base, ordered)

    profile = cfg.get("measured_profile")
    if not isinstance(profile, dict):
        profile = {}
    profile["stem_v"] = host["v"]
    profile["stem_h"] = host["h"]
    if host["h"]:
        profile["contrast"] = round(float(host["v"]) / float(host["h"]), 3)
    profile["note"] = (
        "stem_v / stem_h from font/build/stems.py "
        f"({stems['scan']} scan, n_v={host['n_v']} n_h={host['n_h']})"
    )
    cfg["measured_profile"] = profile

    masters = cfg.get("weight_masters")
    if isinstance(masters, list):
        for row in masters:
            if not isinstance(row, dict):
                continue
            mpath = resolve_letter_source(row.get("path"))
            if mpath is None:
                continue
            try:
                mf = TTFont(str(mpath))
            except Exception:
                continue
            mh = measure_host(mf, principal=principal)
            if mh["v"] is not None:
                row["stem_v"] = mh["v"]
            if mh["h"] is not None:
                row["stem_h"] = mh["h"]
        cfg["weight_masters"] = masters

    base_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{base}: host v={host['v']} h={host['h']} "
        f"atoms={len(atoms)} scan={stems['scan']} -> {glyphs_path(base).name}"
    )
    return {"base": base, "host": {"v": host["v"], "h": host["h"]}, "atoms": len(atoms)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", action="append", default=None, help="face id; repeatable")
    ap.add_argument("--write", action="store_true", help="write bases/*.json and glyphs.json")
    ap.add_argument("--principal", action="store_true", help="also scan along the main stroke angle")
    args = ap.parse_args()
    if not args.write:
        raise SystemExit("pass --write to store measurements")
    bases = args.base
    if not bases:
        bases = sorted(p.stem for p in (PKG / "bases").glob("*.json"))
    for base in bases:
        try:
            write_face(base, principal=args.principal)
        except SystemExit as exc:
            print(f"SKIP {base}: {exc}")


if __name__ == "__main__":
    main()
