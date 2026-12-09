"""Extract atom outlines as SVG path `d` for the Lab v3 stage."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from build.compile_real import (
    resolve_outline,
    resolve_tone_outline,
)
from build.geometry_docs import design_grid_for
from jczspec.inventory import LEGACY_TONE_ATOMS, TONE_ATOMS, TONE_MN_FROM_LEGACY, UNARY_MARK

REPO = Path(__file__).resolve().parents[2]


class _PathOnlyPen:
    """Collect path commands without needing a glyphSet (for draw_fn callables)."""

    def __init__(self) -> None:
        self.parts: list[str] = []

    def moveTo(self, p0) -> None:
        self.parts.append(f"M{p0[0]:.3f} {p0[1]:.3f}")

    def lineTo(self, p1) -> None:
        self.parts.append(f"L{p1[0]:.3f} {p1[1]:.3f}")

    def qCurveTo(self, *points) -> None:
        pts = list(points)
        if len(pts) == 1:
            self.parts.append(f"L{pts[0][0]:.3f} {pts[0][1]:.3f}")
            return
        offs, end = pts[:-1], pts[-1]
        i = 0
        while i < len(offs):
            if i == len(offs) - 1:
                c = offs[i]
                self.parts.append(f"Q{c[0]:.3f} {c[1]:.3f} {end[0]:.3f} {end[1]:.3f}")
                break
            c1 = offs[i]
            c2 = offs[i + 1]
            mid = ((c1[0] + c2[0]) / 2, (c1[1] + c2[1]) / 2)
            self.parts.append(f"Q{c1[0]:.3f} {c1[1]:.3f} {mid[0]:.3f} {mid[1]:.3f}")
            i += 1

    def curveTo(self, p1, p2, p3) -> None:
        self.parts.append(
            f"C{p1[0]:.3f} {p1[1]:.3f} {p2[0]:.3f} {p2[1]:.3f} {p3[0]:.3f} {p3[1]:.3f}"
        )

    def closePath(self) -> None:
        self.parts.append("Z")

    def endPath(self) -> None:
        pass

    def d(self) -> str:
        return " ".join(self.parts)


def _glyph_to_svg_d(
    src_gs, name: str, *, scale: float = 1.0
) -> tuple[str, tuple[float, float, float, float] | None]:
    pen = SVGPathPen(src_gs)
    bp = BoundsPen(src_gs)
    draw_pen: object = pen
    draw_bp: object = bp
    if scale != 1.0:
        t = Transform(scale, 0, 0, scale, 0, 0)
        draw_pen = TransformPen(pen, t)
        draw_bp = TransformPen(bp, t)
    try:
        src_gs[name].draw(draw_bp)
        src_gs[name].draw(draw_pen)
    except Exception:
        return "", None
    return pen.getCommands(), bp.bounds


def _babelstone_path() -> Path | None:
    """Installed BabelStone Han. Not a repo subset."""
    names = ("BabelStoneHan.ttf", "BabelStone Han.ttf")
    roots = (
        Path.home() / "Library" / "Fonts",
        Path("/Library/Fonts"),
        Path("/System/Library/Fonts"),
        Path("/System/Library/Fonts/Supplemental"),
    )
    for root in roots:
        for name in names:
            path = root / name
            if path.is_file():
                return path
    return None


@lru_cache(maxsize=1)
def _open_babelstone() -> dict | None:
    path = _babelstone_path()
    if path is None:
        return None
    font, gs, cmap, upm = _open_host(str(path))
    return {"font": font, "gs": gs, "cmap": cmap, "upm": upm}


def _single_cp(atom: str) -> int | None:
    cp = None
    n = 0
    for ch in atom or "":
        n += 1
        if n > 1:
            return None
        cp = ord(ch)
    return cp


def _babelstone_outline(host: dict, atom: str) -> dict | None:
    """Scale a BabelStone Han glyph into the face em when the host has no outline."""
    cp = _single_cp(atom)
    src = _open_babelstone()
    if cp is None or src is None or cp not in src["cmap"]:
        return None
    scale = float(host.get("upm") or 1000) / float(src["upm"] or 1024)
    d, bounds = _glyph_to_svg_d(src["gs"], src["cmap"][cp], scale=scale)
    if not d or bounds is None:
        return None
    return {
        "d": d,
        "ink": list(bounds),
        "src_box": None,
        "mode": "stretch",
        "tag": "babelstone",
    }


@lru_cache(maxsize=8)
def _open_host(letter_source: str) -> tuple[object, object, dict, int]:
    src = TTFont(letter_source)
    gs = src.getGlyphSet()
    cmap = src.getBestCmap() or {}
    upm = int(src["head"].unitsPerEm)
    return src, gs, cmap, upm


def load_host(base_cfg: dict) -> dict:
    """Open letter source + optional dirs for a face config."""
    letter_source = REPO / base_cfg["letter_source"]
    chars = REPO / base_cfg["chars_dir"] if base_cfg.get("chars_dir") else None
    special = REPO / base_cfg["special_dir"] if base_cfg.get("special_dir") else None
    fb = REPO / base_cfg["fallback_font"] if base_cfg.get("fallback_font") else None
    _font, gs, cmap, upm = _open_host(str(letter_source))
    fb_gs = fb_cmap = None
    fb_upm = upm
    if fb and fb.exists():
        _fb, fb_gs, fb_cmap, fb_upm = _open_host(str(fb))
    peer_gs = peer_cmap = None
    peer_upm = upm
    peer_ideo = None
    peer_id = base_cfg.get("peer_base")
    if peer_id:
        full_path = REPO / "font" / "engine" / "full.json"
        bases = {}
        if full_path.exists():
            bases = (json.loads(full_path.read_text(encoding="utf-8")).get("bases") or {})
        peer_rel = (bases.get(peer_id) or {}).get("letter_source")
        peer_path = REPO / peer_rel if peer_rel else None
        if peer_path is not None and peer_path.exists():
            _peer, peer_gs, peer_cmap, peer_upm = _open_host(str(peer_path))
            peer_ideo = design_grid_for(peer_id)["font"]
    return {
        "gs": gs,
        "cmap": cmap,
        "upm": upm,
        "chars_dir": chars if chars and chars.exists() else None,
        "special_dir": special if special and special.exists() else None,
        "fb_gs": fb_gs,
        "fb_cmap": fb_cmap,
        "fb_upm": fb_upm,
        "peer_gs": peer_gs,
        "peer_cmap": peer_cmap,
        "peer_upm": peer_upm,
        "peer_ideo": peer_ideo,
        "letter_source": letter_source,
        "family": base_cfg.get("family") or "",
    }


def ideo_for_base(base: str) -> tuple[float, float, float, float]:
    """Declared design grid for a face (never recomputed from inventory)."""
    return design_grid_for(base)["font"]


def ideo_for_atoms(
    host: dict,
    atoms: list[str],
    *,
    base: str | None = None,
) -> tuple[float, float, float, float]:
    """Return the declared design grid when ``base`` is known.

    ``atoms`` / ``host`` are kept for call-site compatibility; inventory-derived
    unions are no longer used for placement (memo principle 5).
    """
    if base:
        return ideo_for_base(base)
    # Fallback for callers without a face id: full em (should not happen in lab).
    upm = float(host.get("upm") or 1000)
    return (0.0, 0.0, upm, upm)


def atom_outline(host: dict, atom: str, *, is_tone: bool = False) -> dict:
    """Return {d, ink, src_box, mode, tag} for one atom (font y-up path data)."""
    if is_tone or atom in TONE_ATOMS or atom in LEGACY_TONE_ATOMS:
        draw_atom = TONE_MN_FROM_LEGACY.get(atom, atom)
        draw_tone, tone_src, tag = resolve_tone_outline(
            draw_atom, host["chars_dir"], host["gs"], host["cmap"]
        )
        pen = _PathOnlyPen()
        try:
            draw_tone(pen)
        except Exception:
            pass
        return {
            "d": pen.d(),
            "ink": list(tone_src),
            "src_box": list(tone_src),
            "mode": "tone",
            "tag": tag,
        }

    how, ref, _upm_o, tag, svg_ink = resolve_outline(
        atom,
        host["cmap"],
        host["gs"],
        host["chars_dir"],
        host["special_dir"],
        host["fb_cmap"],
        host["fb_gs"],
        peer_cmap=host.get("peer_cmap"),
        peer_gs=host.get("peer_gs"),
        prefer_svg_mark=(atom == UNARY_MARK),
    )
    if how == "font":
        d, bounds = _glyph_to_svg_d(host["gs"], ref)
        ink = bounds or (0.0, 0.0, float(host["upm"]), float(host["upm"]))
        return {"d": d, "ink": list(ink), "src_box": None, "mode": "stretch", "tag": tag}
    if how == "font_fb" and host["fb_gs"] is not None:
        d, bounds = _glyph_to_svg_d(host["fb_gs"], ref)
        ink = bounds or (0.0, 0.0, float(host["fb_upm"]), float(host["fb_upm"]))
        return {"d": d, "ink": list(ink), "src_box": None, "mode": "stretch", "tag": tag}
    if how == "font_peer" and host.get("peer_gs") is not None:
        d, bounds = _glyph_to_svg_d(host["peer_gs"], ref)
        ink = bounds or (0.0, 0.0, float(host.get("peer_upm") or 1000), float(host.get("peer_upm") or 1000))
        return {"d": d, "ink": list(ink), "src_box": None, "mode": "stretch", "tag": tag}
    if how == "svg" and callable(ref):
        pen = _PathOnlyPen()
        ref(pen)
        return {
            "d": pen.d(),
            "ink": list(svg_ink or (0, 0, 1000, 1000)),
            "src_box": None,
            "mode": "stretch",
            "tag": tag,
        }
    borrowed = _babelstone_outline(host, atom)
    if borrowed is not None:
        return borrowed
    return {
        "d": "",
        "ink": [0, 0, 1000, 1000],
        "src_box": None,
        "mode": "stretch",
        "tag": "missing",
    }


def batch_outlines(base: str, atoms: list[str]) -> dict:
    """Return ``{ok, outlines: {atom: outline}}`` for Lab grid hydration.

    Loads the face host once and extracts SVG path payloads for each atom
    (letters + tone marks). Missing / empty atoms are skipped.
    """
    import json

    pkg = Path(__file__).resolve().parents[1]
    full_path = pkg / "engine" / "full.json"
    if not full_path.exists():
        return {"ok": False, "error": "full.json missing", "outlines": {}}
    full = json.loads(full_path.read_text(encoding="utf-8"))
    bases = full.get("bases") or {}
    if base not in bases:
        return {"ok": False, "error": f"unknown base {base}", "outlines": {}}
    cfg = dict(bases[base])
    base_file = pkg / "bases" / f"{base}.json"
    if base_file.exists():
        cfg.update(json.loads(base_file.read_text(encoding="utf-8")))
    host = load_host(cfg)
    out: dict[str, dict] = {}
    for raw in atoms:
        atom = (raw or "").strip()
        if not atom or atom in out:
            continue
        is_tone = atom in TONE_ATOMS or atom in LEGACY_TONE_ATOMS
        out[atom] = atom_outline(host, atom, is_tone=is_tone)
    return {"ok": True, "outlines": out, "base": base}
