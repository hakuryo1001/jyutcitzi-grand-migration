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
    ALL_JSON,
    default_slot_for,
    flatten_slot_radicals,
    load_classified_inventory,
    pair_allowed,
    thickness_for,
)
from lab.families import get_local, is_overridden, set_key  # noqa: E402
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
        for slot, slot_value in groups.items():
            seen = flatten_slot_radicals(slot_value)
            assert inv["radicals_by_slot"][slot] == seen, f"{idc}/{slot}"
            for ch in seen:
                assert pair_allowed(ch, slot)

    assert inv["unclassified"] == list(raw.get("unclassified") or [])
    assert thickness_for("亻", "s-left") == "thin"
    assert thickness_for("木", "s-left") == "medium"
    assert thickness_for("鬼", "s-left") == "thick"
    assert thickness_for("囗", "s-surrounding") is None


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

    thin = next(r for r in by["s-left"] if r["char"] == "亻")
    medium = next(r for r in by["s-left"] if r["char"] == "木")
    thick = next(r for r in by["s-left"] if r["char"] == "鬼")
    assert thin["thickness"] == "thin"
    assert medium["thickness"] == "medium"
    assert thick["thickness"] == "thick"
    assert thin["mirror"] and thin["mirror"] != "亻"
    assert medium["mirror"] and medium["mirror"] != "木"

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
    assert ok.get("thickness") == "thin"
    sem_comp = next(c for c in ok["components"] if c["id"] == "sem")
    assert sem_comp["key"] == "layout.slots.s-left.classes.thin"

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


def test_build_scene_experimental_pair_needs_flag() -> None:
    from lab.scene import build_scene
    from lab.semanophore_compose import EXPERIMENTAL_JSON

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = doc.get("layout") or {}
    sem = "䏍"
    watched = [ALL_JSON, EXPERIMENTAL_JSON]
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}

    off = build_scene(
        "baa1",
        rules=rules,
        layout=layout,
        wrap="s-right",
        sem=sem,
        siblings=0,
    )
    assert not off.get("ok")
    assert "all.json classified" in (off.get("error") or "")

    on = build_scene(
        "baa1",
        rules=rules,
        layout=layout,
        wrap="s-right",
        sem=sem,
        siblings=0,
        include_experimental=True,
    )
    assert on.get("ok"), on.get("error")
    assert on.get("thickness") == "thick"

    after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
    assert before == after


def test_class_box_used_for_matching_thickness() -> None:
    """Saved classes.thin box applies to 亻; 鬼 uses thick split 1:1."""
    from lab.scene import build_scene
    from build.splits import boxes_for_ratio

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))

    thin_box = [0.0, 0.0, 0.2, 1.0]
    set_key(rules, layout, "layout.slots.s-left.classes.thin", thin_box)
    assert get_local(rules, layout, "layout.slots.s-left.classes.thin") == tuple(
        thin_box
    )
    # Thick has no class override → starting split 1:1 (sem width 1/2).
    thick_default, _ = boxes_for_ratio("s-left", "1:1")
    assert get_local(rules, layout, "layout.slots.s-left.classes.thick") == thick_default

    thin_scene = build_scene(
        "baa1",
        rules=rules,
        layout=layout,
        wrap="s-left",
        sem="亻",
        siblings=0,
    )
    assert thin_scene.get("ok"), thin_scene.get("error")
    thin_sem = next(c for c in thin_scene["components"] if c["id"] == "sem")
    assert thin_sem["local"] == thin_box

    thick_scene = build_scene(
        "baa1",
        rules=rules,
        layout=layout,
        wrap="s-left",
        sem="鬼",
        siblings=0,
    )
    assert thick_scene.get("ok"), thick_scene.get("error")
    thick_sem = next(c for c in thick_scene["components"] if c["id"] == "sem")
    assert thick_sem["key"] == "layout.slots.s-left.classes.thick"
    assert thick_sem["local"] == list(thick_default)
    assert thick_sem["local"] != thin_box


