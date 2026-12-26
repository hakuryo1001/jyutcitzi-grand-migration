#!/usr/bin/env python3
"""Compile full (or slice) johab fonts with real outlines from OTF/TTF + SVG fallbacks."""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.misc.transform import Transform
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.make_fea import generate_fea, atom_tag, var_name, sem_var
from build.gen_variants import variants_for_inventory
from build.compose_radical import compose_draw
from build.design_box import resolve_design_box, stale_design_boxes
from build.geometry_docs import cell_face_for, cell_tuck_for, design_grid_for, load_designed_doc
from build.ot_tables import install_gdef_gpos
from build.wrap_mirror import mirror_cp
from build import tone_fit as tone_fit_mod
from build.tone_fit import (
    apply_config,
    assert_tone_fit,
    load_tone_config,
)
from build import stroke_comp
from build.sources import babelstone_path, resolve_letter_source
from jczspec.inventory import (
    CONS_LETTERS,
    FINALS,
    INITIAL_MODE,
    LEGACY_TONE_ATOMS,
    SYLLABIC_M,
    SYLLABIC_NG,
    TONE_ATOMS,
    TONE_DRAW_ATOM,
    TONE_MN_FROM_LEGACY,
    TONES_HORIZONTAL,
    TONES_VERTICAL,
    UNARY_MARK,
    tone_draw_atom,
)
from jczspec.encoding import specials_range
from jczspec.johab import JCZ_JOINER_ZWJ_CP, dedicated_joiner_cp, letter_cp

UPM, ASC, DESC = 1000, 880, -120
PAD = 0.005
DEFAULT_TUCK = 0.015  # unit-square inset on shared edges; negative = overlap
TUCK = DEFAULT_TUCK
WEIGHT_K = 0.0
WEIGHT_STEM = 0.0
TONE_ASC_MARGIN = 8  # keep T.mk under typo ascender (USE_TYPO_METRICS clips)

# Tone marks committed by johab / RIME (horizontal + vertical sets).
TONE_MARK_CPS = sorted(
    {ord(m) for m in list(TONES_HORIZONTAL.values()) + list(TONES_VERTICAL.values())}
)
TONE_ATOM_SET = frozenset(TONE_ATOMS) | frozenset(LEGACY_TONE_ATOMS)
# Fallback placement frame if geom path bounds are missing (font units).
# Prefer measured bounds from tone_mark_glyph via _geom_tone_src_box.
TONE_SRC_BOX = (550.0, 680.0, 950.0, 880.0)
# Family stroke SVGs (old tone_settings). ﾞ / ˝ have no dedicated SVG.
TONE_SVG_FILES: dict[str, list[str]] = {
    "'": ["'.svg"],
    '"': ['".svg'],
    "´": ["´.svg"],
    "`": ["`.svg"],
    "¯": ["¯.svg"],
    "⁼": ["=.svg", "⁼.svg"],
}
# ˝ has no family SVG; two ´.svg copies. Tone 6 is a prebuilt grave pair, not this.
DOUBLE_TONE_SVG: dict[str, str] = {
    "˝": "´.svg",
}
# Second copy sits just past one stroke width to the right, so tones 5 and 6
# read as a side-by-side pair (tone 4's arrangement, slanted). Font y-up.
DOUBLE_TONE_DX_FRAC = 1.08
# Tone 6 is two graves from `.svg`, shifted by the same fraction.
# Never the host U+FF9E dakuten.
TONE6_ATOM = "ﾞ"
_TONE6_CACHE: dict[tuple, tuple] = {}


def _assert_cmap12_has(font: TTFont, cps: list[int]) -> None:
    """Fail if platform 3 / encoding 10 format 12 is missing any of ``cps``."""
    sub = None
    for t in font["cmap"].tables:
        if t.platformID == 3 and t.platEncID == 10 and t.format == 12:
            sub = t
            break
    if sub is None:
        raise RuntimeError("cmap missing format-12 subtable (platform 3, encoding 10)")
    missing = [cp for cp in cps if cp not in (sub.cmap or {})]
    if missing:
        shown = ", ".join(f"U+{c:04X}" for c in missing[:8])
        raise RuntimeError(f"format-12 cmap missing {len(missing)} mirror(s): {shown}")


def _map_semanophore(
    cmap: dict[int, str],
    uvs_entries: list[tuple[int, int, str]],
    *,
    seat_cp: int | None,
    vs_cp: int | None,
    is_default: bool,
    glyph: str,
) -> None:
    """Map the radical's frozen mirror to the fitted semanophore glyph.

    The radical's own Unicode scalar stays unmapped so the donor kanji can
    occupy it. Linear text types that scalar. Composed squares reach this
    glyph through the mirror. A variation selector is not mapped. ``vs_cp``
    and ``is_default`` are accepted so older manifests still load.
    """
    del vs_cp, is_default, uvs_entries
    if seat_cp is None:
        return
    from jczspec.wrap_encode import MissingMirror

    m = mirror_cp(int(seat_cp))
    if m is None:
        raise MissingMirror(f"no display mirror for U+{int(seat_cp):04X}")
    cmap[int(m)] = glyph


def _install_cmap14(font: TTFont, entries: list[tuple[int, int, str]]) -> None:
    """Install Unicode Variation Sequences (cmap format 14).

    ``entries`` is a list of (base_codepoint, variation_selector, glyph_name).
    """
    if not entries:
        return
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

    uvs: dict[int, list[tuple[int, str]]] = {}
    for base_cp, vs_cp, gname in entries:
        uvs.setdefault(vs_cp, []).append((base_cp, gname))
    sub = CmapSubtable.newSubtable(14)
    sub.platformID = 0
    sub.platEncID = 5
    sub.language = 0
    sub.cmap = {}
    sub.uvsDict = {vs: sorted(pairs) for vs, pairs in uvs.items()}
    font["cmap"].tables.append(sub)


def ps_name(family: str) -> str:
    return "".join(ch for ch in family.title() if ch.isalnum()) + "-Regular"


def font_sample_text() -> str:
    """Name ID 19 sample for Font Book / specimen UIs: coe4 + sdwak1.

    Closed-set seat (coe4) leads so single-glyph previews look like a johab
    square; sdwak1 shows an extended cluster with tone.
    """
    from jczspec.parse import parse_syllable
    from jczspec.syllable_seat import to_johab_commit

    parts: list[str] = []
    for syl in ("coe4", "sdwak1"):
        parses = parse_syllable(syl, dual=False)
        if parses:
            parts.append(to_johab_commit(parses[0]))
    return "  ".join(parts)


def set_tuck(value: float | None) -> None:
    """Publish face tuck into the module alias used by apply_tuck / Lab."""
    global TUCK
    TUCK = DEFAULT_TUCK if value is None else float(value)


def set_weight_comp(k: float = 0.0, stem: float = 0.0) -> None:
    """Publish the legacy linear-in-scale knobs. Stem-target uses stroke_comp."""
    global WEIGHT_K, WEIGHT_STEM
    WEIGHT_K = max(0.0, float(k))
    WEIGHT_STEM = max(0.0, float(stem))


def load_weight_comp(base: str | None) -> tuple[float, float]:
    if not base:
        return 0.0, 0.0
    try:
        wc = load_designed_doc(base).get("weightComp") or {}
    except Exception:
        return 0.0, 0.0
    return float(wc.get("k") or 0.0), float(wc.get("stem") or 0.0)


def apply_weight_comp(base: str | None) -> None:
    """Load weightComp for this face. Stem-target reads measured stems from JSON."""
    stroke_comp.configure(base)
    if stroke_comp.active():
        set_weight_comp(0.0, 0.0)
        return
    set_weight_comp(*load_weight_comp(base))


def apply_tuck(
    box: tuple[float, float, float, float],
    tuck: float | None = None,
) -> tuple[float, float, float, float]:
    """Pull shared edges inward by tuck (unit square). Negative tuck overlaps."""
    t = TUCK if tuck is None else float(tuck)
    x, y, w, h = box
    tx, ty, tw, th = x, y, w, h
    if x > 1e-6:
        tx += t
        tw -= t
    if x + w < 1.0 - 1e-6:
        tw -= t
    if y > 1e-6:
        ty += t
        th -= t
    if y + h < 1.0 - 1e-6:
        th -= t
    tw = max(tw, 0.05)
    th = max(th, 0.05)
    return (tx, ty, tw, th)


def resolve_cell_frame(
    mode: str,
    ideo: tuple[float, float, float, float],
    *,
    typo_asc: float,
    typo_desc: float,
) -> tuple[float, float, float, float]:
    """Return font-unit (x0,y0,x1,y1) for the johab cell.

    ``ideo`` — placement target. Shipping builds pass ``cell.face`` when
    declared, otherwise the design grid (the host letter ink union).
    ``em`` — typo ascender..descender, full UPM width.
    """
    if mode == "em":
        return (0.0, float(typo_desc), float(UPM), float(typo_asc))
    return ideo


def cell_box_to_font(
    box: tuple[float, float, float, float],
    frame: tuple[float, float, float, float],
    *,
    tuck: bool = True,
    clamp_ymax: float | None = None,
) -> tuple[float, float, float, float]:
    """Map unit-square box (y down from top) into the cell frame (font y up).

    One mapping for letters, wraps, semanophores, and tones so they share a
    baseline with host Honzi. Optional clamp under typo ascender so
    USE_TYPO_METRICS engines do not clip.
    """
    ux, uy, uw, uh = apply_tuck(box) if tuck else box
    ix0, iy0, ix1, iy1 = frame
    iw = max(ix1 - ix0, 1e-6)
    ih = max(iy1 - iy0, 1e-6)
    tx0 = ix0 + ux * iw
    tx1 = ix0 + (ux + uw) * iw
    ty1 = iy1 - uy * ih
    ty0 = iy1 - (uy + uh) * ih
    if clamp_ymax is not None and ty1 > clamp_ymax:
        overflow = ty1 - clamp_ymax
        ty1 -= overflow
        ty0 -= overflow
    if ty1 <= ty0:
        mid = (ty0 + ty1) / 2.0
        half = max(ih * 0.04, 12.0)
        ty0, ty1 = mid - half, mid + half
        if clamp_ymax is not None and ty1 > clamp_ymax:
            ty1 = clamp_ymax
            ty0 = ty1 - 2 * half
    dx = (tx1 - tx0) * PAD
    dy = (ty1 - ty0) * PAD
    return (tx0 + dx, ty0 + dy, tx1 - dx, ty1 - dy)


