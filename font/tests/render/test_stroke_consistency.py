#!/usr/bin/env python3
"""Stem compensation keeps squeezed components near the host stroke weight.

The threshold lives in ``designed.json`` ``weightComp.consistency``: the ratio
of the heavier measured stem to the lighter one, across a full cell and a
narrow cell of the same atom.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from fontTools.pens.ttGlyphPen import TTGlyphPen  # noqa: E402

from build import stroke_comp  # noqa: E402
from build.compile_real import find_slot_override, place_from_draw  # noqa: E402
from build.geometry_docs import load_designed_doc  # noqa: E402
from build.stems import glyph_polygons, measure_polygons  # noqa: E402

SANS = (
    REPO
    / "old-code/jyutcitzi-code/font/fonts/SourceHanSansHWHC/Regular/SourceHanSansHWHC-Regular.otf"
)


def _bar(x0, x1, y0, y1):
    pen = TTGlyphPen(None)
    pen.moveTo((x0, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, y1))
    pen.lineTo((x0, y1))
    pen.closePath()
    return pen.glyph()


def _stems(glyph):
    return measure_polygons(glyph_polygons(glyph), upm=1000)


class TestStrokeMath(unittest.TestCase):
    def setUp(self):
        stroke_comp.configure(None)
        stroke_comp._STATE.update({
            "model": "stem-target",
            "k": 0.4,
            "clamp": 0.2,
            "min_stroke_ratio": 0.62,
            "host_v": 80.0,
            "host_h": 80.0,
            "atoms": {},
            "stems": {},
            "active": True,
            "consistency": 1.6,
        })

    def test_narrow_vertical_bar_moves_toward_target(self):
        # Stem 80 inside a 600-wide source, squeezed to half. Target at k=0.4
        # is 80 * (1 - 0.4 * 0.5) = 64, against a raw placed stem of 40.
        ax, ay = stroke_comp.offsets(
            0.5, 1.0, 600.0, 800.0, 300.0, 800.0, stem_v=80.0, stem_h=80.0,
        )
        self.assertGreater(ax, 8.0)
        self.assertAlmostEqual(ay, 0.0, delta=1.0)
        # A thinner-than-host stem at full size stays as drawn. Kai 十 measured
        # a narrow brush and was being fattened up to the face median.
        full_x, full_y = stroke_comp.offsets(
            1.0, 1.0, 600.0, 800.0, 600.0, 800.0, stem_v=43.0, stem_h=43.0,
        )
        self.assertEqual((full_x, full_y), (0.0, 0.0))
        raw = _bar(480, 520, 100, 900)
        self.assertAlmostEqual(_stems(raw)["v"], 40.0, delta=2.0)
        fixed = stroke_comp.compensate_stems(raw, ax, 0.0)
        got = _stems(fixed)["v"]
        self.assertGreater(got, 55.0)
        self.assertLess(got, 110.0)

    def test_counter_survives_a_large_thicken(self):
        pen = TTGlyphPen(None)
        pen.moveTo((200, 100))
        pen.lineTo((800, 100))
        pen.lineTo((800, 900))
        pen.lineTo((200, 900))
        pen.closePath()
        pen.moveTo((280, 180))
        pen.lineTo((280, 820))
        pen.lineTo((720, 820))
        pen.lineTo((720, 180))
        pen.closePath()
        ring = pen.glyph()
        before = _stems(ring)
        self.assertGreater(before["gap_v"], 200)
        ax, _ay = stroke_comp.offsets(
            0.45, 1.0, 600.0, 800.0, 270.0, 800.0,
            stem_v=before["v"], stem_h=before["h"], gap_v=before["gap_v"],
        )
        fixed = stroke_comp.compensate_stems(ring, ax, 0.0)
        after = _stems(fixed)
        floor = float(stroke_comp.state().get("min_counter") or 0.22) * 80.0
        self.assertGreater(after.get("gap_v", 0), floor * 0.5)

    def test_keep_atom_is_not_adjusted(self):
        stroke_comp._STATE["atoms"] = {"丶": {"keep": True}}
        ax, ay = stroke_comp.offsets(
            0.4, 0.4, 400, 400, 200, 200, atom="丶", stem_v=80, stem_h=80,
        )
        self.assertEqual((ax, ay), (0.0, 0.0))

    def test_single_stroke_is_centered_instead_of_stretched(self):
        px, py = stroke_comp.single_stroke_pads(
            3.0, 1.0, 80.0, 800.0, 300.0, 800.0, stem_v=80.0, stem_h=40.0,
        )
        self.assertGreater(px, 40.0)
        self.assertEqual(py, 0.0)

    def test_lerp_rejects_different_structures(self):
        self.assertIsNone(stroke_comp.lerp_coordinates([(0, 0), (1, 1)], [(0, 0)], 0.5))
        mid = stroke_comp.lerp_coordinates([(0, 0), (10, 0)], [(0, 0), (0, 10)], 0.5)
        self.assertEqual(mid, [(0.0, 0.0), (5.0, 5.0)])


class TestPlacedConsistency(unittest.TestCase):
    def setUp(self):
        if not SANS.exists():
            self.skipTest("Source Han Sans is not in the tree")
        stroke_comp.configure("source-han-sans-regular")
        if not stroke_comp.active():
            self.skipTest("sans stems are not measured")

    def test_narrow_kou_stays_within_consistency(self):
        from fontTools.ttLib import TTFont

        from build.compile_real import glyph_bounds
        from build.design_box import resolve_design_box
        from build.geometry_docs import design_grid_for

        font = TTFont(str(SANS))
        gs = font.getGlyphSet()
        cmap = font.getBestCmap() or {}
        name = cmap[ord("口")]
        src = resolve_design_box("source-han-sans-regular", "口", source="font")
        # Fall back to ink if the atom has no explicit box (grid is fine too).
        if src is None:
            src = glyph_bounds(gs, name)
        frame = design_grid_for("source-han-sans-regular")["font"]

        def draw(pen, _gs=gs, _name=name):
            _gs[_name].draw(pen)

        narrow = place_from_draw(
            draw, (0, 0, 0.42, 1), src_box=src, compensate=True, atom="口",
            cell_frame=frame,
        )
        full = place_from_draw(
            draw, (0, 0, 1, 1), src_box=src, compensate=True, atom="口",
            cell_frame=frame,
        )
        raw = place_from_draw(
            draw, (0, 0, 0.42, 1), src_box=src, compensate=False, atom="口",
            cell_frame=frame,
        )
        nv = _stems(narrow).get("v")
        fv = _stems(full).get("v")
        rv = _stems(raw).get("v")
        self.assertIsNotNone(nv)
        self.assertIsNotNone(fv)
        self.assertIsNotNone(rv)
        limit = float(stroke_comp.state().get("consistency") or 1.6)
        self.assertLessEqual(max(nv, fv) / min(nv, fv), limit)
        # The uncorrected squeeze is the failure this pass exists to remove.
        self.assertGreater(nv, rv + 8.0)
        doc = load_designed_doc("source-han-sans-regular")
        self.assertEqual(doc["weightComp"]["model"], "stem-target")
        self.assertEqual(
            float(doc["weightComp"]["consistency"]),
            limit,
        )


class TestSlotOverride(unittest.TestCase):
    def test_face_overrides_directory_wins(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            face = root / "overrides"
            face.mkdir()
            svg = face / "口@D-LR.on.svg"
            svg.write_text("<svg/>", encoding="utf-8")
            # find_slot_override looks under font/rules/<base>/overrides.
            # Point the search at a fake base by staging the file where it looks.
            rules = PKG / "rules" / "_stroke_override_test" / "overrides"
            rules.mkdir(parents=True, exist_ok=True)
            target = rules / "口@D-LR.on.svg"
            target.write_text("<svg/>", encoding="utf-8")
            try:
                found = find_slot_override(
                    "_stroke_override_test", None, None, "口", "D-LR", "on",
                )
                self.assertEqual(found, target)
                self.assertIsNone(
                    find_slot_override("_stroke_override_test", None, None, "口", "D-TB", "on")
                )
            finally:
                target.unlink(missing_ok=True)
                rules.rmdir()
                rules.parent.rmdir()


if __name__ == "__main__":
    unittest.main()
