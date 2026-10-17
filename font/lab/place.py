"""Shared slot→ink placement for Lab v3 (mirrors compile_real place_from_draw).

Unit square: origin top-left, y down, box = (x, y, w, h).
Source font space: y up. Ideograph frame and letter ink are (x0, y0, x1, y1).
"""

from __future__ import annotations

from typing import Literal

from build.compile_real import PAD, TUCK, apply_tuck
from build.gen_variants import nest, wrap_box
from build.tone_fit import nest as nest_box

Box = tuple[float, float, float, float]
Rect = tuple[float, float, float, float]  # x0,y0,x1,y1
FitMode = Literal["stretch", "tone"]


def clamp_box(box: Box, *, min_side: float = 0.05) -> Box:
    x, y, w, h = box
    w = max(float(w), min_side)
    h = max(float(h), min_side)
    x = min(max(float(x), 0.0), 1.0 - w)
    y = min(max(float(y), 0.0), 1.0 - h)
    w = min(w, 1.0 - x)
    h = min(h, 1.0 - y)
    return (x, y, w, h)


def pad_box(box: Box, pad: float = PAD) -> Box:
    """Inset a unit-square box by the same fractional PAD as cell_box_to_font."""
    x, y, w, h = box
    dx = w * pad
    dy = h * pad
    return (x + dx, y + dy, max(w - 2 * dx, 1e-9), max(h - 2 * dy, 1e-9))


def unpad_box(padded: Box, pad: float = PAD) -> Box:
    """Inverse of pad_box (fixed pad fraction)."""
    px, py, pw, ph = padded
    denom = 1.0 - 2.0 * pad
    if denom <= 1e-12:
        return padded
    w = pw / denom
    h = ph / denom
    x = px - w * pad
    y = py - h * pad
    return (x, y, w, h)


def target_box(cell: Box, *, tuck: bool = True, pad: float = PAD) -> Box:
    """Unit-square box the letter's ideograph frame is mapped into."""
    base = apply_tuck(cell) if tuck else cell
    return pad_box(base, pad)


def letter_fracs(ideo: Rect, letter_ink: Rect) -> tuple[float, float, float, float]:
    """Letter position inside ideo as fractions from the top-left (unit, y-down).

    Returns (left, top, width, height) in [0,1] relative to the ideograph frame.
    """
    sx0, sy0, sx1, sy1 = ideo
    lx0, ly0, lx1, ly1 = letter_ink
    sw = max(sx1 - sx0, 1e-9)
    sh = max(sy1 - sy0, 1e-9)
    left = (lx0 - sx0) / sw
    right = (lx1 - sx0) / sw
    # font y-up → distance from top of ideo
    top = (sy1 - ly1) / sh
    bot = (sy1 - ly0) / sh
    return (left, top, max(right - left, 1e-9), max(bot - top, 1e-9))


def ink_from_target(target: Box, fracs: Box) -> Box:
    """Map letter fracs through the target (padded) box → tight ink in unit square."""
    px, py, pw, ph = target
    fl, ft, fw, fh = fracs
    return (px + fl * pw, py + ft * ph, fw * pw, fh * ph)


def target_from_ink(ink: Box, fracs: Box) -> Box:
    """Inverse of ink_from_target."""
    ix, iy, iw, ih = ink
    fl, ft, fw, fh = fracs
    pw = iw / fw
    ph = ih / fh
    px = ix - fl * pw
    py = iy - ft * ph
    return (px, py, pw, ph)


def stretch_ink(
    cell: Box,
    ideo: Rect,
    letter_ink: Rect,
    *,
    tuck: bool = True,
) -> Box:
    """Tight ink bounds for a stretch-placed letter (host / SVG atoms)."""
    fracs = letter_fracs(ideo, letter_ink)
    return ink_from_target(target_box(cell, tuck=tuck), fracs)