# Back-compat aliases used by older call sites / tests.
def unit_box_to_font(box, *, tuck: bool = True):
    """Deprecated: em [0,UPM] mapping. Prefer cell_box_to_font with ideo frame."""
    return cell_box_to_font(box, (0.0, 0.0, float(UPM), float(UPM)), tuck=tuck)


def ideo_unit_box_to_font(
    box: tuple[float, float, float, float],
    ideo: tuple[float, float, float, float],
    *,
    clamp_ymax: float | None = None,
) -> tuple[float, float, float, float]:
    """Deprecated alias of cell_box_to_font (no tuck — tones keep full TONE box)."""
    return cell_box_to_font(box, ideo, tuck=False, clamp_ymax=clamp_ymax)


def _thicken_x(glyph, d: float):
    """Union glyph with a copy shifted by *d* in x, then recenter by -d/2."""
    if d <= 0:
        return glyph
    try:
        import pathops
    except ImportError:
        return glyph
    a = pathops.Path()
    try:
        glyph.draw(a.getPen(), None)
    except Exception:
        return glyph
    b = a.transform(1, 0, 0, 1, d, 0)
    try:
        united = pathops.op(a, b, pathops.PathOp.UNION)
    except Exception:
        return glyph
    pen = TTGlyphPen(None)
    united.draw(TransformPen(pen, Transform(1, 0, 0, 1, -d / 2.0, 0)))
    return pen.glyph()


def _target_rect(
    box,
    src_box,
    src_upm: int,
    *,
    tuck: bool,
    cell_frame: tuple[float, float, float, float] | None,
    clamp_ymax: float | None,
) -> tuple[float, float, float, float, float, float, float, float]:
    """Return tx0, ty0, tx1, ty1, sw, sh, sx0, sy0 for one placement."""
    if len(box) == 4 and box[2] <= 1.01:
        frame = cell_frame if cell_frame is not None else (0.0, 0.0, float(UPM), float(UPM))
        tx0, ty0, tx1, ty1 = cell_box_to_font(
            box, frame, tuck=tuck, clamp_ymax=clamp_ymax
        )
    else:
        tx0, ty0, tx1, ty1 = box
    if src_box is None:
        sx0, sy0, sx1, sy1 = 0.0, 0.0, float(src_upm), float(src_upm)
    else:
        sx0, sy0, sx1, sy1 = src_box
    sw, sh = max(sx1 - sx0, 1e-6), max(sy1 - sy0, 1e-6)
    return tx0, ty0, tx1, ty1, sw, sh, sx0, sy0


def place_from_draw(
    draw_fn,
    box,
    src_box=None,
    src_upm: int = UPM,
    *,
    tuck: bool = True,
    cell_frame: tuple[float, float, float, float] | None = None,
    clamp_ymax: float | None = None,
    atom: str | None = None,
    stem_v: float | None = None,
    stem_h: float | None = None,
    gap_v: float | None = None,
    gap_h: float | None = None,
    compensate: bool = False,
) -> object:
    """Map source box (default full em) into the unit/font target box.

    When ``compensate`` is set and the face uses the stem-target model, the
    target box is inset and the outline is pushed back out so stroke weight
    survives the non-uniform scale. Tones do not use this function.
    """
    tx0, ty0, tx1, ty1, sw, sh, sx0, sy0 = _target_rect(
        box, src_box, src_upm, tuck=tuck, cell_frame=cell_frame, clamp_ymax=clamp_ymax
    )
    tw, th = max(tx1 - tx0, 1e-6), max(ty1 - ty0, 1e-6)
    sx, sy = tw / sw, th / sh
    ax = ay = 0.0
    if compensate and stroke_comp.active():
        px, py = stroke_comp.single_stroke_pads(
            sx, sy, sw, sh, tw, th,
            atom=atom, stem_v=stem_v, stem_h=stem_h,
        )
        if px or py:
            tx0 += px
            tx1 -= px
            ty0 += py
            ty1 -= py
            tw, th = max(tx1 - tx0, 1e-6), max(ty1 - ty0, 1e-6)
            sx, sy = tw / sw, th / sh
        ax, ay = stroke_comp.offsets(
            sx, sy, sw, sh, tw, th,
            atom=atom, stem_v=stem_v, stem_h=stem_h, gap_v=gap_v, gap_h=gap_h,
        )
        if ax or ay:
            nx0, nx1 = tx0 + ax, tx1 - ax
            ny0, ny1 = ty0 + ay, ty1 - ay
            if nx1 - nx0 > 8 and ny1 - ny0 > 8:
                tx0, tx1, ty0, ty1 = nx0, nx1, ny0, ny1
                tw, th = tx1 - tx0, ty1 - ty0
                sx, sy = tw / sw, th / sh
            else:
                ax = ay = 0.0
    elif WEIGHT_K > 0 and WEIGHT_STEM > 0 and sy > sx:
        d = WEIGHT_K * WEIGHT_STEM * (sy - sx) / sy
        if d > 0 and tw > 2 * d + 8:
            tx0 += d
            tx1 -= d
            tw = max(tx1 - tx0, 1e-6)
            sx = tw / sw
            ax = d
    t = Transform(sx, 0, 0, sy, tx0 - sx0 * sx, ty0 - sy0 * sy)
    ttpen = TTGlyphPen(None)
    draw_fn(TransformPen(Cu2QuPen(ttpen, max_err=1.0), t))
    glyph = ttpen.glyph()
    if compensate and stroke_comp.active() and (ax or ay):
        return stroke_comp.compensate_stems(glyph, ax, ay)
    if not compensate and ax > 0 and not stroke_comp.active():
        return _thicken_x(glyph, ax)
    return glyph


def place_with_weight(
    draw_fn,
    box,
    src_box,
    src_upm: int,
    *,
    tuck: bool,
    cell_frame,
    clamp_ymax,
    atom: str | None,
    kind: str,
    session: stroke_comp.WeightMasters | None,
    compensate: bool | None = None,
):
    """Place one component, optionally from a heavier or lighter master."""
    do = kind in ("variant", "sem_var") if compensate is None else compensate
    stem_v = stem_h = gap_v = gap_h = None
    if do and session is not None and atom and stroke_comp.active():
        tx0, ty0, tx1, ty1, sw, sh, _sx0, _sy0 = _target_rect(
            box, src_box, src_upm, tuck=tuck, cell_frame=cell_frame, clamp_ymax=clamp_ymax
        )
        tw, th = max(tx1 - tx0, 1e-6), max(ty1 - ty0, 1e-6)
        sx, sy = tw / sw, th / sh
        rec = (stroke_comp.state().get("stems") or {}).get(atom) or {}
        host_v = float(stroke_comp.state().get("host_v") or 0.0)
        host_h = float(stroke_comp.state().get("host_h") or 0.0)
        atom_v = float(rec.get("v") or host_v)
        atom_h = float(rec.get("h") or host_h)
        gv = float(rec["gap_v"]) if rec.get("gap_v") is not None else None
        gh = float(rec["gap_h"]) if rec.get("gap_h") is not None else None
        picked = session.pick(
            atom, sx, sy, atom_v=atom_v, atom_h=atom_h, gap_v=gv, gap_h=gh,
        )
        if picked is not None:
            draw_fn, stem_v, stem_h, gap_v, gap_h, _weight = picked
    return place_from_draw(
        draw_fn, box, src_box=src_box, src_upm=src_upm, tuck=tuck,
        cell_frame=cell_frame, clamp_ymax=clamp_ymax,
        atom=atom, stem_v=stem_v, stem_h=stem_h, gap_v=gap_v, gap_h=gap_h,
        compensate=do,
    )


def tone_mark_scale(marks: dict | None, atom: str) -> float:
    """Extra uniform scale for one tone mark. 1 leaves the fitted mark as-is.

    Applied about the tone box's top-right, so the mark grows left and down
    and its stroke thickens by the same factor. Read from ``tone.marks``.
    """
    if not marks:
        return 1.0
    draw_id = tone_draw_atom(atom)
    entry = marks.get(draw_id) or marks.get(atom) or {}
    if not isinstance(entry, dict):
        return 1.0
    try:
        scale = float(entry.get("scale") or 1.0)
    except (TypeError, ValueError):
        return 1.0
    return scale if scale > 0 else 1.0


def _scale_glyph_about(glyph, scale: float, ax: float, ay: float):
    """Scale outline about (ax, ay). Advance is unchanged (caller sets hmtx)."""
    if glyph is None or abs(scale - 1.0) < 1e-6:
        return glyph
    pen = TTGlyphPen(None)
    scaled = TransformPen(
        pen, Transform(scale, 0, 0, scale, ax * (1.0 - scale), ay * (1.0 - scale))
    )
    try:
        glyph.draw(scaled, None)
    except TypeError:
        glyph.draw(scaled)
    return pen.glyph()


