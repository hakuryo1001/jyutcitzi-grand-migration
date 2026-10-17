"""Golden vectors for Lab v3 place transform (Python ↔ JS)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from lab.place import (  # noqa: E402
    cell_to_local,
    forward_ink,
    golden_vectors,
    inverse_cell_from_ink,
    local_to_cell,
    stretch_ink,
)


def _approx(a, b, eps: float = 1e-5) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= eps
    if isinstance(a, dict) and isinstance(b, dict):
        return all(k in b and _approx(a[k], b[k], eps) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_approx(x, y, eps) for x, y in zip(a, b))
    return a == b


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
    # nest(FIT, sem) = (0, 0.67, 0.8, 0.33) — FIT is full-height, width 0.8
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
    import tempfile

    gold = golden_vectors()
    js = PKG / "lab" / "ui" / "test_place_golden.mjs"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(gold, f)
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
    test_inverse_roundtrip_stretch()
    test_nest_roundtrip()
    test_toned_s_bottom_radical_and_tone()
    test_forward_ink_never_leaves_cell()
    test_js_port_matches_python()
    print("ok")
