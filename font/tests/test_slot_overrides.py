"""Template slot overrides in rules.json must change gen_variants boxes."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.geometry_docs import load_default_doc, load_designed_doc  # noqa: E402
from build.gen_variants import (  # noqa: E402
    resolve_class_inner,
    resolve_slot_box,
    variants_for_inventory,
    wrap_box,
)
from jczspec.semanophores import thickness_for  # noqa: E402

BASE = "source-han-sans-regular"


def _approx(a, b, tol: float = 1e-3) -> bool:
    return all(abs(float(x) - float(y)) <= tol for x, y in zip(a, b, strict=True))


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
        glyphs = variants_for_inventory(sl, base=BASE)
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


def test_default_json_l0_unary_mark_unchanged() -> None:
    """Canonical L0 mark stays [0,0,1,0.3]; Save never writes default.json."""
    assert load_default_doc(BASE)["templates"]["U"]["mark"] == [0, 0, 1, 0.3]


def test_designed_unary_and_structure_regions() -> None:
    """Emitted boxes follow designed.json unary + structure inners + class sem."""
    designed = load_designed_doc(BASE)
    u_cfg = designed["templates"]["U"]
    mark = tuple(float(x) for x in u_cfg["mark"])
    letter = tuple(float(x) for x in u_cfg["letter"])
    s_left_u = tuple(
        float(x) for x in designed["layout"]["slots"]["s-left"]["inners"]["thin"]["U"]
    )
    s_cap_thin = designed["layout"]["slots"]["s-cap"]["inners"]["thin"]
    assert isinstance(s_cap_thin, list) and len(s_cap_thin) == 4, s_cap_thin
    s_cap_u = tuple(float(x) for x in s_cap_thin)
    s_left_thin_sem = tuple(
        float(x) for x in designed["layout"]["slots"]["s-left"]["classes"]["thin"]
    )
    assert s_left_u == (0.25, 0.0, 0.75, 1.0)

    full = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    thin_left = next(
        s
        for s in full["semanophores"]
        if s["wrap"] == "s-left" and thickness_for(s["char"], "s-left") == "thin"
    )
    thin_cap = next(
        (
            s
            for s in full["semanophores"]
            if s["wrap"] == "s-cap" and thickness_for(s["char"], "s-cap") == "thin"
        ),
        None,
    )
    sems = [thin_left]
    if thin_cap is not None:
        sems.append(thin_cap)
    sl = {
        "consonants": ["并"],
        "finals": ["乍"],
        "semanophores": sems,
        "templates": ["U", "D-LR", "D-TB"],
        "wrap_classes": ["full", "s-left", "s-cap"],
        "unary_mark": "⺍",
        "tones": list(full.get("tones") or []),
    }
    glyphs = variants_for_inventory(sl, base=BASE)

    mk_full = [
        g
        for g in glyphs
        if g.get("template") == "U"
        and g.get("slot") == "mk"
        and g.get("wrap") == "full"
        and not g.get("tone_fit")
    ]
    assert mk_full and _approx(mk_full[0]["box"], mark), mk_full[0]["box"]

    lt_full = [
        g
        for g in glyphs
        if g.get("template") == "U"
        and g.get("slot") == "lt"
        and g.get("wrap") == "full"
        and not g.get("tone_fit")
    ]
    assert lt_full and _approx(lt_full[0]["box"], letter), lt_full[0]["box"]

    lin_mk = [
        g
        for g in glyphs
        if g.get("template") == "LIN" and g.get("slot") == "mk" and g.get("tone_fit")
    ]
    assert lin_mk and _approx(lin_mk[0]["box"], mark), lin_mk[0]["box"]

    assert _approx(resolve_class_inner("s-left", "thin", "U"), s_left_u)
    assert _approx(resolve_class_inner("s-cap", "thin", "U"), s_cap_u)
    assert _approx(resolve_class_inner("s-cap", "thin", "CC.o3c1"), s_cap_u)

    expect_left = wrap_box(letter, s_left_u)
    lt_left = [
        g
        for g in glyphs
        if g.get("template") == "U"
        and g.get("slot") == "lt"
        and g.get("wrap") == "s-left"
        and g.get("thickness") == "thin"
        and not g.get("tone_fit")
    ]
    assert lt_left and _approx(lt_left[0]["box"], expect_left), (
        lt_left[0]["box"] if lt_left else None,
        expect_left,
    )

    expect_cap = wrap_box(letter, s_cap_u)
    lt_cap = [
        g
        for g in glyphs
        if g.get("template") == "U"
        and g.get("slot") == "lt"
        and g.get("wrap") == "s-cap"
        and g.get("thickness") == "thin"
        and not g.get("tone_fit")
    ]
    assert lt_cap and _approx(lt_cap[0]["box"], expect_cap, tol=2e-3), (
        lt_cap[0]["box"] if lt_cap else None,
        expect_cap,
    )

    sem_left = [
        g
        for g in glyphs
        if g.get("kind") == "sem_var"
        and g.get("wrap") == "s-left"
        and g.get("atom") == thin_left["char"]
        and not g.get("tone_fit")
    ]
    assert sem_left and _approx(sem_left[0]["box"], s_left_thin_sem), (
        sem_left[0]["box"] if sem_left else None,
        s_left_thin_sem,
    )


def test_s_left_thin_sem_abuts_phonetic_inner() -> None:
    """Thin 亻 box and D-LR inner must share an edge (no leftover 0.49 vs 0.25)."""
    for base in (
        "source-han-sans-regular",
        "source-han-serif-regular",
        "pmingliu",
        "babelstone-han",
        "tw-kai",
    ):
        designed = load_designed_doc(base)
        sl = designed["layout"]["slots"]["s-left"]
        sem = sl["classes"]["thin"]
        inner = sl["inners"]["thin"]["D-LR"]
        assert abs(float(sem[0]) + float(sem[2]) - float(inner[0])) < 1e-6, (
            base,
            sem,
            inner,
        )
        assert tuple(float(x) for x in sem) == (0.0, 0.0, 0.25, 1.0), (base, sem)
        assert tuple(float(x) for x in inner) == (0.25, 0.0, 0.75, 1.0), (
            base,
            inner,
        )


def test_wrap_thin_does_not_inherit_family_slots() -> None:
    """s-left thin D-LR uses equal-split locals, not full-cell ⿰ overlap."""
    from lab.families import default_local

    designed = load_designed_doc(BASE)
    family_on = tuple(
        float(x) for x in designed["templates"]["D-LR"]["slots"]["on"]
    )
    equal_on = default_local("D-LR", "on")
    assert not _approx(family_on, equal_on), (family_on, equal_on)

    full = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    thin_left = next(
        s
        for s in full["semanophores"]
        if s["wrap"] == "s-left" and thickness_for(s["char"], "s-left") == "thin"
    )
    sl = {
        "consonants": ["并"],
        "finals": ["乍"],
        "semanophores": [thin_left],
        "templates": ["D-LR"],
        "wrap_classes": ["full", "s-left"],
        "tones": [],
    }
    glyphs = variants_for_inventory(sl, base=BASE)
    region = resolve_class_inner("s-left", "thin", "D-LR")
    expect = wrap_box(equal_on, region)
    leaked = wrap_box(family_on, region)
    on_wrap = [
        g
        for g in glyphs
        if g.get("template") == "D-LR"
        and g.get("slot") == "on"
        and g.get("wrap") == "s-left"
        and g.get("thickness") == "thin"
        and not g.get("tone_fit")
    ]
    assert on_wrap and _approx(on_wrap[0]["box"], expect), (
        on_wrap[0]["box"] if on_wrap else None,
        expect,
        leaked,
    )
    assert not _approx(on_wrap[0]["box"], leaked), (on_wrap[0]["box"], leaked)


if __name__ == "__main__":
    test_resolve_slot_box_override()
    test_resolve_u_mark_letter()
    test_variants_honor_d_lr_on_override()
    test_absent_override_keeps_equal_split()
    test_atom_override_beats_slot()
    test_absent_atom_falls_through()
    test_default_json_l0_unary_mark_unchanged()
    test_designed_unary_and_structure_regions()
    test_s_left_thin_sem_abuts_phonetic_inner()
    test_wrap_thin_does_not_inherit_family_slots()
    print("ok")
