#!/usr/bin/env python3
"""Build four tiny scratch fonts that hold only the specials seats.

Shipping johab faces stay untouched. Recipes live in data/specials/scratch.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.compile_real import load_svg_glyph  # noqa: E402
from build.compose_radical import _extract_draw, _fit_uniform  # noqa: E402
from build.geometry_docs import cell_face_for  # noqa: E402
from build.sources import resolve_letter_source  # noqa: E402
from build.stroke_comp import compensate_stems  # noqa: E402

SCRATCH = REPO / "data" / "specials" / "scratch.json"
UPM = 1000
_FONT_CACHE: dict[str, tuple] = {}


def _empty():
    return TTGlyphPen(None).glyph()


def _host_path(base: str) -> Path:
    spec = json.loads((PKG / "bases" / f"{base}.json").read_text(encoding="utf-8"))
    token = spec.get("hanzi_source") or spec.get("letter_source")
    path = resolve_letter_source(token)
    if path is None:
        raise FileNotFoundError(f"{base}: missing host font {token}")
    return path


def _open_host(base: str):
    path = _host_path(base)
    font = TTFont(str(path))
    return font, font.getGlyphSet(), font.getBestCmap() or {}, int(font["head"].unitsPerEm)


def _open_font_path(path: Path):
    key = str(path)
    cached = _FONT_CACHE.get(key)
    if cached is None:
        font = TTFont(str(path))
        cached = (font, font.getGlyphSet(), font.getBestCmap() or {}, int(font["head"].unitsPerEm))
        _FONT_CACHE[key] = cached
    return cached


def _part_host(part: dict, host):
    spec = part.get("extract") if isinstance(part.get("extract"), dict) else part
    token = spec.get("font") or part.get("font")
    if not token:
        return host
    path = Path(token)
    if not path.is_absolute():
        path = REPO / token
    if not path.is_file():
        raise FileNotFoundError(f"missing part font {path}")
    return _open_font_path(path)


def _scale_draw(draw, ink, scale: float):
    if abs(scale - 1.0) < 1e-9:
        return draw, ink

    def scaled(pen, _draw=draw, _s=scale):
        _draw(TransformPen(pen, Transform(_s, 0, 0, _s, 0, 0)))

    ink_s = tuple(v * scale for v in ink)
    return scaled, ink_s


def _glyph_ink(gs, name: str):
    pen = BoundsPen(gs)
    gs[name].draw(pen)
    return pen.bounds


def _char_source(host, ch: str):
    _font, gs, cmap, upm = host
    name = cmap.get(ord(ch))
    if not name or name not in gs:
        raise KeyError(f"host missing {ch}")
    ink = _glyph_ink(gs, name)
    if ink is None:
        raise KeyError(f"host empty {ch}")

    def draw(pen, _gs=gs, _name=name):
        _gs[_name].draw(pen)

    return _scale_draw(draw, ink, UPM / upm)


def _extract_source(host, char: str, cuts: list[str], at=None):
    _font, gs, cmap, upm = host
    name = cmap.get(ord(char))
    if not name or name not in gs:
        raise KeyError(f"host missing {char}")
    recipe = {"cuts": cuts}
    if at is not None:
        recipe["at"] = at if isinstance(at, list) else [at]
    drawn = _extract_draw(gs[name], recipe)
    if drawn is None:
        raise RuntimeError(f"extract {char} {cuts} failed")
    draw, ink = drawn
    return _scale_draw(draw, ink, UPM / upm)


def _svg_source(rel: str):
    draw, ink = load_svg_glyph(REPO / rel)
    if draw is None or ink is None:
        raise RuntimeError(f"could not load {rel}")
    return draw, ink


def _leaf_source(part: dict, host):
    host = _part_host(part, host)
    if "extract" in part:
        spec = part["extract"]
        return _extract_source(host, spec["char"], list(spec["cuts"]), spec.get("at"))
    if "char" in part:
        return _char_source(host, part["char"])
    if part.get("op") == "svg":
        return _svg_source(part["svg"])
    raise ValueError(f"unusable leaf {part}")


def _unit_to_font(box, cell):
    x0, y0, x1, y1 = (float(v) for v in box)
    cx0, cy0, cx1, cy1 = cell
    cw, ch = cx1 - cx0, cy1 - cy0
    return (cx0 + x0 * cw, cy0 + y0 * ch, cx0 + x1 * cw, cy0 + y1 * ch)


def _fit_fill(ink, target) -> Transform | None:
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    tx0, ty0, tx1, ty1 = (float(v) for v in target)
    iw, ih = ix1 - ix0, iy1 - iy0
    tw, th = tx1 - tx0, ty1 - ty0
    if iw <= 1e-6 or ih <= 1e-6 or tw <= 1e-6 or th <= 1e-6:
        return None
    sx, sy = tw / iw, th / ih
    return Transform(sx, 0, 0, sy, tx0 - ix0 * sx, ty0 - iy0 * sy)


def _fit_width(ink, target) -> Transform | None:
    """Uniform scale to the slot width, then shrink if the height overflows."""
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    tx0, ty0, tx1, ty1 = (float(v) for v in target)
    iw, ih = ix1 - ix0, iy1 - iy0
    tw, th = tx1 - tx0, ty1 - ty0
    if iw <= 1e-6 or ih <= 1e-6 or tw <= 1e-6 or th <= 1e-6:
        return None
    s = tw / iw
    if ih * s > th:
        s = th / ih
    ox = tx0 + (tw - iw * s) / 2.0 - ix0 * s
    oy = ty0 + (th - ih * s) / 2.0 - iy0 * s
    return Transform(s, 0, 0, s, ox, oy)


def _fit_height(ink, target) -> Transform | None:
    """Uniform scale to the slot height, then shrink if the width overflows."""
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    tx0, ty0, tx1, ty1 = (float(v) for v in target)
    iw, ih = ix1 - ix0, iy1 - iy0
    tw, th = tx1 - tx0, ty1 - ty0
    if iw <= 1e-6 or ih <= 1e-6 or tw <= 1e-6 or th <= 1e-6:
        return None
    s = th / ih
    if iw * s > tw:
        s = tw / iw
    ox = tx0 + (tw - iw * s) / 2.0 - ix0 * s
    oy = ty0 + (th - ih * s) / 2.0 - iy0 * s
    return Transform(s, 0, 0, s, ox, oy)


def _fit_y(ink, target) -> Transform | None:
    """Uniform scale to the slot height and keep the natural width."""
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    tx0, ty0, tx1, ty1 = (float(v) for v in target)
    iw, ih = ix1 - ix0, iy1 - iy0
    tw, th = tx1 - tx0, ty1 - ty0
    if iw <= 1e-6 or ih <= 1e-6 or tw <= 1e-6 or th <= 1e-6:
        return None
    s = th / ih
    ox = tx0 + (tw - iw * s) / 2.0 - ix0 * s
    oy = ty0 + (th - ih * s) / 2.0 - iy0 * s
    return Transform(s, 0, 0, s, ox, oy)


def _align(transform: Transform, ink, target, align: str) -> Transform:
    if align in ("", "center", None):
        return transform
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    tx0, ty0, tx1, ty1 = (float(v) for v in target)
    xx, xy, yx, yy, dx, dy = transform
    x0 = ix0 * xx + dx
    y0 = iy0 * yy + dy
    x1 = ix1 * xx + dx
    y1 = iy1 * yy + dy
    if align == "top":
        dy += ty1 - y1
    elif align == "bottom":
        dy += ty0 - y0
    elif align == "left":
        dx += tx0 - x0
    elif align == "right":
        dx += tx1 - x1
    return Transform(xx, xy, yx, yy, dx, dy)


def _inset_slot(slot, pad_x: float = 0.0, pad_y: float = 0.0):
    x0, y0, x1, y1 = (float(v) for v in slot)
    dx = (x1 - x0) * pad_x
    dy = (y1 - y0) * pad_y
    return (x0 + dx, y0 + dy, x1 - dx, y1 - dy)


def _scale_about_ink(transform: Transform, ink, scale: float, scale_x: float, scale_y: float) -> Transform:
    if abs(scale - 1.0) < 1e-9 and abs(scale_x - 1.0) < 1e-9 and abs(scale_y - 1.0) < 1e-9:
        return transform
    ix0, iy0, ix1, iy1 = (float(v) for v in ink)
    xx, xy, yx, yy, dx, dy = transform
    cx = ((ix0 + ix1) / 2.0) * xx + dx
    cy = ((iy0 + iy1) / 2.0) * yy + dy
    sx = scale * scale_x
    sy = scale * scale_y
    return Transform(xx * sx, xy * sx, yx * sy, yy * sy, cx - (cx - dx) * sx, cy - (cy - dy) * sy)


def _place(draw, ink, slot_font, part: dict, ttpen, cell=None) -> None:
    fit = part.get("fit") or "uniform"
    slot_font = _inset_slot(
        slot_font,
        float(part.get("pad_x") or 0.0),
        float(part.get("pad_y") or 0.0),
    )
    if fit == "fill":
        transform = _fit_fill(ink, slot_font)
    elif fit == "width":
        transform = _fit_width(ink, slot_font)
    elif fit == "height":
        transform = _fit_height(ink, slot_font)
    elif fit == "y":
        transform = _fit_y(ink, slot_font)
    else:
        transform = _fit_uniform(ink, slot_font)
    if transform is None:
        raise RuntimeError("fit failed")
    transform = _align(transform, ink, slot_font, part.get("align") or "center")
    transform = _scale_about_ink(
        transform,
        ink,
        float(part.get("scale") or 1.0),
        float(part.get("scale_x") or 1.0),
        float(part.get("scale_y") or 1.0),
    )
    dx = float(part.get("dx") or 0.0)
    dy = float(part.get("dy") or 0.0)
    box = cell if cell is not None else slot_font
    if dx or dy:
        xx, xy, yx, yy, tdx, tdy = transform
        transform = Transform(
            xx,
            xy,
            yx,
            yy,
            tdx + dx * (box[2] - box[0]),
            tdy + dy * (box[3] - box[1]),
        )
    temp = TTGlyphPen(None)
    draw(TransformPen(Cu2QuPen(temp, max_err=1.0), transform))
    glyph = temp.glyph()
    thicken_x = float(part.get("thicken_x") or 0.0)
    thicken_y = float(part.get("thicken_y") or 0.0)
    if thicken_x or thicken_y:
        # thicken_* is the extra stem width as a fraction of the cell.
        # compensate_stems takes a per-side push, so split the total in half.
        glyph = compensate_stems(
            glyph,
            thicken_x * (box[2] - box[0]) / 2.0,
            thicken_y * (box[3] - box[1]) / 2.0,
        )
    glyph.draw(ttpen, None)


def _split_ltr(slot, parts, gap: float):
    x0, y0, x1, y1 = slot
    shares = [float(p.get("share", 1.0)) for p in parts]
    total = sum(shares) or 1.0
    usable = (x1 - x0) - gap * (len(parts) - 1)
    cursor = x0
    boxes = []
    for share in shares:
        width = usable * (share / total)
        boxes.append((cursor, y0, cursor + width, y1))
        cursor += width + gap
    return boxes


def _split_tb(slot, parts, gap: float):
    x0, y0, x1, y1 = slot
    shares = [float(p.get("share", 1.0)) for p in parts]
    total = sum(shares) or 1.0
    usable = (y1 - y0) - gap * (len(parts) - 1)
    cursor = y1
    boxes = []
    for share in shares:
        height = usable * (share / total)
        boxes.append((x0, cursor - height, x1, cursor))
        cursor -= height + gap
    return boxes


def _draw_matched_ltr(recipe: dict, host, cell, ttpen) -> None:
    """Place left-to-right parts at one shared height and fill the cell like 𧳑."""
    parts = recipe.get("parts") or []
    gap = float(recipe.get("gap") or 0.0)
    match_h = float(recipe.get("match_height") or 0.96)
    cell_font = _unit_to_font((0.0, 0.0, 1.0, 1.0), cell)
    cx0, cy0, cx1, cy1 = cell_font
    cell_w, cell_h = cx1 - cx0, cy1 - cy0
    leaves = [_leaf_source(part, host) for part in parts]
    target_h = match_h * cell_h
    scales = []
    widths = []
    for part, (_draw, ink) in zip(parts, leaves):
        ih = ink[3] - ink[1]
        iw = ink[2] - ink[0]
        if ih <= 1e-6 or iw <= 1e-6:
            raise RuntimeError("empty ink")
        sx = float(part.get("scale_x") or 1.0)
        sy = float(part.get("scale_y") or 1.0)
        scales.append(((target_h / ih) * sx, (target_h / ih) * sy))
        widths.append(iw * (target_h / ih) * sx)
    gap_font = gap * cell_w
    total_w = sum(widths) + gap_font * (len(parts) - 1)
    max_w = cell_w * float(recipe.get("fill_width") or 0.98)
    if total_w > max_w:
        shrink = max_w / total_w
        target_h *= shrink
        scales = [(sx * shrink, sy * shrink) for sx, sy in scales]
        widths = [w * shrink for w in widths]
        total_w = sum(widths) + gap_font * (len(parts) - 1)
    x = cx0 + (cell_w - total_w) / 2.0
    cy = (cy0 + cy1) / 2.0
    for part, (draw, ink), (sx, sy), width in zip(parts, leaves, scales, widths):
        ix0, iy0, ix1, iy1 = (float(v) for v in ink)
        icx = (ix0 + ix1) / 2.0
        icy = (iy0 + iy1) / 2.0
        dx = float(part.get("dx") or 0.0)
        dy = float(part.get("dy") or 0.0)
        transform = Transform(
            sx,
            0,
            0,
            sy,
            x + width / 2.0 - icx * sx + dx * cell_w,
            cy - icy * sy + dy * cell_h,
        )
        draw(TransformPen(Cu2QuPen(ttpen, max_err=1.0), transform))
        x += width + gap_font


def _draw_recipe(recipe: dict, slot, host, cell, ttpen) -> None:
    op = recipe.get("op")
    if op in ("ltr", "tb"):
        parts = recipe.get("parts") or []
        gap = float(recipe.get("gap") or 0.0)
        if recipe.get("match_height") and op == "ltr" and all(p.get("op") not in ("ltr", "tb") for p in parts):
            _draw_matched_ltr(recipe, host, cell, ttpen)
            return
        boxes = _split_ltr(slot, parts, gap) if op == "ltr" else _split_tb(slot, parts, gap)
        for part, box in zip(parts, boxes):
            if part.get("op") in ("ltr", "tb"):
                _draw_recipe(part, box, host, cell, ttpen)
            else:
                draw, ink = _leaf_source(part, host)
                _place(draw, ink, _unit_to_font(box, cell), part, ttpen, cell)
        return
    draw, ink = _leaf_source(recipe, host)
    _place(draw, ink, _unit_to_font(slot, cell), recipe, ttpen, cell)


def _glyph_from_recipe(recipe: dict, host, cell):
    pen = TTGlyphPen(None)
    _draw_recipe(recipe, (0.0, 0.0, 1.0, 1.0), host, cell, pen)
    return pen.glyph()


def _build_face(face_id: str, face: dict, glyphs: list[dict], out_dir: Path) -> Path:
    host = _open_host(face["base"])
    cell = cell_face_for(face["base"])
    order = [".notdef", "space"]
    glyf = {".notdef": _empty(), "space": _empty()}
    cmap = {0x20: "space"}
    adv = {".notdef": 500, "space": 500}
    for row in glyphs:
        cp = int(str(row["cp"]), 16)
        name = f"sp.u{cp:04X}"
        recipe = row["faces"][face_id]
        glyf[name] = _glyph_from_recipe(recipe, host, cell)
        order.append(name)
        cmap[cp] = name
        adv[name] = UPM
    family = face["family"]
    ps = family.replace(" ", "")
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({n: (adv[n], 0) for n in order})
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120)
    fb.setupPost()
    fb.setupNameTable(
        {
            "familyName": family,
            "styleName": "Regular",
            "fullName": f"{family} Regular",
            "psName": ps,
            "uniqueFontIdentifier": f"scratch;JCZ;{ps}",
        }
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / face["file"]
    fb.save(str(dest))
    host[0].close()
    return dest


def main() -> int:
    spec = json.loads(SCRATCH.read_text(encoding="utf-8"))
    out_dir = REPO / spec["out_dir"]
    written = []
    for face_id, face in spec["faces"].items():
        dest = _build_face(face_id, face, spec["glyphs"], out_dir)
        written.append(dest)
        print(dest.relative_to(REPO))
    missing = [p for p in written if not p.is_file()]
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
