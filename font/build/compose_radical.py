"""Host-drawn semanophores: stack, mirror, or lift a component out of a host glyph.

Recipes live in ``font/rules/composed.json``. ``stack`` and ``flip-x`` draw in
the design grid. ``extract`` keeps whole contours of one side of a host
character and draws them in host coordinates; a contour that really belongs to
both sides of the cut is clipped, and anything else is not sliced.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen

RULES = Path(__file__).resolve().parents[1] / "rules" / "composed.json"

# A contour is sliced only when it reaches this far past the cut on both sides,
# as a fraction of the whole character. That is a stroke that really is both
# components (丽's skeleton). A stroke that merely crosses the cut stays whole
# when most of it is on the kept side, and is dropped when it is not.
_SPAN = 0.12
_CLIP_SCALE = 100


class _C:
    """One contour: original pen ops, plus a polyline used to decide the cut."""

    __slots__ = ("ops", "flat", "poly")

    def __init__(self, ops, flat, poly=None):
        self.ops = ops
        self.flat = flat
        self.poly = poly


@lru_cache(maxsize=1)
def load_composed(path: str | None = None) -> dict:
    """Character → recipe. Missing file yields an empty book."""
    p = Path(path) if path else RULES
    if not p.is_file():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def recipe_for(atom: str, recipes: dict | None = None) -> dict | None:
    if not atom or len(atom) != 1:
        return None
    book = load_composed() if recipes is None else recipes
    row = book.get(atom)
    return row if isinstance(row, dict) else None


def _one_char(value) -> str | None:
    if isinstance(value, str) and len(value) == 1:
        return value
    return None


def recipe_parts(recipe: dict) -> list[str] | None:
    """Encoded host characters the op draws, or None when the recipe is unusable."""
    op = recipe.get("op")
    if op == "stack":
        parts = recipe.get("parts")
        if (
            isinstance(parts, list)
            and len(parts) == 2
            and all(_one_char(p) for p in parts)
        ):
            return list(parts)
        return None
    if op == "flip-x":
        part = _one_char(recipe.get("part"))
        return [part] if part else None
    if op == "extract":
        part = _one_char(recipe.get("part"))
        if not part:
            return None
        cuts = recipe.get("cuts")
        if not isinstance(cuts, list) or not cuts:
            return None
        if not all(c in ("left", "right", "top", "bottom", "enclosure") for c in cuts):
            return None
        return [part]
    return None


def _glyph_name(cmap, gs, ch: str) -> str | None:
    name = cmap.get(ord(ch)) if cmap else None
    if not name or name not in gs:
        return None
    return name


def _ink(gs, name: str):
    pen = BoundsPen(gs)
    gs[name].draw(pen)
    return pen.bounds


def _fit_uniform(ink, half) -> Transform | None:
    """Uniform scale of *ink* into *half*, centered. Shape is preserved."""
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    hx0, hy0, hx1, hy1 = (float(v) for v in half)
    iw, ih = ix1 - ix0, iy1 - iy0
    hw, hh = hx1 - hx0, hy1 - hy0
    if iw <= 1e-6 or ih <= 1e-6 or hw <= 1e-6 or hh <= 1e-6:
        return None
    s = min(hw / iw, hh / ih)
    ox = hx0 + (hw - iw * s) / 2.0 - ix0 * s
    oy = hy0 + (hh - ih * s) / 2.0 - iy0 * s
    return Transform(s, 0, 0, s, ox, oy)


def _sample_curve(p0, p1, p2, p3, into):
    for i in range(1, 13):
        t = i / 12.0
        u = 1.0 - t
        into.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
        ))


def _sample_quad(cur, off, nxt, into):
    for s in range(1, 7):
        t = s / 6.0
        u = 1.0 - t
        into.append((
            u * u * cur[0] + 2 * u * t * off[0] + t * t * nxt[0],
            u * u * cur[1] + 2 * u * t * off[1] + t * t * nxt[1],
        ))


def _contours_from_glyph(glyph) -> list[_C]:
    rec = RecordingPen()
    try:
        glyph.draw(rec)
    except Exception:
        return []
    contours: list[_C] = []
    ops: list = []
    flat: list[tuple[float, float]] = []
    cx = cy = None
    start = None

    def flush() -> None:
        nonlocal ops, flat, cx, cy, start
        if len(flat) >= 3 and ops:
            contours.append(_C(ops, flat))
        ops = []
        flat = []
        cx = cy = start = None

    for op, args in rec.value:
        if op == "moveTo":
            flush()
            ops = [(op, args)]
            cx, cy = float(args[0][0]), float(args[0][1])
            start = (cx, cy)
            flat = [(cx, cy)]
        elif op == "lineTo":
            ops.append((op, args))
            x, y = float(args[0][0]), float(args[0][1])
            flat.append((x, y))
            cx, cy = x, y
        elif op == "curveTo":
            ops.append((op, args))
            pts = [(float(p[0]), float(p[1])) for p in args]
            if cx is not None and len(pts) >= 3:
                _sample_curve((cx, cy), pts[-3], pts[-2], pts[-1], flat)
                cx, cy = pts[-1]
        elif op == "qCurveTo":
            ops.append((op, args))
            pts = [(float(p[0]), float(p[1])) for p in args if p is not None]
            if cx is None or not pts:
                continue
            cur = (cx, cy)
            offs, on = pts[:-1], pts[-1]
            if not offs:
                flat.append(on)
                cx, cy = on
            else:
                for i, off in enumerate(offs):
                    nxt = on if i == len(offs) - 1 else (
                        (off[0] + offs[i + 1][0]) / 2.0,
                        (off[1] + offs[i + 1][1]) / 2.0,
                    )
                    _sample_quad(cur, off, nxt, flat)
                    cur = nxt
                cx, cy = cur
        elif op == "closePath":
            ops.append((op, args))
            if start is not None and flat and flat[-1] != start:
                flat.append(start)
            flush()
    flush()
    return contours


def _bounds(contours: list[_C]):
    xs = [p[0] for c in contours for p in c.flat]
    ys = [p[1] for c in contours for p in c.flat]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def _coverage(contours: list[_C], axis: int):
    box = _bounds(contours)
    if box is None:
        return None
    lo = box[axis]
    hi = box[2 + axis]
    step = 4.0
    n = max(2, int((hi - lo) / step) + 1)
    cov = [0] * n
    for c in contours:
        pts = c.flat
        for a, b in zip(pts, pts[1:]):
            dist = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1.0)
            steps = int(dist / 2.0) + 1
            for i in range(steps + 1):
                t = i / steps
                v = a[axis] + (b[axis] - a[axis]) * t
                k = int((v - lo) / step)
                if 0 <= k < n:
                    cov[k] += 1
    return lo, step, cov


def _tall_neck(contours: list[_C]) -> float | None:
    """Cut just under the top of an outline fused to the component below.

    PMingLiU draws ⺷ and the rest of 羲 as one contour. The sheep head is the
    top fifth of that contour; the valley lands inside the component under it.
    """
    box = _bounds(contours)
    if box is None:
        return None
    height = box[3] - box[1]
    if height <= 1:
        return None
    best = None
    for c in contours:
        ys = [p[1] for p in c.flat]
        span = max(ys) - min(ys)
        if span < 0.85 * height:
            continue
        # The head sits on top of an empty band. A fixed fifth of the contour
        # lands in the crown on PMingLiU. Cut in that band instead.
        band = _neck_band(contours)
        cut = band if band is not None else max(ys) - 0.20 * span
        if best is None or cut > best:
            best = cut
    return best


def _neck_band(contours: list[_C]) -> float | None:
    """Y in the gap between a fused head and the separate body under it.

    The body has its own contours, and they stop where the body stops. The
    head's lowest bar sits just above that. Cutting through the quiet stem
    between the head's own bars severs the crown, so the cut stays in the
    gap under the lowest bar.
    """
    box = _bounds(contours)
    if box is None:
        return None
    height = box[3] - box[1]
    if height <= 1:
        return None
    top = box[3]
    fused = []
    body_top = None
    for c in contours:
        y0, y1 = _span(c, 1)
        if y1 - y0 >= 0.85 * height:
            fused.append(c)
            continue
        if y1 >= top - 0.06 * height:
            continue
        if body_top is None or y1 > body_top:
            body_top = y1
    if not fused or body_top is None:
        return None
    cov_row = _coverage(fused, 1)
    if cov_row is None:
        return None
    lo, step, cov = cov_row
    peak = max(cov) or 1
    bars = [
        lo + i * step
        for i, count in enumerate(cov)
        if count >= 0.25 * peak and lo + i * step > body_top
    ]
    if not bars:
        return None
    head_bottom = min(bars)
    if head_bottom - body_top < step:
        return None
    return (body_top + head_bottom) / 2.0


def _choose_cut(contours: list[_C], side: str) -> float | None:
    """Widest low-coverage valley with ink on both sides. Font y grows up."""
    axis = 0 if side in ("left", "right") else 1
    covered = _coverage(contours, axis)
    if covered is None:
        return None
    lo, step, cov = covered
    total = sum(cov) or 1
    mx = max(cov) or 1
    pref = [0]
    for c in cov:
        pref.append(pref[-1] + c)
    # An empty gap first, so a thin stroke is not swallowed into the cut.
    # A low-but-not-empty band only when nothing is empty: that is where two
    # components overlap in projection (飠 beside 毚, 攵 beside 白).
    strict = _best_valley(contours, side, lo, step, cov, pref, total, mx, 2)
    loose = None if strict is not None else _best_valley(
        contours, side, lo, step, cov, pref, total, mx, mx * 0.18
    )
    return strict if strict is not None else loose


def _best_valley(contours, side, lo, step, cov, pref, total, mx, thresh) -> float | None:
    best = None
    n = len(cov)
    i = 1
    while i < n - 1:
        if cov[i] <= thresh:
            j = i
            while j < n - 1 and cov[j] <= thresh:
                j += 1
            if i > 0 and j < n:
                left = pref[i] / total
                right = (total - pref[j]) / total
                if side in ("right", "top"):
                    kept, other = right, left
                else:
                    kept, other = left, right
                if kept >= 0.08 and other >= 0.12:
                    cut = lo + (i + j) / 2.0 * step
                    # The white inside a thick stroke is also a valley. A real
                    # component gap has a whole contour on each side of it.
                    if not _split_has_whole_contours(contours, side, cut):
                        i = j
                        continue
                    depth = min(cov[i:j]) / mx
                    score = (1.0 - depth) * 10.0 + min(kept, other)
                    if depth < 0.05:
                        score += 3.0
                    if best is None or score > best[0]:
                        best = (score, cut)
            i = j
        else:
            i += 1
    return None if best is None else best[1]


def _cut_at(contours: list[_C], side: str, frac: float) -> float | None:
    box = _bounds(contours)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    if side in ("left", "right"):
        return x0 + float(frac) * (x1 - x0)
    return y0 + float(frac) * (y1 - y0)


def _split_has_whole_contours(contours: list[_C], side: str, cut: float) -> bool:
    """True when one contour sits wholly on each side of *cut*."""
    kept = other = False
    for c in contours:
        frac = _kept_frac(c, side, cut)
        if frac >= 0.98:
            kept = True
        elif frac <= 0.02:
            other = True
        if kept and other:
            return True
    return False


def _kept_frac(contour: _C, side: str, cut: float) -> float:
    axis = 0 if side in ("left", "right") else 1
    vals = [p[axis] for p in contour.flat]
    if not vals:
        return 0.0
    if side in ("right", "top"):
        return sum(v >= cut for v in vals) / len(vals)
    return sum(v <= cut for v in vals) / len(vals)


def _clip_poly(flat, side: str, cut: float) -> list[list[tuple[float, float]]]:
    """Clip one contour to the kept half-plane. Empty if the clip fails."""
    try:
        import pyclipper
    except ImportError:
        return []
    s = _CLIP_SCALE
    path = [(int(round(x * s)), int(round(y * s))) for x, y in flat]
    if len(path) >= 2 and path[0] == path[-1]:
        path = path[:-1]
    if len(path) < 3:
        return []
    big = 2_000_000
    c = int(round(cut * s))
    if side == "right":
        rect = [(c, -big), (big, -big), (big, big), (c, big)]
    elif side == "left":
        rect = [(-big, -big), (c, -big), (c, big), (-big, big)]
    elif side == "top":
        rect = [(-big, c), (big, c), (big, big), (-big, big)]
    else:
        rect = [(-big, -big), (big, -big), (big, c), (-big, c)]
    pc = pyclipper.Pyclipper()
    try:
        pc.AddPath(path, pyclipper.PT_SUBJECT, True)
        pc.AddPath(rect, pyclipper.PT_CLIP, True)
        res = pc.Execute(
            pyclipper.CT_INTERSECTION,
            pyclipper.PFT_NONZERO,
            pyclipper.PFT_NONZERO,
        )
    except Exception:
        return []
    out = []
    for poly in res or []:
        if len(poly) >= 3:
            out.append([(x / s, y / s) for x, y in poly])
    return out


def _area(poly) -> float:
    acc = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return abs(acc) * 0.5


def _drop_nubs(pieces: list[_C]) -> list[_C]:
    """A clip can leave a scrap of the other component beside the real stroke.

    Whole contours are kept. Only a clipped piece smaller than a real stroke
    is dropped, so 飠 does not keep a sliced edge of 毚.
    """
    wholes = [c for c in pieces if c.poly is None]
    clips = [c for c in pieces if c.poly is not None]
    if not clips:
        return pieces
    ref = wholes or clips
    ceiling = max(_area(c.poly if c.poly is not None else c.flat) for c in ref)
    if ceiling <= 0:
        return pieces
    return wholes + [c for c in clips if _area(c.poly) >= ceiling * 0.08]


def _spans(contour: _C, side: str, cut: float, reach_x: float, reach_y: float) -> bool:
    xs = [p[0] for p in contour.flat]
    ys = [p[1] for p in contour.flat]
    if side in ("left", "right"):
        return min(xs) < cut - reach_x and max(xs) > cut + reach_x
    return min(ys) < cut - reach_y and max(ys) > cut + reach_y


def _assign(contours: list[_C], side: str, cut: float, force: bool = False) -> list[_C] | None:
    ink = _bounds(contours)
    if ink is None:
        return None
    reach_x = (ink[2] - ink[0]) * _SPAN
    reach_y = (ink[3] - ink[1]) * _SPAN
    kept: list[_C] = []
    for c in contours:
        if _spans(c, side, cut, reach_x, reach_y):
            frac = _kept_frac(c, side, cut)
            # A side stroke that is mostly the other component is not sliced:
            # the slice keeps a scrap of that component (serif 飠's roof).
            # A top contour that is both pieces, like 丽's skeleton, is sliced.
            if not force and side in ("left", "right") and not 0.40 <= frac <= 0.60:
                if frac >= 0.5:
                    kept.append(c)
                continue
            for poly in _clip_poly(c.flat, side, cut):
                kept.append(_C(None, poly, poly=poly))
            continue
        if _kept_frac(c, side, cut) >= 0.5:
            kept.append(c)
    kept = _drop_nubs(kept)
    if not kept:
        return None
    return kept


def _top_cover(contours: list[_C]) -> list[_C] | None:
    """A wide shallow contour that touches the top is the cover, not the body.

    冖 in 冪 is that shape. A top bar that is only the first stroke of a taller
    component (the two bars of 丽, the frame of 雨) is not: more than one
    contour touches the top, or the contour is tall.
    """
    box = _bounds(contours)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    if width <= 1 or height <= 1:
        return None
    touch = [
        c for c in contours
        if max(p[1] for p in c.flat) >= y1 - 0.04 * height
    ]
    if len(touch) != 1:
        return None
    c = touch[0]
    cy0 = min(p[1] for p in c.flat)
    cy1 = max(p[1] for p in c.flat)
    cx0 = min(p[0] for p in c.flat)
    cx1 = max(p[0] for p in c.flat)
    tall = (cy1 - cy0) / height
    wide = (cx1 - cx0) > 0.60 * width
    if not wide:
        return None
    # 冖 is a short bar. 雨's frame is taller and has the drops inside it.
    # 合's roof is a similar height but nothing sits inside it, so the valley
    # cut is what separates 合 from 皿.
    margin = 0.04 * height
    interiors = []
    for other in contours:
        if other is c:
            continue
        ox0 = min(p[0] for p in other.flat)
        oy0 = min(p[1] for p in other.flat)
        ox1 = max(p[0] for p in other.flat)
        oy1 = max(p[1] for p in other.flat)
        if ox0 >= cx0 - margin and ox1 <= cx1 + margin and oy0 >= cy0 - margin and oy1 <= cy1 + margin:
            interiors.append(other)
    # One stray stroke inside a roof is not 雨's drops. 合 stays on the valley.
    if tall >= 0.50 or (tall >= 0.32 and len(interiors) < 2):
        return None
    # A short bar that a stroke hangs well below is the first stroke of a
    # taller component (㓁), not 冖. 巾's crosses in 冪 only nick the bar.
    if tall < 0.32:
        for other in contours:
            if other is c or other in interiors:
                continue
            oy0 = min(p[1] for p in other.flat)
            oy1 = max(p[1] for p in other.flat)
            if oy1 >= cy0 - margin and cy0 - oy0 > 0.10 * height:
                return None
    return [c, *interiors]


def _enclosure(contours: list[_C]) -> list[_C] | None:
    """⿹ cover: strokes that touch the top or the right, plus the inner top bar.

    The phonetic sits in the hole and is dropped whole. A cover stroke that
    enters the hole stays, because it is not clipped.
    """
    box = _bounds(contours)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    if width <= 1 or height <= 1:
        return None
    top = [
        c for c in contours
        if max(p[1] for p in c.flat) >= y1 - 0.08 * height
    ]
    # 弗 also reaches the right edge. The hook of 气 overlaps the top stroke;
    # 弗 does not.
    top_floor = min(min(p[1] for p in c.flat) for c in top) if top else y1
    right = []
    for c in contours:
        if c in top:
            continue
        if max(p[0] for p in c.flat) < x1 - 0.06 * width:
            continue
        if max(p[1] for p in c.flat) >= top_floor:
            right.append(c)
    if not top or not right:
        return None
    band_lo = min(min(p[1] for p in c.flat) for c in top)
    band_hi = max(max(p[1] for p in c.flat) for c in top)
    extra = []
    mid = (y0 + y1) / 2.0
    for c in contours:
        if c in top or c in right:
            continue
        cy0 = min(p[1] for p in c.flat)
        cy1 = max(p[1] for p in c.flat)
        span = cy1 - cy0
        if span <= 1:
            continue
        overlap = min(cy1, band_hi) - max(cy0, band_lo)
        if overlap > 0.5 * span and cy0 > mid:
            extra.append(c)
    return top + right + extra


def _cuts_of(recipe: dict) -> tuple[list[str], list]:
    cuts = list(recipe.get("cuts") or [])
    ats = recipe.get("at")
    if not isinstance(ats, list):
        ats = [None] * len(cuts)
    while len(ats) < len(cuts):
        ats.append(None)
    return cuts, ats


def _attached_to_top(contours: list[_C]) -> list[_C]:
    """Drop a piece that sits clear below the top component.

    靈's 巫 sends a few strokes up into the gap under 雨. They survive the
    valley cut and are not part of the frame, so they go.
    """
    box = _bounds(contours)
    if box is None or len(contours) < 2:
        return contours
    height = box[3] - box[1]
    if height <= 1:
        return contours
    top = [c for c in contours if max(p[1] for p in c.flat) >= box[3] - 0.04 * height]
    if not top:
        return contours
    # A thin top stroke is not the component. 丽's two bars must not shed the
    # rest of 丽. 雨's frame is tall, and the strokes under it are not 雨.
    top_floor = min(min(p[1] for p in c.flat) for c in top)
    if box[3] - top_floor < 0.25 * height:
        return contours
    kept = list(top)
    margin = 0.02 * height
    pending = [c for c in contours if c not in kept]
    grew = True
    while grew and pending:
        grew = False
        floor = min(min(p[1] for p in c.flat) for c in kept) - margin
        still = []
        for c in pending:
            if max(p[1] for p in c.flat) >= floor:
                kept.append(c)
                grew = True
            else:
                still.append(c)
        pending = still
    return kept or contours


def cut_points(contours, cuts, at=None):
    """Apply *cuts* to polylines. Return kept polylines, or None.

    *contours* is a list of point lists. Used by tests and by the share
    measurement. A cut that removes nothing is kept only when an earlier cut
    in the same recipe already separated a piece.
    """
    wrapped = [_C(None, [(float(x), float(y)) for x, y in c]) for c in contours]
    recipe = {"cuts": list(cuts), "at": list(at) if at is not None else None}
    got = _apply(wrapped, *_cuts_of(recipe))
    if got is None:
        return None
    return [list(c.flat) for c in got]


def _span(contour: _C, axis: int) -> tuple[float, float]:
    vals = [p[axis] for p in contour.flat]
    return min(vals), max(vals)


def _side_cluster(contours: list[_C], side: str) -> list[_C] | None:
    """The component on one side, grown from the outer strokes.

    The valley prefers the most balanced gap, which on 救 sits inside 求 and
    on 派 drops 𠂢's long stroke. Overlap is measured against the candidate's
    own width, so a stroke that merely crosses the gap stays with its side.
    """
    box = _bounds(contours)
    if box is None:
        return None
    width = box[2] - box[0]
    if width <= 1:
        return None
    seeds = []
    for c in contours:
        x0, x1 = _span(c, 0)
        frac = ((x0 + x1) / 2.0 - box[0]) / width
        if side == "right" and frac >= 0.62 and (x0 - box[0]) >= 0.35 * width:
            seeds.append(c)
        elif side == "left" and frac <= 0.25 and (box[2] - x1) >= 0.35 * width:
            seeds.append(c)
    if not seeds:
        return None
    kept = list(seeds)
    grew = True
    while grew:
        grew = False
        kx0 = min(_span(c, 0)[0] for c in kept)
        kx1 = max(_span(c, 0)[1] for c in kept)
        for c in contours:
            if c in kept:
                continue
            x0, x1 = _span(c, 0)
            span = max(1.0, x1 - x0)
            overlap = min(x1, kx1) - max(x0, kx0)
            frac = ((x0 + x1) / 2.0 - box[0]) / width
            if overlap < 0.50 * span:
                continue
            if (side == "right" and frac >= 0.50) or (side == "left" and frac <= 0.50):
                kept.append(c)
                grew = True
    if len(kept) >= len(contours):
        return None
    return kept


def _cluster_side_ok(before: list[_C], after: list[_C], width_limit: float) -> bool:
    """A cluster that still spans the character, or that lost its height, failed."""
    src = _bounds(before)
    kept = _bounds(after)
    if src is None or kept is None:
        return False
    width = src[2] - src[0]
    height = src[3] - src[1]
    if width <= 1 or height <= 1:
        return False
    if (kept[2] - kept[0]) > width_limit * width:
        return False
    if kept[3] < src[3] - 0.12 * height:
        return False
    if kept[1] > src[1] + 0.12 * height:
        return False
    return True


def _center_piece(contours: list[_C]) -> list[_C] | None:
    """What is left after the left cluster and the right cluster are removed.

    卿 is 𠂤 卩 皀 and 微 is 彳 𡵂 攵. A sequential right cut would keep the
    rightmost component, so the center is the complement of both sides.
    """
    left = _side_cluster(contours, "left")
    right = _side_cluster(contours, "right")
    if not left or not right:
        return None
    ban = {id(c) for c in left} | {id(c) for c in right}
    mid = [c for c in contours if id(c) not in ban]
    if not mid or len(mid) >= len(contours):
        return None
    src = _bounds(contours)
    kept = _bounds(mid)
    if src is None or kept is None:
        return None
    width = src[2] - src[0]
    height = src[3] - src[1]
    if width <= 1 or height <= 1:
        return None
    # The center sits a little inside the host. It is still the component
    # when it keeps most of the host's height and well under its width.
    if (kept[2] - kept[0]) > 0.70 * width:
        return None
    if kept[3] < src[3] - 0.20 * height or kept[1] > src[1] + 0.20 * height:
        return None
    # 𡵂 stands on two feet. A complement that kept only one of them, or that
    # still holds 彳, is not the center component.
    if not _stands_on_both_sides(mid):
        return None
    return mid


def _top_cluster(contours: list[_C]) -> list[_C] | None:
    """The component that touches the top, grown down through its own strokes.

    罕, 夢 and 合 have no empty valley between the top component and the body.
    A stroke joins when its top reaches the cluster and a third of it overlaps.
    """
    box = _bounds(contours)
    if box is None:
        return None
    height = box[3] - box[1]
    if height <= 1:
        return None
    seeds = [c for c in contours if _span(c, 1)[1] >= box[3] - 0.06 * height]
    if not seeds:
        return None
    kept = list(seeds)
    grew = True
    while grew:
        grew = False
        floor = min(_span(c, 1)[0] for c in kept)
        ceil = max(_span(c, 1)[1] for c in kept)
        for c in contours:
            if c in kept:
                continue
            cy0, cy1 = _span(c, 1)
            span = cy1 - cy0
            if span <= 1:
                continue
            overlap = min(cy1, ceil) - max(cy0, floor)
            if overlap >= 0.35 * span and cy1 >= floor:
                kept.append(c)
                grew = True
    if len(kept) >= len(contours):
        return None
    return kept


def _lid_piece(contours: list[_C]) -> list[_C] | None:
    """The lid, including a tick that sits on it, and not the body under it.

    塞 draws 宀 as its own contour. Serif splits the tick from the lid, so the
    lid is kept when it meets the tick and stays in the upper half.
    """
    box = _bounds(contours)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    if width <= 1 or height <= 1:
        return None
    seeds = [c for c in contours if _span(c, 1)[1] >= y1 - 0.06 * height]
    if not seeds:
        return None
    kept = list(seeds)
    mid = (y0 + y1) / 2.0
    for c in contours:
        if c in kept:
            continue
        cy0, cy1 = _span(c, 1)
        cx0, cx1 = _span(c, 0)
        if cy1 - cy0 > 0.55 * height:
            continue
        if (cy0 + cy1) / 2.0 < mid:
            continue
        if (cx1 - cx0) < 0.55 * width:
            continue
        floor = min(_span(k, 1)[0] for k in kept)
        ceil = max(_span(k, 1)[1] for k in kept)
        if min(cy1, ceil) - max(cy0, floor) <= 0:
            continue
        kept.append(c)
    if len(kept) >= len(contours):
        return None
    kept_box = _bounds(kept)
    if kept_box is None or kept_box[1] < y0 + 0.50 * height:
        return None
    return kept


def _top_piece(contours: list[_C], neck: bool) -> list[_C] | None:
    cover = _top_cover(contours)
    if cover is not None and len(cover) < len(contours):
        return cover
    # ⺷'s neck is one contour fused to the body. A cluster would keep the horns.
    if not neck:
        cluster = _top_cluster(contours)
        if cluster:
            return cluster
    cut = _tall_neck(contours) if neck else None
    if cut is None:
        cut = _choose_cut(contours, "top")
    if cut is None:
        return None
    got = _assign(contours, "top", cut)
    if got:
        got = _attached_to_top(got)
    return got


def _signed_area(poly) -> float:
    acc = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        acc += x1 * y2 - x2 * y1
    return acc * 0.5


def _orient(poly, positive: bool):
    if (_signed_area(poly) > 0) != positive:
        return list(reversed(poly))
    return list(poly)


def _clip_compound(contours: list[_C], side: str, cut: float) -> list[_C] | None:
    """Clip every contour together, and keep the counters.

    Clipping one fused contour on its own closes across the white inside it.
    PMingLiU and BabelStone 𠂔 are that case: the right of 姊 is one outline
    with a hole, and the hole has to stay a hole.
    """
    try:
        import pyclipper
    except ImportError:
        return None
    s = _CLIP_SCALE
    pc = pyclipper.Pyclipper()
    added = 0
    for c in contours:
        path = [(int(round(x * s)), int(round(y * s))) for x, y in c.flat]
        if len(path) >= 2 and path[0] == path[-1]:
            path = path[:-1]
        if len(path) < 3:
            continue
        pc.AddPath(path, pyclipper.PT_SUBJECT, True)
        added += 1
    if not added:
        return None
    big = 2_000_000
    c = int(round(cut * s))
    if side == "right":
        rect = [(c, -big), (big, -big), (big, big), (c, big)]
    elif side == "left":
        rect = [(-big, -big), (c, -big), (c, big), (-big, big)]
    elif side == "top":
        rect = [(-big, c), (big, c), (big, big), (-big, big)]
    else:
        rect = [(-big, -big), (big, -big), (big, c), (-big, c)]
    pc.AddPath(rect, pyclipper.PT_CLIP, True)
    try:
        tree = pc.Execute2(
            pyclipper.CT_INTERSECTION,
            pyclipper.PFT_NONZERO,
            pyclipper.PFT_NONZERO,
        )
    except Exception:
        return None
    found = []

    def walk(node) -> None:
        for child in node.Childs:
            if child.Contour and len(child.Contour) >= 3:
                found.append((bool(child.IsHole), child.Contour))
            walk(child)

    walk(tree)
    if not found:
        return None
    pieces = []
    for is_hole, raw in found:
        poly = _orient([(x / s, y / s) for x, y in raw], positive=not is_hole)
        if len(poly) >= 3:
            pieces.append(_C(None, poly, poly=poly))
    return pieces or None


def _valley(contours: list[_C], side: str, frac) -> list[_C] | None:
    if frac is not None:
        cut = _cut_at(contours, side, float(frac))
    else:
        cut = _choose_cut(contours, side)
    if cut is None:
        return None
    # An explicit side fraction is a fused component. Clip the whole outline
    # so the counter stays open. A per-contour clip fills that counter.
    if frac is not None and side in ("left", "right"):
        got = _clip_compound(contours, side, cut)
    else:
        got = _assign(contours, side, cut)
    if side == "top" and got:
        got = _attached_to_top(got)
    return got


def _apply(
    contours: list[_C],
    cuts: list[str],
    ats: list,
    neck: bool = False,
    lid: bool = False,
) -> list[_C] | None:
    if not contours or not cuts:
        return None
    # A right cut then a left cut is the center, not the rightmost component.
    if list(cuts) in (["right", "left"], ["left", "right"]):
        return _center_piece(contours)
    changed = False
    for i, side in enumerate(cuts):
        trusted = False
        if side == "enclosure":
            got = _enclosure(contours)
        elif side == "top" and ats[i] is None:
            got = _lid_piece(contours) if lid else _top_piece(contours, neck)
        elif side in ("left", "right"):
            clustered = _side_cluster(contours, side)
            if clustered and _cluster_side_ok(contours, clustered, 0.88):
                got = clustered
                trusted = True
            elif ats[i] is not None:
                got = _valley(contours, side, ats[i])
            else:
                got = _valley(contours, side, None)
        else:
            got = _valley(contours, side, ats[i])
        if got and not trusted and _keeps_too_much(contours, got, side):
            # The gap was not between the two components. Shipping this would
            # draw the neighbour as well. A cluster already passed its own check.
            got = None
        if not got:
            if changed:
                continue
            return None
        # A clipped contour is a new outline even when the count stays one.
        # 秦 is a single contour; the top of it is still a cut.
        if len(got) < len(contours) or any(c.poly is not None for c in got):
            changed = True
        contours = got
    if not changed:
        return None
    return contours


def _keeps_too_much(before: list[_C], after: list[_C], side: str) -> bool:
    """A side cut that still spans most of the character did not separate it."""
    if side not in ("left", "right"):
        return False
    src = _bounds(before)
    kept = _bounds(after)
    if src is None or kept is None:
        return False
    width = src[2] - src[0]
    height = src[3] - src[1]
    if width <= 1 or height <= 1:
        return False
    if (kept[2] - kept[0]) > 0.55 * width:
        return True
    # 刂, 飠, 攵 and 𫧇 run the full height. A result that misses the top or
    # the bottom lost part of the radical when a shared outline was dropped.
    if kept[3] < src[3] - 0.12 * height:
        return True
    if kept[1] > src[1] + 0.12 * height:
        return True
    return False


def _pieces_bounds(contours: list[_C]):
    pen_pts = [p for c in contours for p in c.flat]
    if not pen_pts:
        return None
    xs = [p[0] for p in pen_pts]
    ys = [p[1] for p in pen_pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _stands_on_both_sides(pieces: list[_C]) -> bool:
    box = _bounds(pieces)
    if box is None:
        return False
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    if width <= 1 or height <= 1:
        return False
    lo = y0 + 0.38 * height
    left = right = 0
    for c in pieces:
        for x, y in c.flat:
            if y > lo:
                continue
            if x <= x0 + 0.32 * width:
                left += 1
            if x >= x1 - 0.32 * width:
                right += 1
    return left >= 3 and right >= 3


def _severed_bottom(pieces: list[_C]) -> bool:
    """A clip that crosses one stroke twice left a dangling scrap.

    One flat edge is the cut. Two long edges on the same contour are the
    stroke and the scrap (serif 癶).
    """
    for c in pieces:
        pts = c.poly
        if not pts or len(pts) < 4:
            continue
        ymin = min(p[1] for p in pts)
        spans = []
        on = False
        start = prev = 0.0
        for p in list(pts) + [pts[0]]:
            hit = p[1] <= ymin + 4
            if hit and not on:
                start = prev = p[0]
                on = True
            elif hit and on:
                prev = p[0]
            elif on:
                spans.append(abs(prev - start))
                on = False
        if sum(1 for span in spans if span > 100) >= 2:
            return True
    # A clip that splits one foot into a short island inside the foot.
    # Serif 癶 at a high cut does this; the island is not a second foot.
    box = _bounds(pieces)
    if box is None:
        return False
    height = box[3] - box[1]
    if height <= 1:
        return False
    info = []
    for c in pieces:
        if c.poly is None:
            info.append(None)
            continue
        xs = [p[0] for p in c.poly]
        ys = [p[1] for p in c.poly]
        info.append((min(xs), max(xs), min(ys), max(ys)))
    for i, piece in enumerate(info):
        if piece is None:
            continue
        x0, x1, y0, y1 = piece
        if y0 > box[1] + 4 or (y1 - box[1]) >= 0.55 * height:
            continue
        for j, other in enumerate(info):
            if other is None or i == j:
                continue
            a0, a1, b0, b1 = other
            if b0 > box[1] + 4 or (b1 - box[1]) < 0.80 * height:
                continue
            if x0 >= a0 - 2 and x1 <= a1 + 2:
                return True
    return False


def _full_bottom_bar(pieces: list[_C]) -> bool:
    """The cut landed on a bar that spans the component, not through a stroke.

    𡗗's bottom is one bar. A fraction that slices the sloping bars of 秦
    leaves a flat much shorter than that bar.
    """
    box = _bounds(pieces)
    if box is None:
        return False
    width = box[2] - box[0]
    if width <= 1:
        return False
    xs = []
    for c in pieces:
        pts = c.poly if c.poly is not None else c.flat
        xs.extend(p[0] for p in pts if p[1] <= box[1] + 3)
    if len(xs) < 2:
        return False
    return (max(xs) - min(xs)) > 0.75 * width


def _open_underside(pieces: list[_C]) -> bool:
    """A lid's middle is empty. Ink there is the character under the lid.

    宀 cut from 寶 keeps the lid on a face where the lid is its own shape.
    A cut that still holds 王 has ink in the middle, under the bar.
    """
    box = _bounds(pieces)
    if box is None:
        return False
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    if width <= 1 or height <= 1:
        return False
    n = 0
    for c in pieces:
        pts = c.poly if c.poly is not None else c.flat
        for x, y in pts:
            if y < y0 + 0.45 * height and x0 + 0.22 * width < x < x1 - 0.22 * width:
                n += 1
    return n <= 8


def _ink_runs(pieces: list[_C], axis: int) -> list[float]:
    """Lengths of the filled runs perpendicular to *axis*.

    axis 1 walks horizontal lines and returns vertical-stroke widths.
    axis 0 walks vertical lines and returns horizontal-stroke thicknesses.
    """
    box = _bounds(pieces)
    if box is None:
        return []
    lo = box[axis]
    hi = box[2 + axis]
    span = hi - lo
    if span <= 1:
        return []
    other = 1 - axis
    runs = []
    for i in range(1, 24):
        level = lo + span * i / 24.0
        hits = []
        for c in pieces:
            pts = c.poly if c.poly is not None else c.flat
            if len(pts) < 2:
                continue
            seq = list(pts) + [pts[0]]
            for a, b in zip(seq, seq[1:]):
                a0, b0 = a[axis], b[axis]
                if (a0 <= level < b0) or (b0 <= level < a0):
                    if b0 == a0:
                        continue
                    t = (level - a0) / (b0 - a0)
                    hits.append(a[other] + t * (b[other] - a[other]))
        hits.sort()
        for j in range(0, len(hits) - 1, 2):
            length = hits[j + 1] - hits[j]
            if 1 < length < 0.35 * (box[2 + other] - box[other]):
                runs.append(length)
    return runs


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def _inset_paths(paths: list[list[tuple[float, float]]], dx: float, dy: float):
    """Pull each edge in. dx thins vertical strokes, dy thins horizontal ones."""
    from build.stroke_comp import _offset_axis

    if not paths:
        return paths
    scale = 10.0
    current = [[(x * scale, y * scale) for x, y in poly] for poly in paths]
    if dx >= 0.4:
        current = _offset_axis(current, -dx * scale, "x")
    if dy >= 0.4 and current:
        current = _offset_axis(current, -dy * scale, "y")
    return [[(x / scale, y / scale) for x, y in poly] for poly in current if len(poly) >= 3]


def _shrink_pieces(pieces: list[_C], narrow: float, stroke: float) -> list[_C] | None:
    """Narrow the outline in x, then thin its strokes. Height stays put.

    narrow 0.97 makes the piece 3% less wide. stroke 0.97 insets each side by
    1.5% of that stroke's own thickness.
    """
    box = _bounds(pieces)
    if box is None:
        return None
    cx = (box[0] + box[2]) / 2.0
    vx = _median(_ink_runs(pieces, 1))
    hy = _median(_ink_runs(pieces, 0))
    paths = []
    for c in pieces:
        pts = c.poly if c.poly is not None else c.flat
        if len(pts) < 3:
            continue
        paths.append([(cx + (p[0] - cx) * narrow, p[1]) for p in pts])
    if not paths:
        return None
    if stroke < 1.0 and vx and hy:
        inset = _inset_paths(paths, (1.0 - stroke) / 2.0 * vx, (1.0 - stroke) / 2.0 * hy)
        if inset:
            paths = inset
    return [_C(None, pts, poly=pts) for pts in paths]


def _extract_from_glyph(glyph, recipe: dict) -> list[_C] | None:
    contours = _contours_from_glyph(glyph)
    if not contours:
        return None
    pieces = _apply(
        contours,
        *_cuts_of(recipe),
        neck=bool(recipe.get("neck")),
        lid=bool(recipe.get("lid")),
    )
    if not pieces:
        return None
    if recipe.get("bar") and not _full_bottom_bar(pieces):
        return None
    if recipe.get("open") and not _open_underside(pieces):
        return None
    if _severed_bottom(pieces):
        return None
    src = _bounds(contours)
    kept = _bounds(pieces)
    max_h = recipe.get("max_h")
    if src and kept and isinstance(max_h, (int, float)):
        src_h = src[3] - src[1]
        if src_h > 1 and (kept[3] - kept[1]) > float(max_h) * src_h:
            return None
    narrow = recipe.get("narrow")
    stroke = recipe.get("stroke")
    if isinstance(narrow, (int, float)) or isinstance(stroke, (int, float)):
        pieces = _shrink_pieces(
            pieces,
            float(narrow) if isinstance(narrow, (int, float)) else 1.0,
            float(stroke) if isinstance(stroke, (int, float)) else 1.0,
        )
    return pieces


def _draw_pieces(pen, pieces: list[_C]) -> None:
    for c in pieces:
        if c.poly is not None:
            pen.moveTo(c.poly[0])
            for pt in c.poly[1:]:
                pen.lineTo(pt)
            pen.closePath()
            continue
        for op, args in c.ops or []:
            getattr(pen, op)(*args)


def _extract_draw(glyph, recipe: dict):
    """Return ``(draw_fn, bounds)`` in host units, or None."""
    pieces = _extract_from_glyph(glyph, recipe)
    if not pieces:
        return None
    box = _pieces_bounds(pieces)
    if box is None:
        return None
    frozen = tuple(pieces)

    def draw(pen, _pieces=frozen):
        _draw_pieces(pen, list(_pieces))

    # Bounds of the real curves, not the sample polyline.
    probe = BoundsPen(None)
    try:
        draw(probe)
    except Exception:
        return None
    if probe.bounds is None:
        return None
    return draw, tuple(float(v) for v in probe.bounds)


def compose_draw(atom: str, gs, cmap, grid, recipes: dict | None = None):
    """Return ``(draw_fn, tag, src_box)`` or None.

    ``src_box`` is None for stack and flip-x, which already draw in *grid*.
    For extract it is the kept ink in host units. Parts must be in this face's
    cmap. A cut that does not separate, or a source the face lacks, returns
    None so the caller keeps the outline it already has.
    """
    recipe = recipe_for(atom, recipes)
    if recipe is None:
        return None
    parts = recipe_parts(recipe)
    if not parts:
        return None
    names = []
    for part in parts:
        name = _glyph_name(cmap, gs, part)
        if name is None or _ink(gs, name) is None:
            return None
        names.append(name)
    x0, y0, x1, y1 = (float(v) for v in grid)
    op = recipe.get("op")
    if op == "flip-x":
        name = names[0]
        mirror = Transform(-1, 0, 0, 1, x0 + x1, 0)

        def draw_flip(pen, _gs=gs, _name=name, _t=mirror):
            _gs[_name].draw(TransformPen(pen, _t))

        return draw_flip, "compose:flip-x", None
    if op == "stack":
        mid = (y0 + y1) / 2.0
        halves = ((x0, mid, x1, y1), (x0, y0, x1, mid))
        placed = []
        for name, half in zip(names, halves):
            ink = _ink(gs, name)
            transform = _fit_uniform(ink, half)
            if transform is None:
                return None
            placed.append((name, transform))
        frozen = tuple(placed)

        def draw_stack(pen, _gs=gs, _parts=frozen):
            for name, transform in _parts:
                _gs[name].draw(TransformPen(pen, transform))

        return draw_stack, "compose:stack", None
    if op == "extract":
        drawn = _extract_draw(gs[names[0]], recipe)
        # A host whose top gap keeps only the roof is the wrong character.
        # Try the fallback host instead of shipping that roof.
        if drawn is not None and _one_char(recipe.get("fallback")):
            src_ink = _ink(gs, names[0])
            kept_box = drawn[1]
            src_h = src_ink[3] - src_ink[1]
            kept_h = kept_box[3] - kept_box[1]
            if src_h > 1 and kept_h < 0.48 * src_h:
                drawn = None
        if drawn is None:
            fallback = _one_char(recipe.get("fallback"))
            if fallback is None:
                return None
            fb = _glyph_name(cmap, gs, fallback)
            if fb is None or _ink(gs, fb) is None:
                return None
            alt = dict(recipe)
            alt["part"] = fallback
            drawn = _extract_draw(gs[fb], alt)
            if drawn is None:
                return None
        draw, bounds = drawn
        return draw, "compose:extract", bounds
    return None
