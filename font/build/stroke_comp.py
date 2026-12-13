"""Stem-target stroke compensation and multi-weight master selection.

A slot scales a component by different amounts in x and y, so vertical strokes
and horizontal strokes leave the host weight. ``offsets`` computes the per-side
push or pull that brings each axis back to

    target = host_stem * (1 - k * (1 - scale))

with a slightly lighter result on smaller parts. ``compensate_stems`` applies
that push or pull to the outline. Numbers come from ``designed.json``
``weightComp`` and ``glyphs.json`` ``stems``.
"""

from __future__ import annotations

import json
from pathlib import Path

from fontTools.pens.ttGlyphPen import TTGlyphPen

from build.geometry_docs import load_designed_doc, load_glyphs_doc
from build.sources import resolve_letter_source
from build.tone_fit import MIN_STROKE_RATIO

PKG = Path(__file__).resolve().parents[1]

# Corrections smaller than this (font units, per side) are left alone.
MIN_DELTA = 0.8
# Stretch used when offsetting a single axis, so the other axis barely moves.
_STRETCH = 48
_CLIP_SCALE = 32

_STATE: dict = {
    "model": "linear-in-scale",
    "k": 0.0,
    "clamp": 0.14,
    "min_stroke_ratio": MIN_STROKE_RATIO,
    "min_counter": 0.22,
    "host_v": 0.0,
    "host_h": 0.0,
    "atoms": {},
    "stems": {},
    "active": False,
}
_COUNTS = {"offset": 0, "fail": 0, "swap": 0}


def active() -> bool:
    return bool(_STATE.get("active"))


def counts() -> dict:
    return dict(_COUNTS)


def summary() -> dict:
    return {
        "model": _STATE.get("model"),
        "k": _STATE.get("k"),
        "host_v": _STATE.get("host_v"),
        "host_h": _STATE.get("host_h"),
        "clamp": _STATE.get("clamp"),
        **counts(),
    }


def reset_counts() -> None:
    for key in _COUNTS:
        _COUNTS[key] = 0


def configure(base: str | None) -> None:
    """Load one face's weightComp + measured stems into the module state."""
    global _STATE
    reset_counts()
    _STATE = {
        "model": "linear-in-scale",
        "k": 0.0,
        "clamp": 0.14,
        "min_stroke_ratio": MIN_STROKE_RATIO,
        "min_counter": 0.22,
        "host_v": 0.0,
        "host_h": 0.0,
        "atoms": {},
        "stems": {},
        "active": False,
    }
    if not base:
        return
    try:
        wc = load_designed_doc(base).get("weightComp") or {}
    except Exception:
        wc = {}
    if not isinstance(wc, dict):
        wc = {}
    model = str(wc.get("model") or "linear-in-scale")
    stems_doc: dict = {}
    try:
        stems_doc = (load_glyphs_doc(base).get("stems") or {})
    except Exception:
        stems_doc = {}
    host = stems_doc.get("host") if isinstance(stems_doc, dict) else None
    host_v = host_h = 0.0
    if isinstance(host, dict):
        host_v = float(host.get("v") or 0.0)
        host_h = float(host.get("h") or 0.0)
    if host_v <= 0 or host_h <= 0:
        try:
            base_cfg = json.loads((PKG / "bases" / f"{base}.json").read_text(encoding="utf-8"))
            profile = base_cfg.get("measured_profile") or {}
            host_v = host_v or float(profile.get("stem_v") or 0.0)
            host_h = host_h or float(profile.get("stem_h") or 0.0)
        except Exception:
            pass
    legacy = float(wc.get("stem") or 0.0)
    if host_v <= 0:
        host_v = legacy
    if host_h <= 0:
        host_h = legacy
    atoms_cfg = wc.get("atoms") if isinstance(wc.get("atoms"), dict) else {}
    atom_stems = {}
    raw_atoms = stems_doc.get("atoms") if isinstance(stems_doc, dict) else None
    if isinstance(raw_atoms, dict):
        atom_stems = raw_atoms
    ratio = wc.get("minStrokeRatio")
    counter = wc.get("minCounter")
    _STATE = {
        "model": model,
        "k": float(wc.get("k") or 0.0),
        "clamp": float(wc.get("clamp") if wc.get("clamp") is not None else 0.14),
        "min_stroke_ratio": float(ratio if ratio is not None else MIN_STROKE_RATIO),
        "min_counter": float(counter if counter is not None else 0.22),
        "consistency": float(wc.get("consistency") or 1.6),
        "host_v": host_v,
        "host_h": host_h,
        "atoms": atoms_cfg,
        "stems": atom_stems,
        "active": model == "stem-target" and host_v > 0 and host_h > 0,
    }


