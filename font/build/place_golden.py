#!/usr/bin/env python3
"""Write font/build/place_golden.json — single source for Python ↔ JS place tests.

Committed to the repo. ``test_lab_place.py`` regenerates into a temp file and
fails on any diff. ``golden_vectors`` no longer lives in lab/place.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.compile_real import PAD, TUCK, apply_tuck  # noqa: E402
from build.geometry_docs import cell_tuck_for  # noqa: E402
from build.design_box import fit_to_ink  # noqa: E402
from lab.place import (  # noqa: E402
    cell_to_local,
    design_box_for_ink,
    ink_from_target,
    letter_fracs,
    local_to_cell,
    pad_box,
    stretch_ink,
    svg_transform_for_stretch,
    svg_transform_for_tone,
    target_box,
    tone_ink,
    inverse_cell_from_ink,
)

OUT = Path(__file__).resolve().parent / "place_golden.json"


def _fit_to_ink_gap_case() -> dict:
    """After fit-to-ink, gap between ink and region = exactly tuck + pad.

    design_box = raw ink (no margin). Mapping design_box→region with fracs=full
    fills target_box(cell) = pad(tuck(cell)). The gap from cell edge to ink is
    therefore exactly one tuck (on shared edges) plus pad — never two margins.
    """
    cell = (0.1, 0.0, 0.4, 1.0)
    raw_ink = (200.0, 120.0, 700.0, 800.0)  # font y-up
    design_box = fit_to_ink(raw_ink)
    # Full-frame fracs when design_box is both ideo and letter.
    fracs = letter_fracs(design_box, design_box)
    target = target_box(cell, tuck=True)
    ink_unit = ink_from_target(target, fracs)
    tucked = apply_tuck(cell, tuck=cell_tuck_for(None))
    # Expected: ink_unit == pad(tucked); gap on left = tuck + pad*tucked_w
    left_gap = ink_unit[0] - cell[0]
    expected_left = cell_tuck_for(None) + PAD * tucked[2]
    return {
        "mode": "fit_to_ink_gap",
        "cell": list(cell),
        "raw_ink": list(raw_ink),
        "design_box": list(design_box),
        "fracs": list(fracs),
        "target": list(target),
        "ink": list(ink_unit),
        "PAD": PAD,
        "TUCK": TUCK,
        "left_gap": left_gap,
        "expected_left_gap": expected_left,
        "note": "left_gap must equal TUCK + PAD*tucked_w (one margin only)",
    }


def golden_cases() -> list[dict]:
    ideo = (50.0, 40.0, 950.0, 880.0)  # identity design_box = grid
    letter = (200.0, 120.0, 700.0, 800.0)  # non-identity design_box
    thin = (480.0, 40.0, 520.0, 880.0)  # degenerate-aspect (tall thin)
    tone_src = (550.0, 680.0, 950.0, 880.0)
    cases: list[dict] = []

    cells = [
        (0.0, 0.0, 1.0, 1.0),
        (0.1, 0.0, 0.4, 1.0),
        (0.0, 0.0, 0.333333, 0.5),
        (0.333333, 0.0, 0.333333, 1.0),
        (0.05, 0.1, 0.3, 0.4),
        (0.0, 0.5, 0.5, 0.5),
    ]
    for cell in cells:
        ink = stretch_ink(cell, ideo, letter, tuck=True)
        back = inverse_cell_from_ink(ink, ideo=ideo, letter_ink=letter, tuck=True)
        cases.append(
            {
                "mode": "stretch",
                "label": "non_identity_design_box",
                "cell": list(cell),
                "ideo": list(ideo),
                "design_box": list(letter),
                "letter_ink": list(letter),
                "tuck": True,
                "ink": list(ink),
                "inverse": list(back),
                "target": list(target_box(cell, tuck=True)),
                "svg": svg_transform_for_stretch(cell, ideo, tuck=True, stage_size=1000.0),
            }
        )
        # Identity: design_box == ideo grid
        ink_id = stretch_ink(cell, ideo, ideo, tuck=True)
        cases.append(
            {
                "mode": "stretch",
                "label": "identity_design_box",
                "cell": list(cell),
                "ideo": list(ideo),
                "design_box": list(ideo),
                "letter_ink": list(ideo),
                "tuck": True,
                "ink": list(ink_id),
                "target": list(target_box(cell, tuck=True)),
                "svg": svg_transform_for_stretch(cell, ideo, tuck=True, stage_size=1000.0),
            }
        )

    # Degenerate-aspect atom
    cell = (0.0, 0.0, 0.5, 1.0)
    ink_thin = stretch_ink(cell, ideo, thin, tuck=True)
    cases.append(
        {
            "mode": "stretch",
            "label": "degenerate_aspect",
            "cell": list(cell),
            "ideo": list(ideo),
            "design_box": list(thin),
            "letter_ink": list(thin),
            "tuck": True,
            "ink": list(ink_thin),
            "target": list(target_box(cell, tuck=True)),
            "svg": svg_transform_for_stretch(cell, ideo, tuck=True, stage_size=1000.0),
        }
    )

    # Missing-bounds fallback: letter falls back to full ideo
    cases.append(
        {
            "mode": "stretch",
            "label": "missing_bounds_fallback",
            "cell": [0.1, 0.1, 0.3, 0.4],
            "ideo": list(ideo),
            "design_box": list(ideo),
            "letter_ink": list(ideo),
            "tuck": True,
            "ink": list(stretch_ink((0.1, 0.1, 0.3, 0.4), ideo, ideo, tuck=True)),
            "target": list(target_box((0.1, 0.1, 0.3, 0.4), tuck=True)),
            "svg": svg_transform_for_stretch(
                (0.1, 0.1, 0.3, 0.4), ideo, tuck=True, stage_size=1000.0
            ),
        }
    )

    wrap = (0.35, 0.0, 0.65, 1.0)
    fit = (0.0, 0.0, 0.80, 1.0)
    local = (0.0, 0.0, 0.333333, 0.5)
    cell_w = local_to_cell(local, wrap_inner=wrap, fit=fit, toned=True, kind="slot")
    cases.append(
        {
            "mode": "nest",
            "local": list(local),
            "wrap_inner": list(wrap),
            "fit": list(fit),
            "toned": True,
            "cell": list(cell_w),
            "back_local": list(
                cell_to_local(cell_w, wrap_inner=wrap, fit=fit, toned=True, kind="slot")
            ),
        }
    )

    tone_cell = (0.84, 0.0, 0.16, 0.30)
    cases.append(
        {
            "mode": "tone",
            "cell": list(tone_cell),
            "src_box": list(tone_src),
            "ink": list(tone_ink(tone_cell, tone_src)),
            "svg": svg_transform_for_tone(tone_cell, tone_src, stage_size=1000.0),
        }
    )

    sem = (0.0, 0.0, 0.33, 1.0)
    cases.append(
        {
            "mode": "sem",
            "cell": list(sem),
            "ideo": list(ideo),
            "letter_ink": list(letter),
            "design_box": list(letter),
            "ink": list(stretch_ink(sem, ideo, letter, tuck=True)),
            "svg": svg_transform_for_stretch(sem, ideo, tuck=True),
        }
    )

    sem_bottom = (0.0, 0.67, 1.0, 0.33)
    sem_cell = local_to_cell(
        sem_bottom, wrap_inner=None, fit=fit, toned=True, kind="sem"
    )
    cases.append(
        {
            "mode": "nest",
            "kind": "sem",
            "local": list(sem_bottom),
            "wrap_inner": None,
            "fit": list(fit),
            "toned": True,
            "cell": list(sem_cell),
            "back_local": list(
                cell_to_local(sem_cell, wrap_inner=None, fit=fit, toned=True, kind="sem")
            ),
        }
    )
    tone_local = (0.84, 0.0, 0.16, 0.30)
    wrap_bottom = (0.0, 0.0, 1.0, 0.65)
    tone_cell2 = local_to_cell(
        tone_local, wrap_inner=wrap_bottom, fit=fit, toned=True, kind="tone"
    )
    cases.append(
        {
            "mode": "nest",
            "kind": "tone",
            "local": list(tone_local),
            "wrap_inner": list(wrap_bottom),
            "fit": list(fit),
            "toned": True,
            "cell": list(tone_cell2),
            "back_local": list(
                cell_to_local(
                    tone_cell2,
                    wrap_inner=wrap_bottom,
                    fit=fit,
                    toned=True,
                    kind="tone",
                )
            ),
        }
    )

    cases.append(_fit_to_ink_gap_case())
    cases.extend(_design_box_for_ink_cases())
    return cases


def _design_box_for_ink_cases() -> list[dict]:
    """stretch_ink ↔ design_box_for_ink round-trip, plus larger-visual → smaller frame."""
    cell = (0.0, 0.0, 0.5, 1.0)
    raw = (200.0, 120.0, 700.0, 800.0)
    frame = (50.0, 40.0, 950.0, 880.0)
    visual = stretch_ink(cell, frame, raw, tuck=True)
    recovered = design_box_for_ink(visual, cell, raw, tuck=True)
    fit_visual = stretch_ink(cell, raw, raw, tuck=True)
    vx, vy, vw, vh = fit_visual
    big = (vx - 0.05 * vw, vy - 0.05 * vh, vw * 1.5, vh * 1.5)
    small_frame = design_box_for_ink(big, cell, raw, tuck=True)
    return [
        {
            "mode": "design_box_for_ink",
            "label": "roundtrip",
            "visual": list(visual),
            "cell": list(cell),
            "raw_ink": list(raw),
            "tuck": True,
            "design_box": list(frame),
            "recovered": list(recovered),
        },
        {
            "mode": "design_box_for_ink",
            "label": "larger_visual_smaller_frame",
            "visual": list(big),
            "cell": list(cell),
            "raw_ink": list(raw),
            "tuck": True,
            "design_box": list(small_frame),
            "raw_w": raw[2] - raw[0],
            "frame_w": small_frame[2] - small_frame[0],
            "note": "from fit-to-ink, a larger painted box yields a smaller design_box than raw ink",
        },
    ]


def write_golden(path: Path | None = None) -> Path:
    path = path or OUT
    cases = golden_cases()
    path.write_text(
        json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path


def main() -> None:
    p = write_golden()
    print(f"wrote {p} ({len(golden_cases())} cases)")


if __name__ == "__main__":
    main()
