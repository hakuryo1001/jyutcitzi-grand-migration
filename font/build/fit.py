"""Pure ink-to-slot fit. Stage 1A of the controllable placement engine.

``fit_transform`` maps a source ink rectangle onto a target rectangle and
returns an axis-aligned affine. It does not know faces, family ids, JSON,
tones, semanophores, or legacy ``design_box``. Optical corrections are
applied by a later composer, not here.

Coordinates are font units, y up. Rectangles are ``(x0, y0, x1, y1)`` with
``x1 > x0`` and ``y1 > y0``. Degenerate input raises ``ValueError``; there
is no 1e-6 substitution for a zero side.
"""

from __future__ import annotations

from typing import Literal

PLACEMENT_ENGINE = "v2"
OPTICAL_SCHEMA = 1  # no optical corrections yet

Rect = tuple[float, float, float, float]
Affine = tuple[float, float, float, float, float, float]
# x' = a x + b y + e; y' = c x + d y + f. This fitter is axis-aligned (b = c = 0).

Align = Literal["start", "center", "end"]
Anchor = tuple[Align, Align]
FitPolicy = Literal[
    "proportional",
    "adaptive-1.1",
    "adaptive-1.2",
    "adaptive-1.4",
    "stretch",
]

_ALIGNS: frozenset[str] = frozenset({"start", "center", "end"})

POLICY_DEFINITIONS: dict[str, dict[str, object]] = {
    "proportional": {"kind": "contain", "max_anisotropy": 1.0},
    "adaptive-1.1": {"kind": "contain", "max_anisotropy": 1.1},
    "adaptive-1.2": {"kind": "contain", "max_anisotropy": 1.2},
    "adaptive-1.4": {"kind": "contain", "max_anisotropy": 1.4},
    "stretch": {"kind": "stretch", "max_anisotropy": None},
}

DEFAULT_ANCHOR: Anchor = ("center", "center")


def policy_definition(policy: str) -> dict[str, object]:
    """Numeric snapshot of a named policy. Unknown ids raise ``ValueError``."""
    if policy not in POLICY_DEFINITIONS:
        raise ValueError(f"unknown fit policy {policy!r}")
    return dict(POLICY_DEFINITIONS[policy])


def apply_affine(tf: Affine, x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = tf
    return (a * x + b * y + e, c * x + d * y + f)


def map_rect(tf: Affine, rect: Rect) -> Rect:
    """Image of a rectangle under an axis-aligned affine (corners)."""
    x0, y0, x1, y1 = rect
    p00 = apply_affine(tf, x0, y0)
    p11 = apply_affine(tf, x1, y1)
    xs = (p00[0], p11[0])
    ys = (p00[1], p11[1])
    return (min(xs), min(ys), max(xs), max(ys))


def _as_rect(name: str, rect: Rect) -> Rect:
    if not isinstance(rect, (tuple, list)) or len(rect) != 4:
        raise ValueError(f"{name} must be a 4-tuple (x0, y0, x1, y1)")
    try:
        x0, y0, x1, y1 = (float(v) for v in rect)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must contain four finite numbers") from exc
    if not all(v == v and abs(v) != float("inf") for v in (x0, y0, x1, y1)):
        raise ValueError(f"{name} must contain four finite numbers")
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"degenerate {name} {(x0, y0, x1, y1)}")
    return (x0, y0, x1, y1)


def _parse_anchor(anchor: Anchor) -> Anchor:
    if not isinstance(anchor, (tuple, list)) or len(anchor) != 2:
        raise ValueError("anchor must be (x_align, y_align)")
    x_align, y_align = anchor
    if x_align not in _ALIGNS or y_align not in _ALIGNS:
        raise ValueError(f"unknown anchor {(x_align, y_align)!r}")
    return (x_align, y_align)  # type: ignore[return-value]


def _offset(src0: float, src1: float, tgt0: float, tgt1: float, scale: float, align: Align) -> float:
    if align == "start":
        return tgt0 - src0 * scale
    if align == "end":
        return tgt1 - src1 * scale
    return (tgt0 + tgt1) * 0.5 - scale * (src0 + src1) * 0.5


def _scales(fill_sx: float, fill_sy: float, policy: str) -> tuple[float, float, bool]:
    definition = POLICY_DEFINITIONS[policy]
    if definition["kind"] == "stretch":
        return fill_sx, fill_sy, False
    k = float(definition["max_anisotropy"])  # type: ignore[arg-type]
    lo = min(fill_sx, fill_sy)
    hi = max(fill_sx, fill_sy)
    if hi > k * lo:
        if fill_sx > fill_sy:
            return k * lo, lo, True
        return lo, k * lo, True
    return fill_sx, fill_sy, False