def state() -> dict:
    return _STATE


def _axis_k(atom: str | None, axis: str) -> float | None:
    """Return k for one axis, or None when the atom is marked keep."""
    spec = {}
    if atom:
        raw = (_STATE.get("atoms") or {}).get(atom)
        if isinstance(raw, dict):
            spec = raw
    if spec.get("keep"):
        return None
    if axis == "v" and "k_v" in spec:
        return float(spec["k_v"])
    if axis == "h" and "k_h" in spec:
        return float(spec["k_h"])
    if "k" in spec:
        return float(spec["k"])
    return float(_STATE.get("k") or 0.0)


def _axis_offset(
    *,
    stem: float,
    host: float,
    scale: float,
    k: float,
    sw: float,
    slot: float,
    gap: float | None,
) -> float:
    """Per-side outline offset so the stroke hits the stem target after the pre-shrink.

    Positive thickens. ``sw`` is the source extent on this axis, ``slot`` the
    target extent before the inset.
    """
    if stem <= 0 or host <= 0 or scale <= 0 or sw <= 1 or slot <= 1:
        return 0.0
    # Full-size drawings already carry the host's weight. Only an axis the
    # slot shrinks is pushed back toward the stem target.
    if scale >= 0.98:
        return 0.0
    denom = 2.0 * (1.0 - stem / sw)
    if denom < 0.25:
        return 0.0
    target = host * (1.0 - k * (1.0 - scale))
    cur = stem * scale
    ax = (target - cur) / denom
    limit = float(_STATE.get("clamp") or 0.14) * slot / 2.0
    if limit > 0:
        ax = max(-limit, min(limit, ax))
    if gap and gap > 0 and ax > 0:
        min_counter = float(_STATE.get("min_counter") or 0.22) * host
        max_add = gap * scale - min_counter
        if ax > max_add / 2.0:
            ax = max(0.0, max_add / 2.0)
    floor = float(_STATE.get("min_stroke_ratio") or MIN_STROKE_RATIO) * host * min(scale, 1.0)
    result = cur + 2.0 * ax * (1.0 - stem / sw)
    if result < floor and denom > 0:
        ax = (floor - cur) / denom
        if limit > 0:
            ax = max(-limit, min(limit, ax))
    if abs(ax) * 2.0 > slot * 0.46:
        ax = (slot * 0.23) if ax > 0 else -(slot * 0.23)
    # A push larger than the stroke splits it. 夫's bar under an s-top
    # radical was being offset by several times its own thickness.
    stroke = stem * min(scale, 1.0)
    if stroke > 0 and abs(ax) > stroke * 0.5:
        ax = (stroke * 0.5) if ax > 0 else -(stroke * 0.5)
    if abs(ax) < MIN_DELTA:
        return 0.0
    return float(ax)


def single_stroke_pads(
    sx: float,
    sy: float,
    sw: float,
    sh: float,
    tw: float,
    th: float,
    *,
    atom: str | None = None,
    stem_v: float | None = None,
    stem_h: float | None = None,
) -> tuple[float, float]:
    """Center a stroke that already fills its ink box, instead of stretching it.

    When the measured stem is most of the source extent, an outline offset
    cannot change the stroke-to-box ratio. Inset the slot so the stroke is
    drawn at the target weight.
    """
    if not _STATE.get("active"):
        return 0.0, 0.0
    rec = (_STATE.get("stems") or {}).get(atom or "") or {}
    if not isinstance(rec, dict):
        rec = {}
    if stem_v is None:
        stem_v = float(rec.get("v") or 0.0)
    if stem_h is None:
        stem_h = float(rec.get("h") or 0.0)

    def pad(stem: float, src: float, slot: float, scale: float, k: float | None, host: float) -> float:
        if k is None or stem <= 0 or host <= 0 or src <= 1 or slot <= 1:
            return 0.0
        if stem < 0.72 * src:
            return 0.0
        target = host * (1.0 - k * (1.0 - min(scale, 1.0)))
        if slot <= target * 1.08:
            return 0.0
        inset = (slot - target) / 2.0
        return inset if inset >= MIN_DELTA else 0.0

    return (
        pad(float(stem_v), sw, tw, sx, _axis_k(atom, "v"), float(_STATE["host_v"])),
        pad(float(stem_h), sh, th, sy, _axis_k(atom, "h"), float(_STATE["host_h"])),
    )