def place_tone_draw(draw_fn, target, src_box) -> object:
    """Fit tone ink into target with uniform scale, top-right aligned."""
    tx0, ty0, tx1, ty1 = target
    sx0, sy0, sx1, sy1 = src_box
    sw, sh = max(sx1 - sx0, 1e-6), max(sy1 - sy0, 1e-6)
    tw, th = max(tx1 - tx0, 1e-6), max(ty1 - ty0, 1e-6)
    s = min(tw / sw, th / sh)
    ox = tx1 - sx1 * s
    oy = ty1 - sy1 * s
    t = Transform(s, 0, 0, s, ox, oy)
    ttpen = TTGlyphPen(None)
    draw_fn(TransformPen(Cu2QuPen(ttpen, max_err=1.0), t))
    return ttpen.glyph()


def _shift_glyph_x(glyph, dx: float):
    """Move outline ink by dx font units. Advance is left unchanged.

    ``T.mk.full`` is drawn after a carrier of advance 1000, so dx is −1000
    and the ink lands back in the TONE box. The pen moves by hmtx advance,
    not by the ideographic cell width.
    """
    if not dx or glyph is None or getattr(glyph, "numberOfContours", 0) <= 0:
        return glyph
    pen = TTGlyphPen(None)
    shifted = TransformPen(pen, Transform(1, 0, 0, 1, dx, 0))
    try:
        glyph.draw(shifted, None)
    except TypeError:
        glyph.draw(shifted)
    return pen.glyph()


def glyph_bounds(src_gs, src_name: str):
    bp = BoundsPen(src_gs)
    src_gs[src_name].draw(bp)
    return bp.bounds


def place_glyph(
    src_gs,
    src_name: str,
    box,
    src_box=None,
    src_upm: int = UPM,
    *,
    tuck: bool = True,
    cell_frame: tuple[float, float, float, float] | None = None,
    clamp_ymax: float | None = None,
) -> object:
    bounds = glyph_bounds(src_gs, src_name)
    if bounds is None:
        return empty_glyph()

    def draw(pen):
        src_gs[src_name].draw(pen)

    return place_from_draw(
        draw,
        box,
        src_box=src_box,
        src_upm=src_upm,
        tuck=tuck,
        cell_frame=cell_frame,
        clamp_ymax=clamp_ymax,
    )


def empty_glyph():
    return TTGlyphPen(None).glyph()


def merge_glyphs(parts: list[object]) -> object:
    """Concatenate simple glyf contours from already-placed variant glyphs."""
    pen = TTGlyphPen(None)
    for g in parts:
        if g is None or getattr(g, "numberOfContours", 0) <= 0:
            continue
        # fontTools TTGlyph.draw requires glyfTable for composites; pass None for simple.
        try:
            g.draw(pen, None)
        except TypeError:
            g.draw(pen)
    return pen.glyph()


def tone_mark_glyph(cp: int) -> object:
    """Simple geometric tone marks so CoreText stays in the johab face."""
    pen = TTGlyphPen(None)
    # Place marks in the upper-right of the em (combining-ish, advance 0).
    ch = chr(cp)
    if ch in ("¯", "⁼", '"'):
        # horizontal bar(s)
        y0, y1 = (820, 860) if ch == "¯" else (780, 820)
        pen.moveTo((550, y0))
        pen.lineTo((550, y1))
        pen.lineTo((920, y1))
        pen.lineTo((920, y0))
        pen.closePath()
        if ch == "⁼":
            # Gap equals 1.5 stroke widths. A 20-unit gap (half a stroke)
            # reads as one bar once the pair is fitted into the tone box.
            pen.moveTo((550, 680))
            pen.lineTo((550, 720))
            pen.lineTo((920, 720))
            pen.lineTo((920, 680))
            pen.closePath()
        if ch == '"':
            pen.moveTo((550, 700))
            pen.lineTo((550, 740))
            pen.lineTo((920, 740))
            pen.lineTo((920, 700))
            pen.closePath()
    elif ch in ("´", "'"):
        # acute tick
        pen.moveTo((780, 700))
        pen.lineTo((860, 880))
        pen.lineTo((920, 860))
        pen.lineTo((840, 680))
        pen.closePath()
    elif ch == "`":
        pen.moveTo((620, 860))
        pen.lineTo((700, 680))
        pen.lineTo((760, 700))
        pen.lineTo((680, 880))
        pen.closePath()
    elif ch == "˝":
        pen.moveTo((700, 700))
        pen.lineTo((780, 880))
        pen.lineTo((830, 860))
        pen.lineTo((750, 680))
        pen.closePath()
        pen.moveTo((820, 700))
        pen.lineTo((900, 880))
        pen.lineTo((950, 860))
        pen.lineTo((870, 680))
        pen.closePath()
    elif ch == "ﾞ":
        # dakuten-like dots
        for cx, cy in ((780, 820), (880, 820)):
            pen.moveTo((cx - 30, cy - 30))
            pen.lineTo((cx - 30, cy + 30))
            pen.lineTo((cx + 30, cy + 30))
            pen.lineTo((cx + 30, cy - 30))
            pen.closePath()
    elif ch == "\u0302":
        # One joined circumflex. Two separate arms left a gap at the peak.
        pen.moveTo((610, 740))
        pen.lineTo((750, 890))
        pen.lineTo((890, 740))
        pen.lineTo((835, 740))
        pen.lineTo((750, 830))
        pen.lineTo((665, 740))
        pen.closePath()
    elif ch == "\u030c":
        # One joined caron. Two separate arms left a gap at the point.
        pen.moveTo((610, 890))
        pen.lineTo((750, 740))
        pen.lineTo((890, 890))
        pen.lineTo((835, 890))
        pen.lineTo((750, 800))
        pen.lineTo((665, 890))
        pen.closePath()
    else:
        # generic tick
        pen.moveTo((800, 700))
        pen.lineTo((800, 880))
        pen.lineTo((880, 880))
        pen.lineTo((880, 700))
        pen.closePath()
    return pen.glyph()


def _geom_tone_src_box(tg) -> tuple[float, float, float, float]:
    """Tight path bounds for a geometric tone glyph; fall back to padded TONE_SRC_BOX."""
    bp = BoundsPen(None)
    try:
        tg.draw(bp, None)
    except TypeError:
        tg.draw(bp)
    if bp.bounds is None:
        return TONE_SRC_BOX
    x0, y0, x1, y1 = bp.bounds
    if x1 - x0 < 1e-6 or y1 - y0 < 1e-6:
        return TONE_SRC_BOX
    return (float(x0), float(y0), float(x1), float(y1))


# BabelStone has no tone drawing of its own. It serves the Serif strokes.
SERIF_TONE_CHARS = (
    REPO / "old-code/jyutcitzi-code/font/fonts/SourceHanSerifTC/Regular/chars"
)
TONE_FROM_SERIF = frozenset({"babelstone-han"})
# BabelStone has no ⺍ drawing of its own; chars_dir is Sans. Use the host 𭕄.
MARK_FROM_HOST = frozenset({"babelstone-han"})


def tone_svg_path(
    fname: str,
    chars_dir: Path | None,
    base_id: str | None = None,
) -> Path | None:
    """Family stroke SVG. ``rules/<base>/tones/`` wins over the host chars dir.

    BabelStone borrows the Source Han Serif stroke of the same name.
    """
    if base_id:
        override = PKG / "rules" / base_id / "tones" / fname
        if override.is_file():
            return override
    if base_id in TONE_FROM_SERIF:
        borrowed = SERIF_TONE_CHARS / fname
        if borrowed.is_file():
            return borrowed
    if chars_dir is not None:
        host = Path(chars_dir) / fname
        if host.is_file():
            return host
    return None


def _prebuilt_tone6(chars_dir: Path | None, base_id: str | None = None):
    """One glyph: two `.svg` graves side by side. Cached per source file."""
    grave = tone_svg_path("`.svg", chars_dir, base_id)
    if grave is None:
        return None
    key = (str(grave), DOUBLE_TONE_DX_FRAC)
    hit = _TONE6_CACHE.get(key)
    if hit is not None:
        return hit
    draw, ink = load_svg_glyph(grave)
    if draw is None or ink is None:
        return None
    x0, _y0, x1, _y1 = ink
    delta = max(x1 - x0, 1e-6) * DOUBLE_TONE_DX_FRAC
    pen = TTGlyphPen(None)
    draw(pen)
    draw(TransformPen(pen, Transform(1, 0, 0, 1, delta, 0)))
    glyph = pen.glyph()
    bp = BoundsPen(None)
    try:
        glyph.draw(bp, None)
    except TypeError:
        glyph.draw(bp)
    if bp.bounds is None:
        return None

    def draw_glyph(out_pen, _g=glyph):
        try:
            _g.draw(out_pen, None)
        except TypeError:
            _g.draw(out_pen)

    packed = (draw_glyph, bp.bounds, "prebuilt:tone6")
    _TONE6_CACHE[key] = packed
    return packed


def _stack_tone_svg(draw, ink, dx_frac: float = DOUBLE_TONE_DX_FRAC):
    """Two copies of one stroke SVG, second shifted right (tone 5 beside tone 4)."""
    x0, y0, x1, y1 = ink
    dx = max(x1 - x0, 1e-6) * dx_frac

    def draw_both(pen, _draw=draw, _dx=dx):
        _draw(pen)
        _draw(TransformPen(pen, Transform(1, 0, 0, 1, _dx, 0)))

    return draw_both, (float(x0), float(y0), float(x1) + dx, float(y1))


