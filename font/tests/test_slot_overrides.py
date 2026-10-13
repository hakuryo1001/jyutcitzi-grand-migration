"""Template slot overrides in rules.json must change gen_variants boxes."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.gen_variants import resolve_slot_box, variants_for_inventory  # noqa: E402


def test_resolve_slot_box_override() -> None:
    default = (0.0, 0.0, 0.5, 1.0)
    cfgs = {"D-LR": {"slots": {"on": [0.1, 0.0, 0.4, 1.0]}}}
    assert resolve_slot_box("D-LR", "on", default, cfgs) == (0.1, 0.0, 0.4, 1.0)
    assert resolve_slot_box("D-LR", "nu", default, cfgs) == default


def test_resolve_u_mark_letter() -> None:
    default = (0.0, 0.0, 1.0, 0.3)
    cfgs = {"U": {"mark": [0.0, 0.0, 1.0, 0.25], "letter": [0.0, 0.25, 1.0, 0.75]}}
    assert resolve_slot_box("U", "mk", default, cfgs) == (0.0, 0.0, 1.0, 0.25)
    assert resolve_slot_box("U", "lt", (0, 0.3, 1, 0.7), cfgs) == (0.0, 0.25, 1.0, 0.75)


def test_variants_honor_d_lr_on_override() -> None:
    """When templates.D-LR.slots.on is set, emitted boxes use it."""
    with mock.patch(
        "build.gen_variants.load_template_slot_overrides",
        return_value={"D-LR": {"slots": {"on": [0.05, 0.0, 0.4, 1.0]}}},
    ):
        sl = {
            "consonants": ["并"],  # lr → D-LR
            "finals": ["乍"],
            "semanophores": [],
            "templates": ["D-LR", "D-TB"],
            "wrap_classes": ["full"],
            "unary_mark": "⺍",
        }
        glyphs = variants_for_inventory(sl, base="source-han-sans-regular")
    ons = [
        g
        for g in glyphs
        if g.get("kind") == "variant"
        and g.get("template") == "D-LR"
        and g.get("slot") == "on"
        and g.get("wrap") == "full"
        and not g.get("tone_fit")
    ]
    assert ons, "expected D-LR/on variants"
    for g in ons:
        assert g["box"] == [0.05, 0.0, 0.4, 1.0], g


def test_absent_override_keeps_equal_split() -> None:
    default = (0.5, 0.0, 0.5, 1.0)
    assert resolve_slot_box("D-LR", "nu", default, {"D-LR": {"slots": {}}}) == default


def test_atom_override_beats_slot() -> None:
    default = (0.0, 0.0, 0.5, 1.0)
    cfgs = {
        "CC": {
            "slots": {"o2c3on0": [0.1, 0.0, 0.3, 0.5]},
            "atoms": {"o2c3on0": {"厶": [0.05, 0.0, 0.25, 0.4]}},
        }
    }
    assert resolve_slot_box("CC", "o2c3on0", default, cfgs, atom="厶") == (
        0.05,
        0.0,
        0.25,
        0.4,
    )
    assert resolve_slot_box("CC", "o2c3on0", default, cfgs, atom="比") == (
        0.1,
        0.0,
        0.3,
        0.5,
    )
    assert resolve_slot_box("CC", "o2c3on0", default, cfgs) == (0.1, 0.0, 0.3, 0.5)


def test_absent_atom_falls_through() -> None:
    default = (0.0, 0.0, 1.0, 1.0)
    cfgs = {"D-LR": {"slots": {"on": [0.2, 0.0, 0.3, 1.0]}}}
    assert resolve_slot_box("D-LR", "on", default, cfgs, atom="并") == (
        0.2,
        0.0,
        0.3,
        1.0,
    )


if __name__ == "__main__":
    test_resolve_slot_box_override()
    test_resolve_u_mark_letter()
    test_variants_honor_d_lr_on_override()
    test_absent_override_keeps_equal_split()
    test_atom_override_beats_slot()
    test_absent_atom_falls_through()
    print("ok")
