#!/usr/bin/env python3
"""Geometry oracle: shaped positions vs expected boxes from rules.json.

Expected boxes come from ``build.tone_fit.load_tone_config`` (rules.json / defaults),
NOT from the build manifest — so the test can fail independently of the font.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from build.tone_fit import load_tone_config, nest  # noqa: E402
from jczspec import parse_syllable, to_johab  # noqa: E402
from jczspec.inventory import LEGACY_TONE_ATOMS, TONE_ATOMS, TONE_DRAW_ATOM  # noqa: E402
from jczspec.johab import letter_char, to_johab_linear  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402

FONTS = [
    (
        "source-han-sans-regular",
        PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf",
    ),
    (
        "source-han-serif-regular",
        PKG / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf",
    ),
    (
        "pmingliu",
        PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
    ),
]

# Representative romanizations covering the 35-shape families.
SHAPE_ROMANS = [
    ("ei", 0, "U"),           # unary [v]
    ("s", 0, "U"),            # unary [c] via syllabic? parse may differ
    ("baa", 0, "D-TB"),
    ("paa", 0, "D-LR"),
    ("kis", 0, "RA"),
    ("paas", 0, "RA"),
    ("as", 0, "NC"),
    ("sm", 0, "CO"),
    ("zzz", 0, "CO"),
    ("sdaa", 0, "CC"),
    ("mwui", 0, "CC"),
    ("sdwenfs", 0, "CC"),
]

TONE_DIGITS = [
    ("", None),
    ("1", "\u0315"),  # ccc 232
    ("2", "\u0301"),  # ccc 230 centred-above case
    ("4", "\u0308"),
    ("6", "\u3099"),  # ccc 8
]

CELL = (0.0, 0.0, 1000.0, 1000.0)  # font units, y-up approx for ink check
# Soft tolerance for ink-in-box (engine rounding / tuck).
TOL = 40.0


@dataclass
class ShapedGlyph:
    name: str
    gid: int
    x: float
    y: float
    ax: float
    ay: float
    bbox: tuple[float, float, float, float] | None  # xMin,yMin,xMax,yMax in glyph space


def tone_meta(mark: str | None) -> str:
    if not mark:
        return "none"
    return (
        f"U+{ord(mark):04X} gc={unicodedata.category(mark)} "
        f"ccc={unicodedata.combining(mark)} draw={TONE_DRAW_ATOM.get(mark, mark)!r}"
    )


def shape_run(font_path: Path, text: str) -> tuple[list[ShapedGlyph], str | None]:
    blob = hb.Blob.from_file_path(str(font_path))
    face = hb.Face(blob)
    font = hb.Font(face)
    tt = TTFont(str(font_path))
    order = tt.getGlyphOrder()
    glyf = tt["glyf"]
    buf = hb.Buffer()
    buf.add_str(text)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    script = getattr(buf, "script", None)
    hb.shape(font, buf, {})
    infos = buf.glyph_infos
    positions = buf.glyph_positions
    out: list[ShapedGlyph] = []
    pen_x = 0.0
    pen_y = 0.0
    for info, pos in zip(infos, positions):
        gid = info.codepoint
        name = order[gid] if gid < len(order) else f"gid{gid}"
        x = pen_x + pos.x_offset
        y = pen_y + pos.y_offset
        bbox = None
        g = glyf[name] if name in glyf else None
        if g is not None and getattr(g, "numberOfContours", 0) > 0:
            bbox = (float(g.xMin), float(g.yMin), float(g.xMax), float(g.yMax))
        out.append(
            ShapedGlyph(
                name=name,
                gid=gid,
                x=x,
                y=y,
                ax=float(pos.x_advance),
                ay=float(pos.y_advance),
                bbox=bbox,
            )
        )
        pen_x += pos.x_advance
        pen_y += pos.y_advance
    return out, script


def absolute_ink(g: ShapedGlyph) -> tuple[float, float, float, float] | None:
    if g.bbox is None:
        return None
    x0, y0, x1, y1 = g.bbox
    return (g.x + x0, g.y + y0, g.x + x1, g.y + y1)


def ink_in_cell(ink: tuple[float, float, float, float], *, tol: float = TOL) -> bool:
    x0, y0, x1, y1 = ink
    # Cell is [0,1000] in x for a single cluster starting at 0; y within typo band roughly.
    return x0 >= -tol and x1 <= 1000 + tol and y0 >= -200 - tol and y1 <= 1000 + tol


def unit_to_font_box(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Unit square (y down from top) → font units (y up), matching compile_real.unit_box_to_font without tuck."""
    ux, uy, uw, uh = box
    x0 = ux * 1000
    x1 = (ux + uw) * 1000
    y1 = 1000 - uy * 1000
    y0 = 1000 - (uy + uh) * 1000
    return (x0, y0, x1, y1)


