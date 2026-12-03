#!/usr/bin/env python3
"""Stage 1B specimen-set contract and affine sidecar parity."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.fit import fit_transform
from build.fit_compare import (
    FACES,
    GOOD_QUOTA,
    SPECIMEN_SET,
    TRIALS,
    apply_trial,
    manifest_for,
    run_dir,
)


class TestSpecimenSet(unittest.TestCase):
    def test_ids_and_quotas_documented(self) -> None:
        self.assertEqual(SPECIMEN_SET, "stage1b-v1")
        self.assertEqual(
            tuple(TRIALS),
            ("legacy", "ink-stretch", "proportional", "adaptive-1.1", "adaptive-1.2", "adaptive-1.4"),
        )
        self.assertEqual(set(FACES), set(GOOD_QUOTA))
        self.assertGreaterEqual(GOOD_QUOTA["source-han-serif-regular"], 6)

    def test_manifest_is_versioned(self) -> None:
        man = manifest_for("source-han-serif-regular", "proportional")
        self.assertEqual(man["placement_engine"], "v2")
        self.assertEqual(man["optical_schema"], 1)
        self.assertEqual(man["specimen_set"], SPECIMEN_SET)
        self.assertEqual(man["fit_policy"], "proportional")
        self.assertEqual(man["policy_definition"]["max_anisotropy"], 1.0)
        self.assertIn("source_revision", man)
        self.assertIn("quota", man)


class TestApplyTrial(unittest.TestCase):
    def test_new_path_matches_fit_transform(self) -> None:
        spec = {
            "id": "t",
            "face": "source-han-serif-regular",
            "atom": "夫",
            "category": "known_failure",
            "structural_context": "test",
            "family": "classical",
            "template": "D-LR",
            "slot": "on",
            "roman": "faa",
            "source_ink": [42.0, -79.0, 964.0, 835.0],
            "target": [20.0, 40.0, 400.0, 860.0],
            "path_d": "",
            "legacy_override": {"present": True, "scope": "face", "family": "classical"},
            "note": "",
            "renderer": "phonetic",
            "decision": "",
        }
        applied = apply_trial(spec, "proportional")
        self.assertEqual(applied["renderer"], "new")
        self.assertEqual(applied["decision"], "")
        expected = fit_transform(tuple(spec["source_ink"]), tuple(spec["target"]), "proportional")
        for u, v in zip(applied["transform"], expected):
            self.assertAlmostEqual(float(u), v, places=9)

    def test_legacy_does_not_call_fit_on_design_box(self) -> None:
        spec = {
            "id": "t",
            "face": "source-han-serif-regular",
            "atom": "夫",
            "category": "known_failure",
            "structural_context": "test",
            "family": "classical",
            "template": "D-LR",
            "slot": "on",
            "roman": "faa",
            "source_ink": [42.0, -79.0, 964.0, 835.0],
            "target": [20.0, 40.0, 400.0, 860.0],
            "path_d": "",
            "legacy_override": {"present": True, "scope": "face", "family": "classical"},
            "note": "",
            "renderer": "phonetic",
            "decision": "",
        }
        applied = apply_trial(spec, "legacy")
        self.assertEqual(applied["renderer"], "legacy")
        self.assertEqual(applied["policy"], "legacy-stretch")
        self.assertNotEqual(applied["transform"][0], fit_transform(tuple(spec["source_ink"]), tuple(spec["target"]), "stretch")[0])


class TestGeneratedSidecar(unittest.TestCase):
    def test_sidecar_affine_if_present(self) -> None:
        dest = run_dir()
        path = dest / "source-han-serif-regular" / "proportional.specimens.json"
        if not path.exists():
            self.skipTest("fit-compare sheets not generated yet")
        rows = json.loads(path.read_text(encoding="utf-8"))
        cats = {r["category"] for r in rows}
        self.assertTrue({"known_failure", "representative", "currently_good", "special"} <= cats)
        for r in rows:
            if r.get("renderer") != "new":
                continue
            src, tgt = r["source_ink"], r["target"]
            expected = fit_transform(tuple(src), tuple(tgt), r["policy"])
            for u, v in zip(r["transform"], expected):
                self.assertAlmostEqual(float(u), v, places=9, msg=r["id"])
            self.assertEqual(r["decision"], "")
            self.assertEqual(r["placement_engine"], "v2")


if __name__ == "__main__":
    unittest.main()
