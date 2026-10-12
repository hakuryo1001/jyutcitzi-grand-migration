"""Unit tests for nest() and tone-fit clearance — independent of fonts."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from build.tone_fit import box_clearance, nest, load_tone_config, assert_tone_fit


def test_nest_identity() -> None:
    outer = (0.0, 0.0, 1.0, 1.0)
    inner = (0.2, 0.3, 0.4, 0.5)
    assert nest(outer, inner) == inner


def test_nest_into_half() -> None:
    outer = (0.0, 0.0, 0.5, 1.0)
    inner = (0.0, 0.0, 1.0, 0.5)
    assert nest(outer, inner) == (0.0, 0.0, 0.5, 0.5)


def test_nest_tone_into_fit() -> None:
    fit = (0.0, 0.19, 0.81, 0.81)
    tone_rel = (0.85, 0.0, 0.15, 0.15)
    placed = nest(fit, tone_rel)
    assert abs(placed[0] - 0.0 - 0.85 * 0.81) < 1e-9
    assert abs(placed[2] - 0.15 * 0.81) < 1e-9


def test_clearance_disjoint() -> None:
    a = (0.0, 0.19, 0.81, 0.81)
    b = (0.85, 0.0, 0.15, 0.15)
    assert box_clearance(a, b) + 1e-9 >= 0.04


def test_load_defaults() -> None:
    cfg = load_tone_config()
    assert cfg["source"] == "defaults"
    assert len(cfg["fit"]) == 4
    assert_tone_fit(fit=cfg["fit"], tone=cfg["box"], gap=cfg["gap"])


def main() -> int:
    fails = 0
    for fn in (
        test_nest_identity,
        test_nest_into_half,
        test_nest_tone_into_fit,
        test_clearance_disjoint,
        test_load_defaults,
    ):
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
            fails += 1
    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
