"""Apply merge-by-key and atom/radical geometry keys."""

from __future__ import annotations

import sys
from copy import deepcopy
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from lab.families import (  # noqa: E402
    flatten_geometry_keys,
    get_local,
    merge_geometry,
    set_key,
    delete_key,
)


def test_merge_sets_and_deletes() -> None:
    canon_rules = {"tone": {"fit": [0, 0, 0.8, 1], "box": [0.84, 0, 0.16, 0.3]}, "templates": {}}
    canon_layout = {"slots": {"s-left": {"sem": [0, 0, 0.33, 1], "gap": 0.02}}}
    baseline_rules = deepcopy(canon_rules)
    baseline_layout = deepcopy(canon_layout)
    scratch_rules = deepcopy(canon_rules)
    scratch_layout = deepcopy(canon_layout)
    set_key(scratch_rules, scratch_layout, "CC.o2c3on0", [0.05, 0.0, 0.3, 0.5])
    set_key(scratch_rules, scratch_layout, "CC.o2c3on0@厶", [0.02, 0.0, 0.25, 0.4])
    # delete sem in scratch
    delete_key(scratch_rules, scratch_layout, "layout.slots.s-left.sem")

    new_r, new_l, diff = merge_geometry(
        canon_rules,
        canon_layout,
        scratch_rules,
        scratch_layout,
        baseline_rules,
        baseline_layout,
    )
    assert "CC.o2c3on0" in diff["set"]
    assert "CC.o2c3on0@厶" in diff["set"]
    assert "layout.slots.s-left.sem" in diff["delete"]
    assert not diff["conflicts"]
    assert new_r["templates"]["CC"]["slots"]["o2c3on0"] == [0.05, 0.0, 0.3, 0.5]
    assert new_r["templates"]["CC"]["atoms"]["o2c3on0"]["厶"] == [0.02, 0.0, 0.25, 0.4]
    assert "sem" not in (new_l.get("slots") or {}).get("s-left", {})


def test_merge_conflict_when_canonical_moved() -> None:
    canon_rules = {"templates": {"D-LR": {"slots": {"on": [0.2, 0, 0.3, 1]}}}}
    baseline_rules = {"templates": {"D-LR": {"slots": {"on": [0.0, 0, 0.5, 1]}}}}
    scratch_rules = {"templates": {"D-LR": {"slots": {"on": [0.1, 0, 0.4, 1]}}}}
    empty = {"slots": {}}
    _nr, _nl, diff = merge_geometry(
        canon_rules, empty, scratch_rules, empty, baseline_rules, empty
    )
    assert "D-LR.on" in diff["conflicts"]


def test_serif_sem_apply_leaves_sans_untouched_key() -> None:
    """Sans Apply after Serif changed sem: Sans scratch unchanged → Serif box stays."""
    # Canonical already has Serif's sem write
    canon_layout = {"slots": {"s-left": {"sem": [0.0, 0.0, 0.40, 1.0], "gap": 0.02}}}
    # Sans baseline and scratch never touched sem
    baseline_layout = {"slots": {"s-left": {"sem": [0.0, 0.0, 0.33, 1.0], "gap": 0.02}}}
    scratch_layout = deepcopy(baseline_layout)
    empty_rules = {"templates": {}}
    # But wait — merge compares against canonical. Sans baseline has 0.33, scratch 0.33,
    # canonical 0.40. Scratch unchanged from baseline → no write, no delete.
    _nr, new_l, diff = merge_geometry(
        empty_rules,
        canon_layout,
        empty_rules,
        scratch_layout,
        empty_rules,
        baseline_layout,
    )
    assert "layout.slots.s-left.sem" not in diff["set"]
    assert "layout.slots.s-left.sem" not in diff["delete"]
    assert new_l["slots"]["s-left"]["sem"] == [0.0, 0.0, 0.40, 1.0]


def test_radical_key_roundtrip() -> None:
    rules: dict = {"templates": {}}
    layout: dict = {"slots": {}}
    set_key(rules, layout, "layout.slots.s-left.radicals.亻", [0.0, 0.0, 0.28, 1.0])
    assert get_local(rules, layout, "layout.slots.s-left.radicals.亻") == (
        0.0,
        0.0,
        0.28,
        1.0,
    )
    flat = flatten_geometry_keys(rules, layout)
    assert flat["layout.slots.s-left.radicals.亻"] == [0.0, 0.0, 0.28, 1.0]
    delete_key(rules, layout, "layout.slots.s-left.radicals.亻")
    assert "亻" not in ((layout.get("slots") or {}).get("s-left") or {}).get("radicals", {})


if __name__ == "__main__":
    test_merge_sets_and_deletes()
    test_merge_conflict_when_canonical_moved()
    test_serif_sem_apply_leaves_sans_untouched_key()
    test_radical_key_roundtrip()
    print("ok")
