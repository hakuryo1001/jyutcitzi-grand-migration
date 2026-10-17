"""Family keys, default boxes, local↔cell transforms for the lab v2 UI."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from build.gen_variants import (
    RA_CODA,
    RA_LEFT,
    WRAP,
    _derived_inner,
    apply_layout_overlay,
    dual_slots,
    nest,
    resolve_slot_box,
    wrap_box,
)
from build.tone_fit import DEFAULT_FIT, DEFAULT_GAP, DEFAULT_TONE
from jczspec.families import slots_for_template

# UI / API key strings (dots). Stored under rules.templates / tone / layout.slots.
Key = str


def nest_box(
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    return nest(outer, inner)


def default_local(template: str, slot: str) -> tuple[float, float, float, float]:
    """Equal-split / compiler default for a slot (phonetic-local)."""
    if template == "D-LR":
        return dict(dual_slots("lr"))[slot] if slot in ("on", "nu") else (0, 0, 1, 1)
    if template == "D-TB":
        return dict(dual_slots("tb"))[slot] if slot in ("on", "nu") else (0, 0, 1, 1)
    if template == "U":
        if slot == "mk":
            return (0.0, 0.0, 1.0, 0.3)
        if slot == "lt":
            return (0.0, 0.3, 1.0, 0.7)
    if template == "RA":
        if slot == "co":
            return RA_CODA
        if slot == "on":
            # Prefer lr equal; tb onset override written separately when selected.
            return nest(RA_LEFT, (0.0, 0.0, 0.5, 1.0))
        if slot == "nu_lr":
            return nest(RA_LEFT, (0.5, 0.0, 0.5, 1.0))
        if slot == "nu_tb":
            return nest(RA_LEFT, (0.0, 0.5, 1.0, 0.5))
        # mode-agnostic "on" for tb
        if slot == "on_tb":
            return nest(RA_LEFT, (0.0, 0.0, 1.0, 0.5))
    if template == "CO":
        # h{n}on{i}
        if slot.startswith("h") and "on" in slot:
            n = int(slot[1 : slot.index("on")])
            i = int(slot.split("on")[1])
            return (0.0, i / n, 1.0, 1 / n)
    if template == "NC":
        # c{n}nu or c{n}co{i}
        if "nu" in slot and slot.startswith("c"):
            return (0.0, 0.0, 0.5, 1.0)
        if "co" in slot:
            cn = int(slot[1 : slot.index("co")])
            i = int(slot.split("co")[1])
            return (0.5, i / cn, 0.5, 1 / cn)
    if template == "CC":
        # Parse o{on}c{co}… with optional _lr/_tb
        mode = "lr"
        body = slot
        if body.endswith("_tb"):
            mode = "tb"
            body = body[:-3]
        elif body.endswith("_lr"):
            mode = "lr"
            body = body[:-3]
        # o2c1on0 / o2c1nu / o2c1co0
        try:
            rest = body[1:]  # drop leading o
            on_n = int(rest[: rest.index("c")])
            rest2 = rest[rest.index("c") + 1 :]
            # co arity then role
            if rest2.endswith("nu") or "nu" in rest2:
                # find digits at start
                digits = ""
                for ch in rest2:
                    if ch.isdigit():
                        digits += ch
                    else:
                        break
                co_n = int(digits) if digits else 0
                for s in slots_for_template("CC", onset_n=on_n, coda_n=co_n, nucleus=True, onset_mode=mode):
                    if s.role == "nucleus":
                        return tuple(s.box)
            if "on" in rest2:
                digits = ""
                for ch in rest2:
                    if ch.isdigit():
                        digits += ch
                    else:
                        break
                co_n = int(digits)
                idx = int(rest2.split("on")[1])
                for s in slots_for_template("CC", onset_n=on_n, coda_n=co_n, nucleus=True, onset_mode=mode):
                    if s.role == "onset" and s.index == idx:
                        return tuple(s.box)
            if "co" in rest2:
                digits = ""
                for ch in rest2:
                    if ch.isdigit():
                        digits += ch
                    else:
                        break
                co_n = int(digits)
                idx = int(rest2.split("co")[1])
                for s in slots_for_template("CC", onset_n=on_n, coda_n=co_n, nucleus=True, onset_mode=mode):
                    if s.role == "coda" and s.index == idx:
                        return tuple(s.box)
        except (ValueError, IndexError):
            pass
    return (0.0, 0.0, 1.0, 1.0)


# Partition wraps: phonetic region may overlap the sem box via an explicit inner.
PARTITION_WRAPS = frozenset(
    {"s-left", "s-right", "s-top", "s-bottom", "s-cap", "s-cup"}
)


def parse_family_key(key: str) -> dict[str, Any]:
    """Parse API key into kind + path components.

    Slot keys: ``CC.o2c3on0``. Atom keys: ``CC.o2c3on0@厶``.
    Sem: ``layout.slots.s-left.sem``.
    Inner: ``layout.slots.s-left.inner`` or ``…inners.thin`` (phonetic region).
    Class sem: ``layout.slots.s-left.classes.thin``.
    Class phonetic: ``layout.slots.s-left.phonetic.thin.D-TB.on``.
    Radical: ``layout.slots.s-left.radicals.亻``.
    """
    if key == "tone.box":
        return {"kind": "tone"}
    if key == "tone.fit":
        return {"kind": "fit"}
    if key.startswith("layout.slots.") and ".radicals." in key:
        rest = key[len("layout.slots.") :]
        wrap, _, radical = rest.partition(".radicals.")
        return {"kind": "radical", "wrap": wrap, "radical": radical}
    if key.startswith("layout.slots.") and ".phonetic." in key:
        # layout.slots.<wrap>.phonetic.<thickness>.<Template.slot>
        rest = key[len("layout.slots.") :]
        wrap, _, rest2 = rest.partition(".phonetic.")
        thickness, _, tmpl_slot = rest2.partition(".")
        if "." in tmpl_slot:
            tmpl, slot = tmpl_slot.split(".", 1)
        else:
            tmpl, slot = tmpl_slot, ""
        return {
            "kind": "class_phonetic",
            "wrap": wrap,
            "thickness": thickness,
            "template": tmpl,
            "slot": slot,
        }
    if key.startswith("layout.slots.") and ".inners." in key:
        rest = key[len("layout.slots.") :]
        wrap, _, thickness = rest.partition(".inners.")
        return {"kind": "inner", "wrap": wrap, "thickness": thickness}
    if key.startswith("layout.slots.") and ".classes." in key:
        rest = key[len("layout.slots.") :]
        wrap, _, thickness = rest.partition(".classes.")
        return {"kind": "class", "wrap": wrap, "thickness": thickness}
    if key.startswith("layout.slots.") and key.endswith(".inner"):
        wrap = key[len("layout.slots.") : -len(".inner")]
        return {"kind": "inner", "wrap": wrap, "thickness": None}
    if key.startswith("layout.slots.") and key.endswith(".sem"):
        wrap = key[len("layout.slots.") : -len(".sem")]
        return {"kind": "sem", "wrap": wrap}
    # Template.slot@atom or Template.slot
    if "." in key:
        tmpl, rest = key.split(".", 1)
        if "@" in rest:
            slot, atom = rest.split("@", 1)
            return {"kind": "atom", "template": tmpl, "slot": slot, "atom": atom}
        return {"kind": "slot", "template": tmpl, "slot": rest}
    return {"kind": "unknown", "raw": key}


def class_phonetic_key(wrap: str, thickness: str, template: str, slot: str) -> str:
    return f"layout.slots.{wrap}.phonetic.{thickness}.{template}.{slot}"


def class_inner_key(wrap: str, thickness: str | None) -> str:
    if thickness:
        return f"layout.slots.{wrap}.inners.{thickness}"
    return f"layout.slots.{wrap}.inner"


def family_key(template: str, slot: str, atom: str | None = None) -> str:
    if atom:
        return f"{template}.{slot}@{atom}"
    return f"{template}.{slot}"


def tone_cfg(rules: dict) -> dict:
    t = rules.get("tone") or {}
    return {
        "fit": tuple(t.get("fit") or DEFAULT_FIT),
        "box": tuple(t.get("box") or DEFAULT_TONE),
        "gap": float(t.get("gap") if t.get("gap") is not None else DEFAULT_GAP),
    }


def template_cfgs(rules: dict) -> dict[str, dict]:
    raw = rules.get("templates") or {}
    return {k: v for k, v in raw.items() if isinstance(v, dict)}


def is_overridden(rules: dict, layout: dict, key: str) -> bool:
    meta = parse_family_key(key)
    if meta["kind"] == "tone":
        return True
    if meta["kind"] == "fit":
        return True
    if meta["kind"] == "sem":
        wrap = meta["wrap"]
        slots = (layout.get("slots") or {}).get(wrap) or {}
        return "sem" in slots
    if meta["kind"] == "inner":
        wrap = meta["wrap"]
        thickness = meta.get("thickness")
        slots = (layout.get("slots") or {}).get(wrap) or {}
        if thickness:
            box = (slots.get("inners") or {}).get(thickness)
        else:
            box = slots.get("inner")
        return isinstance(box, (list, tuple)) and len(box) == 4
    if meta["kind"] == "class":
        wrap, thickness = meta["wrap"], meta["thickness"]
        classes = ((layout.get("slots") or {}).get(wrap) or {}).get("classes") or {}
        box = classes.get(thickness)
        return isinstance(box, (list, tuple)) and len(box) == 4
    if meta["kind"] == "class_phonetic":
        wrap, thickness = meta["wrap"], meta["thickness"]
        tmpl, slot = meta["template"], meta["slot"]
        phon = ((layout.get("slots") or {}).get(wrap) or {}).get("phonetic") or {}
        by_th = phon.get(thickness) or {}
        box = by_th.get(f"{tmpl}.{slot}")
        return isinstance(box, (list, tuple)) and len(box) == 4
    if meta["kind"] == "radical":
        wrap, radical = meta["wrap"], meta["radical"]
        rads = ((layout.get("slots") or {}).get(wrap) or {}).get("radicals") or {}
        box = rads.get(radical)
        return isinstance(box, (list, tuple)) and len(box) == 4
    if meta["kind"] == "atom":
        cfg = (rules.get("templates") or {}).get(meta["template"]) or {}
        atoms = (cfg.get("atoms") or {}).get(meta["slot"]) or {}
        box = atoms.get(meta["atom"]) if isinstance(atoms, dict) else None
        return isinstance(box, (list, tuple)) and len(box) == 4
    if meta["kind"] == "slot":
        cfg = (rules.get("templates") or {}).get(meta["template"]) or {}
        slots = cfg.get("slots") or {}
        if meta["slot"] in slots:
            return True
        if meta["template"] == "U":
            if meta["slot"] == "mk" and "mark" in cfg:
                return True
            if meta["slot"] == "lt" and "letter" in cfg:
                return True
        return False
    return False


def get_local(rules: dict, layout: dict, key: str) -> tuple[float, float, float, float]:
    meta = parse_family_key(key)
    if meta["kind"] == "tone":
        return tuple(float(x) for x in tone_cfg(rules)["box"])  # type: ignore
    if meta["kind"] == "fit":
        return tuple(float(x) for x in tone_cfg(rules)["fit"])  # type: ignore
    if meta["kind"] == "radical":
        wrap, radical = meta["wrap"], meta["radical"]
        rads = ((layout.get("slots") or {}).get(wrap) or {}).get("radicals") or {}
        box = rads.get(radical)
        if isinstance(box, (list, tuple)) and len(box) == 4:
            return tuple(float(x) for x in box)  # type: ignore
        # fall through to wrap sem (class resolution needs an explicit class key)
        return get_local(rules, layout, f"layout.slots.{wrap}.sem")
    if meta["kind"] == "class":
        wrap, thickness = meta["wrap"], meta["thickness"]
        classes = ((layout.get("slots") or {}).get(wrap) or {}).get("classes") or {}
        box = classes.get(thickness)
        if isinstance(box, (list, tuple)) and len(box) == 4:
            x, y, w, h = (float(v) for v in box)
            # Reject corrupted drags (e.g. sem moved with kind=slot → x<0, w>1).
            if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.0 < w <= 1.0 and 0.0 < h <= 1.0:
                return (x, y, w, h)
        return get_local(rules, layout, f"layout.slots.{wrap}.sem")
    if meta["kind"] == "sem":
        wrap = meta["wrap"]
        apply_layout_overlay(layout)
        from build.gen_variants import SEM_BOX

        if wrap in SEM_BOX:
            return tuple(SEM_BOX[wrap])  # type: ignore
        slots = (layout.get("slots") or {}).get(wrap) or {}
        if "sem" in slots:
            return tuple(float(x) for x in slots["sem"])  # type: ignore
        return (0.0, 0.0, 0.33, 1.0)
    if meta["kind"] == "inner":
        wrap = meta["wrap"]
        thickness = meta.get("thickness")
        slots = (layout.get("slots") or {}).get(wrap) or {}
        box = None
        if thickness:
            box = (slots.get("inners") or {}).get(thickness)
        if not (isinstance(box, (list, tuple)) and len(box) == 4):
            box = slots.get("inner")
        if isinstance(box, (list, tuple)) and len(box) == 4:
            x, y, w, h = (float(v) for v in box)
            if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.0 < w <= 1.0 and 0.0 < h <= 1.0:
                return (x, y, w, h)
        # Absent → derive from class sem (if any) else slot sem + gap.
        if thickness:
            sem = get_local(rules, layout, f"layout.slots.{wrap}.classes.{thickness}")
            gap = float(slots.get("gap", 0.02))
            return _derived_inner(list(sem), gap, wrap)
        return wrap_inner(layout, wrap)
    if meta["kind"] == "class_phonetic":
        wrap, thickness = meta["wrap"], meta["thickness"]
        tmpl, slot = meta["template"], meta["slot"]
        phon = ((layout.get("slots") or {}).get(wrap) or {}).get("phonetic") or {}
        by_th = phon.get(thickness) or {}
        box = by_th.get(f"{tmpl}.{slot}")
        if isinstance(box, (list, tuple)) and len(box) == 4:
            return tuple(float(x) for x in box)  # type: ignore
        default = default_local(tmpl, slot)
        return resolve_slot_box(tmpl, slot, default, template_cfgs(rules))
    if meta["kind"] == "atom":
        tmpl, slot, atom = meta["template"], meta["slot"], meta["atom"]
        default = default_local(tmpl, slot)
        return resolve_slot_box(tmpl, slot, default, template_cfgs(rules), atom=atom)
    if meta["kind"] == "slot":
        tmpl, slot = meta["template"], meta["slot"]
        default = default_local(tmpl, slot)
        return resolve_slot_box(tmpl, slot, default, template_cfgs(rules))
    return (0.0, 0.0, 1.0, 1.0)


def equal_split_default(key: str) -> tuple[float, float, float, float]:
    meta = parse_family_key(key)
    if meta["kind"] == "tone":
        return DEFAULT_TONE
    if meta["kind"] == "fit":
        return DEFAULT_FIT
    if meta["kind"] in ("sem", "radical", "class"):
        return (0.0, 0.0, 0.33, 1.0)
    if meta["kind"] == "inner":
        wrap = meta.get("wrap") or "s-left"
        return tuple(WRAP.get(wrap, (0.0, 0.0, 1.0, 1.0)))  # type: ignore
    if meta["kind"] == "class_phonetic":
        return default_local(meta["template"], meta["slot"])
    if meta["kind"] in ("slot", "atom"):
        return default_local(meta["template"], meta["slot"])
    return (0.0, 0.0, 1.0, 1.0)


def wrap_inner(
    layout: dict,
    wrap: str,
    *,
    thickness: str | None = None,
    rules: dict | None = None,
) -> tuple[float, float, float, float]:
    """Phonetic region for a wrap; thickness uses class inner / class sem when set."""
    if wrap == "full":
        return (0.0, 0.0, 1.0, 1.0)
    if thickness:
        key = class_inner_key(wrap, thickness)
        return get_local(rules or {}, layout, key)
    apply_layout_overlay(layout)
    if wrap not in WRAP:
        return (0.0, 0.0, 1.0, 1.0)
    return tuple(WRAP[wrap])  # type: ignore


def local_to_cell(
    local: tuple[float, float, float, float],
    *,
    rules: dict,
    layout: dict,
    wrap: str = "full",
    toned: bool = False,
    kind: str = "slot",
) -> tuple[float, float, float, float]:
    """Map phonetic-local (or tone/fit/sem) box to cell coordinates.

    Matches compiler order: wrap square then nest(FIT, …) when toned;
    tone/fit stay cell-level; toned sem/inner nests into FIT.
    """
    if kind in ("tone", "fit"):
        return local
    if kind in ("sem", "inner"):
        if toned:
            fit = tone_cfg(rules)["fit"]
            return nest_box(fit, local)  # type: ignore
        return local
    # phonetic slot — same as gen_variants.add_var: wrap then optional nest(FIT, …)
    placed = local
    if wrap and wrap != "full":
        placed = wrap_box(placed, wrap_inner(layout, wrap))
    if toned:
        fit = tone_cfg(rules)["fit"]
        placed = nest_box(fit, placed)  # type: ignore
    return placed


def set_key(rules: dict, layout: dict, key: str, box: list[float] | tuple[float, ...]) -> None:
    box = [float(x) for x in box]
    meta = parse_family_key(key)
    if meta["kind"] == "tone":
        rules.setdefault("tone", {})["box"] = box
        return
    if meta["kind"] == "fit":
        rules.setdefault("tone", {})["fit"] = box
        return
    if meta["kind"] == "sem":
        wrap = meta["wrap"]
        layout.setdefault("slots", {}).setdefault(wrap, {})["sem"] = box
        return
    if meta["kind"] == "inner":
        wrap = meta["wrap"]
        thickness = meta.get("thickness")
        slot_cfg = layout.setdefault("slots", {}).setdefault(wrap, {})
        if thickness:
            slot_cfg.setdefault("inners", {})[thickness] = box
        else:
            slot_cfg["inner"] = box
        return
    if meta["kind"] == "class":
        wrap, thickness = meta["wrap"], meta["thickness"]
        layout.setdefault("slots", {}).setdefault(wrap, {}).setdefault("classes", {})[
            thickness
        ] = box
        return
    if meta["kind"] == "class_phonetic":
        wrap, thickness = meta["wrap"], meta["thickness"]
        tmpl, slot = meta["template"], meta["slot"]
        layout.setdefault("slots", {}).setdefault(wrap, {}).setdefault(
            "phonetic", {}
        ).setdefault(thickness, {})[f"{tmpl}.{slot}"] = box
        return
    if meta["kind"] == "radical":
        wrap, radical = meta["wrap"], meta["radical"]
        layout.setdefault("slots", {}).setdefault(wrap, {}).setdefault("radicals", {})[
            radical
        ] = box
        return
    if meta["kind"] == "atom":
        tmpl, slot, atom = meta["template"], meta["slot"], meta["atom"]
        cfg = rules.setdefault("templates", {}).setdefault(tmpl, {})
        cfg.setdefault("atoms", {}).setdefault(slot, {})[atom] = box
        return
    if meta["kind"] == "slot":
        tmpl, slot = meta["template"], meta["slot"]
        cfg = rules.setdefault("templates", {}).setdefault(tmpl, {})
        cfg.setdefault("slots", {})[slot] = box
        if tmpl == "U":
            if slot == "mk":
                cfg["mark"] = box
            if slot == "lt":
                cfg["letter"] = box


def delete_key(rules: dict, layout: dict, key: str) -> None:
    meta = parse_family_key(key)
    if meta["kind"] == "tone":
        rules.setdefault("tone", {})["box"] = list(DEFAULT_TONE)
        return
    if meta["kind"] == "fit":
        rules.setdefault("tone", {})["fit"] = list(DEFAULT_FIT)
        return
    if meta["kind"] == "sem":
        wrap = meta["wrap"]
        slots = (layout.get("slots") or {}).get(wrap)
        if isinstance(slots, dict) and "sem" in slots:
            del slots["sem"]
        return
    if meta["kind"] == "inner":
        wrap = meta["wrap"]
        thickness = meta.get("thickness")
        slots = (layout.get("slots") or {}).get(wrap)
        if not isinstance(slots, dict):
            return
        if thickness:
            inners = slots.get("inners")
            if isinstance(inners, dict) and thickness in inners:
                del inners[thickness]
        elif "inner" in slots:
            del slots["inner"]
        return
    if meta["kind"] == "class":
        wrap, thickness = meta["wrap"], meta["thickness"]
        classes = ((layout.get("slots") or {}).get(wrap) or {}).get("classes")
        if isinstance(classes, dict) and thickness in classes:
            del classes[thickness]
        return
    if meta["kind"] == "class_phonetic":
        wrap, thickness = meta["wrap"], meta["thickness"]
        tmpl, slot = meta["template"], meta["slot"]
        phon = ((layout.get("slots") or {}).get(wrap) or {}).get("phonetic")
        if isinstance(phon, dict):
            by_th = phon.get(thickness)
            if isinstance(by_th, dict):
                by_th.pop(f"{tmpl}.{slot}", None)
        return
    if meta["kind"] == "radical":
        wrap, radical = meta["wrap"], meta["radical"]
        rads = ((layout.get("slots") or {}).get(wrap) or {}).get("radicals")
        if isinstance(rads, dict) and radical in rads:
            del rads[radical]
        return
    if meta["kind"] == "atom":
        tmpl, slot, atom = meta["template"], meta["slot"], meta["atom"]
        cfg = (rules.get("templates") or {}).get(tmpl) or {}
        atoms = (cfg.get("atoms") or {}).get(slot)
        if isinstance(atoms, dict) and atom in atoms:
            del atoms[atom]
        return
    if meta["kind"] == "slot":
        tmpl, slot = meta["template"], meta["slot"]
        cfg = (rules.get("templates") or {}).get(tmpl) or {}
        slots = cfg.get("slots") or {}
        if slot in slots:
            del slots[slot]
        if tmpl == "U":
            if slot == "mk" and "mark" in cfg:
                del cfg["mark"]
            if slot == "lt" and "letter" in cfg:
                del cfg["letter"]


def delete_unary_pair(rules: dict, which: str) -> None:
    """Shift+0 on unary: delete mk/lt and mark/letter."""
    if which == "mk":
        delete_key(rules, {}, "U.mk")
        cfg = (rules.get("templates") or {}).get("U") or {}
        cfg.pop("mark", None)
        slots = cfg.get("slots") or {}
        slots.pop("mk", None)
    elif which == "lt":
        delete_key(rules, {}, "U.lt")
        cfg = (rules.get("templates") or {}).get("U") or {}
        cfg.pop("letter", None)
        slots = cfg.get("slots") or {}
        slots.pop("lt", None)


def shape_families(
    *,
    fam: str,
    template: str,
    onset_n: int = 1,
    coda_n: int = 0,
    mode: str = "lr",
    wrap: str = "full",
    toned: bool = False,
    has_sem: bool = False,
) -> list[dict[str, Any]]:
    """Ordered families for Tab cycle: onset… coda… tone fit sem."""
    out: list[dict[str, Any]] = []

    def add(role: str, key: str, label: str) -> None:
        out.append({"role": role, "key": key, "label": label, "template": template})

    if fam == "unary" or template == "U":
        add("onset", "U.mk", "unary mark [U] · U.mk")
        add("nucleus", "U.lt", "unary letter · U.lt")
    elif fam == "classical" or template in ("D-LR", "D-TB"):
        tmpl = template if template in ("D-LR", "D-TB") else ("D-TB" if mode == "tb" else "D-LR")
        add("onset", family_key(tmpl, "on"), f"onset [c] · {tmpl}.on · {mode}")
        add("nucleus", family_key(tmpl, "nu"), f"nucleus [v] · {tmpl}.nu")
    elif fam == "remaining-axis" or template == "RA":
        add("onset", "RA.on", "onset [c] · RA.on")
        nu = "nu_tb" if mode == "tb" else "nu_lr"
        add("nucleus", f"RA.{nu}", f"nucleus [v] · RA.{nu}")
        add("coda", "RA.co", "coda [c] · RA.co")
    elif fam == "co" or template == "CO":
        for i in range(onset_n):
            add("onset", f"CO.h{onset_n}on{i}", f"onset[{i}] · CO.h{onset_n}on{i}")
    elif fam == "nucleus-coda" or template == "NC":
        add("nucleus", f"NC.c{coda_n}nu", f"nucleus · NC.c{coda_n}nu")
        for i in range(coda_n):
            add("coda", f"NC.c{coda_n}co{i}", f"coda[{i}] · NC.c{coda_n}co{i}")
    elif fam == "cluster" or template == "CC":
        suffix = f"_{mode}" if onset_n == 1 and coda_n >= 2 else ""
        for i in range(onset_n):
            add("onset", f"CC.o{onset_n}c{coda_n}on{i}{suffix}", f"onset[{i}] · CC.o{onset_n}c{coda_n}on{i}{suffix}")
        add("nucleus", f"CC.o{onset_n}c{coda_n}nu{suffix}", f"nucleus · CC.o{onset_n}c{coda_n}nu{suffix}")
        for i in range(coda_n):
            add("coda", f"CC.o{onset_n}c{coda_n}co{i}{suffix}", f"coda[{i}] · CC.o{onset_n}c{coda_n}co{i}{suffix}")

    if toned:
        add("tone", "tone.box", "tone [t] · tone.box")
        add("fit", "tone.fit", "phonetic FIT · tone.fit")
    if has_sem and wrap and wrap != "full":
        add("sem", f"layout.slots.{wrap}.sem", f"sem [s] · {wrap}.sem")
        if wrap in PARTITION_WRAPS:
            add("inner", f"layout.slots.{wrap}.inner", f"phonetic region · {wrap}.inner")
    return out


def family_payload(
    rules: dict,
    layout: dict,
    key: str,
    *,
    wrap: str = "full",
    toned: bool = False,
    baseline: tuple[float, float, float, float] | None = None,
) -> dict[str, Any]:
    meta = parse_family_key(key)
    local = get_local(rules, layout, key)
    kind_map = {
        "tone": "tone",
        "fit": "fit",
        "sem": "sem",
        "inner": "inner",
        "class": "sem",
        "class_phonetic": "slot",
        "radical": "sem",
        "slot": "slot",
        "atom": "slot",
    }
    kind = kind_map.get(meta["kind"], "slot")
    cell = local_to_cell(local, rules=rules, layout=layout, wrap=wrap, toned=toned, kind=kind)
    eq = equal_split_default(key)
    base = baseline if baseline is not None else local
    return {
        "key": key,
        "local": list(local),
        "cell": list(cell),
        "overridden": is_overridden(rules, layout, key),
        "baseline": list(base),
        "equal_split": list(eq),
        "delta": [round(local[i] - base[i], 6) for i in range(4)],
        "kind": kind,
        "template": meta.get("template"),
        "slot": meta.get("slot"),
        "atom": meta.get("atom"),
        "wrap": meta.get("wrap"),
    }


def flatten_geometry_keys(rules: dict, layout: dict) -> dict[str, list[float]]:
    """All writable geometry keys currently present (for merge diff)."""
    out: dict[str, list[float]] = {}
    tone = rules.get("tone") or {}
    if "box" in tone:
        out["tone.box"] = list(tone["box"])
    if "fit" in tone:
        out["tone.fit"] = list(tone["fit"])
    for tmpl, cfg in (rules.get("templates") or {}).items():
        if not isinstance(cfg, dict):
            continue
        for slot, box in (cfg.get("slots") or {}).items():
            if isinstance(box, (list, tuple)) and len(box) == 4:
                out[f"{tmpl}.{slot}"] = list(box)
        for slot, atoms in (cfg.get("atoms") or {}).items():
            if not isinstance(atoms, dict):
                continue
            for atom, box in atoms.items():
                if isinstance(box, (list, tuple)) and len(box) == 4:
                    out[f"{tmpl}.{slot}@{atom}"] = list(box)
        if tmpl == "U":
            if "mark" in cfg and "U.mk" not in out:
                out["U.mk"] = list(cfg["mark"])
            if "letter" in cfg and "U.lt" not in out:
                out["U.lt"] = list(cfg["letter"])
    for wrap, cfg in (layout.get("slots") or {}).items():
        if not isinstance(cfg, dict):
            continue
        if "sem" in cfg:
            out[f"layout.slots.{wrap}.sem"] = list(cfg["sem"])
        if "inner" in cfg and isinstance(cfg["inner"], (list, tuple)) and len(cfg["inner"]) == 4:
            out[f"layout.slots.{wrap}.inner"] = list(cfg["inner"])
        for thickness, box in (cfg.get("inners") or {}).items():
            if isinstance(box, (list, tuple)) and len(box) == 4:
                out[f"layout.slots.{wrap}.inners.{thickness}"] = list(box)
        for thickness, box in (cfg.get("classes") or {}).items():
            if isinstance(box, (list, tuple)) and len(box) == 4:
                out[f"layout.slots.{wrap}.classes.{thickness}"] = list(box)
        for thickness, slots_map in (cfg.get("phonetic") or {}).items():
            if not isinstance(slots_map, dict):
                continue
            for tmpl_slot, box in slots_map.items():
                if isinstance(box, (list, tuple)) and len(box) == 4:
                    out[f"layout.slots.{wrap}.phonetic.{thickness}.{tmpl_slot}"] = list(
                        box
                    )
        for radical, box in (cfg.get("radicals") or {}).items():
            if isinstance(box, (list, tuple)) and len(box) == 4:
                out[f"layout.slots.{wrap}.radicals.{radical}"] = list(box)
    return out


def merge_geometry(
    canonical_rules: dict,
    canonical_layout: dict,
    scratch_rules: dict,
    scratch_layout: dict,
    baseline_rules: dict,
    baseline_layout: dict,
) -> tuple[dict, dict, dict]:
    """Merge-by-key Apply. Returns (new_rules, new_layout, diff)."""
    base_keys = flatten_geometry_keys(baseline_rules, baseline_layout)
    scratch_keys = flatten_geometry_keys(scratch_rules, scratch_layout)
    canon_keys = flatten_geometry_keys(canonical_rules, canonical_layout)

    sets: dict[str, list[float]] = {}
    deletes: list[str] = []
    conflicts: list[str] = []

    all_keys = set(base_keys) | set(scratch_keys) | set(canon_keys)
    for k in sorted(all_keys):
        b = base_keys.get(k)
        s = scratch_keys.get(k)
        c = canon_keys.get(k)
        if s is None and b is not None:
            # deleted in scratch
            if c is not None and c != b:
                conflicts.append(k)
            else:
                deletes.append(k)
        elif s is not None and s != b:
            if c is not None and b is not None and c != b:
                conflicts.append(k)
            else:
                sets[k] = s
        # else unchanged — leave alone

    new_rules = deepcopy(canonical_rules)
    new_layout = deepcopy(canonical_layout)
    for k, box in sets.items():
        set_key(new_rules, new_layout, k, box)
    for k in deletes:
        delete_key(new_rules, new_layout, k)

    return new_rules, new_layout, {"set": sets, "delete": deletes, "conflicts": conflicts}


def boxes_overlap_strict(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    eps: float = 1e-6,
) -> bool:
    """True if interiors overlap with area > eps. Touching edges are legal."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x0 = max(ax, bx)
    y0 = max(ay, by)
    x1 = min(ax + aw, bx + bw)
    y1 = min(ay + ah, by + bh)
    w = x1 - x0
    h = y1 - y0
    if w <= 0 or h <= 0:
        return False
    return (w * h) > eps
