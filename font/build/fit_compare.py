"""Stage 1B: offline fit trials from real outlines and real phonetic slots.

Does not write designed.json, glyphs.json, or font/dist. The new path never
reads design_box as geometry; the legacy path is a separate stretch of the
grid or authored box.
"""

from __future__ import annotations

import json
import random
import subprocess
from pathlib import Path
from typing import Any

from build.compile_real import cell_box_to_font
from build.design_box import resolve_design_box
from build.fit import (
    OPTICAL_SCHEMA,
    PLACEMENT_ENGINE,
    apply_affine,
    fit_report,
    policy_definition,
)
from build.geometry_docs import (
    cell_face_for,
    design_box_scope,
    design_grid_for,
    load_glyphs_doc,
    load_rules_layout,
)
from jczspec.inventory import CONSONANT_ATOMS, FINAL_ATOMS, UNARY_MARK
from lab.outlines import atom_outline, load_host
from lab.scene import build_scene

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent

SPECIMEN_SET = "stage1b-v1"
FACES = (
    "source-han-serif-regular",
    "source-han-sans-regular",
    "pmingliu",
)
TRIALS = (
    "legacy",
    "ink-stretch",
    "proportional",
    "adaptive-1.1",
    "adaptive-1.2",
    "adaptive-1.4",
)
TRIAL_POLICY = {
    "ink-stretch": "stretch",
    "proportional": "proportional",
    "adaptive-1.1": "adaptive-1.1",
    "adaptive-1.2": "adaptive-1.2",
    "adaptive-1.4": "adaptive-1.4",
}

# Ink aspect w/h and occupancy (ink area / design-grid area).
ASPECT_NARROW = 0.75
ASPECT_WIDE = 1.25
OCC_SPARSE = 0.20
OCC_FULL = 0.50
REPRESENTATIVE_QUOTA = "1 atom per nonempty (aspect, occupancy) cell; extra stack context for one square/typical"
GOOD_QUOTA = {"source-han-serif-regular": 6, "source-han-sans-regular": 4, "pmingliu": 4}
REP_SEED = 20261024

KNOWN_SYLLABLES = (
    ("faa", "夫"),
    ("faat", "夫"),
    ("ffaa", "夫"),
    ("haa", "亾"),
    ("faas", "夫"),
    ("sm", "五"),
    ("ei", UNARY_MARK),
)
KNOWN_SYNTHETIC = (
    ("丨", "D-LR", "on", "thin stroke in a side slot"),
    ("口", "D-LR", "on", "dense form in a side slot"),
    ("𠄡", "U", "lt", "legacy 𠄡; falls back to 五 if the outline is missing"),
)
WRAP_TILE = {"roman": "baa1", "wrap": "s-left", "sem": "亻"}
TONE_TILE = {"roman": "ei1"}

TILE = 140
COLS = 8


def source_revision() -> str:
    try:
        return (
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True)
            .strip()
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _host_for(base: str) -> dict:
    full = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    cfg = dict((full.get("bases") or {}).get(base) or {})
    base_file = PKG / "bases" / f"{base}.json"
    if base_file.exists():
        cfg.update(json.loads(base_file.read_text(encoding="utf-8")))
    return load_host(cfg)


def _scene(base: str, roman: str, *, wrap: str | None = None, sem: str | None = None) -> dict:
    rules, layout = load_rules_layout(base)
    glyphs = load_glyphs_doc(base)
    return build_scene(roman, base=base, rules=rules, layout=layout, wrap=wrap, sem=sem, siblings=0, glyphs=glyphs)


def _phonetic_component(scene: dict, atom: str) -> dict | None:
    for c in scene.get("components") or []:
        if c.get("kind") == "slot" and c.get("atom") == atom:
            return c
    return None


def _target_from_cell(
    cell: tuple[float, float, float, float],
    frame: tuple[float, float, float, float],
    *,
    tuck: bool,
) -> tuple[float, float, float, float]:
    return cell_box_to_font(cell, frame, tuck=tuck)