def fit_transform(
    source_ink: Rect,
    target: Rect,
    policy: FitPolicy,
    anchor: Anchor = DEFAULT_ANCHOR,
) -> Affine:
    """Fit ``source_ink`` into ``target`` and return ``(a, b, c, d, e, f)``.

    Order: choose scales from sizes under ``policy``; place the scaled ink
    with ``anchor``. ``start`` is the minimum coordinate (bottom for y-up);
    ``end`` is the maximum (top for y-up).
    """
    if policy not in POLICY_DEFINITIONS:
        raise ValueError(f"unknown fit policy {policy!r}")
    sx0, sy0, sx1, sy1 = _as_rect("source_ink", source_ink)
    tx0, ty0, tx1, ty1 = _as_rect("target", target)
    x_align, y_align = _parse_anchor(anchor)
    sw = sx1 - sx0
    sh = sy1 - sy0
    tw = tx1 - tx0
    th = ty1 - ty0
    sx, sy, _cap = _scales(tw / sw, th / sh, policy)
    e = _offset(sx0, sx1, tx0, tx1, sx, x_align)
    f = _offset(sy0, sy1, ty0, ty1, sy, y_align)
    return (sx, 0.0, 0.0, sy, e, f)


def fit_report(
    source_ink: Rect,
    target: Rect,
    policy: FitPolicy,
    anchor: Anchor = DEFAULT_ANCHOR,
) -> dict[str, object]:
    """``fit_transform`` plus diagnostic fields. Same validation rules."""
    tf = fit_transform(source_ink, target, policy, anchor)
    a, _b, _c, d, _e, _f = tf
    _sx, _sy, cap = _scales(
        (target[2] - target[0]) / (source_ink[2] - source_ink[0]),
        (target[3] - target[1]) / (source_ink[3] - source_ink[1]),
        policy,
    )
    return {
        "placement_engine": PLACEMENT_ENGINE,
        "optical_schema": OPTICAL_SCHEMA,
        "source_ink": list(source_ink),
        "target": list(target),
        "transform": list(tf),
        "sx": a,
        "sy": d,
        "policy": policy,
        "policy_definition": policy_definition(policy),
        "anchor": list(anchor),
        "cap_engaged": cap,
        "image": list(map_rect(tf, source_ink)),
    }


# Fixed rectangle pairs for the Stage 1A batch check. Not font outlines.
BATCH_CASES: list[dict[str, object]] = [
    {
        "id": "square-in-square",
        "source_ink": (0.0, 0.0, 100.0, 100.0),
        "target": (0.0, 0.0, 200.0, 200.0),
    },
    {
        "id": "tall-in-square",
        "source_ink": (0.0, 0.0, 100.0, 200.0),
        "target": (0.0, 0.0, 200.0, 200.0),
    },
    {
        "id": "wide-in-square",
        "source_ink": (0.0, 0.0, 200.0, 100.0),
        "target": (0.0, 0.0, 200.0, 200.0),
    },
    {
        "id": "narrow-in-half",
        "source_ink": (480.0, 40.0, 520.0, 880.0),
        "target": (0.0, 0.0, 400.0, 800.0),
    },
    {
        "id": "offset-source-offset-target",
        "source_ink": (50.0, 80.0, 250.0, 480.0),
        "target": (300.0, -20.0, 700.0, 780.0),
    },
    {
        "id": "small-mark-in-slot",
        "source_ink": (400.0, 400.0, 430.0, 430.0),
        "target": (100.0, 100.0, 500.0, 900.0),
    },
]


def batch_records(
    cases: list[dict[str, object]] | None = None,
    *,
    policies: tuple[str, ...] | None = None,
    anchor: Anchor = DEFAULT_ANCHOR,
) -> list[dict[str, object]]:
    """Run ``fit_report`` over a fixed list of source/target rectangles."""
    rows = cases if cases is not None else BATCH_CASES
    pols: tuple[str, ...] = policies if policies is not None else tuple(POLICY_DEFINITIONS)
    out: list[dict[str, object]] = []
    for case in rows:
        src = tuple(case["source_ink"])  # type: ignore[arg-type]
        tgt = tuple(case["target"])  # type: ignore[arg-type]
        for policy in pols:
            rec = fit_report(src, tgt, policy, anchor)  # type: ignore[arg-type]
            rec["id"] = case.get("id")
            out.append(rec)
    return out
