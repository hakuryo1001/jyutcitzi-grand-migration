"""Live stage ink vs compiled placement: cell boxes must agree within one pixel.

Compares place.py forward ink against gen_variants emitted boxes mapped through
the same stretch transform (default geometry, bare / toned / wrapped).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.gen_variants import variants_for_inventory  # noqa: E402
from lab.place import local_to_cell  # noqa: E402
from lab.scene import build_scene  # noqa: E402

# One pixel at 420px hero → unit square
PX = 1.0 / 420.0


def _load() -> tuple[dict, dict]:
    rules = json.loads(
        (PKG / "rules" / "source-han-sans-regular" / "rules.json").read_text(encoding="utf-8")
    )
    layout = json.loads(
        (REPO / "data" / "semanophores" / "layout.json").read_text(encoding="utf-8")
    )
    return rules, layout


def _assert_close(a, b, label: str) -> None:
    for i, (x, y) in enumerate(zip(a, b)):
        if abs(x - y) > PX:
            raise AssertionError(f"{label}[{i}]: {x} vs {y} (tol={PX})")


def test_scene_cells_match_variant_boxes_bare() -> None:
    rules, layout = _load()
    sc = build_scene(
        "sdafks",
        base="source-han-sans-regular",
        rules=rules,
        layout=layout,
        wrap="full",
        siblings=0,
    )
    assert sc["ok"]
    # Emitted CC full-wrap boxes for each atom/slot
    sl = {
        "consonants": ["厶", "大", "夫", "臼"],
        "finals": ["下"],
        "semanophores": [],
        "templates": ["CC"],
        "wrap_classes": ["full"],
        "unary_mark": "⺍",
    }
    glyphs = variants_for_inventory(sl, base="source-han-sans-regular")
    by = {}
    for g in glyphs:
        if g.get("kind") != "variant" or g.get("tone_fit"):
            continue
        if g.get("wrap") != "full":
            continue
        by[(g["atom"], g["slot"])] = tuple(g["box"])
    for c in sc["components"]:
        if c["kind"] != "slot":
            continue
        key = (c["atom"], c["slot"])
        if key not in by:
            continue
        _assert_close(c["cell"], by[key], f"bare {key}")


def test_toned_nests_into_fit() -> None:
    rules, layout = _load()
    sc = build_scene(
        "baa1",
        base="source-han-sans-regular",
        rules=rules,
        layout=layout,
        wrap="full",
        siblings=0,
    )
    assert sc["ok"] and sc["toned"]
    fit = tuple(sc["fit"])
    for c in sc["components"]:
        if c["kind"] != "slot":
            continue
        # cell must lie inside FIT
        cx, cy, cw, ch = c["cell"]
        assert cx + 1e-9 >= fit[0]
        assert cy + 1e-9 >= fit[1]
        assert cx + cw <= fit[0] + fit[2] + 1e-9
        assert cy + ch <= fit[1] + fit[3] + 1e-9


def test_wrapped_local_to_cell() -> None:
    rules, layout = _load()
    sc = build_scene(
        "baa",
        base="source-han-sans-regular",
        rules=rules,
        layout=layout,
        wrap="s-left",
        sem="亻",
        siblings=0,
    )
    assert sc["ok"]
    assert sc["wrap_inner"] is not None
    for c in sc["components"]:
        if c["kind"] != "slot":
            continue
        expected = local_to_cell(
            tuple(c["local"]),
            wrap_inner=tuple(sc["wrap_inner"]),
            fit=None,
            toned=False,
            kind="slot",
        )
        _assert_close(c["cell"], expected, f"wrap {c['id']}")


def test_ink_inside_cell() -> None:
    rules, layout = _load()
    for roman, wrap, sem in (("sdafks", "full", None), ("baa1", "full", None), ("baa", "s-left", "亻")):
        sc = build_scene(
            roman,
            base="source-han-sans-regular",
            rules=rules,
            layout=layout,
            wrap=wrap,
            sem=sem,
            siblings=0,
        )
        for c in sc["components"]:
            if c["mode"] in ("frame",) or c["kind"] == "fit":
                continue
            ink, cell = c["ink"], c["cell"]
            assert ink[0] >= cell[0] - PX
            assert ink[1] >= cell[1] - PX
            assert ink[0] + ink[2] <= cell[0] + cell[2] + PX
            assert ink[1] + ink[3] <= cell[1] + cell[3] + PX


if __name__ == "__main__":
    test_scene_cells_match_variant_boxes_bare()
    test_toned_nests_into_fit()
    test_wrapped_local_to_cell()
    test_ink_inside_cell()
    print("ok")
