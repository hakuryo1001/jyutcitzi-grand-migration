#!/usr/bin/env python3
"""Mode write guard: each lab mode may touch only its own store."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from lab import server as lab_server  # noqa: E402


class TestModeWriteGuard(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="jcz_lab_modes_"))
        self._old_scratch = lab_server.SCRATCH
        lab_server.SCRATCH = self.tmp
        self.base = "source-han-sans-regular"
        # Seed scratch from repo
        lab_server.ensure_scratch(self.base)

    def tearDown(self) -> None:
        lab_server.SCRATCH = self._old_scratch
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _layout_hash(self) -> str:
        return lab_server.designed_scratch_path(self.base).read_bytes().hex()

    def _glyph_hash(self) -> str:
        return lab_server.glyphs_scratch_path(self.base).read_bytes().hex()

    def test_derive_layout_from_slot_key(self) -> None:
        self.assertEqual(
            lab_server.derive_target_store("/api/set", {"key": "D-LR.on", "box": [0, 0, 0.5, 1]}),
            "layout",
        )
        self.assertEqual(
            lab_server.derive_target_store(
                "/api/set", {"key": "D-LR.on@糸", "box": [0, 0, 0.4, 1]}
            ),
            "layout",
        )

    def test_derive_glyph_from_design_box(self) -> None:
        self.assertEqual(
            lab_server.derive_target_store(
                "/api/glyphs/set", {"atom": "糸", "design_box": [1, 2, 3, 4]}
            ),
            "glyph",
        )

    def test_design_grid_forbidden(self) -> None:
        self.assertEqual(
            lab_server.derive_target_store(
                "/api/glyphs", {"design_grid": {"font": [0, 0, 1, 1]}}
            ),
            "forbidden",
        )
        err = lab_server.write_store("glyph", "/api/glyphs", {"design_grid": {}})
        self.assertIsNotNone(err)
        self.assertEqual(err["error"], "forbidden")

    def test_mode_mismatch_rejected(self) -> None:
        err = lab_server.write_store(
            "glyph", "/api/set", {"key": "D-LR.on", "box": [0, 0, 0.5, 1]}
        )
        self.assertIsNotNone(err)
        self.assertEqual(err["error"], "mode/store mismatch")
        err2 = lab_server.write_store(
            "layout",
            "/api/glyphs/set",
            {"atom": "糸", "design_box": [1, 2, 3, 4]},
        )
        self.assertIsNotNone(err2)
        self.assertEqual(err2["error"], "mode/store mismatch")

    def test_scripted_layout_session_touches_only_layout(self) -> None:
        g0 = self._glyph_hash()
        rules, layout = lab_server.load_scratch_rules_layout(self.base)
        from lab.families import set_key

        set_key(rules, layout, "D-LR.on", [0.05, 0.0, 0.4, 1.0])
        result = lab_server.save_scratch(self.base, rules, layout)
        self.assertTrue(result["ok"])
        self.assertEqual(self._glyph_hash(), g0)

    def test_scripted_glyph_session_touches_only_glyphs(self) -> None:
        l0 = self._layout_hash()
        doc = lab_server.load_scratch_glyphs(self.base)
        atoms = doc.setdefault("atoms", {})
        atoms["糸"] = {"design_box": [100.0, 100.0, 900.0, 800.0], "ink_at_set": [100, 100, 900, 800]}
        result = lab_server.save_glyphs_scratch(self.base, doc)
        self.assertTrue(result["ok"])
        self.assertEqual(self._layout_hash(), l0)
        saved = lab_server.load_scratch_glyphs(self.base)
        self.assertEqual(saved["atoms"]["糸"]["design_box"], [100.0, 100.0, 900.0, 800.0])

    def test_glyph_save_preserves_design_grid(self) -> None:
        before = lab_server.load_scratch_glyphs(self.base)["design_grid"]
        doc = lab_server.load_scratch_glyphs(self.base)
        doc["design_grid"] = {"version": 99, "font": [0, 0, 1, 1], "font_fb": [0, 0, 1, 1]}
        doc.setdefault("atoms", {})["丁"] = {"design_box": [10, 10, 20, 20]}
        lab_server.save_glyphs_scratch(self.base, doc)
        after = lab_server.load_scratch_glyphs(self.base)
        self.assertEqual(after["design_grid"], before)
        self.assertIn("丁", after["atoms"])

    def test_family_override_does_not_clobber_face_box(self) -> None:
        l0 = self._layout_hash()
        doc = lab_server.load_scratch_glyphs(self.base)
        atoms = doc.setdefault("atoms", {})
        atoms["丩"] = {
            "design_box": [0.0, 0.0, 1000.0, 1000.0],
            "families": {
                "classical": {
                    "design_box": [200.0, 40.0, 400.0, 960.0],
                    "ink_at_set": [200.0, 40.0, 400.0, 960.0],
                }
            },
        }
        result = lab_server.save_glyphs_scratch(self.base, doc)
        self.assertTrue(result["ok"])
        self.assertEqual(self._layout_hash(), l0)
        saved = lab_server.load_scratch_glyphs(self.base)
        entry = saved["atoms"]["丩"]
        self.assertEqual(entry["design_box"], [0.0, 0.0, 1000.0, 1000.0])
        self.assertEqual(
            entry["families"]["classical"]["design_box"],
            [200.0, 40.0, 400.0, 960.0],
        )

    def test_toggle_modes_no_edits_no_diff(self) -> None:
        # Loading both stores and re-saving unchanged content must be a no-op.
        l0 = self._layout_hash()
        g0 = self._glyph_hash()
        rules, layout = lab_server.load_scratch_rules_layout(self.base)
        lab_server.save_scratch(self.base, rules, layout)
        doc = lab_server.load_scratch_glyphs(self.base)
        lab_server.save_glyphs_scratch(self.base, doc)
        self.assertEqual(self._layout_hash(), l0)
        self.assertEqual(self._glyph_hash(), g0)


if __name__ == "__main__":
    unittest.main()