def offsets(
    sx: float,
    sy: float,
    sw: float,
    sh: float,
    tw: float,
    th: float,
    *,
    atom: str | None = None,
    stem_v: float | None = None,
    stem_h: float | None = None,
    gap_v: float | None = None,
    gap_h: float | None = None,
) -> tuple[float, float]:
    """Per-side (x, y) offsets for one placed component. Zeros when inactive."""
    if not _STATE.get("active"):
        return 0.0, 0.0
    kv = _axis_k(atom, "v")
    kh = _axis_k(atom, "h")
    if kv is None or kh is None:
        return 0.0, 0.0
    rec = (_STATE.get("stems") or {}).get(atom or "") or {}
    if not isinstance(rec, dict):
        rec = {}
    if stem_v is None:
        stem_v = float(rec.get("v") or _STATE["host_v"])
    if stem_h is None:
        stem_h = float(rec.get("h") or _STATE["host_h"])
    if gap_v is None and rec.get("gap_v") is not None:
        gap_v = float(rec["gap_v"])
    if gap_h is None and rec.get("gap_h") is not None:
        gap_h = float(rec["gap_h"])
    ax = _axis_offset(
        stem=float(stem_v), host=float(_STATE["host_v"]), scale=sx, k=kv,
        sw=sw, slot=tw, gap=gap_v,
    )
    ay = _axis_offset(
        stem=float(stem_h), host=float(_STATE["host_h"]), scale=sy, k=kh,
        sw=sh, slot=th, gap=gap_h,
    )
    return ax, ay


def _clean_paths(polys) -> list[list[tuple[int, int]]]:
    out = []
    for poly in polys:
        pts: list[tuple[int, int]] = []
        for x, y in poly:
            ix, iy = int(round(x)), int(round(y))
            if pts and pts[-1] == (ix, iy):
                continue
            pts.append((ix, iy))
        if len(pts) >= 2 and pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) >= 3:
            out.append(pts)
    return out