def test_explicit_inner_overlaps_sem_without_changing_sem() -> None:
    """s-bottom thin inner may cross into the sem band; sem box stays put."""
    from lab.scene import build_scene
    from build.splits import boxes_for_ratio

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))

    # 灬 is thin on s-bottom — starting split 1:3 (sem height 1/4 at bottom).
    thin_sem, thin_inner = boxes_for_ratio("s-bottom", "1:3")
    # designed.json stores s-bottom thick as 1:2 (not the unset starting 1:1).
    thick_sem, thick_inner = boxes_for_ratio("s-bottom", "1:2")
    thin_inner_key = "layout.slots.s-bottom.inners.thin"
    assert get_local(rules, layout, "layout.slots.s-bottom.classes.thin") == thin_sem
    assert get_local(rules, layout, thin_inner_key) == thin_inner
    assert not is_overridden(rules, layout, thin_inner_key)

    # Taller than split complement → overlaps sem band.
    overlap_inner = [0.0, 0.0, 1.0, 0.80]
    set_key(rules, layout, thin_inner_key, overlap_inner)
    assert is_overridden(rules, layout, thin_inner_key)
    assert get_local(rules, layout, thin_inner_key) == tuple(overlap_inner)
    assert get_local(rules, layout, "layout.slots.s-bottom.classes.thin") == thin_sem
    # Other thicknesses keep their starting split.
    assert get_local(rules, layout, "layout.slots.s-bottom.inners.thick") == thick_inner

    scene = build_scene(
        "baa",
        rules=rules,
        layout=layout,
        wrap="s-bottom",
        sem="灬",
        siblings=0,
    )
    assert scene.get("ok"), scene.get("error")
    assert scene["thickness"] == "thin"
    assert scene["wrap_inner"] == overlap_inner

    sem_comp = next(c for c in scene["components"] if c["id"] == "sem")
    assert sem_comp["local"] == list(thin_sem)

    inner_comp = next(c for c in scene["components"] if c["id"] == "inner")
    assert inner_comp["local"] == overlap_inner
    assert inner_comp["key"].startswith("layout.slots.s-bottom.inners.thin")

    ix, iy, iw, ih = overlap_inner
    sx, sy, sw, sh = thin_sem
    assert iy + ih > sy + 1e-6
    nuc = next(c for c in scene["components"] if c["role"] == "nucleus")
    ny, nh = nuc["cell"][1], nuc["cell"][3]
    assert ny + nh > sy + 1e-6, (nuc["cell"], thin_sem, scene["wrap_inner"])
    assert nuc["key"].startswith("layout.slots.s-bottom.phonetic.thin.")


def test_thin_phonetic_edit_does_not_touch_medium() -> None:
    """Letter layout under s-left thin must not rewrite the shared template or medium."""
    from lab.scene import build_scene

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))

    thin_scene = build_scene(
        "baa", rules=rules, layout=layout, wrap="s-left", sem="亻", siblings=0
    )
    assert thin_scene.get("ok"), thin_scene.get("error")
    onset = next(c for c in thin_scene["components"] if c["role"] == "onset")
    assert onset["key"] == "layout.slots.s-left.phonetic.thin.D-TB.on" or onset[
        "key"
    ].startswith("layout.slots.s-left.phonetic.thin.")

    edited = [0.1, 0.0, 0.8, 0.45]
    set_key(rules, layout, onset["key"], edited)
    assert get_local(rules, layout, onset["key"]) == tuple(edited)

    # Shared template slot unchanged.
    tmpl_on = ((rules.get("templates") or {}).get("D-TB") or {}).get("slots") or {}
    assert "on" not in tmpl_on or list(tmpl_on["on"]) != edited

    medium_key = onset["key"].replace(".thin.", ".medium.")
    assert get_local(rules, layout, medium_key) != tuple(edited)


def test_shared_template_does_not_bleed_into_wrapped_thin() -> None:
    """templates.D-TB.slots must not affect s-left-thin letter locals."""
    from lab.scene import build_scene
    from lab.families import default_local

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))
    rules.setdefault("templates", {}).setdefault("D-TB", {})["slots"] = {
        "on": [0.07, 0.0, 0.82, 0.46],
        "nu": [0.12, 0.46, 0.76, 0.44],
    }
    scene = build_scene(
        "baa", rules=rules, layout=layout, wrap="s-left", sem="亻", siblings=0
    )
    assert scene.get("ok"), scene.get("error")
    onset = next(c for c in scene["components"] if c["role"] == "onset")
    assert list(onset["local"]) == list(default_local("D-TB", "on"))


