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
    """Copying s-cap thin onto thick (same hole) drops the thin-U exclusive glyphs."""
    rules, layout = load_rules_layout(BASE)
    cap = (layout.get("slots") or {}).get("s-cap") or {}
    inners = cap.get("inners") or {}
    thin = inners.get("thin")
    thick = inners.get("thick")
    if not (isinstance(thin, list) and isinstance(thick, list)):
        raise AssertionError("s-cap thin/thick should be flat boxes")
    if list(thin) == list(thick):
        raise AssertionError("s-cap thin already equals thick")
    before = budget_payload(
        base=BASE,
        scratch_layout=layout,
        scratch_rules=rules,
        repo_layout=layout,
        repo_rules=rules,
        etag="before-share",
        selected={"wrap": "s-cap", "thickness": "thin", "structure": "U"},
    )
    own = before["region"]["own_glyphs"]
    assert own > 0, before["region"]
    scratch_l = deepcopy(layout)
    scratch_l["slots"]["s-cap"]["inners"]["thin"] = list(thick)
    after = budget_payload(
        base=BASE,
        scratch_layout=scratch_l,
        scratch_rules=rules,
        repo_layout=layout,
        repo_rules=rules,
        etag="after-share",
        selected={"wrap": "s-cap", "thickness": "thin", "structure": "U"},
    )
    dropped = before["scratch_glyphs"] - after["scratch_glyphs"]
    assert dropped > 0, (dropped, before["scratch_glyphs"], after["scratch_glyphs"])
    assert after["region"]["own_glyphs"] == 0, after["region"]
    assert dropped >= own, (dropped, own)


if __name__ == "__main__":
    test_repo_count_matches_variants()
    test_share_region_drops_own_glyphs()
    print("ok")
