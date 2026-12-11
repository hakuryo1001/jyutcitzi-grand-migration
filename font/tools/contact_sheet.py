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
    return (REPO / rel) if rel else None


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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=None)
    ap.add_argument("--fit-label", default="", help="suffix for sheet filename")
    args = ap.parse_args()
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