def test_split_chip_sets_only_one_family() -> None:
    """Choosing 1:1 for s-left-thin leaves medium on 1:2."""
    from build.splits import boxes_for_ratio, set_split
    from lab.scene import build_scene

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))

    set_split(layout, "s-left", "thin", "1:1")
    thin_sem, thin_inner = boxes_for_ratio("s-left", "1:1")
    med_sem, _ = boxes_for_ratio("s-left", "1:2")
    assert get_local(rules, layout, "layout.slots.s-left.classes.thin") == thin_sem
    assert get_local(rules, layout, "layout.slots.s-left.classes.medium") == med_sem

    scene = build_scene(
        "baa", rules=rules, layout=layout, wrap="s-left", sem="亻", siblings=0
    )
    assert scene.get("ok"), scene.get("error")
    sem = next(c for c in scene["components"] if c["id"] == "sem")
    inner = next(c for c in scene["components"] if c["id"] == "inner")
    assert sem["local"] == list(thin_sem)
    assert inner["local"] == list(thin_inner)
    assert scene["split"]["active_chip"] == "1:1"


def test_cover_wrap_scene_emits_inner() -> None:
    """Cover/support wraps expose a selectable phonetic region."""
    from lab.families import INNER_FRAME_WRAPS
    from lab.scene import build_scene

    for wrap in (
        "s-top-left-cover",
        "s-top-right-cover",
        "s-bottom-left-support",
        "s-left-parentheses",
    ):
        assert wrap in INNER_FRAME_WRAPS

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))

    cases = [
        ("s-top-left-cover", "厂"),
        ("s-top-right-cover", "飞"),
        ("s-bottom-left-support", "廴"),
    ]
    for wrap, sem in cases:
        scene = build_scene(
            "baa", rules=rules, layout=layout, wrap=wrap, sem=sem, siblings=0
        )
        assert scene.get("ok"), (wrap, scene.get("error"))
        inner = next((c for c in scene["components"] if c["id"] == "inner"), None)
        assert inner is not None, wrap
        assert inner["kind"] == "inner"
        assert "inners" in inner["key"] or inner["key"].endswith(".inner")


def test_bottom_left_support_is_two_thicknesses() -> None:
    """辶 (thin) and 廴 (thick) are separate families, both seeded from the old region."""
    from lab.families import get_local, set_key
    from lab.scene import build_scene

    assert thickness_for("辶", "s-bottom-left-support") == "thin"
    assert thickness_for("廴", "s-bottom-left-support") == "thick"

    rules_path = PKG / "rules" / "source-han-sans-regular" / "designed.json"
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    rules = {k: v for k, v in doc.items() if k != "layout"}
    layout = json.loads(json.dumps(doc.get("layout") or {}))
    inners = layout["slots"]["s-bottom-left-support"]["inners"]
    assert "medium" not in inners
    # One hole per thickness (daily unary / majority dual). Scene key still
    # names the phonetic structure; get_local falls through to the flat box.
    assert isinstance(inners["thin"], list) and len(inners["thin"]) == 4
    thin_box = list(inners["thin"])
    thick_region = list(inners["thick"])

    thin = build_scene(
        "baa", rules=rules, layout=layout, wrap="s-bottom-left-support", sem="辶", siblings=0
    )
    thick = build_scene(
        "baa", rules=rules, layout=layout, wrap="s-bottom-left-support", sem="廴", siblings=0
    )
    assert thin.get("ok") and thick.get("ok")
    assert thin["thickness"] == "thin" and thick["thickness"] == "thick"
    inner_thin = next(c for c in thin["components"] if c["id"] == "inner")
    inner_thick = next(c for c in thick["components"] if c["id"] == "inner")
    assert inner_thin["key"] == "layout.slots.s-bottom-left-support.inners.thin.D-TB"
    assert inner_thick["key"] == "layout.slots.s-bottom-left-support.inners.thick.D-TB"
    assert inner_thin["local"] == thin_box
    assert inner_thick["local"] == thick_region
    assert inner_thin["local"] != inner_thick["local"]
    assert next(c["key"] for c in thin["components"] if c["id"] == "sem").endswith(".classes.thin")
    assert next(c["key"] for c in thick["components"] if c["id"] == "sem").endswith(".classes.thick")

    set_key(rules, layout, inner_thick["key"], [0.2, 0.2, 0.5, 0.5])
    assert get_local(rules, layout, inner_thick["key"]) == (0.2, 0.2, 0.5, 0.5)
    assert list(get_local(rules, layout, inner_thin["key"])) == thin_box
    other = "layout.slots.s-bottom-left-support.inners.thick.U"
    assert list(get_local(rules, layout, other)) == thick_region


