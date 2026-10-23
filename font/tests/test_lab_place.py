"""Golden vectors for Lab v3 place transform (Python ↔ JS).

The single source of truth is ``font/build/place_golden.json``, written by
``font/build/place_golden.py``. Regenerating it must produce no diff.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.place_golden import golden_cases, write_golden  # noqa: E402
from lab.place import (  # noqa: E402
    cell_to_local,
    design_box_for_ink,
    forward_ink,
    inverse_cell_from_ink,
    load_golden_vectors,
    local_to_cell,
    stretch_ink,
)

GOLDEN = PKG / "build" / "place_golden.json"


def _approx(a, b, eps: float = 1e-5) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= eps
    if isinstance(a, dict) and isinstance(b, dict):
        return all(k in b and _approx(a[k], b[k], eps) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_approx(x, y, eps) for x, y in zip(a, b))
    return a == b


def test_golden_regen_no_diff() -> None:
    """Regenerating place_golden.json must match the committed file exactly."""
    assert GOLDEN.exists(), f"missing committed golden {GOLDEN}"
    committed = GOLDEN.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "place_golden.json"
        write_golden(out)
        fresh = out.read_text(encoding="utf-8")
    assert fresh == committed, (
        "place_golden.json drifted — run: "
        "PYTHONPATH=font python font/build/place_golden.py"
    )


def test_fit_to_ink_gap_is_one_margin() -> None:
    cases = [c for c in golden_cases() if c.get("mode") == "fit_to_ink_gap"]
    assert len(cases) == 1
    c = cases[0]
    assert _approx(c["left_gap"], c["expected_left_gap"], 1e-9), c
    assert _approx(c["design_box"], c["raw_ink"], 1e-12)


def test_design_box_for_ink_roundtrip_and_scale() -> None:
    cell = (0.0, 0.0, 0.5, 1.0)
    raw = (200.0, 120.0, 700.0, 800.0)
    frame = (50.0, 40.0, 950.0, 880.0)
    visual = stretch_ink(cell, frame, raw, tuck=True)
    back = design_box_for_ink(visual, cell, raw, tuck=True)
    assert _approx(back, frame, 1e-4), (frame, back)
    fit_visual = stretch_ink(cell, raw, raw, tuck=True)
    vx, vy, vw, vh = fit_visual
    big = (vx - 0.05 * vw, vy - 0.05 * vh, vw * 1.5, vh * 1.5)
    small = design_box_for_ink(big, cell, raw, tuck=True)
    assert (small[2] - small[0]) < (raw[2] - raw[0])
    assert (small[3] - small[1]) < (raw[3] - raw[1])
    assert _approx(stretch_ink(cell, small, raw, tuck=True), big, 1e-4)


def test_inverse_roundtrip_stretch() -> None:
    ideo = (50.0, 40.0, 950.0, 880.0)
    letter = (200.0, 120.0, 700.0, 800.0)
    for cell in [
        (0.0, 0.0, 1.0, 1.0),
        (0.1, 0.0, 0.4, 1.0),
        (0.05, 0.1, 0.3, 0.4),
        (0.0, 0.5, 0.5, 0.5),
        (0.333333, 0.0, 0.333333, 1.0),
    ]:
        ink = stretch_ink(cell, ideo, letter, tuck=True)
        back = inverse_cell_from_ink(ink, ideo=ideo, letter_ink=letter, tuck=True)
        assert _approx(back, cell, 1e-4), (cell, back)


def test_nest_roundtrip() -> None:
    wrap = (0.35, 0.0, 0.65, 1.0)
    fit = (0.0, 0.0, 0.80, 1.0)
    local = (0.0, 0.0, 0.333333, 0.5)
    cell = local_to_cell(local, wrap_inner=wrap, fit=fit, toned=True, kind="slot")
    back = cell_to_local(cell, wrap_inner=wrap, fit=fit, toned=True, kind="slot")
    assert _approx(back, local, 1e-5)


def test_toned_s_bottom_radical_and_tone() -> None:
    """Wrap square first, then FIT; tone stays at cell TONE."""
    fit = (0.0, 0.0, 0.80, 1.0)
    wrap = (0.0, 0.0, 1.0, 0.65)
    sem = (0.0, 0.67, 1.0, 0.33)
    tone = (0.84, 0.0, 0.16, 0.30)

    sem_cell = local_to_cell(sem, wrap_inner=None, fit=fit, toned=True, kind="sem")
    assert _approx(sem_cell, (0.0, 0.67, 0.80, 0.33), 1e-5)
    back_sem = cell_to_local(sem_cell, wrap_inner=None, fit=fit, toned=True, kind="sem")
    assert _approx(back_sem, sem, 1e-5)

    tone_cell = local_to_cell(
        tone, wrap_inner=wrap, fit=fit, toned=True, kind="tone"
    )
    assert _approx(tone_cell, tone, 1e-5)
    back_tone = cell_to_local(
        tone_cell, wrap_inner=wrap, fit=fit, toned=True, kind="tone"
    )
    assert _approx(back_tone, tone, 1e-5)


def test_js_port_matches_python() -> None:
    gold = load_golden_vectors()
    js = PKG / "lab" / "ui" / "test_place_golden.mjs"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        # JS port only needs stretch/nest/tone/sem cases
        js_cases = [c for c in gold if c.get("mode") != "fit_to_ink_gap"]
        json.dump(js_cases, f)
        gold_path = Path(f.name)
    proc = subprocess.run(
        ["node", str(js), str(gold_path)],
        capture_output=True,
        text=True,
        cwd=str(REPO),
    )
    gold_path.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise AssertionError(
            f"JS golden failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    report = json.loads(proc.stdout)
    assert report.get("ok"), report


def test_forward_ink_never_leaves_cell() -> None:
    ideo = (50.0, 40.0, 950.0, 880.0)
    letter = (200.0, 120.0, 700.0, 800.0)
    cell = (0.1, 0.2, 0.4, 0.5)
    ink = forward_ink(cell, ideo=ideo, letter_ink=letter, mode="stretch")
    assert ink[0] >= cell[0] - 1e-9
    assert ink[1] >= cell[1] - 1e-9
    assert ink[0] + ink[2] <= cell[0] + cell[2] + 1e-9
    assert ink[1] + ink[3] <= cell[1] + cell[3] + 1e-9


if __name__ == "__main__":
    test_golden_regen_no_diff()
    test_fit_to_ink_gap_is_one_margin()
    test_design_box_for_ink_roundtrip_and_scale()
    test_inverse_roundtrip_stretch()
    test_nest_roundtrip()
    test_toned_s_bottom_radical_and_tone()
    test_forward_ink_never_leaves_cell()
    test_js_port_matches_python()
    print("ok")
