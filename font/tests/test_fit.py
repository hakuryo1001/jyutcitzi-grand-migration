#!/usr/bin/env python3
"""Stage 1A: contract, deterministic cases, and property tests for fit.py."""

from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.fit import (
    BATCH_CASES,
    DEFAULT_ANCHOR,
    POLICY_DEFINITIONS,
    Align,
    apply_affine,
    batch_records,
    fit_report,
    fit_transform,
    map_rect,
    policy_definition,
)

MATRIX_TOL = 1e-9
POINT_TOL = 1e-6
ALIGNS: tuple[Align, ...] = ("start", "center", "end")
POLICIES = tuple(POLICY_DEFINITIONS)


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


class TestContract(unittest.TestCase):
    def test_policy_definitions(self) -> None:
        self.assertEqual(
            policy_definition("proportional"),
            {"kind": "contain", "max_anisotropy": 1.0},
        )
        self.assertEqual(
            policy_definition("adaptive-1.4"),
            {"kind": "contain", "max_anisotropy": 1.4},
        )
        self.assertEqual(
            policy_definition("stretch"),
            {"kind": "stretch", "max_anisotropy": None},
        )
        with self.assertRaises(ValueError):
            policy_definition("adaptive")

    def test_unknown_policy_and_anchor(self) -> None:
        src = (0.0, 0.0, 10.0, 10.0)
        tgt = (0.0, 0.0, 20.0, 20.0)
        with self.assertRaises(ValueError):
            fit_transform(src, tgt, "adaptive")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            fit_transform(src, tgt, "proportional", ("middle", "center"))  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            fit_transform(src, tgt, "proportional", ("center",))  # type: ignore[arg-type]

    def test_degenerate_source_and_target(self) -> None:
        good = (0.0, 0.0, 10.0, 10.0)
        for bad in (
            (0.0, 0.0, 0.0, 10.0),
            (0.0, 0.0, 10.0, 0.0),
            (10.0, 0.0, 0.0, 10.0),
            (0.0, 10.0, 10.0, 0.0),
        ):
            with self.assertRaises(ValueError):
                fit_transform(bad, good, "proportional")
            with self.assertRaises(ValueError):
                fit_transform(good, bad, "proportional")

    def test_no_tiny_substitution(self) -> None:
        with self.assertRaises(ValueError):
            fit_transform((0.0, 0.0, 0.0, 100.0), (0.0, 0.0, 200.0, 200.0), "stretch")

    def test_non_finite_rejected(self) -> None:
        good = (0.0, 0.0, 10.0, 10.0)
        with self.assertRaises(ValueError):
            fit_transform((0.0, 0.0, float("nan"), 10.0), good, "stretch")
        with self.assertRaises(ValueError):
            fit_transform(good, (0.0, 0.0, float("inf"), 10.0), "stretch")


