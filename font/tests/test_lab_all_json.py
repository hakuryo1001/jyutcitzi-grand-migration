"""Lab inventory and scene membership follow data/semanophores/all.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from jczspec.semanophores import (  # noqa: E402
    default_slot_for,
    load_classified_inventory,
    pair_allowed,
)
from lab.inventory_api import lab_inventory  # noqa: E402
from lab.slice_manifest import parse_sample_token  # noqa: E402


def test_loader_matches_all_json_classified() -> None:
    raw = json.loads(
        (REPO / "data" / "semanophores" / "all.json").read_text(encoding="utf-8")
    )
    inv = load_classified_inventory()
    expected_slots: list[str] = []
    for groups in raw["classified"].values():
        expected_slots.extend(groups.keys())
    assert [s["slot"] for s in inv["slots"]] == expected_slots

    for idc, groups in raw["classified"].items():
        for slot, radicals in groups.items():
            # in-slot dedupe, order preserved
            seen: list[str] = []
            for r in radicals:
                ch = r.strip()
                if len(ch) == 1 and ch not in seen:
                    seen.append(ch)
            assert inv["radicals_by_slot"][slot] == seen, f"{idc}/{slot}"
            for ch in seen:
                assert pair_allowed(ch, slot)

    assert inv["unclassified"] == list(raw.get("unclassified") or [])


def test_lab_inventory_equals_classified() -> None:
    classified = load_classified_inventory()
    inv = lab_inventory()
    wrap_ids = [w["id"] for w in inv["wraps"]]
    assert wrap_ids[0] == "full"
    assert wrap_ids[1:] == [s["slot"] for s in classified["slots"]]
    # No legacy cup / left-parentheses slots
    assert "s-cup" not in wrap_ids
    assert "s-left-parentheses" not in wrap_ids

    by = inv["semanophores_by_wrap"]
    for slot, rads in classified["radicals_by_slot"].items():
        chars = [r["char"] for r in by.get(slot) or []]
        assert chars == rads
        # no 80-cap: full classified list
        assert len(chars) == len(rads)

    assert inv.get("unclassified") == classified["unclassified"]


def test_pair_allowed_rejects_wrong_slot() -> None:
    assert pair_allowed("亻", "s-left")
    assert not pair_allowed("亻", "s-top")
    assert not pair_allowed("凵", "s-cup")  # no longer classified
    assert default_slot_for("亻") == "s-left"
    assert default_slot_for("艹") == "s-top"


def test_parse_sample_token_resolves_classified_slot() -> None:
    roman, wrap, sem = parse_sample_token("maa1+女")
    assert roman == "maa1"
    assert sem == "女"
    assert wrap == default_slot_for("女")
    assert wrap == "s-left"

    roman, wrap, sem = parse_sample_token("maa1+s-top:艹")
    assert (roman, wrap, sem) == ("maa1", "s-top", "艹")
    assert pair_allowed(sem, wrap)

    roman, wrap, sem = parse_sample_token("maa1+s-cup:凵")
    assert (roman, wrap, sem) == ("maa1", "s-cup", "凵")
    assert not pair_allowed(sem, wrap)


def test_build_scene_rejects_illegal_pair() -> None:
    from lab.scene import build_scene

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = doc.get("layout") or {}

    ok = build_scene(
        "baa1",
        rules=rules,
        layout=layout,
        wrap="s-left",
        sem="亻",
        siblings=0,
    )
    assert ok.get("ok"), ok.get("error")

    bad = build_scene(
        "baa1",
        rules=rules,
        layout=layout,
        wrap="s-top",
        sem="亻",
        siblings=0,
    )
    assert not bad.get("ok")
    assert "illegal semanophore pair" in (bad.get("error") or "")


if __name__ == "__main__":
    test_loader_matches_all_json_classified()
    test_lab_inventory_equals_classified()
    test_pair_allowed_rejects_wrong_slot()
    test_parse_sample_token_resolves_classified_slot()
    test_build_scene_rejects_illegal_pair()
    print("ok")
