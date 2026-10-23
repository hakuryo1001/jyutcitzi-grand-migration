#!/usr/bin/env python3
"""Geometry oracle: shaped positions vs expected boxes from rules.json.

Expected boxes come from ``build.tone_fit.load_tone_config`` (rules.json / defaults)
and the build report's ``cell_frame`` (host ideo ink). Host-parity compares johab
ink against a reference Honzi from the letter-source font.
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
from jczspec.johab import letter_char  # noqa: E402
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

HOST_REF = "漢"  # CJK Unified Ideograph — baseline / ink reference
TONE_ASC_MARGIN = 8.0
# Soft tolerance for ink-in-box / host parity (engine rounding / tuck / PAD).
TOL = 40.0
# Full-cell johab ink must sit within this of host Honzi vertical band.
HOST_Y_TOL = 80.0

# Representative romanizations covering the 35-shape families.
SHAPE_ROMANS = [
    ("ei", 0, "U"),
    ("s", 0, "U"),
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
    ("1", "\u0315"),
    ("2", "\u0301"),
    ("4", "\u0308"),
    ("6", "\u3099"),
]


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


def load_report(font_path: Path) -> dict:
    report = font_path.with_suffix(".report.json")
    if report.exists():
        return json.loads(report.read_text(encoding="utf-8"))
    return {}


def cell_frame_from_report(report: dict) -> tuple[float, float, float, float]:
    """Font-unit (x0,y0,x1,y1) for the johab cell — prefer report, else ideo, else em."""
    if report.get("cell_frame"):
        return tuple(float(x) for x in report["cell_frame"])  # type: ignore
    if report.get("ideo_box"):
        return tuple(float(x) for x in report["ideo_box"])  # type: ignore
    return (0.0, 0.0, 1000.0, 1000.0)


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


def cluster_ink(glyphs: list[ShapedGlyph]) -> tuple[float, float, float, float] | None:
    boxes = [absolute_ink(g) for g in glyphs]
    boxes = [b for b in boxes if b is not None]
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def unit_to_font_box(
    box: tuple[float, float, float, float],
    frame: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    """Unit square (y down) → font units inside cell frame (y up)."""
    ux, uy, uw, uh = box
    ix0, iy0, ix1, iy1 = frame
    iw = max(ix1 - ix0, 1e-6)
    ih = max(iy1 - iy0, 1e-6)
    x0 = ix0 + ux * iw
    x1 = ix0 + (ux + uw) * iw
    y1 = iy1 - uy * ih
    y0 = iy1 - (uy + uh) * ih
    return (x0, y0, x1, y1)


def ink_in_frame(
    ink: tuple[float, float, float, float],
    frame: tuple[float, float, float, float],
    *,
    tol: float = TOL,
) -> bool:
    x0, y0, x1, y1 = ink
    fx0, fy0, fx1, fy1 = frame
    return (
        x0 >= fx0 - tol
        and x1 <= fx1 + tol
        and y0 >= fy0 - tol
        and y1 <= fy1 + tol
    )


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


def check_ink_in_cell(
    glyphs: list[ShapedGlyph],
    frame: tuple[float, float, float, float],
) -> list[str]:
    fails: list[str] = []
    for g in glyphs:
        ink = absolute_ink(g)
        if ink is None:
            continue
        if not ink_in_frame(ink, frame):
            fails.append(f"{g.name} ink {ink} outside cell frame {frame} (x={g.x:.1f})")
    return fails


def check_ascender(glyphs: list[ShapedGlyph], typo_asc: float) -> list[str]:
    fails: list[str] = []
    limit = typo_asc - TONE_ASC_MARGIN + TOL
    for g in glyphs:
        ink = absolute_ink(g)
        if ink is None:
            continue
        if ink[3] > limit:
            fails.append(
                f"{g.name} ink top {ink[3]:.1f} above typo ascender "
                f"{typo_asc}−{TONE_ASC_MARGIN} (limit {limit:.1f})"
            )
    return fails


def host_ref_ink(letter_source: Path, ch: str = HOST_REF) -> tuple[float, float, float, float] | None:
    """Ink bbox of a reference Honzi in the host letter-source font (font units)."""
    if not letter_source.exists():
        return None
    tt = TTFont(str(letter_source))
    cmap = tt.getBestCmap() or {}
    cp = ord(ch)
    if cp not in cmap:
        return None
    name = cmap[cp]
    gs = tt.getGlyphSet()
    from fontTools.pens.boundsPen import BoundsPen

    bp = BoundsPen(gs)
    gs[name].draw(bp)
    if bp.bounds is None:
        return None
    return tuple(float(x) for x in bp.bounds)  # type: ignore


def check_host_parity(
    glyphs: list[ShapedGlyph],
    host_ink: tuple[float, float, float, float] | None,
    *,
    tol: float = HOST_Y_TOL,
) -> list[str]:
    """Single full-cell carriers must share the host Honzi vertical band.

    Multi-slot stacks (unary / CC) only fill their slots' ink, so yMin/yMax
    need not match 漢 — those are covered by ink-in-cell + ascender checks.
    """
    if host_ink is None:
        return []
    ink_glyphs = [g for g in glyphs if absolute_ink(g) is not None]
    # Classical cache / linear full cell: one ink glyph carrying the em.
    if len(ink_glyphs) != 1:
        return []
    if abs(ink_glyphs[0].ax - 1000) > 1.0:
        return []
    ink = absolute_ink(ink_glyphs[0])
    if ink is None:
        return []
    hy0, hy1 = host_ink[1], host_ink[3]
    iy0, iy1 = ink[1], ink[3]
    fails: list[str] = []
    if abs(iy0 - hy0) > tol:
        fails.append(f"cluster yMin {iy0:.1f} vs host {hy0:.1f} (Δ={iy0 - hy0:.1f})")
    if abs(iy1 - hy1) > tol:
        fails.append(f"cluster yMax {iy1:.1f} vs host {hy1:.1f} (Δ={iy1 - hy1:.1f})")
    return fails


def letter_source_for_base(base: str) -> Path | None:
    man = PKG / "engine" / "full.json"
    if not man.exists():
        return None
    data = json.loads(man.read_text(encoding="utf-8"))
    bases = data.get("bases") or {}
    cfg = bases.get(base) or {}
    rel = cfg.get("letter_source")
    if not rel:
        return None
    return REPO / rel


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
                    "parity": digit == "",  # host parity on toneless full cells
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
                        "parity": digit == "",
                    }
                )
    p = parse_syllable("aa1", dual=True)[0]
    from jczspec.inventory import UNARY_MARK

    cases.append(
        {
            "label": "linear-aa1",
            "text": letter_char(UNARY_MARK) + letter_char(p.nucleus) + p.tone,
            "tone": p.tone,
            "kind": "linear",
            "parity": False,
        }
    )
    from jczspec.johab import letter_cp

    p0 = parse_syllable("baa", dual=True)[0]
    legacy = chr(letter_cp("'"))
    cases.append(
        {
            "label": "baa+legacy-SPUA-tone1",
            "text": to_johab(p0) + legacy,
            "tone": legacy,
            "kind": "legacy",
            "parity": False,
        }
    )
    p1 = parse_syllable("baa1", dual=True)[0]
    radical = "\u4ebb"  # 亻
    cases.append(
        {
            "label": "baa1+ZWJ+radical-reorder",
            "text": to_johab(p1) + "\u200d" + radical,
            "tone": p1.tone,
            "kind": "reorder",
            "parity": False,
        }
    )

    # Wrap sweep: one radical per family×thickness on representative shapes.
    # Toneless classical dual (baa) is the regression that the FEA order fix covers.
    from jczspec.semanophores import load_classified_inventory
    from jczspec.wrap_encode import encode_semanophore

    inv = load_classified_inventory()
    wrap_samples: list[tuple[str, str]] = []
    for slot_info in inv["slots"]:
        wrap = slot_info["slot"]
        by_class = slot_info.get("by_class")
        if by_class:
            for th, chars in by_class.items():
                # 𰃦 (s-cap medium) has no outline; that thickness is not emitted.
                present = [c for c in chars if c != "𰃦"]
                if present:
                    wrap_samples.append(
                        (f"{wrap}/{th}", encode_semanophore(present[0], wrap))
                    )
        elif slot_info.get("radicals"):
            wrap_samples.append(
                (wrap, encode_semanophore(slot_info["radicals"][0], wrap))
            )

    for syl in ("baa", "baa2", "sdw", "kis", "aa"):
        p = parse_syllable(syl, dual=True)[0]
        for form_name, base in (
            ("zwj", to_johab(p)),
            ("seat", to_johab_commit(p)),
        ):
            for tag, encoded in wrap_samples:
                cases.append(
                    {
                        "label": f"{syl}/{form_name}/{tag}",
                        "text": base + "\u200d" + encoded,
                        "tone": p.tone or None,
                        "kind": "wrap",
                        "parity": False,
                    }
                )
    return cases


def run_oracle(font_path: Path, base: str, *, expect_green: bool = True) -> int:
    if not font_path.exists():
        print(f"MISSING {font_path}")
        return 1
    cfg = load_tone_config(base)
    report = load_report(font_path)
    frame = cell_frame_from_report(report)
    metrics = report.get("metrics") or {}
    typo_asc = float(metrics.get("ascent") or 880)
    src = letter_source_for_base(base)
    host_ink = host_ref_ink(src) if src else None

    print(
        f"=== {base} tone source={cfg['source']} fit={cfg['fit']} tone={cfg['box']} "
        f"cell={report.get('cell_mode', cfg.get('cell_frame'))} frame={frame} ==="
    )
    print(f"uharfbuzz={hb.version_string if hasattr(hb, 'version_string') else '?'}")
    if host_ink:
        print(f"host {HOST_REF} ink={host_ink} from {src}")
    else:
        print(f"WARN: no host ink for {HOST_REF} (src={src})")

    cases = build_corpus()
    fails = 0
    scripts_seen: set[str] = set()
    red_examples: list[str] = []

    for case in cases:
        glyphs, script = shape_run(font_path, case["text"])
        if script:
            scripts_seen.add(str(script))
        meta = tone_meta(case.get("tone"))
        errs = (
            check_carrier_last(glyphs)
            + check_ink_in_cell(glyphs, frame)
            + check_ascender(glyphs, typo_asc)
        )
        if case.get("parity"):
            errs += check_host_parity(glyphs, host_ink)
        if case.get("pair"):
            g2, _ = shape_run(font_path, case["pair"])
            names_a = [g.name for g in glyphs if not g.name.startswith("jcz.J")]
            names_b = [g.name for g in g2 if not g.name.startswith("jcz.J")]
            if [n for n in names_a if n != "jcz.J"] != [n for n in names_b if n != "jcz.J"]:
                a_vars = [
                    n
                    for n in names_a
                    if n.startswith("jcz.v.") or n.startswith("jcz.pre.") or ".T.mk." in n
                ]
                b_vars = [
                    n
                    for n in names_b
                    if n.startswith("jcz.v.") or n.startswith("jcz.pre.") or ".T.mk." in n
                ]
                if a_vars != b_vars and case.get("tone"):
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
        if errs or case["label"] in (
            "baa/spell",
            "baa1/spell",
            "linear-aa1",
            "baa+legacy-SPUA-tone1",
        ):
            print(f"{status} {case['label']} tone={meta} n={len(glyphs)}")
            for e in errs[:3]:
                print("   ", e)

    print(f"scripts_seen={sorted(scripts_seen)}")
    print(f"cases={len(cases)} failures={fails}")
    if red_examples:
        print("--- failing samples ---")
        for line in red_examples:
            print(line)
    out = PKG / "dist" / "oracle_scripts.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "base": base,
                "scripts": sorted(scripts_seen),
                "failures": fails,
                "cases": len(cases),
                "cell_frame": list(frame),
                "host_ref": HOST_REF,
                "host_ink": list(host_ink) if host_ink else None,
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
    # Diagnostic mode: expect failures on a broken build.
    if fails == 0:
        print("UNEXPECTED: oracle was green (expected red baseline)")
        return 1
    print("RED baseline confirmed")
    return 0


def main() -> int:
    expect_green = "--expect-red" not in sys.argv
    rc = 0
    for base, path in FONTS:
        r = run_oracle(path, base, expect_green=expect_green)
        rc = rc or r
    from tests.test_geometry_boxes import main as box_main

    br = box_main()
    if br:
        print("box unit tests failed")
        rc = rc or br
    return rc


if __name__ == "__main__":
    sys.path.insert(0, str(PKG))
    raise SystemExit(main())
