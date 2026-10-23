#!/usr/bin/env python3
"""Enumerate variant glyphs for slice or full inventory (narrow wraps)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from jczspec.johab import letter_cp, dedicated_joiner_cp
from jczspec.inventory import (
    INITIAL_MODE,
    LEGACY_TONE_ATOMS,
    TONE_ATOMS,
    TONE_MN_FROM_LEGACY,
    UNARY_MARK,
)
from jczspec.families import slots_for_template
from build.box_registry import BoxRegistry
from build.tone_fit import (
    FIT_BOX,
    TONE_BOX,
    apply_config,
    assert_tone_fit,
    load_tone_config,
    nest as nest_fit,
)

# Logical → physical glyph names for FEA (filled by variants_for_inventory).
NAME_MAP: dict[str, str] = {}

# Nested remaining-axis: left ~2/3 classical dual; coda column on the right.
RA_LEFT = (0.0, 0.0, 2 / 3, 1.0)
RA_CODA = (2 / 3, 0.0, 1 / 3, 1.0)

# Phonetic inner region per wrap class (overridden by wrapslots.json when present).
WRAP = {
    "full": (0.0, 0.0, 1.0, 1.0),
    "s-left": (1 / 3, 0.0, 2 / 3, 1.0),
    "s-right": (0.0, 0.0, 2 / 3, 1.0),
    "s-top": (0.0, 1 / 3, 1.0, 2 / 3),
    "s-bottom": (0.0, 0.0, 1.0, 2 / 3),
    "s-surrounding": (0.2, 0.2, 0.6, 0.6),
    "s-cap": (0.06, 0.35, 0.88, 0.65),
    "s-cup": (0.06, 0.0, 0.88, 0.65),
    "s-left-parentheses": (0.28, 0.04, 0.72, 0.92),
    "s-top-left-cover": (0.24, 0.24, 0.76, 0.76),
    "s-top-right-cover": (0.0, 0.24, 0.76, 0.76),
    "s-bottom-left-support": (0.24, 0.0, 0.76, 0.76),
}
SEM_BOX = {
    "s-left": (0.0, 0.0, 1 / 3, 1.0),
    "s-right": (2 / 3, 0.0, 1 / 3, 1.0),
    "s-top": (0.0, 0.0, 1.0, 1 / 3),
    "s-bottom": (0.0, 2 / 3, 1.0, 1 / 3),
    "s-surrounding": (0.0, 0.0, 1.0, 1.0),
    "s-cap": (0.0, 0.0, 1.0, 0.35),
    "s-cup": (0.0, 0.65, 1.0, 0.35),
    "s-left-parentheses": (0.0, 0.0, 0.28, 1.0),
    "s-top-left-cover": (0.0, 0.0, 1.0, 1.0),
    "s-top-right-cover": (0.0, 0.0, 1.0, 1.0),
    "s-bottom-left-support": (0.0, 0.0, 1.0, 1.0),
}


# Legacy per-wrap label (kept in layout JSON). Placement is always wrap-then-FIT
# with TONE at the cell; tone_mode no longer changes geometry.
TONE_MODE: dict[str, str] = {w: "nest" for w in WRAP if w != "full"}
TONE_MODE["full"] = "nest"
# Free per-radical sem overrides: radical char → (wrap, box).
SEM_OVERRIDES: dict[tuple[str, str], tuple[float, float, float, float]] = {}
# Thickness class sem boxes: (wrap, thin|medium|thick) → box.
CLASS_SEM: dict[tuple[str, str], tuple[float, float, float, float]] = {}
# Thickness class phonetic inners: (wrap, thin|medium|thick) → box.
CLASS_INNER: dict[tuple[str, str], tuple[float, float, float, float]] = {}
# Structure-scoped inners: (wrap, thickness, structure_id) → box (lab maps).
CLASS_INNER_STRUCTURE: dict[
    tuple[str, str, str], tuple[float, float, float, float]
] = {}
# Thickness-scoped phonetic slot overrides: (wrap, thickness, "Template.slot") → box.
CLASS_PHONETIC: dict[tuple[str, str, str], tuple[float, float, float, float]] = {}
# Wraps that emit thin/medium/thick glyphs (side splits + any with thickness data).
THICKNESS_WRAPS: set[str] = set()

_WRAP_DEFAULT = dict(WRAP)
_SEM_BOX_DEFAULT = dict(SEM_BOX)
_TONE_MODE_DEFAULT = dict(TONE_MODE)

THICKNESSES = ("thin", "medium", "thick")


def family_id_for(template: str, slot: str = "") -> str | None:
    """Structure-family id for a phonetic variant. None = face-wide only.

    D-LR and D-TB share ``classical``. LIN / T (and anything else) stay face-wide.
    """
    if template in ("LIN", "T"):
        return None
    if template in ("D-LR", "D-TB"):
        return "classical"
    if template in ("RA", "U"):
        return template
    if template in ("CO", "NC", "CC"):
        return structure_id_for(template, slot)
    return None


def structure_id_for(template: str, slot: str) -> str:
    """Match lab ``structure_id`` from template + variant slot name."""
    if template in ("D-LR", "D-TB", "U", "RA", "T", "LIN"):
        return template
    if template == "CO":
        if len(slot) >= 2 and slot[0] == "h" and slot[1].isdigit():
            n = ""
            for ch in slot[1:]:
                if ch.isdigit():
                    n += ch
                else:
                    break
            return f"CO.h{n}" if n else "CO"
        return "CO"
    if template == "NC":
        if len(slot) >= 2 and slot[0] == "c" and slot[1].isdigit():
            n = ""
            for ch in slot[1:]:
                if ch.isdigit():
                    n += ch
                else:
                    break
            return f"NC.c{n}" if n else "NC"
        return "NC"
    if template == "CC":
        # o2c3on0 / o1c2nu_tb / …
        if slot.startswith("o") and "c" in slot[1:]:
            rest = slot[1:]
            o_digits = ""
            i = 0
            while i < len(rest) and rest[i].isdigit():
                o_digits += rest[i]
                i += 1
            if i < len(rest) and rest[i] == "c":
                i += 1
                c_digits = ""
                while i < len(rest) and rest[i].isdigit():
                    c_digits += rest[i]
                    i += 1
                if o_digits and c_digits:
                    return f"CC.o{o_digits}c{c_digits}"
        return "CC"
    return template


def resolve_class_inner(
    wrap: str,
    thickness: str | None,
    structure: str | None = None,
) -> tuple[float, float, float, float]:
    """Lab order: structure → * → flat thickness inner → WRAP[wrap]."""
    if thickness:
        if structure:
            hit = CLASS_INNER_STRUCTURE.get((wrap, thickness, structure))
            if hit is not None:
                return hit
            star = CLASS_INNER_STRUCTURE.get((wrap, thickness, "*"))
            if star is not None:
                return star
        flat = CLASS_INNER.get((wrap, thickness))
        if flat is not None:
            return flat
    return tuple(WRAP.get(wrap, (0.0, 0.0, 1.0, 1.0)))  # type: ignore[return-value]


def _wrap_has_thickness_geometry(cfg: dict) -> bool:
    for key in ("classes", "inners", "phonetic", "split"):
        v = cfg.get(key)
        if isinstance(v, dict) and v:
            return True
    return False


def _q05(x: float) -> float:
    return round(x * 20) / 20.0


def _derived_inner(sem: list[float], gap: float, slot: str) -> tuple[float, float, float, float]:
    """Phonetic inner from sem box + gap (same rules as jczspec.cli enumerate-wraps)."""
    sx, sy, sw, sh = sem
    if slot in ("s-left", "s-left-parentheses"):
        raw = [sx + sw + gap, 0.0, max(0.05, 1.0 - (sx + sw + gap)), 1.0]
    elif slot in ("s-right",):
        raw = [0.0, 0.0, max(0.05, sx - gap), 1.0]
    elif slot in ("s-top", "s-cap"):
        raw = [0.0, sy + sh + gap, 1.0, max(0.05, 1.0 - (sy + sh + gap))]
    elif slot in ("s-bottom", "s-cup"):
        raw = [0.0, 0.0, 1.0, max(0.05, sy - gap)]
    else:
        raw = [
            sx + gap,
            sy + gap,
            max(0.05, sw - 2 * gap),
            max(0.05, sh - 2 * gap),
        ]
    return tuple(_q05(v) for v in raw)  # type: ignore[return-value]


def _load_wrapslots_geometry() -> None:
    """Overlay WRAP/SEM_BOX/TONE_MODE from spec/wrapslots.json when present."""
    path = PKG.parent / "spec" / "wrapslots.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    for s in data.get("slots", []):
        slot = s["slot"]
        if "inner" in s:
            WRAP[slot] = tuple(s["inner"])  # type: ignore
        if "sem" in s:
            SEM_BOX[slot] = tuple(s["sem"])  # type: ignore
        if "tone_mode" in s:
            TONE_MODE[slot] = s["tone_mode"]
        for rad, ov in (s.get("radicals_overrides") or {}).items():
            if isinstance(ov, dict) and "sem" in ov:
                SEM_OVERRIDES[(rad, slot)] = tuple(ov["sem"])  # type: ignore
            elif isinstance(ov, (list, tuple)) and len(ov) == 4:
                SEM_OVERRIDES[(rad, slot)] = tuple(ov)  # type: ignore


def _seed_split_classes(layout: dict | None) -> None:
    """Fill CLASS_SEM / CLASS_INNER from split presets (starting or stored)."""
    from build.splits import SPLIT_WRAPS, effective_ratio, boxes_for_ratio

    for wrap in SPLIT_WRAPS:
        for th in THICKNESSES:
            ratio = effective_ratio(layout, wrap, th)
            sem, inner = boxes_for_ratio(wrap, ratio)
            CLASS_SEM.setdefault((wrap, th), sem)
            CLASS_INNER.setdefault((wrap, th), inner)


def apply_layout_overlay(layout: dict | None = None, *, base: str | None = None) -> None:
    """Overlay SEM_BOX / WRAP / TONE_MODE from designed.json#layout (or legacy)."""
    if layout is None:
        try:
            from build.geometry_docs import load_layout_for_base

            layout = load_layout_for_base(base)
        except Exception:
            path = PKG.parent / "data" / "semanophores" / "layout.json"
            if not path.exists():
                layout = {}
            else:
                layout = json.loads(path.read_text(encoding="utf-8"))
    if layout is None:
        layout = {}
    _seed_split_classes(layout)
    if not layout:
        return
    for slot, cfg in (layout.get("slots") or {}).items():
        if not isinstance(cfg, dict):
            continue
        if "sem" in cfg and isinstance(cfg["sem"], (list, tuple)) and len(cfg["sem"]) == 4:
            SEM_BOX[slot] = tuple(float(x) for x in cfg["sem"])  # type: ignore
        if "tone_mode" in cfg:
            TONE_MODE[slot] = str(cfg["tone_mode"])
        gap = float(cfg.get("gap", 0.02))
        if "inner" in cfg and isinstance(cfg["inner"], (list, tuple)) and len(cfg["inner"]) == 4:
            WRAP[slot] = tuple(float(x) for x in cfg["inner"])  # type: ignore
        elif "sem" in cfg and isinstance(cfg["sem"], (list, tuple)) and len(cfg["sem"]) == 4:
            WRAP[slot] = _derived_inner([float(x) for x in cfg["sem"]], gap, slot)
        for rad, ov in (cfg.get("radicals") or {}).items():
            if isinstance(ov, dict) and "sem" in ov:
                SEM_OVERRIDES[(rad, slot)] = tuple(ov["sem"])  # type: ignore
            elif isinstance(ov, (list, tuple)) and len(ov) == 4:
                SEM_OVERRIDES[(rad, slot)] = tuple(ov)  # type: ignore
        for thickness, box in (cfg.get("classes") or {}).items():
            if isinstance(box, (list, tuple)) and len(box) == 4:
                CLASS_SEM[(slot, str(thickness))] = tuple(float(x) for x in box)
        for thickness, box in (cfg.get("inners") or {}).items():
            th = str(thickness)
            if isinstance(box, (list, tuple)) and len(box) == 4:
                CLASS_INNER[(slot, th)] = tuple(float(x) for x in box)
            elif isinstance(box, dict):
                for structure, sbox in box.items():
                    if not (isinstance(sbox, (list, tuple)) and len(sbox) == 4):
                        continue
                    placed = tuple(float(x) for x in sbox)
                    CLASS_INNER_STRUCTURE[(slot, th, str(structure))] = placed
                    if structure == "*":
                        CLASS_INNER[(slot, th)] = placed
        for thickness, slots_map in (cfg.get("phonetic") or {}).items():
            if not isinstance(slots_map, dict):
                continue
            for tmpl_slot, box in slots_map.items():
                if isinstance(box, (list, tuple)) and len(box) == 4:
                    CLASS_PHONETIC[(slot, str(thickness), str(tmpl_slot))] = tuple(
                        float(x) for x in box
                    )
        if _wrap_has_thickness_geometry(cfg):
            THICKNESS_WRAPS.add(slot)


