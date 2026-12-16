"""Whole-contour extracts. A stroke is clipped only when it is both components."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.compose_radical import cut_points, load_composed, recipe_parts  # noqa: E402


def _rect(x0, y0, x1, y1, n=8):
    """A closed rectangle polyline, sampled so a cut can count a side."""
    top = [(x0 + (x1 - x0) * i / n, y1) for i in range(n + 1)]
    right = [(x1, y1 + (y0 - y1) * i / n) for i in range(1, n + 1)]
    bottom = [(x1 + (x0 - x1) * i / n, y0) for i in range(1, n + 1)]
    left = [(x0, y0 + (y1 - y0) * i / n) for i in range(1, n)]
    return top + right + bottom + left


def _bounds(contours):
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    return min(xs), min(ys), max(xs), max(ys)


class CutPointsTest(unittest.TestCase):
    def test_right_keeps_the_right_rectangle(self):
        left = _rect(0, 0, 40, 100)
        right = _rect(70, 0, 100, 100)
        got = cut_points([left, right], ["right"])
        self.assertIsNotNone(got)
        x0, _y0, x1, _y1 = _bounds(got)
        self.assertGreaterEqual(x0, 70)
        self.assertLessEqual(x1, 100)
        self.assertEqual(len(got), 1)

    def test_second_cut_does_not_see_the_discarded_piece(self):
        left = _rect(0, 0, 30, 100)
        right_low = _rect(60, 0, 100, 30)
        right_high = _rect(60, 60, 100, 100)
        got = cut_points([left, right_low, right_high], ["right", "top"])
        self.assertIsNotNone(got)
        x0, y0, x1, y1 = _bounds(got)
        self.assertGreaterEqual(x0, 60)
        self.assertLessEqual(x1, 100)
        self.assertGreaterEqual(y0, 60)
        self.assertLessEqual(y1, 100)

    def test_stroke_on_one_side_is_not_sliced(self):
        right = _rect(80, 0, 100, 100)
        got = cut_points([_rect(0, 0, 30, 100), right], ["right"])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0][0], right[0])
        self.assertEqual(got[0][-1], right[-1])

    def test_enclosure_drops_the_hole(self):
        top = _rect(0, 80, 100, 100)
        right = _rect(80, 0, 100, 90)
        hole = _rect(20, 20, 60, 50)
        got = cut_points([top, right, hole], ["enclosure"])
        self.assertIsNotNone(got)
        self.assertEqual(len(got), 2)
        for contour in got:
            cx = sum(p[0] for p in contour) / len(contour)
            cy = sum(p[1] for p in contour) / len(contour)
            self.assertFalse(20 < cx < 60 and 20 < cy < 50)

    def test_center_keeps_the_middle_rectangle(self):
        left = _rect(0, 0, 25, 100)
        mid = _rect(40, 0, 60, 100)
        right = _rect(75, 0, 100, 100)
        got = cut_points([left, mid, right], ["right", "left"])
        self.assertIsNotNone(got)
        x0, _y0, x1, _y1 = _bounds(got)
        self.assertGreaterEqual(x0, 40)
        self.assertLessEqual(x1, 60)
        self.assertEqual(len(got), 1)

    def test_recipes_name_one_source(self):
        book = load_composed()
        self.assertEqual(recipe_parts(book["刂"]), ["剟"])
        self.assertEqual(recipe_parts(book["气"]), ["氟"])
        self.assertEqual(book["攵"]["part"], "救")
        self.assertEqual(book["攵"]["cuts"], ["right"])
        self.assertEqual(book["𡗗"]["part"], "秦")
        self.assertEqual(book["𡗗"]["cuts"], ["top"])
        self.assertEqual(book["亼"]["part"], "合")
        self.assertNotIn("fallback", book["亼"])
        self.assertEqual(book["宀"]["part"], "塞")
        self.assertTrue(book["宀"]["lid"])
        self.assertNotIn("癶", book)
        self.assertEqual(book["卩"]["part"], "即")
        self.assertEqual(book["卩"]["cuts"], ["right"])
        self.assertEqual(book["𠂔"]["part"], "姊")
        self.assertEqual(book["爫"]["narrow"], 0.97)
        self.assertEqual(book["爫"]["stroke"], 0.97)
        self.assertEqual(book["冖"]["max_h"], 0.24)


if __name__ == "__main__":
    unittest.main()
