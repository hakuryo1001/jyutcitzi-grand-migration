#!/usr/bin/env python3
"""Render a contact sheet of johab syllables via hb-view.

Each tile shows johab next to a Honzi neighbour (漢) with a baseline guide
so floating regressions are visible by eye.

Usage:
  PYTHONPATH=font python font/tools/contact_sheet.py
  PYTHONPATH=font python font/tools/contact_sheet.py --fit-label horizontal
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(REPO))

from jczspec import parse_syllable, to_johab
from jczspec.syllable_seat import to_johab_commit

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
    (
        "babelstone-han",
        PKG / "dist" / "babelstone-han" / "JyutcitziJohabBabelstone-Regular.ttf",
    ),
    (
        "tw-kai",
        PKG / "dist" / "tw-kai" / "JyutcitziJohabKai-Regular.ttf",
    ),
]

HONZI = "漢"  # neighbour for baseline comparison (fallback if missing from face)

SHEET_SYLS = [
    "baa", "baa1", "baa2", "baa4", "baa6",
    "zou2", "paa1", "kis1", "paas1", "ei1",
    "sm4", "sdaa1", "as1", "mwui2",
]

WRAP_SAMPLES = [
    ("s-left", "baa1", "亻"),
    ("s-right", "baa1", "攵"),
    ("s-top", "baa1", "艹"),
    ("s-bottom", "baa1", "灬"),
    ("s-surrounding", "baa1", "囗"),
    ("s-cap", "baa1", "門"),
    ("s-top-left-cover", "baa1", "广"),
    ("s-top-right-cover", "baa1", "气"),
    ("s-bottom-left-support", "baa1", "辶"),
]

WRAP_TONE_SLOTS = [
    ("s-cap", "門"),
    ("s-top-right-cover", "气"),
    ("s-top-left-cover", "广"),
    ("s-surrounding", "囗"),
    ("s-top", "艹"),
    ("s-left", "亻"),
    ("s-bottom", "灬"),
]
WRAP_TONE_DIGITS = ("1", "2", "4", "6")
BODY_LATIN = "àáâäē"


def cps_hex(text: str) -> str:
    return ",".join(f"{ord(c):04X}" for c in text)


def render_one(font: Path, text: str, out: Path, size: int = 96) -> bool:
    hb_view = shutil.which("hb-view")
    if not hb_view:
        print("hb-view not found; skip render")
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        hb_view,
        str(font),
        "-u",
        cps_hex(text),
        "--font-size",
        str(size),
        "--margin",
        "8",
        "-o",
        str(out),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("hb-view fail", text, r.stderr[:200])
        return False
    return True


def host_font_for_base(base: str) -> Path | None:
    man = PKG / "engine" / "full.json"
    if not man.exists():
        return None
    import json

    data = json.loads(man.read_text(encoding="utf-8"))
    cfg = (data.get("bases") or {}).get(base) or {}
    rel = cfg.get("letter_source")
    if not rel:
        return None
    from build.sources import resolve_letter_source

    return resolve_letter_source(rel)


def pair_with_honzi(
    johab_png: Path,
    host: Path | None,
    out: Path,
    *,
    label: str = "",
    size: int = 96,
) -> bool:
    """Side-by-side johab tile + host 漢, with a shared red baseline."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        out.write_bytes(johab_png.read_bytes())
        return True
    left = Image.open(johab_png).convert("RGB")
    right = None
    if host and host.exists():
        honzi_tile = johab_png.with_name(johab_png.stem + "_honzi.png")
        if render_one(host, HONZI, honzi_tile, size=size):
            right = Image.open(honzi_tile).convert("RGB")
    if right is None:
        right = Image.new("RGB", (left.height, left.height), "white")
    h = max(left.height, right.height)
    w = left.width + right.width + 4
    canvas = Image.new("RGB", (w, h), "white")
    canvas.paste(left, (0, h - left.height))
    canvas.paste(right, (left.width + 4, h - right.height))
    draw = ImageDraw.Draw(canvas)
    # Shared baseline near the bottom of both glyphs.
    y = h - 12
    draw.line([(0, y), (w, y)], fill=(220, 40, 40), width=2)
    if label:
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
        draw.text((4, 2), label, fill=(40, 40, 40), font=font)
    canvas.save(out)
    return True