def reload_geometry(*, base: str | None = None, layout: dict | None = None) -> None:
    """Reset wrap geometry, load wrapslots, then overlay designed.json#layout."""
    global SEM_OVERRIDES, CLASS_SEM, CLASS_INNER, CLASS_INNER_STRUCTURE, CLASS_PHONETIC
    WRAP.clear()
    WRAP.update(_WRAP_DEFAULT)
    SEM_BOX.clear()
    SEM_BOX.update(_SEM_BOX_DEFAULT)
    TONE_MODE.clear()
    TONE_MODE.update(_TONE_MODE_DEFAULT)
    SEM_OVERRIDES = {}
    CLASS_SEM = {}
    CLASS_INNER = {}
    CLASS_INNER_STRUCTURE = {}
    CLASS_PHONETIC = {}
    THICKNESS_WRAPS.clear()
    from build.splits import SPLIT_WRAPS as _SPLIT_WRAPS

    THICKNESS_WRAPS.update(_SPLIT_WRAPS)
    _load_wrapslots_geometry()
    if layout is not None:
        apply_layout_overlay(layout)
    else:
        apply_layout_overlay(base=base)


def reachable_thickness_map(
    sl: dict,
    *,
    atom_ok: Callable[[str], bool] | None = None,
) -> tuple[dict[tuple[str, str], list[str]], list[tuple[str, str, str]]]:
    """(wrap, thickness) → radicals that have an outline; plus dropped triples."""
    try:
        from jczspec.semanophores import thickness_for as _thickness_for
    except Exception:  # pragma: no cover
        def _thickness_for(char: str, wrap: str) -> str | None:  # type: ignore
            return None

    present: dict[tuple[str, str], list[str]] = {}
    dropped: list[tuple[str, str, str]] = []
    for s in sl.get("semanophores") or []:
        w = s.get("wrap")
        ch = s.get("char")
        if not w or not ch:
            continue
        th = _thickness_for(ch, w)
        if not th:
            continue
        if atom_ok is not None and not atom_ok(ch):
            dropped.append((w, th, ch))
            continue
        present.setdefault((w, th), []).append(ch)
    # A dropped triple whose (wrap, th) still has another present radical is kept.
    dropped = [t for t in dropped if (t[0], t[1]) not in present]
    return present, dropped