class TestPolicies(unittest.TestCase):
    def test_proportional_tall_in_square(self) -> None:
        tf = fit_transform((0.0, 0.0, 100.0, 200.0), (0.0, 0.0, 200.0, 200.0), "proportional")
        a, b, c, d, e, f = tf
        self.assertTrue(_close(a, 1.0, MATRIX_TOL))
        self.assertTrue(_close(d, 1.0, MATRIX_TOL))
        self.assertTrue(_close(b, 0.0, MATRIX_TOL) and _close(c, 0.0, MATRIX_TOL))
        self.assertTrue(_close(e, 50.0, MATRIX_TOL))
        self.assertTrue(_close(f, 0.0, MATRIX_TOL))
        self.assertTrue(fit_report((0.0, 0.0, 100.0, 200.0), (0.0, 0.0, 200.0, 200.0), "proportional")["cap_engaged"])

    def test_proportional_wide_in_square(self) -> None:
        tf = fit_transform((0.0, 0.0, 200.0, 100.0), (0.0, 0.0, 200.0, 200.0), "proportional")
        a, _b, _c, d, e, f = tf
        self.assertTrue(_close(a, 1.0, MATRIX_TOL))
        self.assertTrue(_close(d, 1.0, MATRIX_TOL))
        self.assertTrue(_close(e, 0.0, MATRIX_TOL))
        self.assertTrue(_close(f, 50.0, MATRIX_TOL))

    def test_stretch_fills_target(self) -> None:
        src = (10.0, 20.0, 110.0, 220.0)
        tgt = (300.0, 40.0, 700.0, 440.0)
        tf = fit_transform(src, tgt, "stretch")
        img = map_rect(tf, src)
        for u, v in zip(img, tgt):
            self.assertTrue(_close(u, v, POINT_TOL), (img, tgt))
        self.assertFalse(fit_report(src, tgt, "stretch")["cap_engaged"])

    def test_adaptive_cap_engaged_on_x(self) -> None:
        src = (0.0, 0.0, 100.0, 200.0)
        tgt = (0.0, 0.0, 200.0, 200.0)
        rec = fit_report(src, tgt, "adaptive-1.4")
        self.assertTrue(rec["cap_engaged"])
        self.assertTrue(_close(float(rec["sx"]), 1.4, MATRIX_TOL))
        self.assertTrue(_close(float(rec["sy"]), 1.0, MATRIX_TOL))
        img = rec["image"]
        assert isinstance(img, list)
        self.assertTrue(_close(img[0], 30.0, POINT_TOL))
        self.assertTrue(_close(img[2], 170.0, POINT_TOL))
        self.assertTrue(_close(img[1], 0.0, POINT_TOL))
        self.assertTrue(_close(img[3], 200.0, POINT_TOL))

    def test_adaptive_cap_not_engaged(self) -> None:
        src = (0.0, 0.0, 100.0, 100.0)
        tgt = (0.0, 0.0, 130.0, 100.0)
        rec = fit_report(src, tgt, "adaptive-1.4")
        self.assertFalse(rec["cap_engaged"])
        self.assertTrue(_close(float(rec["sx"]), 1.3, MATRIX_TOL))
        self.assertTrue(_close(float(rec["sy"]), 1.0, MATRIX_TOL))

    def test_adaptive_caps_differ(self) -> None:
        src = (0.0, 0.0, 100.0, 200.0)
        tgt = (0.0, 0.0, 200.0, 200.0)
        s11 = float(fit_report(src, tgt, "adaptive-1.1")["sx"])
        s12 = float(fit_report(src, tgt, "adaptive-1.2")["sx"])
        s14 = float(fit_report(src, tgt, "adaptive-1.4")["sx"])
        self.assertTrue(_close(s11, 1.1, MATRIX_TOL))
        self.assertTrue(_close(s12, 1.2, MATRIX_TOL))
        self.assertTrue(_close(s14, 1.4, MATRIX_TOL))

    def test_square_uniform_no_cap(self) -> None:
        rec = fit_report((0.0, 0.0, 100.0, 100.0), (0.0, 0.0, 200.0, 200.0), "proportional")
        self.assertFalse(rec["cap_engaged"])
        self.assertTrue(_close(float(rec["sx"]), 2.0, MATRIX_TOL))
        self.assertTrue(_close(float(rec["sy"]), 2.0, MATRIX_TOL))


class TestAnchors(unittest.TestCase):
    def test_nine_anchors_proportional_tall(self) -> None:
        src = (0.0, 0.0, 100.0, 200.0)
        tgt = (0.0, 0.0, 200.0, 200.0)
        expected = {
            ("start", "start"): (0.0, 0.0, 100.0, 200.0),
            ("start", "center"): (0.0, 0.0, 100.0, 200.0),
            ("start", "end"): (0.0, 0.0, 100.0, 200.0),
            ("center", "start"): (50.0, 0.0, 150.0, 200.0),
            ("center", "center"): (50.0, 0.0, 150.0, 200.0),
            ("center", "end"): (50.0, 0.0, 150.0, 200.0),
            ("end", "start"): (100.0, 0.0, 200.0, 200.0),
            ("end", "center"): (100.0, 0.0, 200.0, 200.0),
            ("end", "end"): (100.0, 0.0, 200.0, 200.0),
        }
        for anchor, image in expected.items():
            tf = fit_transform(src, tgt, "proportional", anchor)
            got = map_rect(tf, src)
            for u, v in zip(got, image):
                self.assertTrue(_close(u, v, POINT_TOL), (anchor, got, image))

    def test_y_start_is_bottom(self) -> None:
        src = (0.0, 0.0, 200.0, 100.0)
        tgt = (0.0, 0.0, 200.0, 200.0)
        start = map_rect(fit_transform(src, tgt, "proportional", ("center", "start")), src)
        end = map_rect(fit_transform(src, tgt, "proportional", ("center", "end")), src)
        self.assertTrue(_close(start[1], 0.0, POINT_TOL))
        self.assertTrue(_close(end[3], 200.0, POINT_TOL))
        self.assertTrue(_close(end[1], 100.0, POINT_TOL))


