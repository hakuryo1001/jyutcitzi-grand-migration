"""Wrap square; tone stays at cell TONE. The square is not nested into FIT."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.gen_variants import variants_for_inventory  # noqa: E402
from build.make_fea import generate_fea  # noqa: E402
from build import tone_fit as tone_fit_mod  # noqa: E402
from jczspec.inventory import TONE_ATOMS  # noqa: E402
from lab.scene import build_scene  # noqa: E402


def test_variants_reuse_unscaled_for_toneful() -> None:
    sl = {
        "consonants": ["比"],
        "finals": ["乍"],
        "semanophores": [
            {"char": "灬", "cp": 0x4E36, "wrap": "s-bottom", "is_default": True}
        ],
        "templates": ["D-TB"],
        "wrap_classes": ["full", "s-bottom"],
        "tones": list(TONE_ATOMS),
    }
    glyphs = variants_for_inventory(sl, base="source-han-sans-regular")
    by = {g["name"]: g for g in glyphs if g.get("kind") != "meta"}

    phon_tf = [
        g
        for g in glyphs
        if g.get("wrap") == "s-bottom"
        and g.get("tone_fit")
        and g.get("kind") == "variant"
        and g.get("template") != "T"
    ]
    assert not phon_tf, "unscaled squares have no FIT-nested phonetic twins"

    for g in glyphs:
        if g.get("template") == "T" and g.get("wrap") == "s-bottom":
            assert tuple(g["box"]) == tuple(tone_fit_mod.TONE_BOX)

    assert "jcz.s.4E36.s-bottom.k0" in by
    assert "jcz.s.4E36.s-bottom.k0.tf" not in by
    assert by["jcz.s.4E36.s-bottom.k0"]["advance"] == 1000


def test_fea_toneful_wrap_uses_sem_tf() -> None:
    sl = {
        "consonants": ["比"],
        "finals": ["乍"],
        "semanophores": [
            {"char": "灬", "cp": 0x4E36, "wrap": "s-bottom", "is_default": True}
        ],
        "templates": ["D-TB"],
        "wrap_classes": ["full", "s-bottom"],
        "tones": list(TONE_ATOMS),
    }
    variants_for_inventory(sl, base="source-han-sans-regular")
    fea = generate_fea(
        consonants=["比"],
        finals=["乍"],
        semanophores=sl["semanophores"],
        templates=["D-TB"],
        wrap_classes=["full", "s-bottom"],
    )
    assert "lookup SEMV_s_bottom_tf" in fea
    assert "SUB_D-TB_on_s_bottom_thin_tf" in fea or "SUB_D-TB_on_s_bottom_tf" in fea
    bad = [
        line
        for line in fea.splitlines()
        if "@T'" in line
        and "SEMV_s_bottom'" in line
        and "SEMV_s_bottom_tf" not in line
    ]
    assert not bad


def test_lab_scene_toned_s_bottom() -> None:
    rules = json.loads(
        (PKG / "rules" / "source-han-sans-regular" / "designed.json").read_text(
            encoding="utf-8"
        )
    )
    layout = rules.get("layout") or {}
    sc = build_scene(
        "baa1",
        base="source-han-sans-regular",
        rules=rules,
        layout=layout,
        wrap="s-bottom",
        sem="灬",
        siblings=0,
    )
    assert sc["ok"], sc.get("error")
    for c in sc["components"]:
        if c["kind"] == "tone":
            assert tuple(c["cell"]) == tuple(sc["tone_box"])
        if c["kind"] == "sem":
            assert c["cell"] == list(c["local"])
        if c["kind"] == "slot":
            cx, cy, cw, ch = c["cell"]
            assert 0.0 - 1e-9 <= cx
            assert cx + cw <= 1.0 + 1e-9


if __name__ == "__main__":
    test_variants_reuse_unscaled_for_toneful()
    test_fea_toneful_wrap_uses_sem_tf()
    test_lab_scene_toned_s_bottom()
    print("ok")
