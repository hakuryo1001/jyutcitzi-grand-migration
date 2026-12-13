#!/usr/bin/env python3
"""Measure ⿰/⿱ gutters: host Han vs composed johab, per face.

Writes font/engine/results/coherence/<base>.json. Read-only on font rules.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_johab_commit  # noqa: E402
from jczspec.families import classify_family, template_for  # noqa: E402

OUT_DIR = PKG / "engine" / "results" / "coherence"

HAN_LR = list("好汐姐峭快持行河他明林村情性休任")
HAN_TB = list("字李花草思想昌星男安")
STEM_CHARS = list("十工川")

JOHAB = [
    ("zik", "D-LR"),
    ("paa", "D-LR"),
    ("gaau", "D-LR"),
    ("faa", "D-LR"),
    ("naa", "D-LR"),
    ("baa", "D-TB"),
    ("maa", "D-TB"),
    ("daa", "D-TB"),
    ("saa", "D-TB"),
    ("jau", "D-TB"),
    ("kis", "RA"),
    ("bat", "RA"),
    ("sdaa", "CC"),
    ("mwui", "CC"),
    ("as", "NC"),
    ("am", "NC"),
    ("sm", "CO"),
    ("zzz", "CO"),
]

WRAPS = [
    ("zik", "亻", "s-left"),
    ("zik", "氵", "s-left"),
    ("zik", "忄", "s-left"),
    ("zik", "扌", "s-left"),
    ("zik", "彳", "s-left"),
    ("zik", "糸", "s-bottom"),
    ("baa", "艹", "s-top"),
    ("zik", "頁", "s-right"),
]


def _median(xs: list[float]) -> float | None:
    if not xs:
        return None
    return float(statistics.median(xs))


def _contour_bounds(gs, name: str) -> list[tuple[float, float, float, float]]:
    rp = DecomposingRecordingPen(gs)
    try:
        gs[name].draw(rp)
    except Exception:
        return []
    out: list[tuple[float, float, float, float]] = []
    cur: list = []
    for op, args in rp.value:
        cur.append((op, args))
        if op in ("closePath", "endPath"):
            bp = BoundsPen(None)
            try:
                for o, a in cur:
                    getattr(bp, o)(*a)
            except Exception:
                cur = []
                continue
            if bp.bounds is not None:
                x0, y0, x1, y1 = (float(v) for v in bp.bounds)
                if x1 > x0 and y1 > y0:
                    out.append((x0, y0, x1, y1))
            cur = []
    return out


def _union(boxes: list[tuple[float, float, float, float]]):
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _split_k2(
    boxes: list[tuple[float, float, float, float]], axis: str
) -> tuple[list, list] | None:
    if len(boxes) < 2:
        return None
    idx = 0 if axis == "x" else 1
    idx1 = 2 if axis == "x" else 3
    centers = [((b[idx] + b[idx1]) / 2.0, b) for b in boxes]
    centers.sort(key=lambda t: t[0])
    # Largest gap between consecutive contour centers.
    best_i = 0
    best_gap = -1.0
    for i in range(len(centers) - 1):
        gap = centers[i + 1][0] - centers[i][0]
        if gap > best_gap:
            best_gap = gap
            best_i = i
    left = [c[1] for c in centers[: best_i + 1]]
    right = [c[1] for c in centers[best_i + 1 :]]
    if not left or not right:
        return None
    return left, right


def _pair_metrics(a, b, axis: str) -> dict:
    au, bu = _union(a), _union(b)
    assert au and bu
    if axis == "x":
        gutter = bu[0] - au[2]
        span = max(au[2], bu[2]) - min(au[0], bu[0])
        share = (au[2] - au[0]) / max(span, 1e-6)
        a_ext = (au[1], au[3])
        b_ext = (bu[1], bu[3])
    else:
        # y-up: first part is top (higher y). Split put lower-center first.
        top, bot = (bu, au) if au[1] < bu[1] else (au, bu)
        gutter = top[1] - bot[3]
        span = max(top[3], bot[3]) - min(top[1], bot[1])
        share = (top[3] - top[1]) / max(span, 1e-6)
        a_ext = (top[0], top[2])
        b_ext = (bot[0], bot[2])
        au, bu = top, bot
    return {
        "gutter": round(gutter, 2),
        "share": round(share, 4),
        "first": [round(v, 2) for v in au],
        "second": [round(v, 2) for v in bu],
        "first_cross": [round(v, 2) for v in a_ext],
        "second_cross": [round(v, 2) for v in b_ext],
    }


def measure_glyph(gs, name: str, axis: str) -> dict | None:
    boxes = _contour_bounds(gs, name)
    split = _split_k2(boxes, axis)
    if split is None:
        return None
    return _pair_metrics(split[0], split[1], axis)


def measure_shaped_groups(groups: list[list[tuple]], axis: str) -> dict | None:
    """Split glyph-union boxes on the largest center gap along axis."""
    unions = [u for u in (_union(g) for g in groups if g) if u]
    split = _split_k2(unions, axis)
    if split is None:
        return None
    return _pair_metrics(split[0], split[1], axis)


def stem_width(gs, name: str) -> float | None:
    boxes = _contour_bounds(gs, name)
    stems = []
    for x0, y0, x1, y1 in boxes:
        w, h = x1 - x0, y1 - y0
        if h > 2.0 * w and h > 200:
            stems.append(w)
    if not stems:
        return None
    return float(min(stems))


def _shape(font_path: Path, text: str):
    import uharfbuzz as hb

    blob = hb.Blob.from_file_path(str(font_path))
    face = hb.Face(blob)
    font = hb.Font(face)
    tt = TTFont(str(font_path))
    order = tt.getGlyphOrder()
    gs = tt.getGlyphSet()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    pen_x = pen_y = 0.0
    out = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        gid = info.codepoint
        name = order[gid] if gid < len(order) else f"gid{gid}"
        x = pen_x + pos.x_offset
        y = pen_y + pos.y_offset
        raw = _contour_bounds(gs, name)
        boxes = [(a + x, b + y, c + x, d + y) for a, b, c, d in raw]
        out.append((name, float(pos.x_advance), boxes))
        pen_x += pos.x_advance
        pen_y += pos.y_advance
    return out, gs


def _bases() -> dict:
    man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    return man.get("bases") or {}


def report_face(base: str, cfg: dict) -> dict:
    from build.sources import resolve_letter_source

    src_path = resolve_letter_source(cfg.get("letter_source"))
    if src_path is None:
        raise SystemExit(f"{base}: letter source not found")
    named = {
        "source-han-sans-regular": PKG
        / "dist"
        / "source-han-sans-regular"
        / "JyutcitziJohabSans-Regular.ttf",
        "source-han-serif-regular": PKG
        / "dist"
        / "source-han-serif-regular"
        / "JyutcitziJohabSerif-Regular.ttf",
        "pmingliu": PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
    }
    johab_path = named.get(base)
    if johab_path is None:
        hits = sorted((PKG / "dist" / base).glob("JyutcitziJohab*.ttf"))
        if not hits:
            raise SystemExit(f"{base}: no built johab face")
        johab_path = hits[0]

    src = TTFont(str(src_path))
    src_gs = src.getGlyphSet()
    cmap = src.getBestCmap() or {}

    han_lr, han_tb = [], []
    for ch in HAN_LR:
        name = cmap.get(ord(ch))
        if not name:
            continue
        m = measure_glyph(src_gs, name, "x")
        if m:
            m["char"] = ch
            han_lr.append(m)
    for ch in HAN_TB:
        name = cmap.get(ord(ch))
        if not name:
            continue
        m = measure_glyph(src_gs, name, "y")
        if m:
            m["char"] = ch
            han_tb.append(m)

    stems = []
    for ch in STEM_CHARS:
        name = cmap.get(ord(ch))
        if not name:
            continue
        w = stem_width(src_gs, name)
        if w is not None:
            stems.append({"char": ch, "stem": round(w, 2)})

    johab, wraps = [], []
    if johab_path.exists():
        for syl, expect in JOHAB:
            parses = parse_syllable(syl)
            if not parses:
                continue
            p = parses[0]
            text = to_johab_commit(p)
            shaped, _ = _shape(johab_path, text)
            ink = [b for _, _, boxes in shaped for b in boxes]
            tmpl = template_for(p)
            axis = "y" if tmpl in ("D-TB", "CO") else "x"
            if len([n for n, _, boxes in shaped if boxes]) <= 1:
                m = measure_glyph(
                    TTFont(str(johab_path)).getGlyphSet(), shaped[0][0], axis
                )
            else:
                groups = [boxes for _, _, boxes in shaped if boxes]
                m = measure_shaped_groups(groups, axis)
            if m:
                m.update(
                    {
                        "syllable": syl,
                        "template": tmpl,
                        "family": classify_family(p),
                        "expect": expect,
                    }
                )
                johab.append(m)
        zwj = "\u200d"
        for syl, rad, slot in WRAPS:
            parses = parse_syllable(syl)
            if not parses:
                continue
            text = to_johab_commit(parses[0]) + zwj + rad
            shaped, _ = _shape(johab_path, text)
            if slot in ("s-left", "s-right"):
                axis = "x"
            else:
                axis = "y"
            groups = [boxes for _, _, boxes in shaped if boxes]
            m = measure_shaped_groups(groups, axis)
            if m:
                m.update({"syllable": syl, "radical": rad, "wrap": slot})
                wraps.append(m)

    def pack(rows, key="gutter"):
        vals = [r[key] for r in rows if key in r]
        return {
            "n": len(rows),
            "median_gutter": _median([r["gutter"] for r in rows]),
            "median_share": _median([r["share"] for r in rows]),
            "rows": rows,
        }

    by_tmpl: dict[str, list] = {}
    for r in johab:
        by_tmpl.setdefault(r["template"], []).append(r)

    return {
        "base": base,
        "letter_source": cfg["letter_source"],
        "stem": {
            "median": _median([s["stem"] for s in stems]),
            "rows": stems,
        },
        "han_lr": pack(han_lr),
        "han_tb": pack(han_tb),
        "johab": pack(johab),
        "johab_by_template": {
            t: {
                "median_gutter": _median([r["gutter"] for r in rs]),
                "median_share": _median([r["share"] for r in rs]),
                "n": len(rs),
            }
            for t, rs in by_tmpl.items()
        },
        "wraps": pack(wraps),
    }


def main() -> int:
    bases = _bases()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wanted = sys.argv[1:] or list(bases)
    for base in wanted:
        if base not in bases:
            print(f"skip unknown {base}", file=sys.stderr)
            continue
        doc = report_face(base, bases[base])
        path = OUT_DIR / f"{base}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(
            f"{base}: han_lr gutter={doc['han_lr']['median_gutter']} "
            f"share={doc['han_lr']['median_share']} "
            f"johab={doc['johab']['median_gutter']} "
            f"wrap={doc['wraps']['median_gutter']} "
            f"stem={doc['stem']['median']} -> {path}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