def tone_ink(cell: Box, src: Rect) -> Box:
    """Tight ink for tone marks: uniform scale, top-right aligned (no tuck/pad)."""
    tx0, ty0, tw, th = cell
    tx1, ty1 = tx0 + tw, ty0 + th
    sx0, sy0, sx1, sy1 = src
    sw = max(sx1 - sx0, 1e-9)
    sh = max(sy1 - sy0, 1e-9)
    s = min(tw / sw, th / sh)
    # Font y-up placement mirrored into unit y-down: top-right of cell.
    # In font: ox = tx1 - sx1*s; oy = ty1 - sy1*s (ty1 is top in font y-up).
    # Unit y-down cell top-right is (tx1, ty0).
    ink_w = (sx1 - sx0) * s
    ink_h = (sy1 - sy0) * s
    ink_x = tx1 - ink_w  # right-aligned (source right → cell right)
    # Top-align: source top (sy1) sits at cell top (ty0)
    ink_y = ty0
    return (ink_x, ink_y, ink_w, ink_h)


def forward_ink(
    cell: Box,
    *,
    ideo: Rect | None = None,
    letter_ink: Rect | None = None,
    src_box: Rect | None = None,
    mode: FitMode = "stretch",
    tuck: bool = True,
) -> Box:
    if mode == "tone":
        src = src_box or letter_ink or (0.0, 0.0, 1000.0, 1000.0)
        return tone_ink(cell, src)
    if ideo is None or letter_ink is None:
        raise ValueError("stretch mode requires ideo and letter_ink")
    return stretch_ink(cell, ideo, letter_ink, tuck=tuck)


def _tuck_flags(box: Box, eps: float = 1e-6) -> tuple[bool, bool, bool, bool]:
    x, y, w, h = box
    return (
        x > eps,
        x + w < 1.0 - eps,
        y > eps,
        y + h < 1.0 - eps,
    )


def untuck_box(tucked: Box, flags: tuple[bool, bool, bool, bool]) -> Box:
    """Reverse apply_tuck given which edges were tucked."""
    tx, ty, tw, th = tucked
    left, right, top, bot = flags
    x, y, w, h = tx, ty, tw, th
    if left:
        x -= TUCK
        w += TUCK
    if right:
        w += TUCK
    if top:
        y -= TUCK
        h += TUCK
    if bot:
        h += TUCK
    return (x, y, w, h)


def inverse_cell_from_ink(
    ink: Box,
    *,
    ideo: Rect | None = None,
    letter_ink: Rect | None = None,
    src_box: Rect | None = None,
    mode: FitMode = "stretch",
    tuck: bool = True,
    min_side: float = 0.05,
) -> Box:
    """Recover the stored cell box from tight ink bounds."""
    if mode == "tone":
        # Tone ink is top-right of the cell with uniform scale; the cell itself
        # is what the user edits. Inverse: expand ink back using src aspect into
        # a box that top-right-aligns that ink — but the editable object is the
        # TONE frame, not the ink. Callers resize the frame directly for tones.
        return clamp_box(ink, min_side=min_side)

    if ideo is None or letter_ink is None:
        raise ValueError("stretch mode requires ideo and letter_ink")
    fracs = letter_fracs(ideo, letter_ink)
    padded = target_from_ink(ink, fracs)
    after_tuck = unpad_box(padded)

    if not tuck:
        return clamp_box(after_tuck, min_side=min_side)

    # Tuck flags depend on the pre-tuck box; iterate until stable.
    cell = after_tuck
    for _ in range(8):
        flags = _tuck_flags(cell)
        candidate = untuck_box(after_tuck, flags)
        candidate = clamp_box(candidate, min_side=min_side)
        # Verify: tuck(candidate) should match after_tuck
        check = apply_tuck(candidate)
        if (
            abs(check[0] - after_tuck[0]) < 1e-6
            and abs(check[1] - after_tuck[1]) < 1e-6
            and abs(check[2] - after_tuck[2]) < 1e-6
            and abs(check[3] - after_tuck[3]) < 1e-6
        ):
            return candidate
        cell = candidate
    return clamp_box(cell, min_side=min_side)


