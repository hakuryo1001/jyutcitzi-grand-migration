"""Reachable thicknesses, no alias copies, shared wrap tones."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.gen_variants import reachable_thickness_map, variants_for_inventory  # noqa: E402

BASE = "source-han-sans-regular"


def test_unreachable_thickness_not_emitted() -> None:
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    present, _ = reachable_thickness_map(sl)
    assert ("s-top-left-cover", "thick") not in present
    assert ("s-top-right-cover", "medium") not in present
    glyphs = variants_for_inventory(sl, base=BASE)
    bad = [
        g
        for g in glyphs
        if g.get("wrap") == "s-top-left-cover" and g.get("thickness") == "thick"
    ]
    assert not bad


def test_missing_outline_dropped() -> None:
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    present, dropped = reachable_thickness_map(sl, atom_ok=lambda ch: ch != "𰃦")
    assert ("s-cap", "medium", "𰃦") in dropped
    assert ("s-cap", "medium") not in present


def test_no_uni_alias_rows() -> None:
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    glyphs = variants_for_inventory(sl, base=BASE)
    aliases = [
        g
        for g in glyphs
        if g.get("alias_of") or str(g.get("name", "")).startswith("uni")
    ]
    assert not aliases


def test_wrap_tones_shared() -> None:
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    glyphs = variants_for_inventory(sl, base=BASE)
    tones = [g for g in glyphs if g.get("template") == "T"]
    names = {g["name"] for g in tones}
    wraps = {n for n in names if n.endswith(".T.mk.wrap")}
    fulls = {n for n in names if n.endswith(".T.mk.full")}
    assert wraps and fulls
    assert len(wraps) == len(fulls)


if __name__ == "__main__":
    test_unreachable_thickness_not_emitted()
    test_missing_outline_dropped()
    test_no_uni_alias_rows()
    test_wrap_tones_shared()
    print("ok")