def _legacy_stretch(
    src_box: tuple[float, float, float, float],
    target: tuple[float, float, float, float],
) -> tuple[float, float, float, float, float, float]:
    """place_from_draw mapping. Not fit_transform; source may be a design_box."""
    sx0, sy0, sx1, sy1 = (float(v) for v in src_box)
    tx0, ty0, tx1, ty1 = (float(v) for v in target)
    sw, sh = sx1 - sx0, sy1 - sy0
    tw, th = tx1 - tx0, ty1 - ty0
    if sw <= 0 or sh <= 0 or tw <= 0 or th <= 0:
        raise ValueError("degenerate legacy frame or target")
    sx, sy = tw / sw, th / sh
    return (sx, 0.0, 0.0, sy, tx0 - sx0 * sx, ty0 - sy0 * sy)


def _legacy_tone_affine(
    src: tuple[float, float, float, float],
    target: tuple[float, float, float, float],
) -> tuple[float, float, float, float, float, float]:
    tx0, ty0, tx1, ty1 = target
    sx0, sy0, sx1, sy1 = src
    sw, sh = sx1 - sx0, sy1 - sy0
    tw, th = tx1 - tx0, ty1 - ty0
    if sw <= 0 or sh <= 0 or tw <= 0 or th <= 0:
        raise ValueError("degenerate tone frame or target")
    s = min(tw / sw, th / sh)
    return (s, 0.0, 0.0, s, tx1 - sx1 * s, ty1 - sy1 * s)


def _aspect_bin(w: float, h: float) -> str:
    ratio = w / h
    if ratio < ASPECT_NARROW:
        return "narrow"
    if ratio > ASPECT_WIDE:
        return "wide"
    return "square"


def _occupancy_bin(ink: tuple[float, float, float, float], grid: tuple[float, float, float, float]) -> str:
    iw = max(ink[2] - ink[0], 0.0)
    ih = max(ink[3] - ink[1], 0.0)
    gw = max(grid[2] - grid[0], 1e-9)
    gh = max(grid[3] - grid[1], 1e-9)
    occ = (iw * ih) / (gw * gh)
    if occ < OCC_SPARSE:
        return "sparse"
    if occ > OCC_FULL:
        return "full"
    return "typical"


def _ink_metrics(host: dict, atom: str, grid: tuple[float, float, float, float]) -> dict[str, Any] | None:
    ol = atom_outline(host, atom)
    ink = tuple(float(v) for v in ol["ink"])
    if ink[2] <= ink[0] or ink[3] <= ink[1] or ol.get("tag") == "missing":
        return None
    w, h = ink[2] - ink[0], ink[3] - ink[1]
    return {
        "atom": atom,
        "ink": ink,
        "aspect": _aspect_bin(w, h),
        "occupancy": _occupancy_bin(ink, grid),
        "d": ol.get("d") or "",
        "tag": ol.get("tag"),
    }


def _legacy_label(base: str, atom: str, family: str | None, glyphs: dict) -> dict[str, Any]:
    scope = design_box_scope(base, atom, family=family, doc=glyphs)
    present = scope in ("face", "family")
    return {
        "present": present,
        "scope": scope,
        "family": family,
    }


def _record(
    *,
    sid: str,
    face: str,
    atom: str,
    category: str,
    context: str,
    family: str | None,
    template: str,
    slot: str,
    roman: str | None,
    source_ink: list[float],
    target: list[float],
    path_d: str,
    legacy_override: dict[str, Any],
    note: str = "",
    renderer: str = "phonetic",
) -> dict[str, Any]:
    return {
        "id": sid,
        "face": face,
        "atom": atom,
        "category": category,
        "structural_context": context,
        "family": family,
        "template": template,
        "slot": slot,
        "roman": roman,
        "source_ink": source_ink,
        "target": target,
        "path_d": path_d,
        "legacy_override": legacy_override,
        "note": note,
        "renderer": renderer,
        "decision": "",
    }


def _from_scene_atom(
    face: str,
    roman: str,
    atom: str,
    *,
    category: str,
    note: str = "",
) -> dict[str, Any] | None:
    scene = _scene(face, roman)
    if not scene.get("ok"):
        return None
    comp = _phonetic_component(scene, atom)
    if comp is None:
        return None
    ol = (scene.get("outlines") or {}).get(atom) or {}
    ink = [float(v) for v in (ol.get("ink") or comp.get("ink") or [])]
    if len(ink) != 4:
        return None
    frame = tuple(float(v) for v in (scene.get("cell_frame") or scene["ideo"]))
    cell = tuple(float(v) for v in comp["cell"])
    tuck = bool(comp.get("tuck", True))
    target = list(_target_from_cell(cell, frame, tuck=tuck))
    glyphs = load_glyphs_doc(face)
    fam = comp.get("family")
    return _record(
        sid=f"{category}:{roman}:{atom}",
        face=face,
        atom=atom,
        category=category,
        context=f"{scene.get('family')} {comp.get('template')}.{comp.get('slot')} {roman}",
        family=fam,
        template=comp.get("template") or "",
        slot=comp.get("slot") or "",
        roman=roman,
        source_ink=ink,
        target=target,
        path_d=ol.get("d") or "",
        legacy_override=_legacy_label(face, atom, fam, glyphs),
        note=note,
    )