def local_to_cell(
    local: Box,
    *,
    wrap_inner: Box | None = None,
    fit: Box | None = None,
    toned: bool = False,
    kind: str = "slot",
) -> Box:
    """Map phonetic-local / tone / fit / sem into cell coordinates.

    Matches gen_variants.add_var + families.local_to_cell:
    slot → wrap_box(local, WRAP) → optional nest(FIT, …);
    tone/fit stay cell-level (outermost); toned sem nests into FIT.
    """
    if kind in ("tone", "fit"):
        return local
    if kind == "sem":
        if toned and fit is not None:
            return nest_box(fit, local)
        return local
    placed = local
    if wrap_inner is not None:
        placed = wrap_box(placed, wrap_inner)
    if toned and fit is not None:
        placed = nest_box(fit, placed)
    return placed


def cell_to_local(
    cell: Box,
    *,
    wrap_inner: Box | None = None,
    fit: Box | None = None,
    toned: bool = False,
    kind: str = "slot",
) -> Box:
    """Inverse of local_to_cell (divide out nest/wrap)."""

    def unnest(outer: Box, nested: Box) -> Box:
        ox, oy, ow, oh = outer
        nx, ny, nw, nh = nested
        if ow <= 1e-12 or oh <= 1e-12:
            return nested
        return ((nx - ox) / ow, (ny - oy) / oh, nw / ow, nh / oh)

    if kind in ("tone", "fit"):
        return cell
    if kind == "sem":
        if toned and fit is not None:
            return unnest(fit, cell)
        return cell
    cur = cell
    if toned and fit is not None:
        cur = unnest(fit, cur)
    if wrap_inner is not None:
        cur = unnest(wrap_inner, cur)
    return cur


def svg_transform_for_stretch(
    cell: Box,
    ideo: Rect,
    *,
    tuck: bool = True,
    stage_size: float = 1000.0,
) -> dict[str, float]:
    """Affine mapping source font coords → stage pixels (y-down).

    Returns {a, b, c, d, e, f} for SVG matrix(a b c d e f) applied to
    font-space path data (y-up). Equivalent to place_from_draw's scale+translate
    composed with unit→stage and the font y-up → stage y-down flip via the
    target box conversion.
    """
    px, py, pw, ph = target_box(cell, tuck=tuck)
    sx0, sy0, sx1, sy1 = ideo
    sw = max(sx1 - sx0, 1e-9)
    sh = max(sy1 - sy0, 1e-9)
    # Stage pixels for the padded box
    Spx, Spy = px * stage_size, py * stage_size
    Spw, Sph = pw * stage_size, ph * stage_size
    # Font (x, y_up) → stage:
    #   X = Spx + (x - sx0) / sw * Spw
    #   Y = Spy + (sy1 - y) / sh * Sph
    a = Spw / sw
    d = -Sph / sh
    e = Spx - sx0 * a
    f = Spy + sy1 * (Sph / sh)
    return {"a": a, "b": 0.0, "c": 0.0, "d": d, "e": e, "f": f}


def svg_transform_for_tone(
    cell: Box,
    src: Rect,
    *,
    stage_size: float = 1000.0,
) -> dict[str, float]:
    """Uniform top-right tone placement → SVG matrix on font-space paths."""
    tx0, ty0, tw, th = cell
    tx1 = tx0 + tw
    sx0, sy0, sx1, sy1 = src
    sw = max(sx1 - sx0, 1e-9)
    sh = max(sy1 - sy0, 1e-9)
    # Work in stage pixels; cell top-right = (tx1*S, ty0*S)
    S = stage_size
    tw_p, th_p = tw * S, th * S
    s = min(tw_p / sw, th_p / sh)
    # Font y-up → stage y-down with top-right align of src into cell
    # X = tx1*S - (sx1 - x) * s = s*x + (tx1*S - sx1*s)
    # Y = ty0*S + (sy1 - y) * s = -s*y + (ty0*S + sy1*s)
    a = s
    d = -s
    e = tx1 * S - sx1 * s
    f = ty0 * S + sy1 * s
    return {"a": a, "b": 0.0, "c": 0.0, "d": d, "e": e, "f": f}