def resolve_tone_outline(
    atom: str,
    chars_dir: Path | None,
    src_gs=None,
    src_cmap=None,
    base_id: str | None = None,
):
    """Return (draw_fn, src_box, tag).

    Preference: prebuilt tone 6 (two graves), dedicated family SVG, stacked
    stroke SVG for ˝, then geometric placeholder. Never the host dakuten.
    A file in ``rules/<base>/tones/`` replaces the host SVG of the same name,
    for the single mark and for the stacked double. ``src_gs`` / ``src_cmap``
    are unused; kept so Lab and compile share a signature.
    """
    del src_gs, src_cmap
    draw_id = tone_draw_atom(atom)
    if draw_id == TONE6_ATOM and (chars_dir or base_id):
        prebuilt = _prebuilt_tone6(chars_dir, base_id)
        if prebuilt is not None:
            return prebuilt
    if chars_dir or base_id:
        for fname in TONE_SVG_FILES.get(draw_id, []):
            path = tone_svg_path(fname, chars_dir, base_id)
            if path is None:
                continue
            draw, ink = load_svg_glyph(path)
            if draw is not None and ink is not None:
                tag = f"svg:tones/{fname}" if path.parent.name == "tones" else f"svg:{fname}"
                return draw, ink, tag

    stack_name = DOUBLE_TONE_SVG.get(draw_id)
    if (chars_dir or base_id) and stack_name:
        path = tone_svg_path(stack_name, chars_dir, base_id)
        if path is not None:
            draw, ink = load_svg_glyph(path)
            if draw is not None and ink is not None:
                stacked, stacked_ink = _stack_tone_svg(draw, ink)
                tag = (
                    f"svg2:tones/{stack_name}"
                    if path.parent.name == "tones"
                    else f"svg2:{stack_name}"
                )
                return stacked, stacked_ink, tag

    tg = tone_mark_glyph(ord(draw_id))

    def draw(pen, _g=tg):
        try:
            _g.draw(pen, None)
        except TypeError:
            _g.draw(pen)

    # Match SVG tones: place against tight path ink, not the shared padded frame.
    return draw, _geom_tone_src_box(tg), "geom"


def union_ideo_box(src_gs, src_cmap, atoms: list[str], src_upm: int):
    """Inventory ink union + 2% UPM pad.

    Used only for the grid-containment check and for seeding a new face's
    ``design_grid``. Shipping placement reads the declared constant from
    ``glyphs.json`` via :func:`design_grid_for` — never this recomputed value.
    """
    x0 = y0 = 1e9
    x1 = y1 = -1e9
    found = 0
    for atom in atoms:
        cp = ord(atom)
        if cp not in src_cmap:
            continue
        b = glyph_bounds(src_gs, src_cmap[cp])
        if b is None:
            continue
        x0 = min(x0, b[0])
        y0 = min(y0, b[1])
        x1 = max(x1, b[2])
        y1 = max(y1, b[3])
        found += 1
    if found == 0:
        return (0.0, 0.0, float(src_upm), float(src_upm))
    # small pad so strokes are not clipped
    pad = src_upm * 0.02
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


def assert_ink_inside_grid(
    src_gs,
    src_cmap,
    atoms: list[str],
    grid: tuple[float, float, float, float],
    *,
    label: str,
) -> None:
    """Hard gate: every atom's ink must lie inside the declared design grid."""
    gx0, gy0, gx1, gy1 = grid
    offenders: list[str] = []
    for atom in atoms:
        if not atom or len(atom) != 1:
            continue
        cp = ord(atom)
        if cp not in src_cmap:
            continue
        b = glyph_bounds(src_gs, src_cmap[cp])
        if b is None:
            continue
        x0, y0, x1, y1 = b
        if x0 < gx0 - 1e-6 or y0 < gy0 - 1e-6 or x1 > gx1 + 1e-6 or y1 > gy1 + 1e-6:
            offenders.append(
                f"{atom} ink=[{x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}]"
            )
    if offenders:
        raise RuntimeError(
            f"design_grid containment failed for {label} "
            f"grid=[{gx0},{gy0},{gx1},{gy1}]; "
            f"{len(offenders)} atom(s) outside: {', '.join(offenders[:12])}"
            + ("…" if len(offenders) > 12 else "")
        )


_PATH_CMD = re.compile(
    r"([MmZzLlHhVvCcSsQqTtAa])"
    r"|([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"
)


def _polygon_to_pen(pen, coords, close: bool) -> None:
    if len(coords) < 2:
        return
    pen.moveTo((coords[0], coords[1]))
    for i in range(2, len(coords), 2):
        pen.lineTo((coords[i], coords[i + 1]))
    if close:
        pen.closePath()


def draw_svg_path(d: str, pen, *, flip_y: bool = True, em: float = 1000.0) -> None:
    """SVG path subset (M/L/H/V/C/S/Q/T/Z) into a pen; optional y-flip for font space."""
    tokens = [t for t in _PATH_CMD.findall(d) if t[0] or t[1]]
    cmd = None
    i = 0
    cx = cy = 0.0
    start = (0.0, 0.0)
    # Last control point for smooth S/T reflection (SVG path data).
    last_ctrl: tuple[float, float] | None = None
    last_kind = None  # "cubic" | "quad" | None

    def fy(y: float) -> float:
        return (em - y) if flip_y else y

    def take(n: int) -> list[float]:
        nonlocal i
        out = []
        while len(out) < n and i < len(tokens):
            if tokens[i][1]:
                out.append(float(tokens[i][1]))
                i += 1
            else:
                break
        return out

    def reflect(ctrl: tuple[float, float] | None) -> tuple[float, float]:
        if ctrl is None:
            return (cx, cy)
        return (2 * cx - ctrl[0], 2 * cy - ctrl[1])

    while i < len(tokens):
        if tokens[i][0]:
            cmd = tokens[i][0]
            i += 1
        if cmd is None:
            break
        if cmd in "Mm":
            vals = take(2)
            if len(vals) < 2:
                break
            x, y = vals
            if cmd == "m":
                x += cx
                y += cy
            cx, cy = x, y
            start = (cx, cy)
            pen.moveTo((cx, fy(cy)))
            last_ctrl, last_kind = None, None
            # Implicit lineto after moveto.
            while True:
                vals = take(2)
                if len(vals) < 2:
                    break
                x, y = vals
                if cmd == "m":
                    x += cx
                    y += cy
                cx, cy = x, y
                pen.lineTo((cx, fy(cy)))
                last_ctrl, last_kind = None, None
                cmd = "l" if cmd == "m" else "L"
        elif cmd in "Ll":
            vals = take(2)
            if len(vals) < 2:
                break
            x, y = vals
            if cmd == "l":
                x += cx
                y += cy
            cx, cy = x, y
            pen.lineTo((cx, fy(cy)))
            last_ctrl, last_kind = None, None
        elif cmd in "Hh":
            vals = take(1)
            if not vals:
                break
            x = vals[0] + (cx if cmd == "h" else 0)
            cx = x
            pen.lineTo((cx, fy(cy)))
            last_ctrl, last_kind = None, None
        elif cmd in "Vv":
            vals = take(1)
            if not vals:
                break
            y = vals[0] + (cy if cmd == "v" else 0)
            cy = y
            pen.lineTo((cx, fy(cy)))
            last_ctrl, last_kind = None, None
        elif cmd in "Cc":
            while True:
                vals = take(6)
                if len(vals) < 6:
                    break
                if cmd == "c":
                    vals = [
                        vals[0] + cx, vals[1] + cy,
                        vals[2] + cx, vals[3] + cy,
                        vals[4] + cx, vals[5] + cy,
                    ]
                pen.curveTo(
                    (vals[0], fy(vals[1])),
                    (vals[2], fy(vals[3])),
                    (vals[4], fy(vals[5])),
                )
                last_ctrl = (vals[2], vals[3])
                last_kind = "cubic"
                cx, cy = vals[4], vals[5]
        elif cmd in "Ss":
            while True:
                vals = take(4)
                if len(vals) < 4:
                    break
                if cmd == "s":
                    vals = [
                        vals[0] + cx, vals[1] + cy,
                        vals[2] + cx, vals[3] + cy,
                    ]
                x1, y1 = reflect(last_ctrl if last_kind == "cubic" else None)
                pen.curveTo(
                    (x1, fy(y1)),
                    (vals[0], fy(vals[1])),
                    (vals[2], fy(vals[3])),
                )
                last_ctrl = (vals[0], vals[1])
                last_kind = "cubic"
                cx, cy = vals[2], vals[3]
        elif cmd in "Qq":
            while True:
                vals = take(4)
                if len(vals) < 4:
                    break
                if cmd == "q":
                    vals = [
                        vals[0] + cx, vals[1] + cy,
                        vals[2] + cx, vals[3] + cy,
                    ]
                pen.qCurveTo((vals[0], fy(vals[1])), (vals[2], fy(vals[3])))
                last_ctrl = (vals[0], vals[1])
                last_kind = "quad"
                cx, cy = vals[2], vals[3]
        elif cmd in "Tt":
            while True:
                vals = take(2)
                if len(vals) < 2:
                    break
                x, y = vals
                if cmd == "t":
                    x += cx
                    y += cy
                qx, qy = reflect(last_ctrl if last_kind == "quad" else None)
                pen.qCurveTo((qx, fy(qy)), (x, fy(y)))
                last_ctrl = (qx, qy)
                last_kind = "quad"
                cx, cy = x, y
        elif cmd in "Aa":
            # Elliptical arcs: rx ry x-axis-rotation large-arc sweep x y
            while True:
                vals = take(7)
                if len(vals) < 7:
                    break
                x, y = vals[5], vals[6]
                if cmd == "a":
                    x += cx
                    y += cy
                # Approximate with a straight segment (FontForge CJK exports rarely use A).
                pen.lineTo((x, fy(y)))
                last_ctrl, last_kind = None, None
                cx, cy = x, y
        elif cmd in "Zz":
            pen.closePath()
            cx, cy = start
            last_ctrl, last_kind = None, None
        else:
            if i < len(tokens) and tokens[i][1]:
                i += 1
            elif i < len(tokens):
                i += 1
            else:
                break