def _synthetic_slot(
    face: str,
    atom: str,
    template: str,
    slot: str,
    *,
    category: str,
    note: str,
) -> dict[str, Any] | None:
    from lab.families import default_local
    from lab.place import local_to_cell

    host = _host_for(face)
    drawn = atom
    ol = atom_outline(host, atom)
    if (not ol.get("d") or ol.get("tag") == "missing") and atom == "𠄡":
        drawn = "五"
        ol = atom_outline(host, drawn)
        note = f"{note}; outline from 五"
    ink = [float(v) for v in ol["ink"]]
    if ink[2] <= ink[0] or ink[3] <= ink[1]:
        return None
    frame = cell_face_for(face)
    local = default_local(template, slot)
    cell = local_to_cell(local)
    target = list(_target_from_cell(cell, frame, tuck=True))
    glyphs = load_glyphs_doc(face)
    fam = "classical" if template in ("D-LR", "D-TB") else template
    return _record(
        sid=f"{category}:synth:{template}.{slot}:{atom}",
        face=face,
        atom=drawn,
        category=category,
        context=f"synthetic {template}.{slot}",
        family=fam,
        template=template,
        slot=slot,
        roman=None,
        source_ink=ink,
        target=target,
        path_d=ol.get("d") or "",
        legacy_override=_legacy_label(face, drawn, fam, glyphs),
        note=note,
    )


