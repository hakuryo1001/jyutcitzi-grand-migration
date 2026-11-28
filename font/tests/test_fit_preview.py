#!/usr/bin/env python3
"""Stage 1C: /api/fit is a cheap affine batch and does not open fonts."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.fit import fit_transform
from lab.fit_preview import preview_fits


class TestPreviewFits(unittest.TestCase):
    def test_explicit_target_matches_fit_transform(self) -> None:
        payload = preview_fits(
            {
                "policy": "proportional",
                "anchor": ["center", "center"],
                "items": [
                    {
                        "id": "on",
                        "source_ink": [0.0, 0.0, 100.0, 200.0],
                        "target": [0.0, 0.0, 200.0, 200.0],
                    }
                ],
            }
        )
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["placement_engine"], "v2")
        self.assertEqual(payload["policy_origin"], "session trial")
        rec = payload["items"][0]
        expected = fit_transform((0.0, 0.0, 100.0, 200.0), (0.0, 0.0, 200.0, 200.0), "proportional")
        for u, v in zip(rec["transform"], expected):
            self.assertAlmostEqual(float(u), v, places=9)

    def test_cell_plus_frame_uses_compiler_target(self) -> None:
        from build.compile_real import cell_box_to_font

        cell = (0.0, 0.0, 0.5, 1.0)
        frame = (0.0, 0.0, 1000.0, 1000.0)
        ink = (100.0, 100.0, 400.0, 800.0)
        payload = preview_fits(
            {
                "policy": "stretch",
                "cell_frame": list(frame),
                "items": [{"id": "on", "source_ink": list(ink), "cell": list(cell), "tuck": True}],
            }
        )
        self.assertTrue(payload["ok"])
        tgt = cell_box_to_font(cell, frame, tuck=True)
        expected = fit_transform(ink, tgt, "stretch")
        for u, v in zip(payload["items"][0]["transform"], expected):
            self.assertAlmostEqual(float(u), v, places=9)

    def test_rejects_unknown_policy_and_degenerate(self) -> None:
        bad = preview_fits({"policy": "adaptive", "items": []})
        self.assertFalse(bad["ok"])
        deg = preview_fits(
            {
                "policy": "proportional",
                "items": [{"source_ink": [0, 0, 0, 10], "target": [0, 0, 10, 10]}],
            }
        )
        self.assertFalse(deg["ok"])

    def test_does_not_open_fonts(self) -> None:
        with patch("fontTools.ttLib.TTFont") as opened:
            preview_fits(
                {
                    "policy": "proportional",
                    "items": [
                        {
                            "source_ink": [0.0, 0.0, 10.0, 10.0],
                            "target": [0.0, 0.0, 20.0, 20.0],
                        }
                    ],
                }
            )
            opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