def stitch(pngs: list[Path], out: Path, cols: int = 7) -> None:
    try:
        from PIL import Image
    except ImportError:
        print("Pillow missing; leaving individual tiles")
        return
    ims = [Image.open(p).convert("RGB") for p in pngs if p.exists()]
    if not ims:
        return
    tw = max(i.width for i in ims)
    th = max(i.height for i in ims)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 8) + 8, rows * (th + 8) + 8), "white")
    for i, im in enumerate(ims):
        r, c = divmod(i, cols)
        sheet.paste(im, (8 + c * (tw + 8), 8 + r * (th + 8)))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print("wrote", out, sheet.size)


def _ink_box(glyph):
    from fontTools.pens.boundsPen import BoundsPen

    bp = BoundsPen(None)
    try:
        glyph.draw(bp, None)
    except TypeError:
        glyph.draw(bp)
    return bp.bounds


def stroke_compare(base: str) -> dict:
    """Draw the same components with and without stem compensation.

    Writes ``font/dist/<base>/sheet_stroke.png`` and returns the measurements
    recorded in ``font/engine/results/stroke-weight.json``.
    """
    import json

    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw

    from build import stroke_comp
    from build.compile_real import glyph_bounds, place_from_draw
    from build.design_box import resolve_design_box
    from build.geometry_docs import design_grid_for
    from build.sources import resolve_letter_source
    from build.stems import glyph_polygons, measure_polygons

    man = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    cfg = (man.get("bases") or {}).get(base) or {}
    src_path = resolve_letter_source(cfg.get("letter_source"))
    if src_path is None:
        base_cfg = json.loads((PKG / "bases" / f"{base}.json").read_text(encoding="utf-8"))
        src_path = resolve_letter_source(base_cfg.get("letter_source"))
    if src_path is None:
        raise SystemExit(f"{base}: no letter source")
    font = TTFont(str(src_path))
    gs = font.getGlyphSet()
    cmap = font.getBestCmap() or {}
    upm = int(font["head"].unitsPerEm)
    stroke_comp.configure(base)
    grid = design_grid_for(base)["font"]
    samples = [ch for ch in "口木十目日" if ord(ch) in cmap]
    boxes = {
        "full": (0.0, 0.0, 1.0, 1.0),
        "narrow": (0.0, 0.0, 0.42, 1.0),
        "short": (0.0, 0.0, 1.0, 0.42),
    }
    rows = []
    tiles = []
    cell = 180

    def render(glyph) -> Image.Image:
        from build.stems import _h_crossings

        im = Image.new("L", (cell, cell), 255)
        polys = glyph_polygons(glyph, tol=1.2)
        bounds = _ink_box(glyph)
        if bounds is None or not polys:
            return im
        x0, y0, x1, y1 = bounds
        span = max(x1 - x0, y1 - y0, 1.0)
        pad = 8
        s = (cell - 2 * pad) / span
        # Even-odd scanlines so counters (口, 日) stay white.
        pix = im.load()
        for py in range(pad, cell - pad):
            fy = y1 - (py - pad) / s
            cuts = _h_crossings(polys, fy)
            for i in range(0, len(cuts) - 1, 2):
                xa = int(pad + (cuts[i] - x0) * s)
                xb = int(pad + (cuts[i + 1] - x0) * s)
                xa = max(0, min(cell - 1, xa))
                xb = max(0, min(cell, xb))
                for px in range(xa, xb):
                    pix[px, py] = 0
        return im

    for ch in samples:
        name = cmap[ord(ch)]
        src_box = resolve_design_box(base, ch, source="font")

        def draw(pen, _gs=gs, _name=name):
            _gs[_name].draw(pen)

        for label, box in boxes.items():
            before = place_from_draw(
                draw, box, src_box=src_box, src_upm=upm, compensate=False,
                cell_frame=grid, atom=ch,
            )
            after = place_from_draw(
                draw, box, src_box=src_box, src_upm=upm, compensate=True,
                cell_frame=grid, atom=ch,
            )
            sb = measure_polygons(glyph_polygons(before), upm=float(upm))
            sa = measure_polygons(glyph_polygons(after), upm=float(upm))
            rows.append({
                "atom": ch,
                "box": label,
                "before": sb,
                "after": sa,
            })
            pair = Image.new("RGB", (cell * 2 + 6, cell), "white")
            pair.paste(render(before).convert("RGB"), (0, 0))
            pair.paste(render(after).convert("RGB"), (cell + 6, 0))
            tiles.append((f"{ch} {label}", pair))

    if tiles:
        tw = tiles[0][1].width
        th = tiles[0][1].height
        cols = 3
        label_h = 16
        rows_n = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (tw + 8) + 8, rows_n * (th + label_h + 8) + 8), "white")
        pen = ImageDraw.Draw(sheet)
        for i, (label, im) in enumerate(tiles):
            r, c = divmod(i, cols)
            x = 8 + c * (tw + 8)
            y = 8 + r * (th + label_h + 8)
            pen.text((x, y), label, fill=(40, 40, 40))
            sheet.paste(im, (x, y + label_h))
        out = PKG / "dist" / base / "sheet_stroke.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out)
        print("wrote", out)

    host = stroke_comp.state()
    return {
        "base": base,
        "host": {"v": host.get("host_v"), "h": host.get("host_h")},
        "k": host.get("k"),
        "samples": rows,
    }


