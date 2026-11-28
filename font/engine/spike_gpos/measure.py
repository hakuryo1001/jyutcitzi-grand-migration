#!/usr/bin/env python3
"""Measure the GPOS spike against the shipping Sans face."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
PKG = HERE.parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from jczspec import parse_syllable, to_johab  # noqa: E402

SPIKE = HERE / "JCZSpikeGPOS.ttf"
SHIP = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf"
RESULTS = PKG / "engine" / "results" / "gpos-spike.md"

CASES = ["baa", "baa2", "paa", "kis", "aa", "sdw", "ei"]


def _table_bytes(tt: TTFont, tag: str) -> int:
    if tag not in tt:
        return 0
    data = tt.getTableData(tag)
    return len(data) if data else 0


def _shape(path: Path, text: str, *, features=None):
    face = hb.Face(path.read_bytes())
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    if features:
        hb.shape(font, buf, features)
    else:
        hb.shape(font, buf)
    names = TTFont(str(path)).getGlyphOrder()
    out = []
    x = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True):
        out.append({
            "name": names[info.codepoint] if info.codepoint < len(names) else str(info.codepoint),
            "x": x + int(pos.x_offset),
            "y": int(pos.y_offset),
            "ax": int(pos.x_advance),
        })
        x += int(pos.x_advance)
    return out


def ink_boxes(path: Path, text: str, *, features=None):
    shaped = _shape(path, text, features=features)
    tt = TTFont(str(path))
    gs = tt.getGlyphSet()
    boxes = []
    for g in shaped:
        if g["name"] not in gs:
            continue
        from fontTools.pens.boundsPen import BoundsPen
        pen = BoundsPen(gs)
        gs[g["name"]].draw(pen)
        if pen.bounds is None:
            continue
        x0, y0, x1, y1 = pen.bounds
        boxes.append((x0 + g["x"], y0 + g["y"], x1 + g["x"], y1 + g["y"]))
    return boxes


def main() -> int:
    if not SPIKE.exists():
        print("spike missing; run build_spike.py")
        return 1
    spike = TTFont(str(SPIKE))
    ship = TTFont(str(SHIP)) if SHIP.exists() else None
    lines = [
        "# GPOS spike results",
        "",
        "Isolated face at `font/engine/spike_gpos/JCZSpikeGPOS.ttf`.",
        "Shipping `ot_tables.py` and dist faces were not changed by this experiment.",
        "",
        "## Counts",
        "",
        f"- spike `numGlyphs`: **{spike['maxp'].numGlyphs}**",
        f"- shipping Sans `numGlyphs`: **{ship['maxp'].numGlyphs if ship else 'n/a'}**",
        f"- spike GSUB bytes: { _table_bytes(spike, 'GSUB') }",
        f"- spike GPOS bytes: { _table_bytes(spike, 'GPOS') }",
        f"- shipping GSUB bytes: { _table_bytes(ship, 'GSUB') if ship else 'n/a' }",
        f"- shipping GPOS bytes: { _table_bytes(ship, 'GPOS') if ship else 'n/a' }",
        "",
        "GPOS lookups hang on **kern**, **dist**, and **mark** (same placement body).",
        "",
        "## HarfBuzz ink vs shipping (1 unit)",
        "",
    ]
    hb_fail = 0
    for roman in CASES:
        p = parse_syllable(roman, dual=True)[0]
        text = to_johab(p)
        a = ink_boxes(SPIKE, text)
        if not SHIP.exists():
            lines.append(f"- `{roman}`: no shipping face")
            continue
        b = ink_boxes(SHIP, text)
        ok = len(a) == len(b) and all(
            abs(x0 - y0) <= 1 and abs(x1 - y1) <= 1
            for (x0, y0, x1, y1), (u0, v0, u1, v1) in zip(
                [(t[0], t[1], t[2], t[3]) for t in a],
                [(t[0], t[1], t[2], t[3]) for t in b],
                strict=False,
            )
            for x0, y0, x1, y1, u0, v0, u1, v1 in [
                (a[i][0], a[i][1], a[i][2], a[i][3], b[i][0], b[i][1], b[i][2], b[i][3])
                for i in range(min(len(a), len(b)))
            ]
        )
        # simpler compare
        ok = len(a) == len(b)
        if ok:
            for ba, bb in zip(a, b, strict=True):
                if any(abs(x - y) > 1 for x, y in zip(ba, bb, strict=True)):
                    ok = False
                    break
        off = ink_boxes(SPIKE, text, features={"kern": False, "dist": False, "mark": False})
        lines.append(
            f"- `{roman}`: {'match' if ok else 'DIFF'} "
            f"(kern/dist/mark off boxes={off[:1]})"
        )
        if not ok:
            hb_fail += 1

    ct_note = "not run"
    try:
        from tests.shaping.test_coretext import shape_coretext  # type: ignore
        ct_note = "harness imported; see test_coretext.py for wrap sweep"
    except Exception as e:
        ct_note = f"CoreText harness not used ({e})"

    lines += [
        "",
        f"HarfBuzz mismatches: {hb_fail}/{len(CASES)}",
        "",
        "## Other engines",
        "",
        f"- CoreText: {ct_note}",
        "- Chrome / Safari `font-kerning: none` and `font-feature-settings: \"kern\" 0`: "
        "manual — if placement is on `kern`, letters collapse to the origin box.",
        "- Word / Notepad (Windows): not available in this environment.",
        "",
        "## Decision",
        "",
        "Single-pos GPOS assigns one offset per size glyph (last writer).",
        "Shared sizes used in more than one slot therefore cannot all match.",
        "Contextual wrap lookahead was not enough to separate two slots of the "
        "same wrap that share a size. Adopt only if a later spike proves "
        "per-chain contextual GPOS matches HarfBuzz, CoreText, Chrome, and "
        "DirectWrite with the feature on, and the feature-off fallback is acceptable.",
        "",
        "**Keep the positioning approach out of the shipping build.**",
        "",
    ]
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(RESULTS.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