def _iso_offset(paths: list[list[tuple[int, int]]], delta: float) -> list[list[tuple[int, int]]]:
    import pyclipper

    if not paths or abs(delta) < 0.5:
        return paths
    paths = [[(int(round(x)), int(round(y))) for x, y in poly] for poly in paths]
    paths = [poly for poly in paths if len(poly) >= 3]
    if not paths:
        return []
    clip = pyclipper.Pyclipper()
    clip.AddPaths(paths, pyclipper.PT_SUBJECT, True)
    try:
        united = clip.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    except Exception:
        united = paths
    if not united:
        return paths
    off = pyclipper.PyclipperOffset()
    off.MiterLimit = 2.0
    off.AddPaths(united, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    try:
        result = off.Execute(delta)
    except Exception:
        return paths
    return result or []


def _offset_axis(paths: list[list[tuple[int, int]]], delta: float, axis: str) -> list[list[tuple[int, int]]]:
    """Isotropic offset in a stretched space so only ``axis`` ('x' or 'y') moves."""
    if abs(delta) < 0.5 or not paths:
        return paths
    m = _STRETCH
    if axis == "x":
        stretched = [[(x, y * m) for x, y in poly] for poly in paths]
        moved = _iso_offset(stretched, delta)
        return [[(x, y / m) for x, y in poly] for poly in moved]
    stretched = [[(x * m, y) for x, y in poly] for poly in paths]
    moved = _iso_offset(stretched, delta)
    return [[(x / m, y) for x, y in poly] for poly in moved]


def compensate_stems(glyph, ax: float, ay: float):
    """Push or pull an outline by ``ax`` in x and ``ay`` in y (per side).

    Positive thickens that axis. Returns the original glyph if the offset
    cannot be built.
    """
    if glyph is None or (abs(ax) < MIN_DELTA and abs(ay) < MIN_DELTA):
        return glyph
    try:
        from build.stems import glyph_polygons
    except Exception:
        return glyph
    try:
        polys = glyph_polygons(glyph, tol=0.85)
        paths = _clean_paths([(x * _CLIP_SCALE, y * _CLIP_SCALE) for x, y in poly] for poly in polys)
        if not paths:
            return glyph
        if abs(ax) >= abs(ay):
            if abs(ax) >= MIN_DELTA:
                paths = _offset_axis(paths, ax * _CLIP_SCALE, "x")
            if abs(ay) >= MIN_DELTA and paths:
                paths = _offset_axis(paths, ay * _CLIP_SCALE, "y")
        else:
            if abs(ay) >= MIN_DELTA:
                paths = _offset_axis(paths, ay * _CLIP_SCALE, "y")
            if abs(ax) >= MIN_DELTA and paths:
                paths = _offset_axis(paths, ax * _CLIP_SCALE, "x")
        if not paths:
            _COUNTS["fail"] += 1
            return glyph
        pen = TTGlyphPen(None)
        drawn = 0
        for poly in paths:
            pts = [(x / _CLIP_SCALE, y / _CLIP_SCALE) for x, y in poly]
            if len(pts) < 3:
                continue
            pen.moveTo(pts[0])
            for pt in pts[1:]:
                pen.lineTo(pt)
            pen.closePath()
            drawn += 1
        if drawn == 0:
            _COUNTS["fail"] += 1
            return glyph
        # A thicken keeps the contour count. A jump means a stroke was
        # cut into pieces; keep the placed outline instead.
        if drawn > len(paths) + 1 and drawn > len(paths) * 1.25:
            _COUNTS["fail"] += 1
            return glyph
        _COUNTS["offset"] += 1
        return pen.glyph()
    except Exception:
        _COUNTS["fail"] += 1
        return glyph


def ideal_source_stem(host: float, scale: float, k: float) -> float:
    """Source-space stem whose scaled result equals the stem target."""
    if scale < 0.08 or host <= 0:
        return host
    return host * (1.0 - k * (1.0 - scale)) / scale


def _score(pred_v: float, pred_h: float, target_v: float, target_h: float) -> float:
    err_v = pred_v - target_v
    err_h = pred_h - target_h
    # Thinning an overshot axis costs more than leaving a stroke a little light.
    pen_v = (err_v * 1.85) ** 2 if err_v > 0 else err_v ** 2
    pen_h = (err_h * 1.85) ** 2 if err_h > 0 else err_h ** 2
    return pen_v + pen_h


class WeightMasters:
    """Other weights of the same family. The compiling face stays the base."""

    def __init__(self, base: str, base_upm: int):
        self.base = base
        self.base_upm = int(base_upm)
        self.rows: list[dict] = []
        self.preferred_region = ""
        self._lerp_ok: dict[tuple, bool] = {}
        self._lerp_cache: dict[tuple, object] = {}
        self._load()

    def _load(self) -> None:
        path = PKG / "bases" / f"{self.base}.json"
        if not path.exists():
            return
        try:
            cfg = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        raw = cfg.get("weight_masters")
        if not isinstance(raw, list):
            return
        from fontTools.ttLib import TTFont

        from build.stems import measure_host

        host_v = float(_STATE.get("host_v") or 0.0)
        host_h = float(_STATE.get("host_h") or 0.0)
        self.preferred_region = str(cfg.get("master_region") or "")
        for spec in raw:
            if not isinstance(spec, dict):
                continue
            src = resolve_letter_source(spec.get("path"))
            if src is None:
                continue
            try:
                font = TTFont(str(src))
            except Exception:
                continue
            stem_v = spec.get("stem_v")
            stem_h = spec.get("stem_h")
            if stem_v is None or stem_h is None:
                measured = measure_host(font)
                stem_v = measured.get("v")
                stem_h = measured.get("h")
            if not stem_v or not stem_h:
                continue
            self.rows.append({
                "weight": str(spec.get("weight") or src.stem),
                "region": spec.get("region") or "",
                "font": font,
                "gs": font.getGlyphSet(),
                "cmap": font.getBestCmap() or {},
                "upm": int(font["head"].unitsPerEm),
                "stem_v": float(stem_v),
                "stem_h": float(stem_h),
                "ratio_v": (float(stem_v) / host_v) if host_v else 1.0,
                "ratio_h": (float(stem_h) / host_h) if host_h else 1.0,
                "path": str(src),
            })

    def __len__(self) -> int:
        return len(self.rows)

    def pick(
        self,
        atom: str | None,
        sx: float,
        sy: float,
        *,
        atom_v: float,
        atom_h: float,
        gap_v: float | None,
        gap_h: float | None,
    ) -> tuple[object, float, float, float | None, float | None, str] | None:
        """Return (draw, stem_v, stem_h, gap_v, gap_h, weight) or None to keep the base."""
        if not self.rows or not atom or not _STATE.get("active"):
            return None
        if abs(sx - 1.0) < 0.06 and abs(sy - 1.0) < 0.06:
            return None
        # A heavier master is drawn for a full em. Squashing it on only one
        # axis closes the counters: 必, 介, 彡, 生 in a half-width slot spill
        # and look too thick. Stem offset on this face's own outline is the
        # tool for that; a master swap is for scales that stay near-uniform.
        lo, hi = (sx, sy) if sx <= sy else (sy, sx)
        if hi > 1e-6 and lo / hi < 0.72:
            return None
        k = float(_STATE.get("k") or 0.0)
        host_v = float(_STATE["host_v"])
        host_h = float(_STATE["host_h"])
        target_v = host_v * (1.0 - k * (1.0 - sx))
        target_h = host_h * (1.0 - k * (1.0 - sy))
        base_score = _score(atom_v * sx, atom_h * sy, target_v, target_h)
        best = None
        best_score = base_score
        for row in self.rows:
            if ord(atom) not in row["cmap"]:
                continue
            pred_v = atom_v * row["ratio_v"] * sx
            pred_h = atom_h * row["ratio_h"] * sy
            score = _score(pred_v, pred_h, target_v, target_h)
            if score < best_score * 0.97:
                best_score = score
                best = row
        if best is None or best_score > base_score * 0.62:
            return None
        # When two weights are close, keep the compiling face's region.
        if self.preferred_region:
            near = []
            for row in self.rows:
                if ord(atom) not in row["cmap"]:
                    continue
                pred_v = atom_v * row["ratio_v"] * sx
                pred_h = atom_h * row["ratio_h"] * sy
                score = _score(pred_v, pred_h, target_v, target_h)
                if score <= best_score * 1.12:
                    near.append((0 if row["region"] == self.preferred_region else 1, score, row))
            if near:
                near.sort()
                best = near[0][2]
        draw, used = self._draw_for(best, atom, sx, sy, atom_v, atom_h, target_v, target_h)
        if draw is None:
            return None
        _COUNTS["swap"] += 1
        rv, rh = best["ratio_v"], best["ratio_h"]
        return (
            draw,
            atom_v * rv,
            atom_h * rh,
            (gap_v * rv) if gap_v else None,
            (gap_h * rh) if gap_h else None,
            str(used),
        )

    def _draw_for(self, row, atom, sx, sy, atom_v, atom_h, target_v, target_h):
        """Snap, or interpolate when the two bracketing masters share point structure."""
        name = row["cmap"][ord(atom)]
        gs = row["gs"]
        scale = float(self.base_upm) / float(row["upm"] or self.base_upm)
        partner = self._bracket_partner(row, atom, atom_v, atom_h, target_v, target_h, sx, sy)
        if partner is not None:
            lerped = self._try_lerp(row, partner, atom, target_v, target_h, sx, sy)
            if lerped is not None:
                glyph, tag = lerped

                def draw(pen, _g=glyph):
                    try:
                        _g.draw(pen, None)
                    except TypeError:
                        _g.draw(pen)

                return draw, tag

        def draw_snap(pen, _gs=gs, _name=name, _s=scale):
            if abs(_s - 1.0) < 1e-6:
                _gs[_name].draw(pen)
            else:
                from fontTools.misc.transform import Transform
                from fontTools.pens.transformPen import TransformPen
                _gs[_name].draw(TransformPen(pen, Transform(_s, 0, 0, _s, 0, 0)))

        return draw_snap, row["weight"]

    def _bracket_partner(self, row, atom, atom_v, atom_h, target_v, target_h, sx, sy):
        """A second master on the other side of the target, if one exists."""
        def pred(r):
            return (
                atom_v * r["ratio_v"] * sx - target_v,
                atom_h * r["ratio_h"] * sy - target_h,
            )
        ev, eh = pred(row)
        # Average signed error; partner should have the opposite sign.
        sign = ev + eh
        if abs(sign) < 1.0:
            return None
        best = None
        best_abs = 1e18
        for other in self.rows:
            if other is row or ord(atom) not in other["cmap"]:
                continue
            ov, oh = pred(other)
            other_sign = ov + oh
            if other_sign == 0 or (other_sign > 0) == (sign > 0):
                continue
            mag = abs(other_sign)
            if mag < best_abs:
                best_abs = mag
                best = other
        return best

    def _structure_key(self, glyph) -> tuple | None:
        if glyph is None or getattr(glyph, "numberOfContours", 0) <= 0:
            return None
        if glyph.numberOfContours < 0:
            return None
        ends = tuple(int(e) for e in glyph.endPtsOfContours)
        return (int(glyph.numberOfContours), len(glyph.coordinates), ends)

    def _glyph_of(self, row, atom):
        from fontTools.pens.cu2quPen import Cu2QuPen
        from fontTools.pens.ttGlyphPen import TTGlyphPen as Pen

        name = row["cmap"].get(ord(atom))
        if not name:
            return None
        scale = float(self.base_upm) / float(row["upm"] or self.base_upm)
        pen = Pen(None)
        try:
            if abs(scale - 1.0) < 1e-6:
                row["gs"][name].draw(Cu2QuPen(pen, max_err=1.0))
            else:
                from fontTools.misc.transform import Transform
                from fontTools.pens.transformPen import TransformPen
                row["gs"][name].draw(
                    TransformPen(Cu2QuPen(pen, max_err=1.0), Transform(scale, 0, 0, scale, 0, 0))
                )
        except Exception:
            return None
        return pen.glyph()

    def _pair_can_lerp(self, a, b, atom: str) -> bool:
        key = (a["path"], b["path"], atom)
        if key in self._lerp_ok:
            return self._lerp_ok[key]
        ga = self._glyph_of(a, atom)
        gb = self._glyph_of(b, atom)
        ok = (
            ga is not None
            and gb is not None
            and self._structure_key(ga) is not None
            and self._structure_key(ga) == self._structure_key(gb)
        )
        self._lerp_ok[key] = ok
        self._lerp_ok[(b["path"], a["path"], atom)] = ok
        return ok

    def _try_lerp(self, row, partner, atom, target_v, target_h, sx, sy):
        if not self._pair_can_lerp(row, partner, atom):
            return None
        ga = self._glyph_of(row, atom)
        gb = self._glyph_of(partner, atom)
        if ga is None or gb is None or self._structure_key(ga) != self._structure_key(gb):
            return None
        # t=0 is row, t=1 is partner. Match the average of the two axes.
        def level(r):
            return 0.5 * (
                (atom_stem(r, "v") * sx - target_v) + (atom_stem(r, "h") * sy - target_h)
            )
        # atom stems are not in scope here; use the ratio against host.
        def atom_stem(r, axis):
            host = _STATE["host_v"] if axis == "v" else _STATE["host_h"]
            ratio = r["ratio_v"] if axis == "v" else r["ratio_h"]
            # The caller's atom stem is host * (row ratio / row ratio). Use host * ratio
            # only as the face stem. Interpolation still needs the atom. Approximate
            # with the face ratio, which is what pick() uses.
            return float(host) * float(ratio)
        lv = level(row)
        lp = level(partner)
        if abs(lp - lv) < 1e-3:
            return None
        t = max(0.0, min(1.0, (0.0 - lv) / (lp - lv)))
        # Quantize so the cache hits.
        tq = round(t, 2)
        cache_key = (row["path"], partner["path"], atom, tq)
        cached = self._lerp_cache.get(cache_key)
        if cached is not None:
            return cached, f"{row['weight']}+{partner['weight']}@{tq}"
        from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates

        glyph = Glyph()
        glyph.numberOfContours = ga.numberOfContours
        glyph.endPtsOfContours = list(ga.endPtsOfContours)
        blended = GlyphCoordinates([(0, 0)] * len(ga.coordinates))
        for i, (p, q) in enumerate(zip(ga.coordinates, gb.coordinates)):
            blended[i] = (
                p[0] * (1.0 - tq) + q[0] * tq,
                p[1] * (1.0 - tq) + q[1] * tq,
            )
        glyph.coordinates = blended
        glyph.flags = ga.flags
        self._lerp_cache[cache_key] = glyph
        return glyph, f"{row['weight']}+{partner['weight']}@{tq}"


def lerp_coordinates(a: list[tuple[float, float]], b: list[tuple[float, float]], t: float):
    """Linear blend of equal-length point lists. None when the structure differs."""
    if len(a) != len(b):
        return None
    t = max(0.0, min(1.0, float(t)))
    return [
        (x0 * (1.0 - t) + x1 * t, y0 * (1.0 - t) + y1 * t)
        for (x0, y0), (x1, y1) in zip(a, b)
    ]
