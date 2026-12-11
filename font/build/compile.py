#!/usr/bin/env python3
"""Compile stand-alone TrueType johab font from a slice or full manifest.

For P1 slice: geometric dummies (proves pipeline). Real outlines replace dummies at P3.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from build.make_fea import generate_fea  # noqa: E402
from build.gen_variants import variants_for_slice  # noqa: E402

UPM, ASC, DESC = 1000, 880, -120
H = ASC - DESC
PAD = 0.04


def to_font(box):
    # box is x,y,w,h top-left y-down in unit square
    if len(box) == 4:
        x, y, w, h = box
        u0, v0, u1, v1 = x, y, x + w, y + h
    else:
        u0, v0, u1, v1 = box
    return (u0 * UPM, ASC - v1 * H, u1 * UPM, ASC - v0 * H)


def padded(b):
    x0, y0, x1, y1 = b
    dx, dy = (x1 - x0) * PAD, (y1 - y0) * PAD
    return (x0 + dx, y0 + dy, x1 - dx, y1 - dy)


def poly(pen, pts):
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


SHAPES = {
    "比": "solid", "并": "ring", "乍": "tri", "介": "cross",
    "亻": "bars", "艹": "diamond",
}


def draw(pen, shape, unit_box):
    x0, y0, x1, y1 = padded(to_font(unit_box if len(unit_box) == 4 and unit_box[2] <= 1.5
                                    else unit_box))
    # normalize box format
    if len(unit_box) == 4:
        x, y, w, h = unit_box
        unit_box = (x, y, x + w, y + h)
    x0, y0, x1, y1 = padded(to_font_xyxy(unit_box))
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    if shape == "solid":
        poly(pen, [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
    elif shape == "ring":
        poly(pen, [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
        ww, hh = (x1 - x0) * 0.28, (y1 - y0) * 0.28
        poly(pen, [(x0 + ww, y0 + hh), (x1 - ww, y0 + hh), (x1 - ww, y1 - hh), (x0 + ww, y1 - hh)])
    elif shape == "tri":
        poly(pen, [(x0, y0), (xm, y1), (x1, y0)])
    elif shape == "cross":
        tx, ty = (x1 - x0) * 0.17, (y1 - y0) * 0.17
        poly(pen, [(xm - tx, y0), (xm - tx, y1), (xm + tx, y1), (xm + tx, y0)])
        poly(pen, [(x0, ym - ty), (x0, ym + ty), (x1, ym + ty), (x1, ym - ty)])
    elif shape == "bars":
        hh = (y1 - y0) * 0.18
        poly(pen, [(x0, y0 + hh), (x0, y0 + 2 * hh), (x1, y0 + 2 * hh), (x1, y0 + hh)])
        poly(pen, [(x0, y1 - 2 * hh), (x0, y1 - hh), (x1, y1 - hh), (x1, y1 - 2 * hh)])
    elif shape == "diamond":
        poly(pen, [(xm, y0), (x0, ym), (xm, y1), (x1, ym)])
    else:
        poly(pen, [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])


def to_font_xyxy(b):
    u0, v0, u1, v1 = b
    return (u0 * UPM, ASC - v1 * H, u1 * UPM, ASC - v0 * H)


def compile_slice(sl: dict, out: Path, family: str = "JCZ Johab Slice") -> Path:
    glyphs_meta = variants_for_slice(sl)
    glyphs, adv, order = {}, {}, [".notdef"]
    cmap = {}

    def add(name, shape=None, box=None, advance=0, cp=None):
        pen = TTGlyphPen(None)
        if shape and box is not None:
            # convert x,y,w,h to xyxy
            if len(box) == 4 and box[2] <= 1.01:
                x, y, w, h = box
                box = (x, y, x + w, y + h)
            draw(pen, shape, box)
        glyphs[name] = pen.glyph()
        adv[name] = advance
        if name not in order:
            order.append(name)
        if cp is not None:
            cmap[cp] = name

    add(".notdef", "ring", (0, 0, 1, 1), 1000)
    for g in glyphs_meta:
        name = g["name"]
        kind = g["kind"]
        atom = g.get("atom")
        shape = SHAPES.get(atom, "solid")
        box = g.get("box")
        if kind in ("joiner", "cell"):
            add(name, advance=g.get("advance", 0), cp=g.get("cp"))
        elif kind == "linear":
            add(name, shape, box or (0, 0, 0.5, 1), g.get("advance", 500), g.get("cp"))
        elif kind == "sem_base":
            add(name, shape, box or (0, 0, 1, 1), 1000, g.get("cp"))
        else:
            add(name, shape, box, 0)

    from jczspec.selectors import selector_codepoints

    for cp, name in selector_codepoints(sl["semanophores"]):
        if name not in glyphs:
            add(name, advance=0, cp=cp)

    fea = generate_fea(
        sl["consonants"], sl["finals"], sl["semanophores"],
        sl.get("templates"), sl.get("wrap_classes"),
    )
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    gt = fb.font["glyf"]
    fb.setupHorizontalMetrics({n: (adv[n], getattr(gt[n], "xMin", 0)) for n in order})
    fb.setupHorizontalHeader(ascent=ASC, descent=DESC)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0,
                usWinAscent=ASC, usWinDescent=-DESC)
    fb.setupPost()
    addOpenTypeFeaturesFromString(fb.font, fea)
    out.parent.mkdir(parents=True, exist_ok=True)
    fb.save(str(out))
    out.with_suffix(".fea").write_text(fea, encoding="utf-8")
    print(f"glyphs={len(order)} -> {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", type=Path, default=PKG / "engine" / "slice.json")
    ap.add_argument("--base", default="source-han-sans-regular")
    ap.add_argument("-o", type=Path, default=None)
    args = ap.parse_args()
    sl = json.loads(args.slice.read_text(encoding="utf-8"))
    out = args.o or (PKG / "dist" / args.base / "JyutcitziJohab-Slice.ttf")
    compile_slice(sl, out)


if __name__ == "__main__":
    main()
