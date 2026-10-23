"""Lab budget counts match the build, and sharing a region drops that region's glyphs."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.gen_variants import variants_for_inventory  # noqa: E402
from build.geometry_docs import load_rules_layout  # noqa: E402
from lab.budget_count import budget_payload, count_inventory  # noqa: E402

BASE = "source-han-sans-regular"


def test_repo_count_matches_variants() -> None:
    rules, layout = load_rules_layout(BASE)
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    built = variants_for_inventory(sl, base=BASE)
    n_built = sum(1 for g in built if g.get("kind") != "meta")
    counted = count_inventory(base=BASE, layout=layout, rules=rules)
    assert counted["glyphs"] == n_built, (counted["glyphs"], n_built)


def test_share_region_drops_own_glyphs() -> None:
    rules, layout = load_rules_layout(BASE)
    cap = (layout.get("slots") or {}).get("s-cap") or {}
    inners = cap.get("inners") or {}
    thin = inners.get("thin") or {}
    thick = inners.get("thick") or {}
    if not isinstance(thin, dict) or not isinstance(thick, dict):
        raise AssertionError("s-cap thin/thick inners missing")
    if "D-TB" not in thin or "D-TB" not in thick:
        raise AssertionError("s-cap D-TB region missing")
    if list(thin["D-TB"]) == list(thick["D-TB"]):
        raise AssertionError("s-cap thin D-TB already equals thick")
    before = budget_payload(
        base=BASE,
        scratch_layout=layout,
        scratch_rules=rules,
        repo_layout=layout,
        repo_rules=rules,
        etag="before",
        selected={"wrap": "s-cap", "thickness": "thin", "structure": "D-TB"},
    )
    own = before["region"]["own_glyphs"]
    assert own > 0, before["region"]
    scratch_l = deepcopy(layout)
    scratch_l["slots"]["s-cap"]["inners"]["thin"]["D-TB"] = list(thick["D-TB"])
    after = budget_payload(
        base=BASE,
        scratch_layout=scratch_l,
        scratch_rules=rules,
        repo_layout=layout,
        repo_rules=rules,
        etag="after",
        selected={"wrap": "s-cap", "thickness": "thin", "structure": "D-TB"},
    )
    dropped = before["scratch_glyphs"] - after["scratch_glyphs"]
    assert dropped == own, (dropped, own, after["region"])


if __name__ == "__main__":
    test_repo_count_matches_variants()
    test_share_region_drops_own_glyphs()
    print("ok")