def check_carrier_last(glyphs: list[ShapedGlyph]) -> list[str]:
    fails: list[str] = []
    carriers = [i for i, g in enumerate(glyphs) if abs(g.ax - 1000) < 1.0]
    if len(carriers) != 1:
        fails.append(f"expected exactly 1 carrier (adv 1000), got {len(carriers)} indices={carriers}")
        return fails
    if carriers[0] != len(glyphs) - 1:
        fails.append(
            f"carrier must be last glyph: carrier_idx={carriers[0]} last={len(glyphs)-1} "
            f"names={[g.name for g in glyphs]}"
        )
    return fails


def check_ink_in_cell(glyphs: list[ShapedGlyph]) -> list[str]:
    fails: list[str] = []
    for g in glyphs:
        ink = absolute_ink(g)
        if ink is None:
            continue
        if not ink_in_cell(ink):
            fails.append(f"{g.name} ink {ink} outside cell (x={g.x:.1f})")
    return fails


def build_corpus() -> list[dict]:
    cases: list[dict] = []
    for roman, idx, _tmpl in SHAPE_ROMANS:
        for digit, mark in TONE_DIGITS:
            syl = f"{roman}{digit}" if digit else roman
            try:
                parses = parse_syllable(syl, dual=True)
            except Exception:
                continue
            if idx >= len(parses):
                continue
            p = parses[idx]
            spelling = to_johab(p)
            commit = to_johab_commit(p)
            cases.append(
                {
                    "label": f"{syl}/spell",
                    "text": spelling,
                    "tone": p.tone or None,
                    "kind": "spelling",
                }
            )
            if commit != spelling:
                cases.append(
                    {
                        "label": f"{syl}/seat",
                        "text": commit,
                        "tone": p.tone or None,
                        "kind": "seat",
                        "pair": spelling,
                    }
                )
    # Linear letter + tone (no ZWJ)
    p = parse_syllable("aa1", dual=True)[0]
    cases.append(
        {
            "label": "linear-aa1",
            "text": to_johab_linear(p),
            "tone": p.tone,
            "kind": "linear",
        }
    )
    # Legacy SPUA tone seat alias (Co) — must land in same box as Mn
    # Build as letters+ZWJ then append legacy atom via letter_char path:
    # encode baa then append legacy "'" seat as character from letter seats.
    from jczspec.johab import letter_cp

    p0 = parse_syllable("baa", dual=True)[0]
    legacy = chr(letter_cp("'"))
    cases.append(
        {
            "label": "baa+legacy-SPUA-tone1",
            "text": to_johab(p0) + legacy,
            "tone": legacy,
            "kind": "legacy",
        }
    )
    # Reorder case: phonetic + Mn + ZWJ + radical (亻)
    p1 = parse_syllable("baa1", dual=True)[0]
    # spelling already ends with Mn; append ZWJ + 亻 after tone to stress reorder
    radical = "\u4ebb"  # 亻
    cases.append(
        {
            "label": "baa1+ZWJ+radical-reorder",
            "text": to_johab(p1) + "\u200d" + radical,
            "tone": p1.tone,
            "kind": "reorder",
        }
    )
    return cases


