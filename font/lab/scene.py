"""Build Lab v3 stage components for a syllable (slot boxes + outlines)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from build.gen_variants import (
    TONE_MODE,
    WRAP,
    apply_layout_overlay,
    family_id_for,
    reload_geometry,
    resolve_slot_box,
)
from build.compile_real import set_tuck
from build.geometry_docs import cell_tuck_for
from build.tone_fit import DEFAULT_FIT
from jczspec import parse_syllable
from jczspec.families import classify_family, template_for
from jczspec.inventory import INITIAL_MODE, UNARY_MARK
from jczspec.parse import SyllableParse
from lab.families import (
    INNER_FRAME_WRAPS,
    class_inner_key,
    class_phonetic_key,
    default_local,
    equal_split_default,
    family_key,
    get_local,
    structure_id,
    template_cfgs,
    tone_cfg,
    wrap_inner as resolve_wrap_inner,
)
from lab.semanophore_compose import pair_allowed_lab, thickness_for_lab
from build.design_box import resolve_design_box
from build.geometry_docs import design_box_scope
from lab.outlines import atom_outline, face_for_base, ideo_for_atoms, load_host
from lab.place import forward_ink, local_to_cell

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
FULL = PKG / "engine" / "full.json"


def _slot_name_for(template: str, role: str, index: int, *, onset_n: int, coda_n: int, mode: str) -> str:
    """Match gen_variants / families.py slot id strings."""
    if template == "U":
        return "mk" if role == "unary_mark" else "lt"
    if template in ("D-LR", "D-TB"):
        return "on" if role == "onset" else "nu"
    if template == "RA":
        if role == "onset":
            return "on_tb" if mode == "tb" else "on"
        if role == "nucleus":
            return "nu_tb" if mode == "tb" else "nu_lr"
        return "co"
    if template == "CO":
        return f"h{onset_n}on{index}"
    if template == "NC":
        if role == "nucleus":
            return f"c{coda_n}nu"
        return f"c{coda_n}co{index}"
    # CC
    suffix = f"_{mode}" if onset_n == 1 and coda_n >= 2 else ""
    if role == "onset":
        return f"o{onset_n}c{coda_n}on{index}{suffix}"
    if role == "nucleus":
        return f"o{onset_n}c{coda_n}nu{suffix}"
    return f"o{onset_n}c{coda_n}co{index}{suffix}"


def _atom_key(template: str, slot: str, atom: str) -> str:
    return f"{template}.{slot}@{atom}"


def _has_atom_override(rules: dict, template: str, slot: str, atom: str) -> bool:
    cfg = (rules.get("templates") or {}).get(template) or {}
    atoms = cfg.get("atoms") or {}
    slot_atoms = atoms.get(slot) if isinstance(atoms, dict) else None
    if not isinstance(slot_atoms, dict):
        return False
    box = slot_atoms.get(atom)
    return isinstance(box, (list, tuple)) and len(box) == 4


def _has_radical_override(layout: dict, wrap: str, radical: str) -> bool:
    slots = (layout.get("slots") or {}).get(wrap) or {}
    rads = slots.get("radicals") or {}
    box = rads.get(radical)
    return isinstance(box, (list, tuple)) and len(box) == 4


def resolve_local_box(
    rules: dict,
    layout: dict,
    *,
    template: str,
    slot: str,
    atom: str | None,
    kind: str,
    key: str,
) -> tuple[float, float, float, float]:
    if kind == "slot":
        # Thickness-scoped phonetic slot (does not write the shared template).
        if key.startswith("layout.slots.") and ".phonetic." in key:
            return get_local(rules, layout, key)
        default = default_local(template, slot)
        return resolve_slot_box(template, slot, default, template_cfgs(rules), atom=atom)
    return get_local(rules, layout, key)


def parse_from_atoms(
    *,
    onset: list[str] | None = None,
    nucleus: str | None = None,
    coda: list[str] | None = None,
    tone: str | None = None,
) -> SyllableParse:
    """Build a SyllableParse from atom lists (no roman required)."""
    on = tuple(onset or ())
    nuc = nucleus or ""
    co = tuple(coda or ())
    return SyllableParse(
        onset=on,
        nucleus=nuc,
        coda=co,
        tone=tone or "",
        is_syllabic=bool(nuc and not on and not co),
    )


def build_scene(
    roman: str | None = None,
    *,
    base: str = "source-han-sans-regular",
    rules: dict,
    layout: dict,
    wrap: str | None = None,
    sem: str | None = None,
    siblings: int = 12,
    onset: list[str] | None = None,
    nucleus: str | None = None,
    coda: list[str] | None = None,
    tone: str | None = None,
    glyphs: dict | None = None,
    include_experimental: bool = False,
) -> dict[str, Any]:
    """Return stage payload: components, ideo, outlines cache, siblings, meta.

    Prefer ``roman`` when provided; otherwise build from onset/nucleus/coda/tone atoms.
    """
    reload_geometry()
    apply_layout_overlay(layout)
    set_tuck(cell_tuck_for(base))

    p: SyllableParse | None = None
    if roman:
        parses = parse_syllable(roman, dual=True)
        if parses:
            p = parses[0]
    if p is None and (onset is not None or nucleus or coda or tone):
        p = parse_from_atoms(onset=onset, nucleus=nucleus, coda=coda, tone=tone)
    if p is None:
        return {"ok": False, "error": f"no parse for {roman!r}" if roman else "need roman or atoms"}

    label_roman = roman or (
        "".join(p.onset) + (p.nucleus or "") + "".join(p.coda) + (p.tone or "")
    )
    fam = classify_family(p)
    tmpl = template_for(p)
    if fam == "classical" and p.onset:
        tmpl = "D-TB" if INITIAL_MODE.get(p.onset[0], "lr") == "tb" else "D-LR"

    onset = list(p.onset)
    coda = list(p.coda)
    nuc = p.nucleus or ""
    toned = bool(p.tone)
    wrap_s = wrap or "full"
    has_sem = bool(sem) and wrap_s != "full"
    if has_sem and not pair_allowed_lab(
        sem, wrap_s, include_experimental=include_experimental
    ):
        where = (
            "classified inventory"
            if include_experimental
            else "all.json classified"
        )
        return {
            "ok": False,
            "error": f"illegal semanophore pair wrap={wrap_s!r} radical={sem!r} (not in {where})",
        }
    mode = "lr"
    if onset:
        mode = INITIAL_MODE.get(onset[0], "lr")
    onset_n = len(onset)
    coda_n = len(coda)
    if fam == "unary" and p.is_syllabic:
        onset_n, coda_n = 0, 0

    tc = tone_cfg(rules)
    fit_local = tc["fit"]
    tone_local = tc["box"]
    # Thickness known once we have a sem; resolve wrap_inner after thickness_for_lab.
    thickness = (
        thickness_for_lab(sem, wrap_s, include_experimental=include_experimental)
        if has_sem and sem
        else None
    )
    wrap_inner = None
    if wrap_s != "full" and wrap_s in WRAP:
        wrap_inner = resolve_wrap_inner(
            layout, wrap_s, thickness=thickness, rules=rules
        )

    full = json.loads(FULL.read_text(encoding="utf-8"))
    bases = full.get("bases") or {}
    if base not in bases:
        return {"ok": False, "error": f"unknown base {base}"}
    # Merge base file for chars_dir etc.
    base_file = PKG / "bases" / f"{base}.json"
    cfg = dict(bases[base])
    if base_file.exists():
        cfg.update(json.loads(base_file.read_text(encoding="utf-8")))

    host = load_host(cfg)
    # Declared design grid — same constant the compiler uses (never inventory union).
    inv_letters = list(
        dict.fromkeys(
            list(full.get("consonants") or [])
            + list(full.get("finals") or [])
            + [a for a in onset + ([nuc] if nuc else []) + coda if a]
        )
    )
    ideo = ideo_for_atoms(host, inv_letters, base=base)

    components: list[dict[str, Any]] = []
    outlines: dict[str, dict] = {}

    def add_letter(
        *,
        cid: str,
        role: str,
        atom: str,
        template: str,
        slot: str,
        kind: str,
        key: str,
        is_tone: bool = False,
        tuck: bool = True,
    ) -> None:
        local = resolve_local_box(
            rules, layout, template=template, slot=slot, atom=atom if kind == "slot" else None, kind=kind, key=key
        )
        cell = local_to_cell(
            local,
            wrap_inner=wrap_inner if kind == "slot" else None,
            fit=fit_local if (toned and kind in ("slot", "sem")) else None,
            toned=toned and kind in ("slot", "sem"),
            kind=kind,
        )
        ol = outlines.get(atom)
        if ol is None:
            ol = atom_outline(host, atom, is_tone=is_tone, base_id=base)
            outlines[atom] = ol
        mode_fit = "tone" if is_tone or ol.get("mode") == "tone" else "stretch"
        fam_id = family_id_for(template, slot) if kind == "slot" else None
        try:
            src_kind = "font"
            if ol.get("tag") == "font_peer":
                src_kind = "font_peer"
            elif ol.get("tag") == "fallback_font":
                src_kind = "font_fb"
            dbox = (
                resolve_design_box(
                    base, atom, source=src_kind, family=fam_id, doc=glyphs,
                    peer_grid=host.get("peer_ideo"),
                )
                if base and atom
                else ideo
            )
        except Exception:
            dbox = ideo
        try:
            scope = (
                design_box_scope(base, atom, family=fam_id, doc=glyphs)
                if base and atom
                else "grid"
            )
        except Exception:
            scope = "grid"
        if mode_fit == "tone":
            ink = forward_ink(cell, src_box=tuple(ol["src_box"] or ol["ink"]), mode="tone")
            tuck = False
        else:
            ink = forward_ink(
                cell,
                ideo=dbox,
                letter_ink=tuple(ol["ink"]),
                mode="stretch",
                tuck=tuck,
            )
        detached = False
        if kind == "slot" and atom:
            detached = _has_atom_override(rules, template, slot, atom)
        if kind == "sem" and sem:
            detached = _has_radical_override(layout, wrap_s, sem)
        try:
            eq = list(equal_split_default(key))
        except Exception:
            eq = list(local)
        components.append(
            {
                "id": cid,
                "role": role,
                "atom": atom,
                "kind": kind,
                "template": template,
                "slot": slot,
                "key": key,
                "atom_key": _atom_key(template, slot, atom) if kind == "slot" else None,
                "local": list(local),
                "cell": list(cell),
                "ink": list(ink),
                "design_box": list(dbox),
                "design_box_scope": scope,
                "family": fam_id,
                "equal_split": eq,
                "mode": mode_fit,
                "tuck": tuck,
                "detached": detached,
                "label": f"{role} {atom}",
            }
        )

    def slot_layout_key(template: str, slot: str) -> str:
        """Thickness class owns letter layout; do not write the shared template."""
        base_key = family_key(template, slot)
        if thickness and wrap_s != "full":
            return class_phonetic_key(wrap_s, thickness, template, slot)
        return base_key

    # Semanophore — radical override > thickness class box > slot sem
    if has_sem and sem:
        if _has_radical_override(layout, wrap_s, sem):
            sem_key = f"layout.slots.{wrap_s}.radicals.{sem}"
        elif thickness:
            sem_key = f"layout.slots.{wrap_s}.classes.{thickness}"
        else:
            sem_key = f"layout.slots.{wrap_s}.sem"
        local_sem = get_local(rules, layout, sem_key)
        add_letter(
            cid="sem",
            role="sem",
            atom=sem,
            template="",
            slot="sem",
            kind="sem",
            key=sem_key,
            tuck=True,
        )
        # overwrite local/cell — add_letter used get_local(sem_key); keep radical detach flag
        for c in components:
            if c["id"] != "sem":
                continue
            c["local"] = list(local_sem)
            sem_cell = local_to_cell(
                local_sem,
                wrap_inner=None,
                fit=fit_local if toned else None,
                toned=toned,
                kind="sem",
            )
            c["cell"] = list(sem_cell)
            c["thickness"] = thickness
            ol = outlines[sem]
            c["ink"] = list(
                forward_ink(
                    sem_cell,
                    ideo=ideo,
                    letter_ink=tuple(ol["ink"]),
                    mode="stretch",
                    tuck=True,
                )
            )
            c["detached"] = _has_radical_override(layout, wrap_s, sem)

    # Phonetic region frame — may overlap sem; letters nest into it.
    # Per-thickness (+ phonetic structure) when classified; else slot-level.
    # s-surrounding has no shared partition edge; the frame is still selectable.
    if has_sem and wrap_s in INNER_FRAME_WRAPS:
        sid = (
            structure_id(tmpl, onset_n=onset_n, coda_n=coda_n)
            if thickness and wrap_s != "full"
            else None
        )
        inner_key = class_inner_key(wrap_s, thickness, sid)
        local_inner = get_local(rules, layout, inner_key)
        inner_cell = local_to_cell(
            local_inner,
            wrap_inner=None,
            fit=fit_local if toned else None,
            toned=toned,
            kind="inner",
        )
        components.append(
            {
                "id": "inner",
                "role": "inner",
                "atom": "",
                "kind": "inner",
                "template": "",
                "slot": "inner",
                "key": inner_key,
                "atom_key": None,
                "local": list(local_inner),
                "cell": list(inner_cell),
                "ink": list(inner_cell),
                "equal_split": list(equal_split_default(inner_key)),
                "mode": "frame",
                "tuck": False,
                "detached": False,
                "label": f"phonetic region ({thickness})" if thickness else "phonetic region",
                "thickness": thickness,
            }
        )
        # Keep WRAP / wrap_inner in sync with the resolved box for this scene.
        wrap_inner = tuple(local_inner)

    # Phonetic letters via shape_families slot keys + atoms
    if fam == "unary" or tmpl == "U":
        if p.is_syllabic or (not onset and nuc and not coda):
            add_letter(
                cid="lt",
                role="nucleus",
                atom=nuc or (onset[0] if onset else "?"),
                template="U",
                slot="lt",
                kind="slot",
                key=slot_layout_key("U", "lt"),
                tuck=False,
            )
            add_letter(
                cid="mk",
                role="mark",
                atom=UNARY_MARK,
                template="U",
                slot="mk",
                kind="slot",
                key=slot_layout_key("U", "mk"),
                tuck=False,
            )
        elif onset and not nuc:
            add_letter(
                cid="lt",
                role="onset",
                atom=onset[0],
                template="U",
                slot="lt",
                kind="slot",
                key=slot_layout_key("U", "lt"),
                tuck=False,
            )
            add_letter(
                cid="mk",
                role="mark",
                atom=UNARY_MARK,
                template="U",
                slot="mk",
                kind="slot",
                key=slot_layout_key("U", "mk"),
                tuck=False,
            )
    else:
        # Build role→atom list from parse + slot ids
        role_atoms: list[tuple[str, str, int]] = []
        for i, a in enumerate(onset):
            role_atoms.append(("onset", a, i))
        if nuc:
            role_atoms.append(("nucleus", nuc, 0))
        for i, a in enumerate(coda):
            role_atoms.append(("coda", a, i))

        for role, atom, idx in role_atoms:
            slot = _slot_name_for(
                tmpl, role, idx, onset_n=max(onset_n, 1) if tmpl == "CO" else onset_n, coda_n=coda_n, mode=mode
            )
            # NC/CO onset_n conventions
            if tmpl == "CO":
                slot = f"h{len(onset)}on{idx}"
            add_letter(
                cid=f"{role}{idx}",
                role=role,
                atom=atom,
                template=tmpl,
                slot=slot,
                kind="slot",
                key=slot_layout_key(tmpl, slot),
            )

    # FIT frame (toned) — cell-level; wrap square nests into it, tone sits outside.
    if toned:
        fit_cell = list(fit_local)
        components.append(
            {
                "id": "fit",
                "role": "fit",
                "atom": "",
                "kind": "fit",
                "template": "",
                "slot": "fit",
                "key": "tone.fit",
                "atom_key": None,
                "local": list(fit_local),
                "cell": fit_cell,
                "ink": list(fit_cell),
                "equal_split": list(DEFAULT_FIT),
                "mode": "frame",
                "tuck": False,
                "detached": False,
                "label": "FIT",
            }
        )
        # Tone mark
        add_letter(
            cid="tone",
            role="tone",
            atom=p.tone,
            template="T",
            slot="mk",
            kind="tone",
            key="tone.box",
            is_tone=True,
            tuck=False,
        )

    # Sibling strip: same shape (arity). Prefer real romans; fill with letter swaps.
    sib_romans = _sibling_romans(p, fam, tmpl, onset_n, coda_n, limit=siblings)
    sibling_scenes: list[dict[str, Any]] = []
    for sr in sib_romans:
        sub = build_scene(
            sr,
            base=base,
            rules=rules,
            layout=layout,
            wrap=wrap_s if has_sem else "full",
            sem=sem if has_sem else None,
            siblings=0,
            glyphs=glyphs,
        )
        if not sub.get("ok"):
            continue
        outlines.update(sub.get("outlines") or {})
        sibling_scenes.append({"roman": sr, "components": sub["components"]})

    if len(sibling_scenes) < siblings:
        synth = _synthetic_siblings(
            components,
            outlines=outlines,
            host=host,
            ideo=ideo,
            rules=rules,
            layout=layout,
            template=tmpl,
            onset=onset,
            nuc=nuc,
            coda=coda,
            consonants=list(full.get("consonants") or []),
            finals=list(full.get("finals") or []),
            need=siblings - len(sibling_scenes),
            toned=toned,
            wrap_inner=wrap_inner,
            fit_local=fit_local,
            wrap_s=wrap_s,
        )
        sibling_scenes.extend(synth)
        sib_romans = [s["roman"] for s in sibling_scenes]

    from build.splits import (
        PRESET_LABELS,
        SPLIT_WRAPS,
        effective_ratio,
        match_preset,
        starting_ratio,
        stored_ratio,
    )

    split_info = None
    if has_sem and wrap_s in SPLIT_WRAPS and thickness:
        stored = stored_ratio(layout, wrap_s, thickness)
        sem_comp = next((c for c in components if c.get("id") == "sem"), None)
        if stored:
            active_chip = stored
        elif sem_comp:
            # Highlight when boxes match a preset; None after a custom drag.
            active_chip = match_preset(wrap_s, sem_comp["local"])
        else:
            active_chip = starting_ratio(thickness)
        split_info = {
            "wraps": sorted(SPLIT_WRAPS),
            "presets": list(PRESET_LABELS),
            "starting": starting_ratio(thickness),
            "stored": stored,
            "effective": effective_ratio(layout, wrap_s, thickness),
            "active_chip": active_chip,
            "structure": structure_id(tmpl, onset_n=onset_n, coda_n=coda_n),
        }

    return {
        "ok": True,
        "roman": label_roman,
        "family": fam,
        "template": tmpl,
        "onset_n": onset_n,
        "coda_n": coda_n,
        "mode": mode,
        "wrap": wrap_s,
        "sem": sem,
        "thickness": thickness,
        "toned": toned,
        "tone": p.tone,
        "ideo": list(ideo),
        "cell_frame": list(face_for_base(base)) if base else list(ideo),
        "fit": list(fit_local),
        "tone_box": list(tone_local),
        "wrap_inner": list(wrap_inner) if wrap_inner else None,
        "tone_mode": TONE_MODE.get(wrap_s, "nest"),
        "components": components,
        "outlines": outlines,
        "siblings": sib_romans,
        "sibling_scenes": sibling_scenes,
        "unary_hardcoded": tmpl == "U",
        "sem_shared_warning": has_sem,
        "structure": structure_id(tmpl, onset_n=onset_n, coda_n=coda_n),
        "split": split_info,
    }


def _sibling_romans(p, fam: str, tmpl: str, onset_n: int, coda_n: int, limit: int = 12) -> list[str]:
    """Heuristic sibling list from known shape romans / engine samples."""
    if limit <= 0:
        return []
    candidates = [
        "baa",
        "paa",
        "maa",
        "faa",
        "daa",
        "taa",
        "naa",
        "laa",
        "gaa",
        "kaa",
        "haa",
        "zaa",
        "caa",
        "saa",
        "waa",
        "jaa",
        "zou",
        "kei",
        "sdafks",
        "sdwenfs",
        "coe",
        "ei",
        "sm",
        "ng",
        "aa",
    ]
    out: list[str] = []
    for r in candidates:
        try:
            ps = parse_syllable(r, dual=True)
        except Exception:
            continue
        if not ps:
            continue
        q = ps[0]
        if classify_family(q) != fam:
            continue
        if template_for(q) != tmpl and fam != "classical":
            continue
        if len(q.onset) != onset_n or len(q.coda) != coda_n:
            continue
        if q.nucleus and not p.nucleus:
            continue
        if not q.nucleus and p.nucleus:
            continue
        # skip self
        if list(q.onset) == list(p.onset) and q.nucleus == p.nucleus and list(q.coda) == list(p.coda):
            continue
        out.append(r)
        if len(out) >= limit:
            break
    return out


def _synthetic_siblings(
    hero_components: list[dict],
    *,
    outlines: dict,
    host: dict,
    ideo: tuple,
    rules: dict,
    layout: dict,
    template: str,
    onset: list[str],
    nuc: str,
    coda: list[str],
    consonants: list[str],
    finals: list[str],
    need: int,
    toned: bool,
    wrap_inner,
    fit_local,
    wrap_s: str,
) -> list[dict]:
    """Build sibling previews by swapping letters in the same slots."""
    if need <= 0:
        return []
    cons = [c for c in consonants if c not in onset and c not in coda] or consonants
    fins = [f for f in finals if f != nuc] or finals
    out: list[dict] = []
    i = 0
    while len(out) < need and i < max(len(cons), 1) * 3:
        new_onset = [
            cons[(i + j) % len(cons)] if cons else a for j, a in enumerate(onset)
        ]
        new_coda = [
            cons[(i + 3 + j) % len(cons)] if cons else a for j, a in enumerate(coda)
        ]
        new_nuc = fins[i % len(fins)] if nuc and fins else nuc
        label = "".join(new_onset) + (new_nuc or "") + "".join(new_coda)
        comps: list[dict] = []
        for c in hero_components:
            if c["kind"] in ("fit", "tone", "sem", "inner"):
                comps.append(dict(c))
                continue
            atom = c["atom"]
            if c["role"] == "onset" and onset:
                idx = int(c["id"].replace("onset", "") or 0)
                if idx < len(new_onset):
                    atom = new_onset[idx]
            elif c["role"] == "coda" and coda:
                idx = int(c["id"].replace("coda", "") or 0)
                if idx < len(new_coda):
                    atom = new_coda[idx]
            elif c["role"] == "nucleus" and new_nuc:
                atom = new_nuc
            if atom not in outlines:
                outlines[atom] = atom_outline(host, atom, is_tone=False)
            ol = outlines[atom]
            cell = tuple(c["cell"])
            ink = forward_ink(
                cell,
                ideo=ideo,
                letter_ink=tuple(ol["ink"]),
                mode="stretch",
                tuck=c.get("tuck", True),
            )
            comps.append(
                {
                    **c,
                    "atom": atom,
                    "label": f"{c['role']} {atom}",
                    "ink": list(ink),
                    "detached": _has_atom_override(
                        rules, c.get("template") or template, c.get("slot") or "", atom
                    ),
                }
            )
        out.append({"roman": f"~{label}", "components": comps})
        i += 1
    return out
