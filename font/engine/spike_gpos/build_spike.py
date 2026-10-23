#!/usr/bin/env python3
"""Isolated GPOS spike: one glyph per (atom, size, toned); contextual placement.

Does not touch shipping compile or ot_tables.py. Face lands in this folder.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.compile_real import (  # noqa: E402
    DESC,
    TONE_ASC_MARGIN,
    TONE_ATOM_SET,
    UPM,
    cell_box_to_font,
    empty_glyph,
    merge_glyphs,
    place_from_draw,
    place_glyph,
    place_tone_draw,
    resolve_cell_frame,
    resolve_outline,
    resolve_tone_outline,
)
from build.gen_variants import atom_tag, variants_for_inventory  # noqa: E402
from build.make_fea import generate_fea, var_name  # noqa: E402
from build.geometry_docs import design_grid_for  # noqa: E402
from build.tone_fit import TONE_BOX, apply_config, assert_tone_fit, load_tone_config  # noqa: E402
from jczspec.inventory import INITIAL_MODE, TONE_ATOMS  # noqa: E402
from jczspec.johab import JCZ_JOINER_ZWJ_CP, dedicated_joiner_cp  # noqa: E402

OUT = Path(__file__).resolve().parent / "JCZSpikeGPOS.ttf"
BASE = "source-han-sans-regular"


def _size_key(atom: str, box: list, *, tf: bool, carrier: bool) -> tuple:
    w, h = round(float(box[2]), 3), round(float(box[3]), 3)
    return (atom, w, h, bool(tf), bool(carrier))


def _size_name(key: tuple) -> str:
    atom, w, h, tf, carrier = key
    tag = f"jcz.sz.{atom_tag(atom)}.w{int(w * 1000):04d}.h{int(h * 1000):04d}"
    if tf:
        tag += ".tf"
    if carrier:
        tag += ".car"
    return tag


def _offset(box, cell_frame, clamp) -> tuple[int, int]:
    ux, uy, uw, uh = (float(x) for x in box)
    placed = cell_box_to_font((ux, uy, uw, uh), cell_frame, tuck=True, clamp_ymax=clamp)
    origin = cell_box_to_font((0.0, 0.0, uw, uh), cell_frame, tuck=True, clamp_ymax=clamp)
    return int(round(placed[0] - origin[0])), int(round(placed[1] - origin[1]))


def _gdef(font, order: list[str]) -> None:
    gdef = newTable("GDEF")
    gdef.table = ot.GDEF()
    gdef.table.Version = 0x00010000
    cd = ot.GlyphClassDef()
    cd.classDefs = {n: 1 for n in order if n != ".notdef"}
    gdef.table.GlyphClassDef = cd
    gdef.table.AttachList = None
    gdef.table.LigCaretList = None
    gdef.table.MarkAttachClassDef = None
    font["GDEF"] = gdef


def _gpos_fea(offsets: dict[str, tuple[int, int]], wrap_classes: list[str]) -> str:
    """Single-pos GPOS on kern/dist/mark. Shared sizes keep the last offset."""
    del wrap_classes
    body = [
        f"  pos {name} <{dx} {dy} 0 0>;"
        for name, (dx, dy) in sorted(offsets.items())
        if dx or dy
    ]
    if not body:
        return ""
    lookup = "lookup POS_SIZE useExtension {\n" + "\n".join(body) + "\n} POS_SIZE;\n"
    return (
        lookup
        + "feature kern {\n  lookup POS_SIZE;\n} kern;\n"
        + "feature dist {\n  lookup POS_SIZE;\n} dist;\n"
        + "feature mark {\n  lookup POS_SIZE;\n} mark;\n"
    )


def build() -> Path:
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    sl = dict(sl)
    sl["skip_seats"] = True
    cfg = (sl.get("bases") or {}).get(BASE) or {}
    letter_source = REPO / cfg["letter_source"]
    chars_dir = REPO / cfg["chars_dir"] if cfg.get("chars_dir") else None
    special_dir = REPO / cfg["special_dir"] if cfg.get("special_dir") else None
    fallback_font = REPO / cfg["fallback_font"] if cfg.get("fallback_font") else None

    src = TTFont(str(letter_source))
    src_gs = src.getGlyphSet()
    src_cmap = src.getBestCmap() or {}
    fb_cmap = fb_gs = None
    if fallback_font and fallback_font.exists():
        fb = TTFont(str(fallback_font))
        fb_gs = fb.getGlyphSet()
        fb_cmap = fb.getBestCmap() or {}

    tone_cfg = load_tone_config(BASE)
    apply_config(tone_cfg)
    assert_tone_fit(fit=tone_cfg["fit"], tone=tone_cfg["box"], gap=tone_cfg["gap"])

    def atom_ok(atom: str) -> bool:
        how, *_ = resolve_outline(
            atom, src_cmap, src_gs, chars_dir, special_dir, fb_cmap, fb_gs
        )
        return how is not None

    meta = variants_for_inventory(sl, base=BASE, atom_ok=atom_ok)
    name_map: dict[str, str] = {}
    for row in meta:
        if row.get("kind") == "meta":
            name_map = dict(row.get("name_map") or {})

    # Collapse phonetic variants to one glyph per (atom, size, tf, carrier).
    size_of: dict[str, str] = {}
    first_row: dict[str, dict] = {}
    offsets: dict[str, tuple[int, int]] = {}
    logical_offset: dict[str, tuple[int, int]] = {}

    host_hhea = src["hhea"]
    host_os2 = src["OS/2"]
    ideo = design_grid_for(BASE)["font"]
    typo_asc = int(getattr(host_os2, "sTypoAscender", None) or host_hhea.ascent or 880)
    typo_desc = int(getattr(host_os2, "sTypoDescender", None) or host_hhea.descent or DESC)
    tone_clamp = float(typo_asc - TONE_ASC_MARGIN)
    cell_frame = resolve_cell_frame(
        tone_cfg.get("cell_frame") or "ideo",
        ideo,
        typo_asc=typo_asc,
        typo_desc=typo_desc,
    )

    collapsed: list[dict] = []
    seen_size: set[str] = set()
    for g in meta:
        if g.get("kind") == "meta":
            continue
        if (
            g.get("kind") == "variant"
            and g.get("template") not in ("T", "LIN")
            and g.get("atom")
        ):
            box = list(g.get("box") or [0, 0, 1, 1])
            key = _size_key(
                g["atom"],
                box,
                tf=bool(g.get("tone_fit")),
                carrier=int(g.get("advance") or 0) == 1000,
            )
            sz = _size_name(key)
            origin_box = [0.0, 0.0, box[2], box[3]]
            dx, dy = _offset(box, cell_frame, tone_clamp)
            logical = None
            for log, phys in name_map.items():
                if phys == g["name"]:
                    name_map[log] = sz
                    logical_offset[log] = (dx, dy)
            size_of[g["name"]] = sz
            offsets[sz] = (dx, dy)  # last write — see measure notes
            row = dict(g)
            row["name"] = sz
            row["box"] = origin_box
            row["_placed_box"] = box
            if sz not in seen_size:
                seen_size.add(sz)
                first_row[sz] = row
                collapsed.append(row)
            continue
        collapsed.append(g)

    # Point compile NAME_MAP at size glyphs for generate_fea.
    from build import gen_variants as gv

    gv.NAME_MAP = dict(name_map)

    glyphs: dict = {".notdef": empty_glyph()}
    adv: dict = {".notdef": 1000}
    order = [".notdef"]
    cmap: dict[int, str] = {}

    for g in collapsed:
        name = g["name"]
        kind = g["kind"]
        atom = g.get("atom")
        if name not in order:
            order.append(name)
        if kind == "joiner":
            glyphs[name] = empty_glyph()
            adv[name] = 0
            cmap[dedicated_joiner_cp()] = name
            cmap[JCZ_JOINER_ZWJ_CP] = name
            continue
        box = list(g.get("box") or [0, 0, 1, 1])
        is_tone = atom in TONE_ATOM_SET
        if is_tone and kind in ("linear", "variant"):
            draw_tone, tone_src, _tag = resolve_tone_outline(atom, chars_dir, src_gs, src_cmap)
            unit = list(TONE_BOX) if kind == "linear" else box
            target = cell_box_to_font(unit, cell_frame, tuck=False, clamp_ymax=tone_clamp)
            glyphs[name] = place_tone_draw(draw_tone, target, tone_src)
            adv[name] = int(g.get("advance", 0) or 0)
            if g.get("cp") is not None and kind == "linear":
                cmap[int(g["cp"])] = name
                if atom:
                    cmap[ord(atom)] = name
            continue
        how, ref, upm_o, tag, ink = resolve_outline(
            atom or "",
            src_cmap,
            src_gs,
            chars_dir,
            special_dir,
            fb_cmap,
            fb_gs,
            prefer_svg_mark=g.get("template") == "U" and g.get("slot") == "mk",
        )
        tuck = not (g.get("template") == "U")
        if how is None:
            glyphs[name] = empty_glyph()
        elif how in ("font", "font_fb"):
            gs = src_gs if how == "font" else fb_gs
            glyphs[name] = place_glyph(
                gs,
                ref,
                box,
                src_upm=upm_o or 1000,
                tuck=tuck,
                cell_frame=cell_frame,
                clamp_ymax=tone_clamp,
            )
        else:
            glyphs[name] = place_from_draw(
                ref,
                box,
                src_box=ink,
                src_upm=upm_o or 1000,
                tuck=tuck,
                cell_frame=cell_frame,
                clamp_ymax=tone_clamp,
            )
        adv[name] = int(g.get("advance", 1000 if kind in ("linear", "sem_base") else 0) or 0)
        if kind == "linear" and atom:
            cmap[ord(atom)] = name
        if kind == "sem_base" and g.get("is_default") and g.get("cp") is not None:
            cmap[int(g["cp"])] = name

    for c in sl["consonants"]:
        mode = INITIAL_MODE.get(c, "lr")
        tmpl = "D-TB" if mode == "tb" else "D-LR"
        for f in sl["finals"]:
            on_n = var_name(c, tmpl, "on", "full")
            nu_n = var_name(f, tmpl, "nu", "full")
            if on_n not in glyphs or nu_n not in glyphs:
                continue
            pre = f"jcz.pre.{tmpl}.{atom_tag(c)}.{atom_tag(f)}"
            if pre in glyphs:
                continue
            glyphs[pre] = merge_glyphs([glyphs[on_n], glyphs[nu_n]])
            adv[pre] = 1000
            order.append(pre)

    if "space" not in glyphs:
        glyphs["space"] = empty_glyph()
        adv["space"] = 1000
        order.append("space")
        cmap[0x20] = "space"

    tones = list(TONE_ATOMS)
    fea = generate_fea(
        sl["consonants"],
        sl["finals"],
        sl["semanophores"],
        sl.get("templates"),
        sl.get("wrap_classes"),
        sl.get("unary_mark"),
        tones,
        skip_seats=True,
        atom_ok=atom_ok,
    )
    fea += "\n" + _gpos_fea(offsets, list(sl.get("wrap_classes") or []))

    fbld = FontBuilder(UPM, isTTF=True)
    fbld.setupGlyphOrder(order)
    fbld.setupCharacterMap(cmap)
    fbld.setupGlyf(glyphs)
    fbld.setupHorizontalMetrics({n: (adv[n], 0) for n in order})
    fbld.setupHorizontalHeader(ascent=int(src["hhea"].ascent), descent=int(src["hhea"].descent))
    fbld.setupOS2()
    fbld.setupNameTable({"familyName": "JCZ Spike GPOS", "styleName": "Regular"})
    fbld.setupPost()
    addOpenTypeFeaturesFromString(fbld.font, fea)
    _gdef(fbld.font, order)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fbld.save(str(OUT))
    OUT.with_suffix(".fea").write_text(fea, encoding="utf-8")
    report = {
        "glyphs": len(order),
        "size_glyphs": len(seen_size),
        "offsets": len(offsets),
        "out": str(OUT),
    }
    OUT.with_suffix(".report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"spike gpos glyphs={len(order)} size={len(seen_size)} -> {OUT}")
    return OUT


if __name__ == "__main__":
    build()