def golden_vectors() -> list[dict]:
    """Cases for Python↔JS parity tests."""
    ideo = (50.0, 40.0, 950.0, 880.0)
    letter = (200.0, 120.0, 700.0, 800.0)  # smaller ink inside ideo
    tone_src = (550.0, 680.0, 950.0, 880.0)
    cases: list[dict] = []

    cells = [
        (0.0, 0.0, 1.0, 1.0),
        (0.1, 0.0, 0.4, 1.0),
        (0.0, 0.0, 0.333333, 0.5),
        (0.333333, 0.0, 0.333333, 1.0),
        (0.05, 0.1, 0.3, 0.4),
        (0.0, 0.5, 0.5, 0.5),
    ]
    for cell in cells:
        ink = stretch_ink(cell, ideo, letter, tuck=True)
        back = inverse_cell_from_ink(ink, ideo=ideo, letter_ink=letter, tuck=True)
        cases.append(
            {
                "mode": "stretch",
                "cell": list(cell),
                "ideo": list(ideo),
                "letter_ink": list(letter),
                "tuck": True,
                "ink": list(ink),
                "inverse": list(back),
                "target": list(target_box(cell, tuck=True)),
                "svg": svg_transform_for_stretch(cell, ideo, tuck=True, stage_size=1000.0),
            }
        )

    wrap = (0.35, 0.0, 0.65, 1.0)
    fit = (0.0, 0.0, 0.80, 1.0)
    local = (0.0, 0.0, 0.333333, 0.5)
    cell_w = local_to_cell(local, wrap_inner=wrap, fit=fit, toned=True, kind="slot")
    cases.append(
        {
            "mode": "nest",
            "local": list(local),
            "wrap_inner": list(wrap),
            "fit": list(fit),
            "toned": True,
            "cell": list(cell_w),
            "back_local": list(
                cell_to_local(cell_w, wrap_inner=wrap, fit=fit, toned=True, kind="slot")
            ),
        }
    )

    tone_cell = (0.84, 0.0, 0.16, 0.30)
    cases.append(
        {
            "mode": "tone",
            "cell": list(tone_cell),
            "src_box": list(tone_src),
            "ink": list(tone_ink(tone_cell, tone_src)),
            "svg": svg_transform_for_tone(tone_cell, tone_src, stage_size=1000.0),
        }
    )

    sem = (0.0, 0.0, 0.33, 1.0)
    cases.append(
        {
            "mode": "sem",
            "cell": list(sem),
            "ideo": list(ideo),
            "letter_ink": list(letter),
            "ink": list(stretch_ink(sem, ideo, letter, tuck=True)),
            "svg": svg_transform_for_stretch(sem, ideo, tuck=True),
        }
    )

    # Toned wrap: radical nests into FIT; tone stays at cell TONE.
    sem_bottom = (0.0, 0.67, 1.0, 0.33)
    sem_cell = local_to_cell(
        sem_bottom, wrap_inner=None, fit=fit, toned=True, kind="sem"
    )
    cases.append(
        {
            "mode": "nest",
            "kind": "sem",
            "local": list(sem_bottom),
            "wrap_inner": None,
            "fit": list(fit),
            "toned": True,
            "cell": list(sem_cell),
            "back_local": list(
                cell_to_local(
                    sem_cell, wrap_inner=None, fit=fit, toned=True, kind="sem"
                )
            ),
        }
    )
    tone_local = (0.84, 0.0, 0.16, 0.30)
    wrap_bottom = (0.0, 0.0, 1.0, 0.65)
    tone_cell = local_to_cell(
        tone_local, wrap_inner=wrap_bottom, fit=fit, toned=True, kind="tone"
    )
    cases.append(
        {
            "mode": "nest",
            "kind": "tone",
            "local": list(tone_local),
            "wrap_inner": list(wrap_bottom),
            "fit": list(fit),
            "toned": True,
            "cell": list(tone_cell),
            "back_local": list(
                cell_to_local(
                    tone_cell,
                    wrap_inner=wrap_bottom,
                    fit=fit,
                    toned=True,
                    kind="tone",
                )
            ),
        }
    )
    return cases


if __name__ == "__main__":
    import json

    print(json.dumps(golden_vectors(), indent=2))