def test_shared_layout_key_helpers() -> None:
    from lab.families import apply_key_diff, is_shared_layout_key

    assert is_shared_layout_key("layout.slots.s-cap.inners.thin.U")
    assert is_shared_layout_key("tone.fit")
    assert is_shared_layout_key("D-TB.on")
    assert not is_shared_layout_key("D-TB.on@比")

    rules: dict = {}
    layout: dict = {"slots": {}}
    box = [0.1, 0.2, 0.3, 0.4]
    apply_key_diff(
        rules,
        layout,
        {"layout.slots.s-cap.inners.thin": box},
        [],
    )
    assert layout["slots"]["s-cap"]["inners"]["thin"] == box
    apply_key_diff(rules, layout, {}, ["layout.slots.s-cap.inners.thin"])
    assert "thin" not in (layout["slots"]["s-cap"].get("inners") or {})


def test_apply_to_repo_syncs_shared_keys_across_faces() -> None:
    """Save propagates shared layout keys to sibling faces; atom detaches stay local."""
    from build.geometry_docs import designed_path, join_doc, load_rules_layout, split_doc
    from lab.families import get_local
    from lab.server import (
        BASES,
        _write_baseline,
        apply_to_repo,
        designed_scratch_path,
        ensure_scratch,
        save_scratch,
    )

    sans = "source-han-sans-regular"
    shared_key = "layout.slots.s-cap.inners.thin.__lab_sync_test__"
    atom_key = "D-TB.on@__lab_sync_atom__"
    shared_box = [0.11, 0.22, 0.33, 0.44]
    atom_box = [0.01, 0.02, 0.03, 0.04]

    backups: dict[str, str] = {}
    scratch_backups: dict[str, str | None] = {}
    try:
        for base in BASES:
            path = designed_path(base)
            backups[base] = path.read_text(encoding="utf-8")
            sp = designed_scratch_path(base)
            scratch_backups[base] = (
                sp.read_text(encoding="utf-8") if sp.exists() else None
            )

        ensure_scratch(sans)
        rules, layout = load_rules_layout(sans)
        # Baseline = current designed so only our scratch edits appear in the diff.
        designed_scratch_path(sans).write_text(
            json.dumps(join_doc(rules, layout), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        _write_baseline(sans)

        set_key(rules, layout, shared_key, shared_box)
        set_key(rules, layout, atom_key, atom_box)
        save_scratch(sans, rules, layout)

        result = apply_to_repo(sans, force=True)
        assert result.get("ok"), result
        assert result.get("shared_key_count", 0) >= 1
        assert set(result.get("also_faces") or []) == set(BASES) - {sans}

        for other in BASES:
            if other == sans:
                continue
            o_rules, o_layout = load_rules_layout(other)
            assert get_local(o_rules, o_layout, shared_key) == tuple(shared_box)
            # Atom detach must not appear on siblings.
            flat = json.dumps(o_rules)
            assert "__lab_sync_atom__" not in flat
            # Scratch rebased too.
            sdoc = json.loads(designed_scratch_path(other).read_text(encoding="utf-8"))
            s_rules, s_layout = split_doc(sdoc)
            assert get_local(s_rules, s_layout, shared_key) == tuple(shared_box)

        # Active face kept the atom detach.
        s_rules, s_layout = load_rules_layout(sans)
        assert get_local(s_rules, s_layout, atom_key) == tuple(atom_box)
        assert get_local(s_rules, s_layout, shared_key) == tuple(shared_box)
    finally:
        for base, text in backups.items():
            designed_path(base).write_text(text, encoding="utf-8")
            sp = designed_scratch_path(base)
            old = scratch_backups[base]
            if old is None:
                if sp.exists():
                    sp.unlink()
            else:
                sp.parent.mkdir(parents=True, exist_ok=True)
                sp.write_text(old, encoding="utf-8")


if __name__ == "__main__":
    test_loader_matches_all_json_classified()
    test_lab_inventory_equals_classified()
    test_pair_allowed_rejects_wrong_slot()
    test_parse_sample_token_resolves_classified_slot()
    test_build_scene_rejects_illegal_pair()
    test_build_scene_experimental_pair_needs_flag()
    test_class_box_used_for_matching_thickness()
    test_explicit_inner_overlaps_sem_without_changing_sem()
    test_thin_phonetic_edit_does_not_touch_medium()
    test_shared_template_does_not_bleed_into_wrapped_thin()
    test_split_chip_sets_only_one_family()
    test_cover_wrap_scene_emits_inner()
    test_bottom_left_support_is_two_thicknesses()
    test_shared_layout_key_helpers()
    test_apply_to_repo_syncs_shared_keys_across_faces()
    print("ok")
