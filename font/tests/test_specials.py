#!/usr/bin/env python3
"""Specials cmap, ordinary hanzi, extra tones, and goetsu clearance."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from jczspec.encoding import specials_range  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from jczspec import parse_syllable  # noqa: E402
from jczspec.wrap_encode import encode_semanophore  # noqa: E402

FACES = [
    PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf",
    PKG / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf",
    PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
    PKG / "dist" / "babelstone-han" / "JyutcitziJohabBabelstone-Regular.ttf",
]
HOST_BASELINE = {
    "JyutcitziJohabSans-Regular.ttf": {
        0x87F9: "hz.u87F9",
        0x8766: "hz.u8766",
        0x5572: "hz.u5572",
        0x8C78: "hz.u2F98",
        0x9F99: "hz.u2EF0",
        0x9F8D: "hz.u2FD3",
    },
    "JyutcitziJohabSerif-Regular.ttf": {
        0x87F9: "hz.u87F9",
        0x8766: "hz.u8766",
        0x5572: None,
        0x8C78: "hz.u2F98",
        0x9F99: "hz.u2EF0",
        0x9F8D: "hz.u2FD3",
    },
    "JyutcitziJohabPmingliu-Regular.ttf": {
        0x87F9: "hz.u87F9",
        0x8766: "hz.u8766",
        0x5572: "hz.u5572",
        0x8C78: "hz.u8C78",
        0x9F99: "hz.u9F99",
        0x9F8D: "hz.u9F8D",
    },
    "JyutcitziJohabBabelstone-Regular.ttf": {
        0x87F9: None,
        0x8766: None,
        0x5572: None,
        0x8C78: None,
        0x9F99: None,
        0x9F8D: None,
    },
}
GOETSU = Path("/Users/bon/Documents/goetsuese/goetsu-siauzy-mapping/goetsu-siauzy.ttf")


def _cmap(path: Path) -> dict[int, str]:
    return TTFont(str(path)).getBestCmap() or {}


class SpecialsFontTest(unittest.TestCase):
    def test_assigned_specials_and_host_hanzi(self):
        lo, hi = specials_range()
        assigned = {0x10F200, 0x10F201, 0x10F202, 0x10F203}
        for path in FACES:
            if not path.exists():
                self.skipTest(f"missing {path}")
            cmap = _cmap(path)
            mapped = {cp for cp in cmap if lo <= cp <= hi}
            self.assertEqual(mapped, set(), path.name)
            for cp in assigned:
                self.assertNotIn(cp, cmap, path.name)
            baseline = HOST_BASELINE[path.name]
            for cp, name in baseline.items():
                self.assertEqual(cmap.get(cp), name, f"{path.name} U+{cp:04X}")
            self.assertIn(0x0302, cmap, path.name)
            self.assertIn(0x030C, cmap, path.name)
            self.assertFalse(cmap[0x0302].startswith("hz."), path.name)
            self.assertFalse(cmap[0x030C].startswith("hz."), path.name)

    def test_goetsu_does_not_touch_specials(self):
        if not GOETSU.exists():
            self.skipTest("goetsu-siauzy.ttf missing")
        cmap = _cmap(GOETSU)
        lo, hi = specials_range()
        hit = [cp for cp in cmap if lo <= cp <= hi]
        self.assertEqual(hit, [])
        pua = [
            cp
            for cp in cmap
            if 0xE000 <= cp <= 0xF8FF
            or 0xF0000 <= cp <= 0xFFFFD
            or 0x100000 <= cp <= 0x10FFFD
        ]
        self.assertTrue(pua)
        self.assertLessEqual(max(pua), 0xF545)

    def test_extra_tones_shape_unwrapped_and_wrapped(self):
        path = FACES[0]
        if not path.exists():
            self.skipTest(f"missing {path}")
        import uharfbuzz as hb

        plain = parse_syllable("baa", dual=True)[0]
        radical = encode_semanophore("亻", None)
        samples = []
        for mark in ("\u0302", "\u030c"):
            samples.append(to_johab_commit(plain) + mark)
            samples.append(to_johab_commit(plain) + mark + "\u200d" + radical)

        blob = hb.Blob.from_file_path(str(path))
        face = hb.Face(blob)
        font = hb.Font(face)
        order = TTFont(str(path)).getGlyphOrder()
        for text in samples:
            buf = hb.Buffer()
            buf.add_str(text)
            buf.guess_segment_properties()
            hb.shape(font, buf, {})
            names = [order[info.codepoint] for info in buf.glyph_infos]
            advances = [pos.x_advance for pos in buf.glyph_positions]
            self.assertTrue(any(".T.mk." in n or n.startswith("jcz.L.u030") for n in names), names)
            self.assertEqual(sum(1 for a in advances if abs(a - 1000) < 1), 1, names)

        try:
            from tests.shaping.test_geometry import _ct_names
        except Exception:
            return
        for text in samples:
            names, carriers, width = _ct_names(path, text)
            self.assertEqual(carriers, 1, names)
            self.assertAlmostEqual(width, 1000, delta=50)


if __name__ == "__main__":
    unittest.main()