def load_svg_glyph(path: Path, em: float = 1000.0):
    """Return (draw_fn, ink_box_in_em) or (None, None)."""
    if not path.exists():
        return None, None
    try:
        tree = ET.parse(path)
        root = tree.getroot()
        for el in root.iter():
            if "}" in el.tag:
                el.tag = el.tag.split("}", 1)[1]
        paths = [el.get("d") for el in root.iter("path") if el.get("d")]
        if not paths:
            return None, None
        vb = root.get("viewBox") or ""
        # FontForge SVG exports use SVG y-down; convert to font y-up.
        flip = True
        vb_em = em
        if vb:
            parts = vb.replace(",", " ").split()
            if len(parts) == 4:
                vb_em = float(parts[3]) or em
        def draw_raw(pen):
            for d in paths:
                draw_svg_path(d, pen, flip_y=flip, em=vb_em)

        bp = BoundsPen(None)
        draw_raw(bp)
        if bp.bounds is None:
            ink = (0.0, 0.0, vb_em, vb_em)
        else:
            ink = bp.bounds
        if abs(vb_em - em) > 1e-6:
            s = em / vb_em

            def draw_scaled(pen):
                draw_raw(TransformPen(pen, Transform(s, 0, 0, s, 0, 0)))

            ink_s = (ink[0] * s, ink[1] * s, ink[2] * s, ink[3] * s)
            return draw_scaled, ink_s
        return draw_raw, ink
    except Exception:
        return None, None


def _babelstone_path() -> Path | None:
    """Installed BabelStone Han. Not a repo subset."""
    return babelstone_path()


@lru_cache(maxsize=1)
def open_babelstone():
    """Return (font, glyphset, cmap, upm) for installed BabelStone Han, or None."""
    path = _babelstone_path()
    if path is None:
        return None
    font = TTFont(str(path))
    return font, font.getGlyphSet(), font.getBestCmap() or {}, int(font["head"].unitsPerEm)


def babelstone_glyph(atom: str):
    """(glyphset, name, upm) when BabelStone Han has ink for this one character."""
    if not atom or len(atom) != 1:
        return None
    src = open_babelstone()
    if src is None:
        return None
    _font, gs, cmap, upm = src
    name = cmap.get(ord(atom))
    if not name or glyph_bounds(gs, name) is None:
        return None
    return gs, name, upm


# This face's cmap only. A miss skips SVG, the peer, and the Sans fallback
# so compile_real draws BabelStone Han instead of another face's ink.
_HOST_ELSE_BABELSTONE = frozenset("𢛳𦰩𥫗𠫓𡗗龹")


def resolve_outline(
    atom: str,
    src_cmap: dict,
    src_gs,
    chars_dir: Path | None,
    special_dir: Path | None,
    fallback_cmap=None,
    fallback_gs=None,
    *,
    peer_cmap=None,
    peer_gs=None,
    prefer_svg_mark: bool = False,
    base_id: str | None = None,
):
    """Return (how, ref, upm_o, tag, ink_box_or_None).

    Order: host cmap, chars/special SVG, the peer traditional face, then Sans.
    ``_HOST_ELSE_BABELSTONE`` uses only this face's cmap; a miss returns nothing
    so compile_real draws BabelStone. Other semanophore misses are composed
    from this face's cmap, then drawn from BabelStone Han.
    """
    if atom in _HOST_ELSE_BABELSTONE:
        cp = ord(atom)
        if cp in src_cmap:
            return ("font", src_cmap[cp], None, "font", None)
        return (None, None, None, None, None)

    if atom in (
        "𠂢", "𦚏",
        "𠬝", "𠂤",
        "龸", "𠆢", "龶",
        "𦍌", "𤇾", "𦥯",
    ):
        for folder in (chars_dir, special_dir):
            if folder is None:
                continue
            draw, ink = load_svg_glyph(folder / f"{atom}.svg")
            if draw is not None:
                return ("svg", draw, 1000, f"svg:{atom}.svg", ink)

    if prefer_svg_mark or atom in (UNARY_MARK, "⺍", "𭕄"):
        if base_id in MARK_FROM_HOST:
            host_cp = ord("𭕄")
            if host_cp in src_cmap:
                return ("font", src_cmap[host_cp], None, "font", None)
        candidates = []
        if chars_dir:
            candidates.append(chars_dir / "𭕄.svg")
            candidates.append(chars_dir / f"{atom}.svg")
        if special_dir:
            candidates.append(special_dir / "three_dots.svg")
            candidates.append(special_dir / f"{atom}.svg")
        for p in candidates:
            draw, ink = load_svg_glyph(p)
            if draw is not None:
                return ("svg", draw, 1000, f"svg:{p.name}", ink)

    cp = ord(atom)
    if cp in src_cmap:
        return ("font", src_cmap[cp], None, "font", None)
    candidates = []
    if chars_dir:
        candidates.append(chars_dir / f"{atom}.svg")
    if special_dir:
        if atom == "⺍":
            candidates.append(special_dir / "three_dots.svg")
        candidates.append(special_dir / f"{atom}.svg")
    for p in candidates:
        draw, ink = load_svg_glyph(p)
        if draw is not None:
            return ("svg", draw, 1000, f"svg:{p.name}", ink)
    if peer_cmap and cp in peer_cmap and peer_gs is not None:
        return ("font_peer", peer_cmap[cp], None, "font_peer", None)
    if fallback_cmap and cp in fallback_cmap and fallback_gs is not None:
        return ("font_fb", fallback_cmap[cp], None, "fallback_font", None)
    return (None, None, None, None, None)


def find_slot_override(
    base_id: str | None,
    chars_dir: Path | None,
    special_dir: Path | None,
    atom: str,
    template: str,
    slot: str,
) -> Path | None:
    """Hand-drawn component for one atom in one slot.

    A designer drops ``<atom>@<template>.<slot>.svg`` in the face's
    ``overrides`` directory, or next to the host SVGs. That drawing replaces
    the computed placement and is not stem-compensated.
    """
    if not atom or not template or not slot:
        return None
    name = f"{atom}@{template}.{slot}.svg"
    candidates: list[Path] = []
    if base_id:
        candidates.append(PKG / "rules" / base_id / "overrides" / name)
    if chars_dir is not None:
        candidates.append(Path(chars_dir) / name)
    if special_dir is not None:
        candidates.append(Path(special_dir) / name)
    for path in candidates:
        if path.is_file():
            return path
    return None


def install_special_glyphs(glyphs, adv, order, cmap, cell_frame) -> int:
    """Keep assigned specials reserved and unmapped.

    The seats stay in ``spec/specials.json``. No outline is installed, so the
    four code points draw nothing until a later design is added. Ordinary
    hanzi scalars stay free for the donor.
    """
    spec_path = REPO / "spec" / "specials.json"
    if not spec_path.is_file():
        return 0
    data = json.loads(spec_path.read_text(encoding="utf-8"))
    lo, hi = specials_range()
    for row in data.get("assignments") or []:
        cp = int(str(row["cp"]), 16)
        if not lo <= cp <= hi:
            raise RuntimeError(f"special {row['cp']} is outside the specials span")
        if cp in cmap:
            raise RuntimeError(
                f"special U+{cp:04X} is already mapped to {cmap[cp]}"
            )
    return 0