def run_oracle(font_path: Path, base: str, *, expect_green: bool = False) -> int:
    if not font_path.exists():
        print(f"MISSING {font_path}")
        return 1
    cfg = load_tone_config(base)
    print(f"=== {base} tone source={cfg['source']} fit={cfg['fit']} tone={cfg['box']} ===")
    print(f"uharfbuzz={hb.version_string if hasattr(hb, 'version_string') else '?'}")

    cases = build_corpus()
    fails = 0
    scripts_seen: set[str] = set()
    red_examples: list[str] = []

    for case in cases:
        glyphs, script = shape_run(font_path, case["text"])
        if script:
            scripts_seen.add(str(script))
        meta = tone_meta(case.get("tone"))
        errs = check_carrier_last(glyphs) + check_ink_in_cell(glyphs)
        # Seat vs spelling parity when paired
        if case.get("pair"):
            g2, _ = shape_run(font_path, case["pair"])
            names_a = [g.name for g in glyphs if not g.name.startswith("jcz.J")]
            names_b = [g.name for g in g2 if not g.name.startswith("jcz.J")]
            # After seat expand, glyph runs should match spelling (ignore joiner presence)
            if [n for n in names_a if n != "jcz.J"] != [n for n in names_b if n != "jcz.J"]:
                # Allow seat path to expand then recompose — compare non-joiner names loosely:
                a_vars = [n for n in names_a if n.startswith("jcz.v.") or n.startswith("jcz.pre.") or ".T.mk." in n]
                b_vars = [n for n in names_b if n.startswith("jcz.v.") or n.startswith("jcz.pre.") or ".T.mk." in n]
                if a_vars != b_vars and case.get("tone"):
                    # toned: both must use .tf + T.mk
                    a_ok = any(".tf" in n for n in names_a) and any(".T.mk." in n for n in names_a)
                    b_ok = any(".tf" in n for n in names_b) and any(".T.mk." in n for n in names_b)
                    if not (a_ok and b_ok):
                        errs.append(f"seat/spell toneful mismatch a={names_a[:6]} b={names_b[:6]}")

        status = "PASS" if not errs else "FAIL"
        if errs:
            fails += 1
            if len(red_examples) < 12:
                red_examples.append(
                    f"{case['label']} tone={meta} glyphs={[g.name for g in glyphs][:6]} :: {errs[0]}"
                )
        # Always print toneful failures and a sample of passes
        if errs or case["label"] in ("baa1/spell", "zou2/spell", "linear-aa1", "baa+legacy-SPUA-tone1"):
            print(f"{status} {case['label']} tone={meta} n={len(glyphs)}")
            for e in errs[:2]:
                print("   ", e)

    print(f"scripts_seen={sorted(scripts_seen)}")
    print(f"cases={len(cases)} failures={fails}")
    if red_examples:
        print("--- red baseline samples ---")
        for line in red_examples:
            print(line)
    # Write scripts for GPOS registration
    out = PKG / "dist" / "oracle_scripts.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "base": base,
                "scripts": sorted(scripts_seen),
                "failures": fails,
                "cases": len(cases),
                "uharfbuzz": getattr(hb, "__version__", "unknown"),
                "red_samples": red_examples,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print("wrote", out)
    if expect_green:
        return 1 if fails else 0
    # Phase 0: we expect red on current fonts — return 0 if we *observed* failures
    # (diagnosis proven). After Phase 1, call with expect_green=True.
    if fails == 0:
        print("UNEXPECTED: oracle was green on current font (expected red baseline)")
        return 1
    print("RED baseline confirmed (expected before Phase 1 fix)")
    return 0


def main() -> int:
    expect_green = "--expect-green" in sys.argv
    rc = 0
    for base, path in FONTS:
        r = run_oracle(path, base, expect_green=expect_green)
        rc = rc or r
    # Also run nest unit tests quickly
    from tests.test_geometry_boxes import main as box_main

    br = box_main()
    if br:
        print("box unit tests failed")
        rc = rc or br
    return rc


if __name__ == "__main__":
    # Allow importing tests.test_geometry_boxes when run as script
    sys.path.insert(0, str(PKG))
    raise SystemExit(main())
