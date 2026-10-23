#!/usr/bin/env python3
"""Family-scoped design_box: resolve chain, identity, family ids."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from unittest.mock import patch

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.box_registry import BoxRegistry
from build.design_box import resolve_design_box
from build.gen_variants import family_id_for, source_frame_key, variants_for_inventory
from build.geometry_docs import atom_design_box, design_box_scope, load_designed_doc
from lab.scene import build_scene

BASE = "source-han-sans-regular"
GRID = (80.0, 80.0, 920.0, 920.0)
FACE = (100.0, 100.0, 900.0, 900.0)
CLASSICAL = (200.0, 40.0, 400.0, 960.0)

DOC = {
    "design_grid": {
        "version": 1,
        "font": list(GRID),
        "font_fb": list(GRID),
        "reason": "test",
    },
    "atoms": {
        "丩": {
            "design_box": list(FACE),
            "families": {
                "classical": {"design_box": list(CLASSICAL)},
            },
        }
    },
}

_SRC_RE = re.compile(r"\.s\d{4}")


def test_family_id_for_templates() -> None:
    assert family_id_for("D-LR", "on") == "classical"
    assert family_id_for("D-TB", "nu") == "classical"
    assert family_id_for("RA", "on") == "RA"
    assert family_id_for("U", "lt") == "U"
    assert family_id_for("NC", "c2n0") == "NC.c2"
    assert family_id_for("CO", "h2l0") == "CO.h2"
    assert family_id_for("CC", "o2c3on0") == "CC.o2c3"
    assert family_id_for("LIN", "mk") is None
    assert family_id_for("T", "mk") is None


def test_resolve_chain() -> None:
    assert atom_design_box(BASE, "丩", family="classical", doc=DOC) == CLASSICAL
    assert atom_design_box(BASE, "丩", family="RA", doc=DOC) == FACE
    assert atom_design_box(BASE, "丩", family=None, doc=DOC) == FACE
    assert resolve_design_box(BASE, "丩", family="classical", doc=DOC) == CLASSICAL
    assert resolve_design_box(BASE, "丩", family="RA", doc=DOC) == FACE
    assert resolve_design_box(BASE, "无此字", family="classical", doc=DOC) == GRID
    assert design_box_scope(BASE, "丩", family="classical", doc=DOC) == "family"
    assert design_box_scope(BASE, "丩", family="RA", doc=DOC) == "face"
    assert design_box_scope(BASE, "无此字", family="classical", doc=DOC) == "grid"


def test_registry_splits_only_when_frames_differ() -> None:
    reg = BoxRegistry()
    box = (0.0, 0.0, 0.5, 1.0)
    same = reg.physical_name("丩", box)
    again = reg.physical_name("丩", box)
    split = reg.physical_name("丩", box, src_box=CLASSICAL)
    other_fam_same_place = reg.physical_name("丩", box, src_box=FACE)
    assert same == again
    assert not _SRC_RE.search(same)
    assert same != split
    assert _SRC_RE.search(split)
    assert split != other_fam_same_place


def test_source_frame_key_when_override_differs() -> None:
    with patch("build.geometry_docs.load_glyphs_doc", return_value=DOC):
        with patch(
            "build.geometry_docs.design_grid_for",
            return_value={"font": GRID, "font_fb": GRID, "version": 1, "reason": ""},
        ):
            assert source_frame_key(BASE, "丩", "classical") == CLASSICAL
            assert source_frame_key(BASE, "丩", "RA") is None
            assert source_frame_key(BASE, "丩", None) is None


def test_no_override_names_have_no_src_suffix() -> None:
    man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    sl = {
        "consonants": ["丩", "并"],
        "finals": ["乍"],
        "semanophores": [],
        "wrap_classes": ["full"],
        "templates": ["D-LR", "D-TB", "RA", "CC", "U"],
        "tones": [],
        "unary_mark": man.get("unary_mark"),
    }
    rows = variants_for_inventory(sl, base=BASE)
    names = [r["name"] for r in rows]
    src = [n for n in names if _SRC_RE.search(n)]
    assert not src, src[:8]
    for r in rows:
        if r.get("kind") == "variant" and r.get("template") in ("D-LR", "D-TB"):
            assert r.get("family") == "classical"


def test_override_splits_classical_not_ra() -> None:
    man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    sl = {
        "consonants": ["丩"],
        "finals": ["乍"],
        "semanophores": [],
        "wrap_classes": ["full"],
        "templates": ["D-LR", "RA"],
        "tones": [],
        "unary_mark": man.get("unary_mark"),
    }
    with patch("build.geometry_docs.load_glyphs_doc", return_value=DOC):
        with patch(
            "build.geometry_docs.design_grid_for",
            return_value={"font": GRID, "font_fb": GRID, "version": 1, "reason": ""},
        ):
            rows = variants_for_inventory(sl, base=BASE)
    class_names = [
        r["name"]
        for r in rows
        if r.get("atom") == "丩" and r.get("family") == "classical"
    ]
    ra_names = [
        r["name"] for r in rows if r.get("atom") == "丩" and r.get("family") == "RA"
    ]
    assert class_names
    assert all(_SRC_RE.search(n) for n in class_names)
    assert ra_names
    assert not any(_SRC_RE.search(n) for n in ra_names)


SVG_GRID = (11.0, 16.0, 997.0, 987.0)
SVG_INK = (64.0, 41.0, 486.0, 959.0)


def test_svg_grid_when_declared() -> None:
    doc = {
        "design_grid": {
            "version": 1,
            "font": list(GRID),
            "font_fb": list(GRID),
            "svg": list(SVG_GRID),
            "reason": "test",
        },
        "atoms": {},
    }
    assert resolve_design_box(
        BASE, "忄", source="svg", svg_ink=SVG_INK, doc=doc
    ) == SVG_GRID


def test_svg_ink_when_grid_svg_absent() -> None:
    assert resolve_design_box(
        BASE, "忄", source="svg", svg_ink=SVG_INK, doc=DOC
    ) == SVG_INK


def test_explicit_box_beats_svg_grid() -> None:
    doc = {
        "design_grid": {
            "version": 1,
            "font": list(GRID),
            "font_fb": list(GRID),
            "svg": list(SVG_GRID),
            "reason": "test",
        },
        "atoms": {"忄": {"design_box": list(FACE)}},
    }
    assert resolve_design_box(
        BASE, "忄", source="svg", svg_ink=SVG_INK, doc=doc
    ) == FACE


def test_scene_classical_uses_family_box() -> None:
    rules = load_designed_doc(BASE)
    layout = rules.get("layout") or {}
    sc = build_scene(
        None,
        base=BASE,
        rules=rules,
        layout=layout,
        wrap="full",
        siblings=0,
        onset=["丩"],
        nucleus="乍",
        glyphs=DOC,
    )
    assert sc.get("ok"), sc
    letters = [c for c in sc["components"] if c.get("atom") == "丩" and c.get("kind") == "slot"]
    assert letters
    assert letters[0]["family"] == "classical"
    assert letters[0]["design_box"] == list(CLASSICAL)
    assert letters[0]["design_box_scope"] == "family"

    ra = build_scene(
        None,
        base=BASE,
        rules=rules,
        layout=layout,
        wrap="full",
        siblings=0,
        onset=["丩"],
        nucleus="乍",
        coda=["介"],
        glyphs=DOC,
    )
    assert ra.get("ok"), ra
    ra_letters = [c for c in ra["components"] if c.get("atom") == "丩" and c.get("kind") == "slot"]
    assert ra_letters
    assert ra_letters[0]["family"] == "RA"
    assert ra_letters[0]["design_box"] == list(FACE)
    assert ra_letters[0]["design_box_scope"] == "face"


def main() -> int:
    fails = 0
    for fn in (
        test_family_id_for_templates,
        test_resolve_chain,
        test_registry_splits_only_when_frames_differ,
        test_source_frame_key_when_override_differs,
        test_no_override_names_have_no_src_suffix,
        test_override_splits_classical_not_ra,
        test_svg_grid_when_declared,
        test_svg_ink_when_grid_svg_absent,
        test_explicit_box_beats_svg_grid,
        test_scene_classical_uses_family_box,
    ):
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
            fails += 1
    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