class TestPurity(unittest.TestCase):
    def test_identical_inputs_identical_affine(self) -> None:
        rng = random.Random(20261024)
        for _ in range(80):
            src = _rand_rect(rng)
            tgt = _rand_rect(rng)
            policy = rng.choice(POLICIES)
            anchor = (rng.choice(ALIGNS), rng.choice(ALIGNS))
            a = fit_transform(src, tgt, policy, anchor)
            b = fit_transform(src, tgt, policy, anchor)
            self.assertEqual(a, b)

    def test_different_source_sizes_different_scales(self) -> None:
        tgt = (0.0, 0.0, 400.0, 800.0)
        a = fit_transform((0.0, 0.0, 100.0, 200.0), tgt, "proportional")
        b = fit_transform((0.0, 0.0, 200.0, 100.0), tgt, "proportional")
        self.assertFalse(_close(a[0], b[0], MATRIX_TOL) and _close(a[3], b[3], MATRIX_TOL))

    def test_caller_is_not_an_input(self) -> None:
        """Family name is not an argument; two callers cannot diverge."""
        args = ((10.0, 20.0, 110.0, 220.0), (0.0, 0.0, 300.0, 600.0), "adaptive-1.2", DEFAULT_ANCHOR)
        self.assertEqual(fit_transform(*args), fit_transform(*args))


class TestTranslation(unittest.TestCase):
    def test_target_translation_preserves_linear_and_moves_image(self) -> None:
        rng = random.Random(7)
        for _ in range(60):
            src = _rand_rect(rng)
            tgt = _rand_rect(rng)
            dx = rng.uniform(-400.0, 400.0)
            dy = rng.uniform(-400.0, 400.0)
            shifted = (tgt[0] + dx, tgt[1] + dy, tgt[2] + dx, tgt[3] + dy)
            policy = rng.choice(POLICIES)
            anchor = (rng.choice(ALIGNS), rng.choice(ALIGNS))
            base = fit_transform(src, tgt, policy, anchor)
            moved = fit_transform(src, shifted, policy, anchor)
            self.assertTrue(_close(base[0], moved[0], MATRIX_TOL))
            self.assertTrue(_close(base[1], moved[1], MATRIX_TOL))
            self.assertTrue(_close(base[2], moved[2], MATRIX_TOL))
            self.assertTrue(_close(base[3], moved[3], MATRIX_TOL))
            px, py = src[0], src[1]
            ix, iy = apply_affine(base, px, py)
            mx, my = apply_affine(moved, px, py)
            self.assertTrue(_close(mx, ix + dx, POINT_TOL), (mx, ix + dx))
            self.assertTrue(_close(my, iy + dy, POINT_TOL), (my, iy + dy))


class TestBatch(unittest.TestCase):
    def test_batch_records_every_policy(self) -> None:
        rows = batch_records()
        self.assertEqual(len(rows), len(BATCH_CASES) * len(POLICIES))
        for rec in rows:
            tf = rec["transform"]
            assert isinstance(tf, list)
            self.assertEqual(len(tf), 6)
            self.assertTrue(_close(float(tf[1]), 0.0, MATRIX_TOL))
            self.assertTrue(_close(float(tf[2]), 0.0, MATRIX_TOL))
            self.assertIn("cap_engaged", rec)
            self.assertIn("sx", rec)
            self.assertIn("sy", rec)
            self.assertEqual(rec["placement_engine"], "v2")

    def test_batch_matches_direct_call(self) -> None:
        rows = batch_records()
        by_key = {(r["id"], r["policy"]): r for r in rows}
        for case in BATCH_CASES:
            rec = by_key[(case["id"], "stretch")]
            direct = fit_transform(tuple(case["source_ink"]), tuple(case["target"]), "stretch")  # type: ignore[arg-type]
            for u, v in zip(rec["transform"], direct):  # type: ignore[arg-type]
                self.assertTrue(_close(float(u), v, MATRIX_TOL))


def _rand_rect(rng: random.Random) -> tuple[float, float, float, float]:
    x0 = rng.uniform(-200.0, 400.0)
    y0 = rng.uniform(-200.0, 400.0)
    w = rng.uniform(4.0, 600.0)
    h = rng.uniform(4.0, 600.0)
    return (x0, y0, x0 + w, y0 + h)


if __name__ == "__main__":
    unittest.main()
