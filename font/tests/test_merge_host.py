#!/usr/bin/env python3
"""Hanzi cmap merge: scale, reserved code points, and the glyph ceiling."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from build.budget import CAP, RESERVE
from build.merge_host import (
    CJK_RANGE_MASK,
    apply_coverage_bits,
    claim_letter_scalars,
    ensure_iteration_mark,
    merge_host,
)


def _square(size: int):
    pen = TTGlyphPen(None)
    pen.moveTo((0, 0))
    pen.lineTo((size, 0))
    pen.lineTo((size, size))
    pen.lineTo((0, size))
    pen.closePath()
    return pen.glyph()


def _empty():
    return TTGlyphPen(None).glyph()


def _face(upm: int, glyphs: dict, cmap: dict, advances: dict) -> TTFont:
    order = list(glyphs)
    fb = FontBuilder(upm, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(
        {name: (advances[name], 0) for name in order}
    )
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120)
    fb.setupPost()
    return fb.font


class MergeHostTest(unittest.TestCase):
    def test_scale_and_reserved_radical(self) -> None:
        johab = _face(
            1000,
            {
                ".notdef": _empty(),
                "space": _empty(),
                "jcz.sem.4EBB.s-left": _square(1000),
            },
            {0x20: "space", 0x4EBB: "jcz.sem.4EBB.s-left"},
            {".notdef": 0, "space": 1000, "jcz.sem.4EBB.s-left": 1000},
        )
        donor = _face(
            500,
            {
                ".notdef": _empty(),
                "space": _square(500),
                "uni6F22": _square(500),
                "uni4EBB": _square(400),
                "uni3001": _square(250),
            },
            {
                0x20: "space",
                0x6F22: "uni6F22",
                0x4EBB: "uni4EBB",
                0x3001: "uni3001",
                0xF900: "uni6F22",
            },
            {
                ".notdef": 0,
                "space": 500,
                "uni6F22": 500,
                "uni4EBB": 500,
                "uni3001": 250,
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "donor.ttf"
            donor.save(str(path))
            report = merge_host(johab, path, label="test")
        self.assertFalse(report["skipped"])
        self.assertEqual(report["added"], 2)
        self.assertEqual(report["mapped"], 3)
        cmap = johab.getBestCmap() or {}
        self.assertEqual(cmap[0x4EBB], "jcz.sem.4EBB.s-left")
        self.assertEqual(cmap[0x20], "space")
        self.assertEqual(cmap[0x6F22], "hz.u6F22")
        self.assertEqual(cmap[0xF900], "hz.u6F22")
        self.assertTrue(cmap[0x3001].startswith("hz."))
        glyph = johab["glyf"]["hz.u6F22"]
        self.assertEqual(int(glyph.xMax), 1000)
        self.assertEqual(johab["hmtx"]["hz.u6F22"][0], 1000)
        self.assertEqual(johab["hmtx"][cmap[0x3001]][0], 500)
        self.assertNotIn("hz.u4EBB", johab.getGlyphOrder())
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "merged.ttf"
            johab.save(str(out))
            saved = TTFont(str(out))
            self.assertEqual((saved.getBestCmap() or {})[0x6F22], "hz.u6F22")

    def test_budget_skip_leaves_cmap(self) -> None:
        johab = _face(
            1000,
            {".notdef": _empty(), "space": _empty()},
            {0x20: "space"},
            {".notdef": 0, "space": 1000},
        )
        # One past the reserve: current + 1 new glyph + reserve exceeds the ceiling.
        pad = CAP - RESERVE
        johab.setGlyphOrder([f"g{i}" for i in range(pad)])
        donor = _face(
            1000,
            {".notdef": _empty(), "uni6F22": _square(1000)},
            {0x6F22: "uni6F22"},
            {".notdef": 0, "uni6F22": 1000},
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "donor.ttf"
            donor.save(str(path))
            report = merge_host(johab, path, label="budget")
        self.assertTrue(report["skipped"])
        self.assertEqual(report["reason"], "budget")
        self.assertEqual(report["added"], 0)
        self.assertNotIn(0x6F22, johab.getBestCmap() or {})

    def test_iteration_mark_when_the_full_merge_is_skipped(self) -> None:
        johab = _face(
            1000,
            {".notdef": _empty(), "space": _empty()},
            {0x20: "space"},
            {".notdef": 0, "space": 1000},
        )
        bare = _face(
            1000,
            {".notdef": _empty()},
            {},
            {".notdef": 0},
        )
        donor = _face(
            500,
            {".notdef": _empty(), "uni3005": _square(500)},
            {0x3005: "uni3005"},
            {".notdef": 0, "uni3005": 500},
        )
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.ttf"
            path = Path(tmp) / "donor.ttf"
            bare.save(str(empty))
            donor.save(str(path))
            missing = ensure_iteration_mark(johab, empty, label="none")
            report = ensure_iteration_mark(
                johab, empty, fallback_path=path, label="test"
            )
        self.assertEqual(missing["reason"], "missing")
        self.assertEqual(report["added"], 1)
        cmap = johab.getBestCmap() or {}
        self.assertEqual(cmap[0x3005], "hz.u3005")
        self.assertEqual(johab["hmtx"]["hz.u3005"][0], 1000)
        again = ensure_iteration_mark(johab, path, label="test")
        self.assertEqual(again["reason"], "present")
        self.assertEqual(johab.getGlyphOrder().count("hz.u3005"), 1)

    def test_missing_donor_letter_uses_the_letter_glyph(self) -> None:
        johab = _face(
            1000,
            {".notdef": _empty(), "space": _empty(), "jcz.L.u4EBE": _square(1000)},
            {0x20: "space"},
            {".notdef": 0, "space": 1000, "jcz.L.u4EBE": 1000},
        )
        donor = _face(
            1000,
            {".notdef": _empty(), "uni6B62": _square(800)},
            {0x6B62: "uni6B62"},
            {".notdef": 0, "uni6B62": 1000},
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "donor.ttf"
            donor.save(str(path))
            merge_host(johab, path, label="test")
        claimed = claim_letter_scalars(johab, ["止", "亾"])
        cmap = johab.getBestCmap() or {}
        self.assertEqual(claimed, ["亾"])
        self.assertEqual(cmap[0x6B62], "hz.u6B62")
        self.assertEqual(cmap[0x4EBE], "jcz.L.u4EBE")
        again = claim_letter_scalars(johab, ["止", "亾"])
        self.assertEqual(again, [])

    def test_specials_span_stays_unmapped(self) -> None:
        johab = _face(
            1000,
            {".notdef": _empty(), "space": _empty()},
            {0x20: "space"},
            {".notdef": 0, "space": 1000},
        )
        donor = _face(
            1000,
            {".notdef": _empty(), "uniSpecial": _square(1000), "uni6F22": _square(1000)},
            {0x10F200: "uniSpecial", 0x6F22: "uni6F22"},
            {".notdef": 0, "uniSpecial": 1000, "uni6F22": 1000},
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "donor.ttf"
            donor.save(str(path))
            report = merge_host(johab, path, label="specials")
        self.assertFalse(report["skipped"])
        cmap = johab.getBestCmap() or {}
        self.assertNotIn(0x10F200, cmap)
        self.assertEqual(cmap[0x6F22], "hz.u6F22")

    def test_coverage_bits_follow_the_merge(self) -> None:
        font = _face(
            1000,
            {".notdef": _empty(), "space": _empty(), "jcz.sem.4EBB.s-left": _square(1000)},
            {0x20: "space", 0x4EBB: "jcz.sem.4EBB.s-left"},
            {".notdef": 0, "space": 1000, "jcz.sem.4EBB.s-left": 1000},
        )
        os2 = font["OS/2"]
        apply_coverage_bits(os2, font, embedded=False)
        self.assertEqual(os2.ulUnicodeRange2 & CJK_RANGE_MASK, 0)
        apply_coverage_bits(os2, font, embedded=True)
        self.assertEqual(os2.ulUnicodeRange2 & CJK_RANGE_MASK, CJK_RANGE_MASK)


if __name__ == "__main__":
    unittest.main()