def compile_real(
    sl: dict,
    letter_source: Path,
    out: Path,
    family: str,
    *,
    chars_dir: Path | None = None,
    special_dir: Path | None = None,
    fallback_font: Path | None = None,
    base_id: str | None = None,
    hanzi_source: Path | None = None,
) -> tuple[Path, dict]:
    src = TTFont(str(letter_source))
    src_gs = src.getGlyphSet()
    src_cmap = src.getBestCmap() or {}
    src_upm = int(src["head"].unitsPerEm)

    fb_cmap = fb_gs = None
    fb_upm = src_upm
    if fallback_font and fallback_font.exists():
        fb = TTFont(str(fallback_font))
        fb_gs = fb.getGlyphSet()
        fb_cmap = fb.getBestCmap() or {}
        fb_upm = int(fb["head"].unitsPerEm)

    peer_cmap = peer_gs = None
    peer_upm = src_upm
    peer_ideo = None
    if base_id:
        peer_id = ((sl.get("bases") or {}).get(base_id) or {}).get("peer_base")
        peer_cfg = (sl.get("bases") or {}).get(peer_id) if peer_id else None
        peer_rel = peer_cfg.get("letter_source") if isinstance(peer_cfg, dict) else None
        peer_path = resolve_letter_source(peer_rel) if peer_rel else None
        if peer_path is not None and peer_path.exists():
            peer = TTFont(str(peer_path))
            peer_gs = peer.getGlyphSet()
            peer_cmap = peer.getBestCmap() or {}
            peer_upm = int(peer["head"].unitsPerEm)
            peer_ideo = design_grid_for(peer_id)["font"]

    tone_cfg = load_tone_config(base_id)
    apply_config(tone_cfg)
    assert_tone_fit(fit=tone_cfg["fit"], tone=tone_cfg["box"], gap=tone_cfg["gap"])
    set_tuck(cell_tuck_for(base_id) if base_id else None)
    apply_weight_comp(base_id)
    masters = (
        stroke_comp.WeightMasters(base_id, src_upm)
        if base_id and stroke_comp.active()
        else None
    )
    if masters is not None and len(masters):
        print(f"weight masters: {len(masters)} ({base_id})")
    raw_tones = list(sl.get("tones") or TONE_ATOMS)
    tones: list[str] = []
    for t in raw_tones:
        if t in LEGACY_TONE_ATOMS:
            tones.append(TONE_MN_FROM_LEGACY[t])
        else:
            tones.append(t)
    for m in TONE_ATOMS:
        if m not in tones:
            tones.append(m)
    tones = list(dict.fromkeys(tones))
    atoms = list(dict.fromkeys(
        list(sl["consonants"])
        + list(sl["finals"])
        + [sl.get("unary_mark") or UNARY_MARK]
        + tones
    ))
    letter_atoms = [a for a in atoms if a != UNARY_MARK and a not in TONE_ATOM_SET]
    if base_id:
        # Declared constant — never recompute from inventory (memo principle 5).
        grid = design_grid_for(base_id)
        ideo = grid["font"]
        fb_ideo = grid["font_fb"]
        assert_ink_inside_grid(
            src_gs, src_cmap, letter_atoms, ideo, label=f"{base_id}:font"
        )
        if fb_gs is not None and fb_cmap is not None:
            # Letters only: tones use place_tone_draw, not fb_ideo as src_box.
            assert_ink_inside_grid(
                fb_gs,
                fb_cmap,
                letter_atoms,
                fb_ideo,
                label=f"{base_id}:font_fb",
            )
    else:
        # Legacy / ad-hoc compile without a face id: keep inventory union.
        ideo = union_ideo_box(src_gs, src_cmap, letter_atoms, src_upm)
        fb_ideo = None
        if fb_gs is not None and fb_cmap is not None:
            fb_ideo = union_ideo_box(
                fb_gs, fb_cmap, [a for a in atoms if a != UNARY_MARK], fb_upm
            )

    host_hhea = src["hhea"]
    host_os2 = src["OS/2"]
    metric_scale = float(UPM) / float(src_upm)
    def _host_metric(value: float | None, fallback: float) -> int:
        raw = fallback if value is None else float(value)
        return int(round(raw * metric_scale))

    # Line box follows host hhea (Sans/Serif already have headroom above the
    # square). Typo follows, because USE_TYPO_METRICS is on.
    typo_asc = _host_metric(getattr(host_hhea, "ascent", None), ASC)
    typo_desc = _host_metric(getattr(host_hhea, "descent", None), DESC)
    host_line_gap = _host_metric(
        getattr(host_hhea, "lineGap", None),
        float(getattr(host_os2, "sTypoLineGap", 0) or 0),
    )
    host_win_asc = _host_metric(
        getattr(host_os2, "usWinAscent", None), float(typo_asc)
    )
    host_win_desc = _host_metric(
        getattr(host_os2, "usWinDescent", None), float(abs(typo_desc))
    )
    # Tone ink may sit above the square; do not clamp to the old typo 880.
    tone_clamp = None
    cell_mode = tone_cfg.get("cell_frame") or "ideo"
    # Source frame stays the design grid (``ideo``). The square maps into the
    # face box so composed ink sits on the host Hanzi face, with side bearings.
    target = cell_face_for(base_id) if base_id else ideo
    cell_frame = resolve_cell_frame(
        cell_mode, target, typo_asc=typo_asc, typo_desc=typo_desc
    )

    sem_atoms = {s.get("char") for s in (sl.get("semanophores") or []) if s.get("char")}

    def _atom_has_outline(atom: str) -> bool:
        how, *_rest = resolve_outline(
            atom, src_cmap, src_gs, chars_dir, special_dir, fb_cmap, fb_gs,
            peer_cmap=peer_cmap, peer_gs=peer_gs, base_id=base_id,
        )
        if how is not None:
            return True
        if atom in sem_atoms and compose_draw(atom, src_gs, src_cmap, ideo) is not None:
            return True
        return atom in sem_atoms and babelstone_glyph(atom) is not None

    meta = variants_for_inventory(sl, base=base_id, atom_ok=_atom_has_outline)
    dropped_th = []
    for row in meta:
        if row.get("kind") == "meta":
            dropped_th = list(row.get("dropped_thickness") or [])
            break
    if dropped_th:
        shown = ", ".join(
            f"{d['wrap']}/{d['thickness']}:{d['radical']}" for d in dropped_th[:12]
        )
        extra = f" (+{len(dropped_th) - 12})" if len(dropped_th) > 12 else ""
        print(f"dropped thickness families (no outline): {shown}{extra}")
    glyphs, adv, order = {}, {}, [".notdef"]
    cmap: dict[int, str] = {}
    uvs_entries: list[tuple[int, int, str]] = []  # (base_cp, vs_cp, glyph_name)
    missing: list[str] = []
    fallbacks: list[str] = []
    current_ink_for_stale: dict[str, tuple[float, float, float, float]] = {}

    glyphs[".notdef"] = empty_glyph()
    adv[".notdef"] = 1000

    for g in meta:
        name = g["name"]
        kind = g["kind"]
        if kind == "meta":
            continue
        atom = g.get("atom")
        if name not in order:
            order.append(name)

        if kind == "joiner":
            glyphs[name] = empty_glyph()
            adv[name] = 0
            # Live dedicated seat + ZWJ prototype alias (same invisible glyph).
            cmap[dedicated_joiner_cp()] = name
            cmap[JCZ_JOINER_ZWJ_CP] = name
            if g.get("cp") is not None:
                cmap[g["cp"]] = name
            continue

        seat_cp = g.get("cp")
        box = list(g.get("box") or [0, 0, 1, 1])
        # Alias glyphs (e.g. uniXXXX → jcz.sem.*) share outlines; cmap only.
        if kind == "sem_base" and g.get("alias_of"):
            alias = g["alias_of"]
            glyphs[name] = glyphs.get(alias) or empty_glyph()
            adv[name] = 1000
            _map_semanophore(
                cmap,
                uvs_entries,
                seat_cp=seat_cp,
                vs_cp=g.get("vs_cp"),
                is_default=bool(g.get("is_default", True)),
                glyph=alias if alias in glyphs else name,
            )
            continue
        is_tone = atom in TONE_ATOM_SET or g.get("draw_atom") in TONE_ATOM_SET
        if kind == "linear" and not is_tone:
            box = [0, 0, 1, 1]

        # Tone marks: family strokes into TONE_BOX / T.mk slots (advance 0).
        if is_tone and kind in ("linear", "variant"):
            draw_atom = g.get("draw_atom") or atom
            draw_tone, tone_src, tone_tag = resolve_tone_outline(
                draw_atom, chars_dir, src_gs, src_cmap, base_id=base_id
            )
            if tone_tag != "geom":
                fallbacks.append(f"{draw_atom}:{tone_tag}")
            unit = list(tone_fit_mod.TONE_BOX) if kind == "linear" else box
            target = cell_box_to_font(
                unit, cell_frame, tuck=False, clamp_ymax=tone_clamp
            )
            placed = place_tone_draw(draw_tone, target, tone_src)
            mark_scale = tone_mark_scale(tone_cfg.get("marks"), draw_atom)
            if abs(mark_scale - 1.0) > 1e-6:
                placed = _scale_glyph_about(placed, mark_scale, target[2], target[3])
            glyphs[name] = _shift_glyph_x(
                placed,
                float(g.get("shift_x") or 0),
            )
            adv[name] = int(g.get("advance", 0) or 0)
            # seat_cp for a tone is the Mn scalar, so the mark stays on this glyph.
            if seat_cp is not None and kind == "linear":
                cmap[seat_cp] = name
            continue

        # Unary mark/letter boxes come from designed.json (templates.U); do not
        # replace them here. Mark prefers the three-dots SVG; both skip tuck.
        tuck = True
        prefer_mark_svg = False
        if kind == "variant" and g.get("template") == "U" and g.get("slot") == "mk":
            prefer_mark_svg = True
            tuck = False
        elif kind == "variant" and g.get("template") == "U" and g.get("slot") == "lt":
            tuck = False

        slot_svg = None
        if kind in ("variant", "sem_var") and atom and g.get("template") and g.get("slot"):
            slot_svg = find_slot_override(
                base_id, chars_dir, special_dir, atom, g["template"], g["slot"]
            )
        if slot_svg is not None:
            ov_draw, ov_ink = load_svg_glyph(slot_svg)
            if ov_draw is not None:
                fallbacks.append(f"{atom}:slot-override")
                glyphs[name] = place_with_weight(
                    ov_draw, box, ov_ink, 1000,
                    tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                    atom=atom, kind=kind, session=None, compensate=False,
                )
                if kind in ("linear", "sem_base"):
                    adv[name] = 1000
                else:
                    adv[name] = int(g.get("advance", 0) or 0)
                continue

        # A composed recipe wins over the host radical, the SVG shortcut, and
        # BabelStone. The source character has the joins the full-em radical
        # loses when it is squeezed into the slot. Stem offset is not applied
        # to that ink: the offset is what opens those joins.
        composed = (
            compose_draw(atom, src_gs, src_cmap, ideo)
            if atom in sem_atoms
            else None
        )
        if composed is None:
            how, ref, upm_o, tag, svg_ink = resolve_outline(
                atom or "?",
                src_cmap, src_gs,
                chars_dir, special_dir,
                fb_cmap, fb_gs,
                peer_cmap=peer_cmap, peer_gs=peer_gs,
                prefer_svg_mark=prefer_mark_svg,
                base_id=base_id,
            )
        else:
            how = ref = upm_o = tag = svg_ink = None
        bs = (
            babelstone_glyph(atom)
            if composed is None and how is None and atom in sem_atoms
            else None
        )
        if how is None and composed is None and bs is None:
            missing.append(atom or name)
            glyphs[name] = empty_glyph()
            adv[name] = int(g.get("advance", 0) or 0)
            if seat_cp is not None and kind in ("linear", "sem_base"):
                cmap[seat_cp] = name
            continue

        if tag and tag != "font":
            fallbacks.append(f"{atom}:{tag}")

        if composed is not None:
            draw_composed, comp_tag, comp_box = composed
            fallbacks.append(f"{atom}:{comp_tag}")
            src_box = comp_box if comp_box is not None else ideo
            ink_pen = BoundsPen(None)
            draw_composed(ink_pen)
            if atom and ink_pen.bounds is not None:
                current_ink_for_stale[atom] = tuple(float(x) for x in ink_pen.bounds)
            extract = str(comp_tag).startswith("compose:extract")
            glyphs[name] = place_with_weight(
                draw_composed, box, src_box, src_upm,
                tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                atom=atom, kind=kind, session=None if extract else masters,
                compensate=not extract,
            )
        elif bs is not None:
            fallbacks.append(f"{atom}:babelstone")
            bs_gs, bs_name, bs_upm = bs
            scale = float(src_upm) / float(bs_upm or src_upm)
            if base_id:
                src_box = resolve_design_box(
                    base_id, atom or "?", source="font", family=g.get("family")
                )
            else:
                src_box = ideo
            ink_now = glyph_bounds(bs_gs, bs_name)
            if atom and ink_now is not None:
                current_ink_for_stale[atom] = tuple(float(x) * scale for x in ink_now)

            def _draw_bs(pen, _gs=bs_gs, _name=bs_name, _scale=scale):
                _gs[_name].draw(TransformPen(pen, Transform(_scale, 0, 0, _scale, 0, 0)))

            glyphs[name] = place_with_weight(
                _draw_bs, box, src_box, src_upm,
                tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                atom=atom, kind=kind, session=masters,
            )
        elif how == "font":
            if base_id:
                src_box = resolve_design_box(
                    base_id, atom or "?", source="font", family=g.get("family")
                )
            else:
                src_box = ideo
            ink_now = glyph_bounds(src_gs, ref)
            if atom and ink_now is not None:
                current_ink_for_stale[atom] = tuple(float(x) for x in ink_now)
            def _draw_src(pen, _gs=src_gs, _name=ref):
                _gs[_name].draw(pen)

            glyphs[name] = place_with_weight(
                _draw_src, box, src_box, src_upm,
                tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                atom=atom, kind=kind, session=masters,
            )
        elif how == "font_fb":
            if base_id:
                src_box = resolve_design_box(
                    base_id, atom or "?", source="font_fb", family=g.get("family")
                )
            else:
                src_box = fb_ideo or (0.0, 0.0, float(fb_upm), float(fb_upm))
            ink_now = glyph_bounds(fb_gs, ref)
            if atom and ink_now is not None:
                current_ink_for_stale[atom] = tuple(float(x) for x in ink_now)
            def _draw_fb(pen, _gs=fb_gs, _name=ref):
                _gs[_name].draw(pen)

            glyphs[name] = place_with_weight(
                _draw_fb, box, src_box, fb_upm,
                tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                atom=atom, kind=kind, session=masters,
            )
        elif how == "font_peer":
            if base_id:
                src_box = resolve_design_box(
                    base_id, atom or "?", source="font_peer",
                    family=g.get("family"), peer_grid=peer_ideo,
                )
            else:
                src_box = peer_ideo or ideo
            ink_now = glyph_bounds(peer_gs, ref)
            if atom and ink_now is not None:
                current_ink_for_stale[atom] = tuple(float(x) for x in ink_now)
            def _draw_peer(pen, _gs=peer_gs, _name=ref):
                _gs[_name].draw(pen)

            glyphs[name] = place_with_weight(
                _draw_peer, box, src_box, peer_upm,
                tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                atom=atom, kind=kind, session=masters,
            )
        else:
            if base_id:
                src_box = resolve_design_box(
                    base_id,
                    atom or "?",
                    source="svg",
                    svg_ink=tuple(svg_ink) if svg_ink else None,
                    family=g.get("family"),
                )
            else:
                src_box = svg_ink
            if atom and svg_ink is not None:
                current_ink_for_stale[atom] = tuple(float(x) for x in svg_ink)
            glyphs[name] = place_with_weight(
                ref, box, src_box, upm_o or 1000,
                tuck=tuck, cell_frame=cell_frame, clamp_ymax=tone_clamp,
                atom=atom, kind=kind, session=masters,
            )

        if kind in ("linear", "sem_base"):
            adv[name] = 1000
        else:
            adv[name] = int(g.get("advance", 0) or 0)
        if seat_cp is not None and kind == "linear":
            cmap[seat_cp] = name
        # The hanzi scalar of a linear letter stays free for the donor outline.
        # Semanophore bases map the display mirror only. The radical's own
        # scalar stays free for the same donor kanji.
        if kind == "sem_base":
            _map_semanophore(
                cmap,
                uvs_entries,
                seat_cp=seat_cp,
                vs_cp=g.get("vs_cp"),
                is_default=bool(g.get("is_default", True)),
                glyph=name,
            )

    # Classical dual single-glyph caches (Hangul Syllables analogue) — full wrap only.
    consonants = list(sl["consonants"])
    finals = list(sl["finals"])
    templates = set(
        sl.get("templates")
        or ["U", "D-LR", "D-TB", "RA", "NC", "CO", "CC"]
    )
    pre_count = 0
    for c in consonants:
        mode = INITIAL_MODE.get(c, "lr")
        tmpl = "D-TB" if mode == "tb" else "D-LR"
        if tmpl not in templates:
            continue
        for f in finals:
            on_n = var_name(c, tmpl, "on", "full")
            nu_n = var_name(f, tmpl, "nu", "full")
            if on_n not in glyphs or nu_n not in glyphs:
                continue
            pre = f"jcz.pre.{tmpl}.{atom_tag(c)}.{atom_tag(f)}"
            if pre in glyphs:
                continue
            glyphs[pre] = merge_glyphs([glyphs[on_n], glyphs[nu_n]])
            adv[pre] = 1000
            order.append(pre)
            pre_count += 1

    # Alias legacy SPUA tone seats ↔ live Mn marks (same glyph).
    for mn, legacy in TONE_DRAW_ATOM.items():
        mn_cp, leg_cp = ord(mn), letter_cp(legacy)
        if mn_cp in cmap and leg_cp not in cmap:
            cmap[leg_cp] = cmap[mn_cp]
        elif leg_cp in cmap and mn_cp not in cmap:
            cmap[mn_cp] = cmap[leg_cp]

    # Every CJK radical already in the cmap gets its display mirror. Covers
    # rows that only went through the UVS branch and radicals whose default
    # sem_base was an alias.
    for cp, gname in list(cmap.items()):
        m = mirror_cp(int(cp))
        if m is not None and m not in cmap:
            cmap[int(m)] = gname

    # seat_only_present: a slice that still wants the closed-set commit for the
    # letters it drew. Shipping manifests leave the flag unset.
    seat_only_present = bool(sl.get("seat_only_present"))
    skip_seats = bool(sl.get("skip_seats") or sl.get("lab_slice")) and not seat_only_present
    seat_available = set(glyphs) if seat_only_present else None
    seat_n = 0
    if not skip_seats:
        from build.seat_fea import register_seat_glyphs

        seat_n = register_seat_glyphs(
            glyphs, adv, order, cmap, available=seat_available
        )

    if "space" not in glyphs:
        glyphs["space"] = empty_glyph()
        adv["space"] = 1000
        order.append("space")
        cmap[0x20] = "space"

    from jczspec.continuations import mark_for
    from jczspec.selectors import glyph_name, missing_selectors, selector_codepoints

    absent = missing_selectors(sl["semanophores"])
    if absent:
        shown = ", ".join(absent[:8])
        raise RuntimeError(
            f"{len(absent)} semanophore(s) have no selector index: {shown}"
        )
    for cp, name in selector_codepoints(sl["semanophores"]):
        if name not in glyphs:
            glyphs[name] = empty_glyph()
            adv[name] = 0
            order.append(name)
        cmap[cp] = name
    # Letter continuations share this block with radical selectors. A specimen
    # that ships only a page of radicals still names every letter mark in the
    # feature file, so each of those marks needs a glyph.
    unary = sl.get("unary_mark") or ""
    for atom in dict.fromkeys([*sl["consonants"], *sl["finals"], unary]):
        mark = mark_for(atom)
        if mark is None:
            continue
        name = glyph_name(mark)
        if name not in glyphs:
            glyphs[name] = empty_glyph()
            adv[name] = 0
            order.append(name)
        cmap[mark] = name

    install_special_glyphs(glyphs, adv, order, cmap, cell_frame)

    fea = generate_fea(
        sl["consonants"], sl["finals"], sl["semanophores"],
        sl.get("templates"), sl.get("wrap_classes"),
        sl.get("unary_mark"),
        tones,
        skip_seats=skip_seats,
        atom_ok=_atom_has_outline,
        seat_available=seat_available,
    )
    fbld = FontBuilder(UPM, isTTF=True)
    fbld.setupGlyphOrder(order)
    fbld.setupCharacterMap(cmap)
    probe_mirrors = [c for c in cmap if c >= 0xF732B]
    if probe_mirrors:
        _assert_cmap12_has(fbld.font, [0xF73E6, *probe_mirrors[:3]])
    fbld.setupGlyf(glyphs)
    if uvs_entries:
        _install_cmap14(fbld.font, uvs_entries)
    gt = fbld.font["glyf"]

    # Host hhea / usWin, then raise if a tone mark still overflows.
    asc = typo_asc
    desc = typo_desc
    line_gap = host_line_gap
    win_asc = max(host_win_asc, asc)
    win_desc = max(host_win_desc, abs(desc))
    for name in order:
        is_tone = ".T.mk." in name or (
            name.startswith("jcz.L.")
            and any(name == f"jcz.L.u{ord(a):04X}" for a in TONE_ATOMS)
        )
        if not is_tone:
            continue
        g = gt[name]
        ymax = getattr(g, "yMax", None)
        ymin = getattr(g, "yMin", None)
        if ymax is not None:
            need = int(ymax) + TONE_ASC_MARGIN
            if need > asc:
                asc = need
            if need > win_asc:
                win_asc = need
        if ymin is not None and int(ymin) < 0:
            need_d = abs(int(ymin)) + TONE_ASC_MARGIN
            if int(ymin) < desc:
                desc = int(ymin)
            if need_d > win_desc:
                win_desc = need_d

    fbld.setupHorizontalMetrics({n: (adv[n], getattr(gt[n], "xMin", 0) or 0) for n in order})
    fbld.setupHorizontalHeader(ascent=asc, descent=desc, lineGap=line_gap)
    hanzi_report = {
        "added": 0,
        "mapped": 0,
        "reserved": 0,
        "draw_fail": 0,
        "skipped": True,
        "reason": "no donor",
        "source": None,
    }
    from build.merge_host import (
        claim_letter_scalars,
        ensure_iteration_mark,
        merge_host,
    )

    if hanzi_source is not None:
        hanzi_report = merge_host(
            fbld.font, hanzi_source, label=base_id or family
        )
    hanzi_report["iteration"] = ensure_iteration_mark(
        fbld.font,
        hanzi_source,
        fallback_path=fallback_font,
        label=base_id or family,
    )
    hanzi_report["letter_scalars"] = claim_letter_scalars(
        fbld.font,
        list(CONS_LETTERS.values()) + list(FINALS.values()) + [SYLLABIC_M, SYLLABIC_NG],
    )
    order = list(fbld.font.getGlyphOrder())
    ps = ps_name(family)
    sample = font_sample_text()
    import hashlib
    import subprocess

    all_bytes = (REPO / "data" / "semanophores" / "all.json").read_bytes()
    all_sha = hashlib.sha256(all_bytes).hexdigest()
    try:
        all_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO, text=True
        ).strip()
    except Exception:
        all_commit = "unknown"
    version = f"Version 0.3.0; all.json {all_sha[:12]}; {all_commit[:12]}"
    fbld.setupNameTable({
        "familyName": family,
        "styleName": "Regular",
        "fullName": f"{family} Regular",
        "psName": ps,
        "version": version,
        "uniqueFontIdentifier": f"3.0;JCZ;{ps}",
        "designer": "Jyutcitzi johab pipeline",
        "description": (
            (
                "Jyutcitzi johab with host hanzi outlines. Algebraic closed-set "
                "seats; ZWJ letter overlay; Mn tones as modifier marks. "
                "Sample: coe4 sdwak1."
            )
            if hanzi_report.get("mapped")
            else (
                "Stand-alone Jyutcitzi johab. Algebraic closed-set seats; ZWJ letter "
                "overlay; Mn tones as modifier marks. Sample: coe4 sdwak1."
            )
        ),
        "vendorURL": "https://github.com/",
        "typographicFamily": family,
        "typographicSubfamily": "Regular",
        "wwsFamilyName": family,
        "wwsSubfamilyName": "Regular",
        # Font Book / specimen UIs: johab squares, not a fallback 字.
        "sampleText": sample,
    })
    fbld.setupOS2(
        sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=line_gap,
        usWinAscent=win_asc, usWinDescent=win_desc,
        fsType=0,
    )
    os2 = fbld.font["OS/2"]
    os2.version = max(int(os2.version), 4)
    os2.fsSelection = (os2.fsSelection | 0x40 | 0x80) & ~0x20  # REGULAR + USE_TYPO_METRICS
    os2.achVendID = "JCZ "
    os2.sxHeight = int(getattr(host_os2, "sxHeight", 0) or 500)
    os2.sCapHeight = int(getattr(host_os2, "sCapHeight", 0) or 750)
    # Radical scalars alone set the CJK range bits. Clear them unless the donor
    # merge claimed ordinary characters, in which case this face really is a
    # CJK font and Word should bind East Asian text to it. Name ID 19 stays
    # the johab sample either way.
    from build.merge_host import apply_coverage_bits

    apply_coverage_bits(
        os2, fbld.font, embedded=bool(hanzi_report.get("mapped"))
    )

    # Do not force head.flags bit claiming LSB at x=0.
    fbld.setupPost()
    try:
        addOpenTypeFeaturesFromString(fbld.font, fea)
    except Exception as e:
        # fontTools may raise OTLOffsetOverflowError; fail loudly after repack attempts.
        name = type(e).__name__
        if "Overflow" in name or "overflow" in str(e).lower():
            raise RuntimeError(
                f"GSUB/GPOS offset overflow after fontTools compile ({name}: {e}). "
                "Emit large lookups with useExtension or reduce glyph/lookup count."
            ) from e
        raise
    # Install AFTER FEA so feaLib does not drop GDEF/GPOS.
    oracle_scripts = ["DFLT", "hani", "latn", "kana"]
    scripts_path = PKG / "dist" / "oracle_scripts.json"
    if scripts_path.exists():
        try:
            oscripts = json.loads(scripts_path.read_text(encoding="utf-8")).get("scripts") or []
            for s in oscripts:
                if s and s not in oracle_scripts:
                    oracle_scripts.append(s)
        except Exception:
            pass
    install_gdef_gpos(fbld.font, order, scripts=oracle_scripts)
    out.parent.mkdir(parents=True, exist_ok=True)
    fbld.save(str(out))
    out.with_suffix(".fea").write_text(fea, encoding="utf-8")
    stale: list[dict] = []
    if base_id and current_ink_for_stale:
        stale = stale_design_boxes(base_id, current_ink_for_stale)
        if stale:
            print(
                f"WARNING: {len(stale)} stale design_box(es) in {base_id} "
                f"(ink diverged from ink_at_set): "
                + ", ".join(s["atom"] for s in stale[:12])
            )
    report = {
        "family": family,
        "ps_name": ps,
        "glyphs": len(order),
        "hanzi": hanzi_report,
        "classical_cache_glyphs": pre_count,
        "seat_glyphs": seat_n,
        "missing": sorted(set(missing)),
        "missing_count": len(set(missing)),
        "fallbacks": sorted(set(fallbacks))[:50],
        "fallback_count": len(set(fallbacks)),
        "ideo_box": list(ideo),
        "cell_frame": list(cell_frame),
        "cell_mode": cell_mode,
        "stale_design_boxes": stale,
        "stroke": stroke_comp.summary(),
        "metrics": {
            "ascent": asc,
            "descent": desc,
            "lineGap": line_gap,
            "winAscent": win_asc,
            "winDescent": win_desc,
            "source": "host",
        },
        "out": str(out),
        "all_json_sha256": all_sha,
        "all_json_commit": all_commit,
    }
    out.with_suffix(".report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"glyphs={len(order)} hanzi={hanzi_report.get('added')} "
        f"pre={pre_count} missing={report['missing_count']} "
        f"fallbacks={report['fallback_count']} "
        f"stroke={report['stroke'].get('offset')}"
        f"/swap={report['stroke'].get('swap')}"
        f"/fail={report['stroke'].get('fail')} -> {out}"
    )
    return out, report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, default=PKG / "engine" / "full.json")
    ap.add_argument("--slice", type=Path, default=None, help="alias for --manifest")
    ap.add_argument("--base", default=None, help="single base id; default: all in manifest")
    ap.add_argument("--source", type=Path, default=None)
    ap.add_argument("-o", type=Path, default=None)
    ap.add_argument("--family", default=None)
    args = ap.parse_args()
    man_path = args.slice or args.manifest
    sl = json.loads(man_path.read_text(encoding="utf-8"))
    bases = sl.get("bases") or {}

    if args.source:
        family = args.family or "Jyutcitzi Johab"
        out = args.o or (PKG / "dist" / "source-han-sans-regular" / f"{ps_name(family)}.ttf")
        compile_real(sl, Path(args.source), out, family)
        return

    ids = [args.base] if args.base else list(bases.keys())
    if not ids:
        rel = sl.get("letter_source")
        src = REPO / rel if rel else None
        if not src or not src.exists():
            raise SystemExit("no bases and no letter_source")
        family = args.family or "Jyutcitzi Johab"
        out = args.o or (PKG / "dist" / "source-han-sans-regular" / f"{ps_name(family)}.ttf")
        compile_real(sl, src, out, family)
        return

    for bid in ids:
        cfg = bases[bid]
        src = resolve_letter_source(cfg.get("letter_source"))
        chars = REPO / cfg["chars_dir"] if cfg.get("chars_dir") else None
        special = REPO / cfg["special_dir"] if cfg.get("special_dir") else None
        fb_spec = cfg.get("fallback_font")
        fb = resolve_letter_source(fb_spec) if fb_spec else None
        family = args.family or cfg.get("family") or f"Jyutcitzi Johab {bid}"
        out = args.o if (args.o and len(ids) == 1) else (
            PKG / "dist" / bid / f"{ps_name(family)}.ttf"
        )
        if src is None or not src.exists():
            print(f"SKIP {bid}: missing {cfg.get('letter_source')}")
            continue
        hz_spec = cfg.get("hanzi_source")
        hz = resolve_letter_source(hz_spec) if hz_spec else None
        if hz_spec and hz is None:
            print(f"SKIP hanzi {bid}: missing {hz_spec}")
        compile_real(
            sl, src, out, family,
            chars_dir=chars if chars and chars.exists() else None,
            special_dir=special if special and special.exists() else None,
            fallback_font=fb if fb and fb.exists() else None,
            base_id=bid,
            hanzi_source=hz,
        )


if __name__ == "__main__":
    main()
