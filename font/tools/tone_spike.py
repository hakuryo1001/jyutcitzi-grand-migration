#!/usr/bin/env python3
"""Spike three tone-mark positions on an unshrunk square.

Writes remapped TTFs, contact tiles, overlap numbers, and a reading /
attribution sheet. Thresholds are fixed in this file before any sheet
is opened.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.compile_real import cell_box_to_font  # noqa: E402
from build.tone_fit import load_tone_config  # noqa: E402
from jczspec import parse_syllable, to_johab  # noqa: E402
from jczspec.inventory import TONE_ATOMS  # noqa: E402
from jczspec.johab import JCZ_JOINER_ZWJ  # noqa: E402

OUT = PKG / "engine" / "results" / "tone-spike"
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

# Thresholds written before any sheet is opened.
ARM12_P95 = 0.05
ARM12_MAX = 0.30
CLUSTERS = [
    ("classical-baa1", "baa1", None, None),
    ("unary-ei1", "ei1", None, None),
    ("ra-kis1", "kis1", None, None),
    ("cc-sdwenfs1", "sdwenfs1", None, None),
    ("linear-aa1", None, "linear", None),
    ("s-left", "baa1", "s-left", "亻"),
    ("s-right", "baa1", "s-right", "攵"),
    ("s-top", "baa1", "s-top", "艹"),
    ("s-bottom", "baa1", "s-bottom", "灬"),
    ("s-surrounding", "baa1", "s-surrounding", "囗"),
    ("s-cap", "baa1", "s-cap", "門"),
    ("s-top-left-cover", "baa1", "s-top-left-cover", "广"),
    ("s-top-right-cover", "baa1", "s-top-right-cover", "气"),
    ("s-bottom-left-support", "baa1", "s-bottom-left-support", "辶"),
    ("s-left-paas1", "paas1", "s-left", "亻"),
    ("s-cap-kis1", "kis1", "s-cap", "門"),
    ("s-surrounding-ei1", "ei1", "s-surrounding", "囗"),
    ("s-bottom-sm4", "sm4", "s-bottom", "灬"),
    ("s-top-mwui2", "mwui2", "s-top", "艹"),
    ("s-right-as1", "as1", "s-right", "攵"),
]

ARMS = {
    "1-incell": (0.84, 0.0, 0.16, 0.30),
    "2-corner": (0.90, 0.0, 0.10, 0.10),
    "3-above": (0.80, -0.26, 0.20, 0.22),
}


def _is_tone_name(name: str) -> bool:
    if ".T.mk." in name:
        return True
    tags = {f"u{ord(a):04X}" for a in TONE_ATOMS}
    return any(name == f"jcz.L.{tag}" for tag in tags)


def _cluster_text(roman: str | None, wrap: str | None, sem: str | None, kind: str | None) -> str:
    if kind == "linear":
        from jczspec.johab import letter_char
        from jczspec.inventory import TONES_HORIZONTAL

        return letter_char("乍") + TONES_HORIZONTAL["1"]
    p = parse_syllable(roman, dual=True)[0]
    text = to_johab(p)
    if wrap and sem:
        text = text + JCZ_JOINER_ZWJ + sem
    return text


def _rect_area(b: tuple[float, float, float, float]) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _intersect(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def remap_tones(src: Path, dest: Path, old_box, new_box, frame) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    tt = TTFont(str(dest))
    glyf = tt["glyf"]
    old_f = cell_box_to_font(old_box, frame, tuck=False)
    new_f = cell_box_to_font(new_box, frame, tuck=False)
    ox0, oy0, ox1, oy1 = old_f
    nx0, ny0, nx1, ny1 = new_f
    sx = (nx1 - nx0) / max(ox1 - ox0, 1e-6)
    sy = (ny1 - ny0) / max(oy1 - oy0, 1e-6)
    t = Transform(sx, 0, 0, sy, nx0 - ox0 * sx, ny0 - oy0 * sy)
    n = 0
    ymax = None
    for name in tt.getGlyphOrder():
        if not _is_tone_name(name):
            continue
        g = glyf[name]
        if getattr(g, "numberOfContours", 0) <= 0:
            continue
        pen = TTGlyphPen(None)
        g.draw(TransformPen(pen, t), glyf)
        glyf[name] = pen.glyph()
        n += 1
        yg = glyf[name]
        if getattr(yg, "yMax", None) is not None:
            ymax = yg.yMax if ymax is None else max(ymax, yg.yMax)
    if ymax is not None:
        hhea = tt["hhea"]
        os2 = tt["OS/2"]
        need = int(ymax) + 8
        if need > hhea.ascent:
            hhea.ascent = need
        if need > os2.sTypoAscender:
            os2.sTypoAscender = need
        if need > os2.usWinAscent:
            os2.usWinAscent = need
    tt.save(str(dest))
    return {"tones": n, "ymax": ymax, "new_font": [nx0, ny0, nx1, ny1]}


def measure(font_path: Path, text: str) -> dict:
    import uharfbuzz as hb

    blob = hb.Blob.from_file_path(str(font_path))
    font = hb.Font(hb.Face(blob))
    tt = TTFont(str(font_path))
    order = tt.getGlyphOrder()
    glyf = tt["glyf"]
    buf = hb.Buffer()
    buf.add_str(text)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    pen_x = 0.0
    tone_inks = []
    other_inks = []
    names = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        names.append(name)
        g = glyf[name]
        x = pen_x + pos.x_offset
        y = pos.y_offset
        if getattr(g, "numberOfContours", 0) > 0:
            box = (x + g.xMin, y + g.yMin, x + g.xMax, y + g.yMax)
            if _is_tone_name(name):
                tone_inks.append(box)
            elif not name.startswith("jcz.J"):
                other_inks.append(box)
        pen_x += pos.x_advance
    hit = 0.0
    t_area = 0.0
    t_top = None
    for t_ink in tone_inks:
        t_area += _rect_area(t_ink)
        t_top = t_ink[3] if t_top is None else max(t_top, t_ink[3])
        for o in other_inks:
            inter = _intersect(t_ink, o)
            if inter:
                hit += _rect_area(inter)
    hhea = tt["hhea"]
    os2 = tt["OS/2"]
    line_top = max(hhea.ascent + hhea.lineGap, os2.usWinAscent)
    return {
        "names": names,
        "overlap": (hit / t_area) if t_area else 0.0,
        "tone_top": t_top,
        "line_top": float(line_top),
        "hhea_ascent": int(hhea.ascent),
        "hhea_gap": int(hhea.lineGap),
        "win_ascent": int(os2.usWinAscent),
        "in_line": t_top is None or t_top <= line_top + 0.5,
    }


def render(font: Path, text: str, out: Path, size: int) -> bool:
    hb_view = shutil.which("hb-view")
    if not hb_view:
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    cps = ",".join(f"{ord(c):04X}" for c in text)
    r = subprocess.run(
        [hb_view, str(font), "-u", cps, "--font-size", str(size), "--margin", "12", "-o", str(out)],
        capture_output=True,
        text=True,
    )
    return r.returncode == 0


def collage(paths: list[Path], dest: Path, cols: int = 5) -> None:
    try:
        from PIL import Image
    except ImportError:
        return
    imgs = [Image.open(p).convert("RGB") for p in paths if p.exists()]
    if not imgs:
        return
    w = max(i.width for i in imgs)
    h = max(i.height for i in imgs)
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), (255, 255, 255))
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    report: dict = {"thresholds": {"p95": ARM12_P95, "max": ARM12_MAX, "arm3": "hard-zero"}}
    for base, src in FONTS:
        if not src.exists():
            report[base] = {"error": f"missing {src}"}
            continue
        cfg = load_tone_config(base)
        old_box = tuple(cfg["box"])
        rep_path = src.with_suffix(".report.json")
        frame = (0.0, 0.0, 1000.0, 1000.0)
        if rep_path.exists():
            rep = json.loads(rep_path.read_text(encoding="utf-8"))
            if rep.get("cell_frame"):
                frame = tuple(rep["cell_frame"])
        base_dir = OUT / base
        base_dir.mkdir(parents=True, exist_ok=True)
        arms_out = {}
        for arm, box in ARMS.items():
            ttf = base_dir / f"{arm}.ttf"
            meta = remap_tones(src, ttf, old_box, box, frame)
            rows = []
            tiles = []
            for label, roman, wrap, sem in CLUSTERS:
                kind = wrap if wrap == "linear" else None
                text = _cluster_text(roman, wrap if wrap != "linear" else None, sem, kind)
                m = measure(ttf, text)
                m["label"] = label
                rows.append(m)
                tile = base_dir / arm / f"{label}.png"
                if render(ttf, text, tile, 96):
                    tiles.append(tile)
            fracs = sorted(r["overlap"] for r in rows)
            p95 = fracs[int(0.95 * (len(fracs) - 1))] if fracs else 0.0
            mx = max(fracs) if fracs else 0.0
            hard = arm.startswith("3")
            pass_p95 = all(f <= ARM12_P95 + 1e-9 for f in fracs[: max(1, int(0.95 * len(fracs)))]) if not hard else all(f == 0 for f in fracs)
            # 95% of clusters ≤ 5%; no cluster > 30%. Arm 3: all zero.
            n_ok = sum(1 for f in fracs if f <= ARM12_P95)
            gate = (
                all(f == 0 for f in fracs) and all(r["in_line"] for r in rows)
                if hard
                else (n_ok / max(len(fracs), 1) >= 0.95 and mx <= ARM12_MAX)
            )
            collage(tiles, base_dir / f"{arm}-sheet.png")
            arms_out[arm] = {
                "box": list(box),
                "remap": meta,
                "p95": p95,
                "max": mx,
                "n_le_5pct": n_ok,
                "n": len(fracs),
                "gate": gate,
                "line": {
                    "hhea_ascent": rows[0]["hhea_ascent"] if rows else None,
                    "hhea_gap": rows[0]["hhea_gap"] if rows else None,
                    "win_ascent": rows[0]["win_ascent"] if rows else None,
                    "tone_top_max": max((r["tone_top"] or 0) for r in rows),
                    "in_line": all(r["in_line"] for r in rows),
                },
                "clusters": [
                    {k: r[k] for k in ("label", "overlap", "tone_top", "in_line", "names")}
                    for r in rows
                ],
            }
            print(
                f"{base} {arm}: max={mx:.3f} p95={p95:.3f} "
                f"gate={'PASS' if gate else 'FAIL'} in_line={arms_out[arm]['line']['in_line']}"
            )

        # Arm 2 reading + attribution sheets
        ttf2 = base_dir / "2-corner.ttf"
        read_tiles = []
        from jczspec.inventory import TONES_HORIZONTAL
        from jczspec.johab import letter_char

        dual = to_johab(parse_syllable("baa", dual=True)[0])
        for size in (14, 16):
            for i, mark in enumerate(TONES_HORIZONTAL.values(), 1):
                text = dual + mark
                tile = base_dir / "reading" / f"t{i}-{size}.png"
                if render(ttf2, text, tile, size):
                    read_tiles.append(tile)
        collage(read_tiles, base_dir / "2-reading.png", cols=8)
        left_heavy = to_johab(parse_syllable("baa1", dual=True)[0]) + JCZ_JOINER_ZWJ + "亻"
        attr = to_johab(parse_syllable("baa1", dual=True)[0]) + left_heavy
        render(ttf2, attr, base_dir / "2-attribution.png", 96)
        report[base] = {"frame": list(frame), "old_box": list(old_box), "arms": arms_out}

    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("wrote", OUT / "report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
