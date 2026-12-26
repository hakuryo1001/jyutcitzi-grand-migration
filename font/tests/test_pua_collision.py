#!/usr/bin/env python3
"""Private-use collision ranges. Font scans stay in the viewer command."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from tools.pua_collision import (  # noqa: E402
    GOETSU_BAND_END,
    GOETSU_BAND_START,
    blocks,
    bucket,
    build_payload,
    summarise,
)


class PuaCollisionTest(unittest.TestCase):
    def test_band_is_the_goetsu_span(self):
        self.assertEqual(GOETSU_BAND_END - GOETSU_BAND_START + 1, 1317)
        self.assertEqual(bucket(0xF020), "bmp_f000_f020")
        self.assertEqual(bucket(0xF021), "goetsu_band")
        self.assertEqual(bucket(0xF545), "goetsu_band")
        self.assertEqual(bucket(0xF546), "bmp_f546_f8ff")
        self.assertEqual(bucket(0xF0000), "legacy_spua_a")
        self.assertEqual(bucket(0xF732A), "legacy_spua_a")
        self.assertEqual(bucket(0xF732B), "spua_a_mirrors")
        self.assertEqual(bucket(0x10B000), "seats")
        self.assertEqual(bucket(0x10F000), "letters")
        self.assertEqual(bucket(0x10F100), "controls")
        self.assertEqual(bucket(0x10F200), "specials")
        self.assertEqual(bucket(0x10F3FF), "specials")
        self.assertEqual(bucket(0x10F400), "spua_b_other")

    def test_blocks_merge_runs(self):
        self.assertEqual(blocks([1, 2, 3, 5, 8, 9]), [[1, 3], [5, 5], [8, 9]])
        self.assertEqual(blocks([]), [])

    def test_summarise_overlap_is_the_shared_set(self):
        goetsu = {0xF021, 0xF022, 0xF030}
        clear = summarise({0x10F000, 0x10F001}, goetsu)
        self.assertEqual(clear["overlap"], 0)
        self.assertEqual(clear["bmp_pua"], 0)
        self.assertEqual(clear["legacy_spua_a"], 0)

        hit = summarise({0xF021, 0x10F000, 0xF0000}, goetsu)
        self.assertEqual(hit["overlap"], 1)
        self.assertEqual(hit["bmp_pua"], 1)
        self.assertEqual(hit["legacy_spua_a"], 1)
        self.assertEqual(hit["band"], 1)

    def test_missing_faces_stay_out_of_the_payload(self):
        payload, fonts = build_payload(
            None,
            [("sans", "Johab Sans", "Sans", Path("/no/such/face.ttf"))],
            None,
        )
        self.assertFalse(payload["goetsu"]["present"])
        self.assertFalse(payload["faces"][0]["present"])
        self.assertEqual(payload["faces"][0]["overlap"], 0)
        self.assertFalse(payload["host"]["present"])
        self.assertEqual(fonts, {})


if __name__ == "__main__":
    unittest.main()