def wrap_targets_for(
    wrap: str,
    present: dict[tuple[str, str], list[str]] | None = None,
) -> list[tuple[str, str | None]]:
    """(wkey_suffix, thickness|None) for emission."""
    if wrap in THICKNESS_WRAPS:
        ths = (
            [th for th in THICKNESSES if (wrap, th) in (present or {})]
            if present is not None
            else list(THICKNESSES)
        )
        if ths:
            return [(f"{wrap.replace('-', '_')}_{th}", th) for th in ths]
    return [(wrap.replace("-", "_"), None)]


reload_geometry()


def load_template_slot_overrides(base: str | None) -> dict[str, dict]:
    """Load ``templates.<tmpl>.slots`` (and U mark/letter) from designed.json."""
    if not base:
        return {}
    from build.geometry_docs import load_designed_doc

    data = load_designed_doc(base)
    raw = data.get("templates") or {}
    out: dict[str, dict] = {}
    for tmpl, cfg in raw.items():
        if isinstance(cfg, dict):
            out[tmpl] = cfg
    return out


def resolve_slot_box(
    template: str,
    slot: str,
    default_box: tuple[float, float, float, float],
    template_cfgs: dict[str, dict],
    atom: str | None = None,
) -> tuple[float, float, float, float]:
    """Prefer rules.json overrides; fall back to the equal-split default.

    Resolution order (most specific first):
    1. ``templates.<tmpl>.atoms.<slot>.<atom>`` — this letter only
    2. ``templates.<tmpl>.slots.<slot>`` — all letters in the slot
    3. unary ``mark`` / ``letter`` (template U)
    4. equal-split ``default_box``
    """
    cfg = template_cfgs.get(template) or {}
    if atom:
        atoms = cfg.get("atoms") or {}
        slot_atoms = atoms.get(slot) if isinstance(atoms, dict) else None
        if isinstance(slot_atoms, dict):
            box = slot_atoms.get(atom)
            if isinstance(box, (list, tuple)) and len(box) == 4:
                return tuple(float(x) for x in box)  # type: ignore[return-value]
    slots = cfg.get("slots") or {}
    if slot in slots and isinstance(slots[slot], (list, tuple)) and len(slots[slot]) == 4:
        return tuple(float(x) for x in slots[slot])  # type: ignore[return-value]
    if template == "U":
        if slot == "mk" and "mark" in cfg:
            return tuple(float(x) for x in cfg["mark"])  # type: ignore[return-value]
        if slot == "lt" and "letter" in cfg:
            return tuple(float(x) for x in cfg["letter"])  # type: ignore[return-value]
    return default_box