def write_stroke_report(bases: list[str]) -> Path:
    import json

    payload = {"faces": [stroke_compare(b) for b in bases]}
    out = PKG / "engine" / "results" / "stroke-weight.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=None)
    ap.add_argument("--fit-label", default="", help="suffix for sheet filename")
    ap.add_argument(
        "--stroke-compare",
        action="store_true",
        help="draw each sample before and after stem compensation",
    )
    args = ap.parse_args()
    if args.stroke_compare:
        bases = [args.base] if args.base else [name for name, _ in FONTS]
        write_stroke_report(bases)
        return 0
    hb_view = shutil.which("hb-view")
    if not hb_view:
        print("FAIL: hb-view required")
        return 1

    fonts = FONTS
    if args.base:
        fonts = [f for f in FONTS if f[0] == args.base]
    for base, font in fonts:
        if not font.exists():
            print("SKIP missing", font)
            continue
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            tiles: list[Path] = []
            host = host_font_for_base(base)
            for syl in SHEET_SYLS:
                parses = parse_syllable(syl, dual=True)
                if not parses:
                    continue
                p = parses[0]
                raw = td_path / f"{syl}_raw.png"
                tile = td_path / f"{syl}.png"
                if render_one(font, to_johab_commit(p), raw):
                    if pair_with_honzi(raw, host, tile, label=syl):
                        tiles.append(tile)
            zwj = "\u200d"
            for slot, syl, rad in WRAP_SAMPLES:
                parses = parse_syllable(syl, dual=True)
                if not parses:
                    continue
                text = to_johab_commit(parses[0]) + zwj + rad
                raw = td_path / f"wrap_{slot}_raw.png"
                tile = td_path / f"wrap_{slot}.png"
                if render_one(font, text, raw):
                    if pair_with_honzi(raw, host, tile, label=slot):
                        tiles.append(tile)
            for slot, rad in WRAP_TONE_SLOTS:
                for digit in WRAP_TONE_DIGITS:
                    parses = parse_syllable(f"baa{digit}", dual=True)
                    if not parses:
                        continue
                    text = to_johab_commit(parses[0]) + zwj + rad
                    raw = td_path / f"wt_{slot}_{digit}_raw.png"
                    tile = td_path / f"wt_{slot}_{digit}.png"
                    if render_one(font, text, raw):
                        if pair_with_honzi(raw, host, tile, label=f"{slot}/{digit}"):
                            tiles.append(tile)
            attr_left = to_johab_commit(parse_syllable("baa1", dual=True)[0])
            attr_right = to_johab_commit(parse_syllable("baa", dual=True)[0]) + zwj + "亻"
            raw = td_path / "attr_raw.png"
            tile = td_path / "attr.png"
            if render_one(font, attr_left + attr_right, raw):
                if pair_with_honzi(raw, host, tile, label="attr baa1+亻"):
                    tiles.append(tile)
            for size in (14, 16):
                parts = []
                for d in "12345678":
                    p = parse_syllable(f"baa{d}", dual=True)
                    if p:
                        parts.append(to_johab_commit(p[0]))
                raw = td_path / f"body_{size}_raw.png"
                tile = td_path / f"body_{size}.png"
                if render_one(font, "".join(parts) + BODY_LATIN, raw, size=size):
                    if pair_with_honzi(raw, host, tile, label=f"{size}px", size=size):
                        tiles.append(tile)
            suffix = f"_{args.fit_label}" if args.fit_label else ""
            out = PKG / "dist" / base / f"sheet{suffix}.png"
            stitch(tiles, out, cols=7)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