def known_failure_specs(face: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for roman, atom in KNOWN_SYLLABLES:
        rec = _from_scene_atom(face, roman, atom, category="known_failure")
        if rec:
            out.append(rec)
    for atom, tmpl, slot, note in KNOWN_SYNTHETIC:
        rec = _synthetic_slot(face, atom, tmpl, slot, category="known_failure", note=note)
        if rec:
            out.append(rec)
    return out


def representative_specs(face: str) -> list[dict[str, Any]]:
    host = _host_for(face)
    grid = design_grid_for(face)["font"]
    letters = [a for a in CONSONANT_ATOMS + FINAL_ATOMS + (UNARY_MARK,) if a]
    measured: list[dict[str, Any]] = []
    for atom in letters:
        m = _ink_metrics(host, atom, grid)
        if m:
            measured.append(m)
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for m in measured:
        buckets.setdefault((m["aspect"], m["occupancy"]), []).append(m)
    rng = random.Random(REP_SEED)
    picked: list[dict[str, Any]] = []
    for key in sorted(buckets):
        group = list(buckets[key])
        rng.shuffle(group)
        picked.append(group[0])
    context_for_aspect = {
        "narrow": ("faa", None),
        "square": ("faas", None),
        "wide": ("baa", None),
    }
    out: list[dict[str, Any]] = []
    extra_stack: dict[str, Any] | None = None
    for m in picked:
        roman, _ = context_for_aspect[m["aspect"]]
        rec = _synthetic_slot(
            face,
            m["atom"],
            "D-LR" if m["aspect"] == "narrow" else "RA" if m["aspect"] == "square" else "D-TB",
            "on" if m["aspect"] != "square" else "on",
            category="representative",
            note=f"stratum {m['aspect']}/{m['occupancy']}",
        )
        if rec:
            rec["id"] = f"representative:{m['aspect']}:{m['occupancy']}:{m['atom']}"
            rec["structural_context"] = (
                f"{rec['structural_context']} [{m['aspect']}/{m['occupancy']}]"
            )
            out.append(rec)
        if m["aspect"] == "square" and m["occupancy"] == "typical":
            extra_stack = m
    if extra_stack is None and picked:
        extra_stack = picked[0]
    if extra_stack:
        rec = _synthetic_slot(
            face,
            extra_stack["atom"],
            "CC",
            "o2c0on0",
            category="representative",
            note="extra stack context CC.o2c0",
        )
        if rec:
            rec["id"] = f"representative:stack:{extra_stack['atom']}"
            out.append(rec)
    _ = roman  # quota uses synthetic slots, not the helper syllable
    return out


def currently_good_specs(face: str) -> list[dict[str, Any]]:
    glyphs = load_glyphs_doc(face)
    atoms_doc = glyphs.get("atoms") or {}
    host = _host_for(face)
    grid = design_grid_for(face)["font"]
    candidates: list[dict[str, Any]] = []
    for atom in CONSONANT_ATOMS + FINAL_ATOMS:
        entry = atoms_doc.get(atom)
        if isinstance(entry, dict) and entry.get("design_box"):
            continue
        m = _ink_metrics(host, atom, grid)
        if not m:
            continue
        candidates.append(m)
    rng = random.Random(REP_SEED + 1)
    rng.shuffle(candidates)
    typical = [m for m in candidates if m["occupancy"] == "typical"]
    pool = typical + [m for m in candidates if m not in typical]
    quota = GOOD_QUOTA[face]
    out: list[dict[str, Any]] = []
    for m in pool[:quota]:
        tmpl = "D-LR"
        rec = _synthetic_slot(
            face,
            m["atom"],
            tmpl,
            "on",
            category="currently_good",
            note="no authored design_box",
        )
        if rec:
            rec["id"] = f"currently_good:{m['atom']}"
            out.append(rec)
    return out


def special_tiles(face: str) -> list[dict[str, Any]]:
    """Wrap and tone tiles. Always the legacy renderer."""
    out: list[dict[str, Any]] = []
    wrap_scene = _scene(face, WRAP_TILE["roman"], wrap=WRAP_TILE["wrap"], sem=WRAP_TILE["sem"])
    if wrap_scene.get("ok"):
        out.append(
            {
                "id": f"special:wrap:{WRAP_TILE['wrap']}",
                "face": face,
                "atom": WRAP_TILE["sem"],
                "category": "special",
                "structural_context": f"wrap {WRAP_TILE['wrap']} {WRAP_TILE['roman']}",
                "family": None,
                "template": WRAP_TILE["wrap"],
                "slot": "sem",
                "roman": WRAP_TILE["roman"],
                "source_ink": None,
                "target": None,
                "path_d": "",
                "legacy_override": {"present": False, "scope": "n/a", "family": None},
                "note": "legacy renderer; wrap geometry unchanged",
                "renderer": "legacy_wrap",
                "decision": "",
                "scene": wrap_scene,
            }
        )
    tone_scene = _scene(face, TONE_TILE["roman"])
    if tone_scene.get("ok"):
        out.append(
            {
                "id": "special:tone:ei1",
                "face": face,
                "atom": (tone_scene.get("tone") or ""),
                "category": "special",
                "structural_context": "tone ei1",
                "family": None,
                "template": "T",
                "slot": "tone",
                "roman": "ei1",
                "source_ink": None,
                "target": None,
                "path_d": "",
                "legacy_override": {"present": False, "scope": "n/a", "family": None},
                "note": "legacy renderer; tone fitter unchanged",
                "renderer": "legacy_tone",
                "decision": "",
                "scene": tone_scene,
            }
        )
    return out


def specimens_for_face(face: str) -> list[dict[str, Any]]:
    return known_failure_specs(face) + representative_specs(face) + currently_good_specs(face) + special_tiles(face)


def apply_trial(spec: dict[str, Any], trial: str) -> dict[str, Any]:
    """Attach transform fields for one trial. Special tiles stay on the legacy renderer."""
    rec = {k: v for k, v in spec.items() if k != "scene" and k != "path_d"}
    rec["path_d"] = spec.get("path_d") or ""
    rec["trial"] = trial
    rec["placement_engine"] = PLACEMENT_ENGINE
    rec["optical_schema"] = OPTICAL_SCHEMA
    if spec.get("renderer") in ("legacy_wrap", "legacy_tone"):
        rec["policy"] = None
        rec["policy_definition"] = None
        rec["cap_engaged"] = None
        rec["transform"] = None
        rec["renderer"] = spec["renderer"]
        return rec
    src = tuple(spec["source_ink"])
    tgt = tuple(spec["target"])
    if trial == "legacy":
        glyphs = load_glyphs_doc(spec["face"])
        src_box = resolve_design_box(
            spec["face"],
            spec["atom"],
            family=spec.get("family"),
            doc=glyphs,
        )
        tf = _legacy_stretch(src_box, tgt)
        rec["policy"] = "legacy-stretch"
        rec["policy_definition"] = {"kind": "legacy-stretch", "source": "design_box_or_grid"}
        rec["cap_engaged"] = False
        rec["transform"] = list(tf)
        rec["legacy_source_frame"] = list(src_box)
        rec["renderer"] = "legacy"
        return rec
    policy = TRIAL_POLICY[trial]
    report = fit_report(src, tgt, policy)  # type: ignore[arg-type]
    rec["policy"] = policy
    rec["policy_definition"] = report["policy_definition"]
    rec["cap_engaged"] = report["cap_engaged"]
    rec["transform"] = report["transform"]
    rec["sx"] = report["sx"]
    rec["sy"] = report["sy"]
    rec["renderer"] = "new"
    return rec


# --- drawing -----------------------------------------------------------------

def _parse_svg_d(d: str) -> list[list[tuple[str, list[float]]]]:
    """Split an SVG path into contours of (cmd, numbers)."""
    if not d:
        return []
    tokens: list[str] = []
    buf = ""
    for ch in d.replace(",", " "):
        if ch.isalpha():
            if buf.strip():
                tokens.append(buf.strip())
            buf = ""
            tokens.append(ch)
        else:
            buf += ch
    if buf.strip():
        tokens.append(buf.strip())
    cmds: list[tuple[str, list[float]]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            nums: list[float] = []
            i += 1
            while i < len(tokens) and not tokens[i].isalpha():
                for part in tokens[i].split():
                    if part:
                        nums.append(float(part))
                i += 1
            cmds.append((tok, nums))
        else:
            i += 1
    contours: list[list[tuple[str, list[float]]]] = []
    cur: list[tuple[str, list[float]]] = []
    for cmd, nums in cmds:
        if cmd in "Mm" and cur:
            contours.append(cur)
            cur = []
        cur.append((cmd, nums))
        if cmd in "Zz":
            contours.append(cur)
            cur = []
    if cur:
        contours.append(cur)
    return contours


def _flatten_path(d: str, tf: tuple[float, ...], steps: int = 8) -> list[list[tuple[float, float]]]:
    polys: list[list[tuple[float, float]]] = []
    cx = cy = 0.0
    sx = sy = 0.0
    for contour in _parse_svg_d(d):
        pts: list[tuple[float, float]] = []
        for cmd, nums in contour:
            if cmd == "M" and len(nums) >= 2:
                cx, cy = nums[0], nums[1]
                sx, sy = cx, cy
                pts.append(apply_affine(tf, cx, cy))  # type: ignore[arg-type]
                extra = nums[2:]
                for j in range(0, len(extra), 2):
                    cx, cy = extra[j], extra[j + 1]
                    pts.append(apply_affine(tf, cx, cy))  # type: ignore[arg-type]
            elif cmd == "L" and len(nums) >= 2:
                for j in range(0, len(nums), 2):
                    cx, cy = nums[j], nums[j + 1]
                    pts.append(apply_affine(tf, cx, cy))  # type: ignore[arg-type]
            elif cmd == "Q" and len(nums) >= 4:
                for j in range(0, len(nums), 4):
                    x1, y1, x, y = nums[j : j + 4]
                    for t in range(1, steps + 1):
                        u = t / steps
                        px = (1 - u) ** 2 * cx + 2 * (1 - u) * u * x1 + u**2 * x
                        py = (1 - u) ** 2 * cy + 2 * (1 - u) * u * y1 + u**2 * y
                        pts.append(apply_affine(tf, px, py))  # type: ignore[arg-type]
                    cx, cy = x, y
            elif cmd == "C" and len(nums) >= 6:
                for j in range(0, len(nums), 6):
                    x1, y1, x2, y2, x, y = nums[j : j + 6]
                    for t in range(1, steps + 1):
                        u = t / steps
                        px = (
                            (1 - u) ** 3 * cx
                            + 3 * (1 - u) ** 2 * u * x1
                            + 3 * (1 - u) * u**2 * x2
                            + u**3 * x
                        )
                        py = (
                            (1 - u) ** 3 * cy
                            + 3 * (1 - u) ** 2 * u * y1
                            + 3 * (1 - u) * u**2 * y2
                            + u**3 * y
                        )
                        pts.append(apply_affine(tf, px, py))  # type: ignore[arg-type]
                    cx, cy = x, y
            elif cmd in "Zz":
                cx, cy = sx, sy
                pts.append(apply_affine(tf, cx, cy))  # type: ignore[arg-type]
        if len(pts) >= 3:
            polys.append(pts)
    return polys


def _even_odd_fill(
    polys: list[list[tuple[float, float]]],
    w: int,
    h: int,
    fill: tuple[int, int, int] = (20, 20, 20),
):
    from PIL import Image

    img = Image.new("RGB", (w, h), (255, 255, 255))
    px = img.load()
    edges: list[tuple[float, float, float, float]] = []
    for poly in polys:
        for i in range(len(poly) - 1):
            x0, y0 = poly[i]
            x1, y1 = poly[i + 1]
            if y0 != y1:
                edges.append((x0, y0, x1, y1))
    for y in range(h):
        ys = y + 0.5
        xs: list[float] = []
        for x0, y0, x1, y1 in edges:
            if (y0 <= ys < y1) or (y1 <= ys < y0):
                t = (ys - y0) / (y1 - y0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            a = max(0, int(xs[i]))
            b = min(w - 1, int(xs[i + 1]))
            for x in range(a, b + 1):
                px[x, y] = fill
    return img


def _font_to_tile_affine(
    frame: tuple[float, float, float, float],
    tile: int,
) -> tuple[float, float, float, float, float, float]:
    fx0, fy0, fx1, fy1 = frame
    fw, fh = fx1 - fx0, fy1 - fy0
    a = tile / fw
    d = -tile / fh
    e = -fx0 * a
    f = fy1 * (tile / fh)
    return (a, 0.0, 0.0, d, e, f)


def _compose(a: tuple[float, ...], b: tuple[float, ...]) -> tuple[float, ...]:
    """Compose axis-aligned affines: apply ``a`` then ``b``."""
    aa, _ab, _ac, ad, ae, af = a
    ba, _bb, _bc, bd, be, bf = b
    return (ba * aa, 0.0, 0.0, bd * ad, ba * ae + be, bd * af + bf)


def _draw_phonetic_tile(
    spec: dict[str, Any],
    applied: dict[str, Any],
    frame: tuple[float, float, float, float],
):
    from PIL import Image, ImageDraw, ImageFont

    tf = applied.get("transform")
    d = spec.get("path_d") or ""
    img = Image.new("RGB", (TILE, TILE + 28), (255, 255, 255))
    if tf and d:
        view = _font_to_tile_affine(frame, TILE)
        combined = _compose(tuple(tf), view)
        polys = _flatten_path(d, combined)
        glyph = _even_odd_fill(polys, TILE, TILE)
        img.paste(glyph, (0, 0))
        draw = ImageDraw.Draw(img)
        tgt = spec["target"]
        x0, y0 = apply_affine(view, tgt[0], tgt[3])
        x1, y1 = apply_affine(view, tgt[2], tgt[1])
        box = [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]
        draw.rectangle(box, outline=(180, 60, 60), width=1)
    draw = ImageDraw.Draw(img)
    label = f"{spec['atom']} {applied.get('trial')}"
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.text((3, TILE + 4), (applied.get("id") or label)[:32], fill=(40, 40, 40), font=font)
    return img


def _draw_scene_tile(spec: dict[str, Any], frame: tuple[float, float, float, float]):
    from PIL import Image, ImageDraw, ImageFont

    scene = spec["scene"]
    img = Image.new("RGB", (TILE, TILE + 28), (255, 255, 255))
    view = _font_to_tile_affine(frame, TILE)
    outlines = scene.get("outlines") or {}
    for comp in scene.get("components") or []:
        atom = comp.get("atom")
        ol = outlines.get(atom) or {}
        d = ol.get("d") or ""
        if not d:
            continue
        cell = tuple(float(v) for v in comp["cell"])
        tuck = bool(comp.get("tuck", True)) and comp.get("mode") != "tone"
        if comp.get("mode") == "tone":
            src = tuple(float(v) for v in (ol.get("src_box") or ol.get("ink")))
            target = _target_from_cell(cell, frame, tuck=False)
            tf = _legacy_tone_affine(src, target)
        else:
            src_box = tuple(float(v) for v in (comp.get("design_box") or scene["ideo"]))
            ink = tuple(float(v) for v in (ol.get("ink") or src_box))
            target = _target_from_cell(cell, frame, tuck=tuck)
            # Legacy paint: stretch the design_box/grid, then the path follows that map.
            tf = _legacy_stretch(src_box, target)
            _ = ink
        combined = _compose(tf, view)
        polys = _flatten_path(d, combined)
        if not polys:
            continue
        layer = _even_odd_fill(polys, TILE, TILE)
        base = img.crop((0, 0, TILE, TILE))
        from PIL import ImageChops

        img.paste(ImageChops.darker(base, layer), (0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.text((3, TILE + 4), f"{spec['id']} legacy", fill=(40, 40, 40), font=font)
    return img


def _stitch(tiles: list[Any], cols: int = COLS):
    from PIL import Image

    if not tiles:
        return Image.new("RGB", (TILE, TILE), (255, 255, 255))
    tw, th = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 6) + 6, rows * (th + 6) + 6), (245, 245, 245))
    for i, im in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet.paste(im, (6 + c * (tw + 6), 6 + r * (th + 6)))
    return sheet


def manifest_for(face: str, trial: str) -> dict[str, Any]:
    policy = TRIAL_POLICY.get(trial)
    return {
        "placement_engine": PLACEMENT_ENGINE,
        "optical_schema": OPTICAL_SCHEMA,
        "source_revision": source_revision(),
        "face": face,
        "fit_policy": "legacy-stretch" if trial == "legacy" else policy,
        "policy_definition": (
            {"kind": "legacy-stretch", "source": "design_box_or_grid"}
            if trial == "legacy"
            else policy_definition(policy) if policy else None
        ),
        "specimen_set": SPECIMEN_SET,
        "trial": trial,
        "quota": {
            "aspect_narrow_lt": ASPECT_NARROW,
            "aspect_wide_gt": ASPECT_WIDE,
            "occupancy_sparse_lt": OCC_SPARSE,
            "occupancy_full_gt": OCC_FULL,
            "representative": REPRESENTATIVE_QUOTA,
            "currently_good": GOOD_QUOTA,
            "seed": REP_SEED,
        },
    }


def run_dir(root: Path | None = None, run: str = SPECIMEN_SET) -> Path:
    return (root or (PKG / "engine" / "results" / "fit-compare")) / run


def generate(out_root: Path | None = None, *, faces: tuple[str, ...] = FACES) -> Path:
    dest = run_dir(out_root)
    dest.mkdir(parents=True, exist_ok=True)
    index: dict[str, Any] = {
        "placement_engine": PLACEMENT_ENGINE,
        "specimen_set": SPECIMEN_SET,
        "source_revision": source_revision(),
        "faces": list(faces),
        "trials": list(TRIALS),
        "stages_2_to_5": "gated",
    }
    for face in faces:
        frame = cell_face_for(face)
        specs = specimens_for_face(face)
        face_dir = dest / face
        face_dir.mkdir(parents=True, exist_ok=True)
        for trial in TRIALS:
            applied_rows: list[dict[str, Any]] = []
            tiles = []
            for spec in specs:
                applied = apply_trial(spec, trial)
                slim = {k: v for k, v in applied.items() if k != "path_d"}
                applied_rows.append(slim)
                if spec.get("renderer") in ("legacy_wrap", "legacy_tone"):
                    tiles.append(_draw_scene_tile(spec, frame))
                else:
                    tiles.append(_draw_phonetic_tile(spec, applied, frame))
            man = manifest_for(face, trial)
            (face_dir / f"{trial}.manifest.json").write_text(
                json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            (face_dir / f"{trial}.specimens.json").write_text(
                json.dumps(applied_rows, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            sheet = _stitch(tiles)
            sheet.save(face_dir / f"{trial}.png")
        index[face] = {
            "n_specimens": len(specs),
            "categories": {
                cat: sum(1 for s in specs if s["category"] == cat)
                for cat in ("known_failure", "representative", "currently_good", "special")
            },
        }
    (dest / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return dest


def main() -> int:
    dest = generate()
    print("wrote", dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