# CC arities we shape in FEA (every onset×coda with nucleus used by the 35 shapes)
CC_ARITIES = [
    (1, 2), (1, 3),
    (2, 0), (2, 1), (2, 2), (2, 3),
    (3, 0), (3, 1), (3, 2), (3, 3),
]
CO_HEIGHTS = (2, 3)
NC_CODA_NS = (1, 2, 3)


def atom_tag(atom: str) -> str:
    return f"u{ord(atom):04X}"


def nest(outer, inner):
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    return (ox + ix * ow, oy + iy * oh, iw * ow, ih * oh)


def wrap_box(b, r):
    u0, v0, uw, uh = b
    r0, s0, rw, rh = r
    return (r0 + u0 * rw, s0 + v0 * rh, uw * rw, uh * rh)


def dual_slots(mode: str):
    if mode == "tb":
        return [("on", (0, 0, 1, 0.5)), ("nu", (0, 0.5, 1, 0.5))]
    return [("on", (0, 0, 0.5, 1)), ("nu", (0.5, 0, 0.5, 1))]


def source_frame_key(
    base: str | None,
    atom: str,
    family: str | None,
) -> tuple[float, float, float, float] | None:
    """Resolved family src frame when it differs from face-wide; else None."""
    if not base or not family or not atom:
        return None
    from build.design_box import resolve_design_box

    try:
        fam_box = resolve_design_box(base, atom, source="font", family=family)
        face_box = resolve_design_box(base, atom, source="font", family=None)
    except Exception:
        return None
    if fam_box == face_box:
        return None
    return fam_box


def variants_for_inventory(
    sl: dict,
    *,
    base: str | None = None,
    layout: dict | None = None,
    rules: dict | None = None,
    atom_ok: Callable[[str], bool] | None = None,
) -> list[dict]:
    """Full (or slice) variant enumeration. Alias: variants_for_slice.

    Carrier rule: toneless full-wrap last phonetic has advance 1000; toned chains
    give advance 1000 to T.mk.full (``.tf`` twins always advance 0).
    """
    reload_geometry(base=base, layout=layout)
    if rules is not None:
        template_cfgs = {
            k: v for k, v in (rules.get("templates") or {}).items() if isinstance(v, dict)
        }
        cfg = load_tone_config(base) if base else {}
        tone = rules.get("tone") if isinstance(rules.get("tone"), dict) else None
        if tone:
            if "fit" in tone:
                cfg["fit"] = tuple(float(x) for x in tone["fit"])
            if "box" in tone:
                cfg["box"] = tuple(float(x) for x in tone["box"])
            if "gap" in tone:
                cfg["gap"] = float(tone["gap"])
        if cfg:
            apply_config(cfg)
    else:
        if base:
            apply_config(load_tone_config(base))
        template_cfgs = load_template_slot_overrides(base)
    assert_tone_fit()
    consonants = list(sl["consonants"])
    finals = list(sl["finals"])
    wraps = list(sl.get("wrap_classes") or ["full", "s-left", "s-top"])
    templates = set(sl.get("templates") or ["D-LR", "D-TB", "RA", "CC"])
    unary = sl.get("unary_mark") or UNARY_MARK
    raw_tones = list(sl.get("tones") or TONE_ATOMS)
    tones = []
    for t in raw_tones:
        tones.append(TONE_MN_FROM_LEGACY[t] if t in LEGACY_TONE_ATOMS else t)
    for m in TONE_ATOMS:
        if m not in tones:
            tones.append(m)
    tones = list(dict.fromkeys(tones))
    letters = consonants + finals  # phonetic atoms excluding mark unless listed
    out: list[dict] = []
    registry = BoxRegistry()
    name_map: dict[str, str] = {}
    physical: dict[str, dict] = {}  # physical name → glyph row

    def add_linear(atom: str, *, advance: int = 1000, cp: int | None = None,
                   box=None, name: str | None = None, **extra) -> None:
        if cp is None:
            cp = letter_cp(atom)
        row = {
            "name": name or f"jcz.L.{atom_tag(atom)}",
            "kind": "linear",
            "atom": atom,
            "cp": cp,
            "box": list(box if box is not None else [0, 0, 1, 1]),
            "advance": advance,
        }
        row.update(extra)
        out.append(row)

    for a in consonants + finals:
        add_linear(a)
        # Linear FIT twin: letter + Mn with no ZWJ (RIME linear candidates).
        # No cmap — substituted only via FEA.
        out.append({
            "name": f"jcz.L.{atom_tag(a)}.tf",
            "kind": "variant",
            "atom": a,
            "template": "LIN",
            "slot": "lt",
            "wrap": "full",
            "box": list(FIT_BOX),
            "advance": 0,
            "tone_fit": True,
        })
    if unary not in consonants and unary not in finals:
        add_linear(unary)
    # Live Mn tones: cmap at real codepoints. Linear Mn seats advance 0;
    # T.mk.full (below) is the toned-cluster carrier (advance 1000).
    # Legacy SPUA seats share these glyphs via cmap (compile_real).
    for a in tones:
        add_linear(a, advance=0, cp=ord(a), box=list(TONE_BOX))
    # Zero-advance linear unary mark (used in linear unary + Mn chains).
    # Box from designed.json templates.U (same mark the composed unary uses).
    lin_mk = resolve_slot_box(
        "U", "mk", (0.0, 0.0, 1.0, 0.3), template_cfgs
    )
    out.append({
        "name": f"jcz.L.{atom_tag(unary)}.tf",
        "kind": "variant",
        "atom": unary,
        "template": "LIN",
        "slot": "mk",
        "wrap": "full",
        "box": list(lin_mk),
        "advance": 0,
        "tone_fit": True,
    })

    for s in sl["semanophores"]:
        w = s["wrap"]
        # Unique base per (char, wrap) so multi-slot radicals don't collide.
        # Default wrap also maps from cmap[cp]; alternates use cmap14 + VS.
        out.append({
            "name": f"jcz.sem.{s['cp']:04X}.{w}",
            "kind": "sem_base",
            "atom": s["char"],
            "cp": s["cp"],
            "wrap": w,
            "vs_cp": s.get("vs_cp"),
            "is_default": bool(s.get("is_default", True)),
            "box": [0, 0, 1, 1],
            "advance": 1000,
        })

    def _emit_physical(row: dict) -> None:
        n = row["name"]
        if n not in physical:
            physical[n] = row
            out.append(row)

    present_th, dropped_th = reachable_thickness_map(sl, atom_ok=atom_ok)

    def _wrap_targets(wrap: str) -> list[tuple[str, str | None]]:
        """(wkey_suffix, thickness|None). Only thicknesses that have a radical."""
        return wrap_targets_for(wrap, present_th)

    def _resolve_phonetic_box(
        template: str,
        slot: str,
        default_box: tuple[float, float, float, float],
        *,
        wrap: str,
        thickness: str | None,
        atom: str | None,
    ) -> tuple[float, float, float, float]:
        if wrap != "full" and thickness:
            hit = CLASS_PHONETIC.get((wrap, thickness, f"{template}.{slot}"))
            if hit is not None:
                return hit
            # Thickness family never inherits shared templates.*.slots.
            if atom:
                cfg = template_cfgs.get(template) or {}
                atoms = (cfg.get("atoms") or {}).get(slot) or {}
                abox = atoms.get(atom) if isinstance(atoms, dict) else None
                if isinstance(abox, (list, tuple)) and len(abox) == 4:
                    return tuple(float(x) for x in abox)  # type: ignore[return-value]
            return default_box
        return resolve_slot_box(
            template, slot, default_box, template_cfgs, atom=atom
        )

    def add_var(
        atom: str,
        template: str,
        slot: str,
        wrap: str,
        box,
        *,
        cell_end: bool = False,
        thickness: str | None = None,
    ) -> None:
        local = _resolve_phonetic_box(
            template,
            slot,
            tuple(box),
            wrap=wrap,
            thickness=thickness,
            atom=atom,
        )
        # Last slot of an unwrapped toneless block carries the em.
        # Tone-fit twins (.tf) always advance 0 — T.mk.full is the toned carrier.
        advance = 1000 if cell_end and wrap == "full" else 0
        fam = family_id_for(template, slot)
        structure = structure_id_for(template, slot) if thickness else None
        region = resolve_class_inner(wrap, thickness, structure)
        placed = wrap_box(local, region)
        wkey = wrap.replace("-", "_")
        if thickness:
            wkey = f"{wkey}_{thickness}"
        logical = f"jcz.v.{atom_tag(atom)}.{template}.{slot}.{wkey}"
        src_box = source_frame_key(base, atom, fam)
        # Carrier (adv 1000) and wrapped (adv 0) must not share a physical glyph
        # when geometry coincides — see BoxRegistry.physical_name(carrier=…).
        phys = registry.physical_name(
            atom, placed, tf=False, carrier=(advance == 1000), src_box=src_box
        )
        row = {
            "name": phys,
            "kind": "variant",
            "atom": atom,
            "template": template,
            "slot": slot,
            "wrap": wrap,
            "thickness": thickness,
            "family": fam,
            "box": list(registry.round_box(placed)),
            "advance": advance,
            "box_id": registry.get_id(placed),
        }
        if phys in physical:
            # Same carrier/non-carrier class: advances should already match.
            physical[phys]["advance"] = max(physical[phys]["advance"], advance)
        else:
            _emit_physical(row)
        name_map[logical] = phys
        # Tone-fit twin: nest the wrapped square into FIT (tone sits at cell TONE).
        if template != "T":
            fit_box = nest_fit(FIT_BOX, placed)
            logical_tf = f"{logical}.tf"
            phys_tf = registry.physical_name(
                atom, fit_box, tf=True, src_box=src_box
            )
            row_tf = {
                "name": phys_tf,
                "kind": "variant",
                "atom": atom,
                "template": template,
                "slot": slot,
                "wrap": wrap,
                "thickness": thickness,
                "family": fam,
                "box": list(registry.round_box(fit_box)),
                "advance": 0,
                "tone_fit": True,
                "box_id": registry.get_id(fit_box),
            }
            _emit_physical(row_tf)
            name_map[logical_tf] = phys_tf

    def add_var_wraps(
        atom: str,
        template: str,
        slot: str,
        wrap: str,
        box,
        *,
        cell_end: bool = False,
    ) -> None:
        for _wkey, th in _wrap_targets(wrap):
            add_var(
                atom, template, slot, wrap, box, cell_end=cell_end, thickness=th
            )

    # --- Classical duals ---
    if "D-TB" in templates or "D-LR" in templates:
        for c in consonants:
            mode = INITIAL_MODE.get(c, "lr")
            tmpl = "D-TB" if mode == "tb" else "D-LR"
            if tmpl not in templates:
                continue
            for slot, box in dual_slots(mode):
                atoms = [c] if slot == "on" else finals
                for w in wraps:
                    for a in atoms:
                        add_var_wraps(
                            a, tmpl, slot, w, box, cell_end=(slot == "nu")
                        )

    # --- Remaining-axis ---
    # TB: classical dual in left 2/3 + coda column (on_tb / nu_tb).
    # LR: equal thirds (⿲), not nested ⿰⿰ — on / nu_lr must not share a glyph name.
    if "RA" in templates:
        for c in consonants:
            mode = INITIAL_MODE.get(c, "lr")
            for slot, inner in dual_slots(mode):
                box = nest(RA_LEFT, inner)
                atoms = [c] if slot == "on" else finals
                if slot == "on":
                    slot_name = "on_tb" if mode == "tb" else "on"
                else:
                    slot_name = f"nu_{mode}"
                for w in wraps:
                    for a in atoms:
                        add_var_wraps(a, "RA", slot_name, w, box)
            for w in wraps:
                for a in consonants:
                    add_var_wraps(a, "RA", "co", w, RA_CODA, cell_end=True)

    # --- Unary ---
    if "U" in templates:
        for slt in slots_for_template("U"):
            slot = "mk" if slt.role == "unary_mark" else "lt"
            box = slt.box
            for w in wraps:
                if slot == "mk":
                    add_var_wraps(unary, "U", slot, w, box)
                else:
                    for a in letters:
                        add_var_wraps(a, "U", slot, w, box, cell_end=True)

    # --- CO (consonant-only stacks) ---
    if "CO" in templates:
        for h in CO_HEIGHTS:
            for slt in slots_for_template("CO", onset_n=h):
                slot = f"h{h}on{slt.index}"
                last = slt.index == h - 1
                for w in wraps:
                    for a in consonants:
                        add_var_wraps(a, "CO", slot, w, slt.box, cell_end=last)

    # --- NC (nucleus + coda stack) ---
    if "NC" in templates:
        for cn in NC_CODA_NS:
            for slt in slots_for_template("NC", coda_n=cn):
                if slt.role == "nucleus":
                    slot = f"c{cn}nu"
                    atoms = finals
                    last = False
                else:
                    slot = f"c{cn}co{slt.index}"
                    atoms = consonants
                    last = slt.index == cn - 1
                for w in wraps:
                    for a in atoms:
                        add_var_wraps(a, "NC", slot, w, slt.box, cell_end=last)

    # --- CC (onset stack | nucleus | coda stack) ---
    # Lone onset (o1c2 / o1c3): tb nests dual in left 2/3; lr keeps equal thirds.
    # Slot names carry _tb / _lr so FEA can bind @C_TB vs @C_LR separately.
    if "CC" in templates:
        for on_n, co_n in CC_ARITIES:
            lone_modes = ("tb", "lr") if on_n == 1 and co_n >= 2 else (None,)
            for mode in lone_modes:
                for slt in slots_for_template(
                    "CC",
                    onset_n=on_n,
                    coda_n=co_n,
                    nucleus=True,
                    onset_mode=mode or "lr",
                ):
                    suffix = f"_{mode}" if mode else ""
                    if slt.role == "onset":
                        slot = f"o{on_n}c{co_n}on{slt.index}{suffix}"
                        if mode == "tb":
                            atoms = [c for c in consonants if INITIAL_MODE.get(c, "lr") == "tb"]
                        elif mode == "lr":
                            atoms = [c for c in consonants if INITIAL_MODE.get(c, "lr") == "lr"]
                        else:
                            atoms = consonants
                        last = False
                    elif slt.role == "nucleus":
                        slot = f"o{on_n}c{co_n}nu{suffix}"
                        atoms = finals
                        last = co_n == 0
                    else:
                        slot = f"o{on_n}c{co_n}co{slt.index}{suffix}"
                        atoms = consonants
                        last = slt.index == co_n - 1
                    for w in wraps:
                        for a in atoms:
                            add_var_wraps(a, "CC", slot, w, slt.box, cell_end=last)
        # Map o2c1 short FEA names onto the long o2c1 slot boxes (no extra glyphs).
        for slt in slots_for_template("CC", onset_n=2, coda_n=1, nucleus=True):
            if slt.role == "onset":
                short, long = f"on{slt.index}", f"o2c1on{slt.index}"
                atoms = consonants
            elif slt.role == "nucleus":
                short, long = "nu", "o2c1nu"
                atoms = finals
            else:
                short, long = "co", "o2c1co0"
                atoms = consonants
            for w in wraps:
                for wkey, _th in _wrap_targets(w):
                    for a in atoms:
                        for tf in ("", ".tf"):
                            logical_short = f"jcz.v.{atom_tag(a)}.CC.{short}.{wkey}{tf}"
                            logical_long = f"jcz.v.{atom_tag(a)}.CC.{long}.{wkey}{tf}"
                            if logical_long in name_map:
                                name_map[logical_short] = name_map[logical_long]

    # Tone mark overlays: always at cell TONE (outermost). T.mk.full is the
    # toned-cluster carrier (advance 1000); wrapped T.mk.* stay advance 0
    # and share one physical glyph per tone (same box, same advance).
    for w in wraps:
        for a in tones:
            wkey = w.replace("-", "_")
            mode = TONE_MODE.get(w, "nest")
            placed = tuple(TONE_BOX)
            adv = 1000 if w == "full" else 0
            # One physical glyph per tone for every wrap (same box, advance 0);
            # full wrap keeps its own carrier (advance 1000).
            phys = (
                f"jcz.v.{atom_tag(a)}.T.mk.full"
                if adv == 1000
                else f"jcz.v.{atom_tag(a)}.T.mk.wrap"
            )
            logical = f"jcz.v.{atom_tag(a)}.T.mk.{wkey}"
            row = {
                "name": phys,
                "kind": "variant",
                "atom": a,
                "template": "T",
                "slot": "mk",
                "wrap": w,
                "box": list(placed),
                "advance": adv,
                "tone_mode": mode if w != "full" else "nest",
            }
            if phys not in physical:
                _emit_physical(row)
            name_map[logical] = phys

    try:
        from jczspec.semanophores import thickness_for as _thickness_for
    except Exception:  # pragma: no cover
        def _thickness_for(char: str, wrap: str) -> str | None:  # type: ignore
            return None

    for s in sl["semanophores"]:
        w = s["wrap"]
        th = _thickness_for(s["char"], w)
        box = SEM_OVERRIDES.get((s["char"], w))
        if box is None and th:
            box = CLASS_SEM.get((w, th))
        if box is None:
            box = SEM_BOX[w]
        out.append({
            "name": f"jcz.s.{s['cp']:04X}.{w}.k0",
            "kind": "sem_var",
            "atom": s["char"],
            "wrap": w,
            "box": list(box),
            # Wrap chains end on the semanophore variant (replaces jcz.cell).
            "advance": 1000,
        })
        # Tone-fit twin: shrink the radical with the phonetic square into FIT.
        fit_box = nest_fit(FIT_BOX, tuple(box))
        out.append({
            "name": f"jcz.s.{s['cp']:04X}.{w}.k0.tf",
            "kind": "sem_var",
            "atom": s["char"],
            "wrap": w,
            "box": list(fit_box),
            "advance": 1000,
            "tone_fit": True,
        })
    # Dedicated SPUA joiner is the live cmap; ZWJ alias added in compile_real.
    out.append({
        "name": "jcz.J",
        "kind": "joiner",
        "cp": dedicated_joiner_cp(),
        "advance": 0,
    })

    global NAME_MAP
    NAME_MAP = dict(name_map)
    seen: dict[str, dict] = {}
    for g in out:
        seen[g["name"]] = g
    # Stash map on a sentinel so callers can retrieve it.
    result = list(seen.values())
    result.append({
        "name": ".jcz.name_map",
        "kind": "meta",
        "name_map": NAME_MAP,
        "box_registry": registry.dump(),
        "dropped_thickness": [
            {"wrap": w, "thickness": th, "radical": ch} for w, th, ch in dropped_th
        ],
        "advance": 0,
    })
    return result


# Back-compat name used by compile_real / tests
variants_for_slice = variants_for_inventory


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice", type=Path, default=PKG / "engine" / "full.json")
    ap.add_argument("-o", type=Path, default=PKG / "dist" / "full" / "manifest.json")
    args = ap.parse_args()
    sl = json.loads(args.slice.read_text(encoding="utf-8"))
    variants = variants_for_inventory(sl)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(
        json.dumps({"manifest": sl, "glyphs": variants, "count": len(variants)},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"glyphs={len(variants)} -> {args.o}")


if __name__ == "__main__":
    main()
