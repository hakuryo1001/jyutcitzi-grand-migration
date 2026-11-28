"""35 spatial families from the grammar; slot enumeration."""

from __future__ import annotations

from dataclasses import dataclass

from .inventory import INITIAL_MODE, ROLE, v_letters
from .parse import SyllableParse


@dataclass(frozen=True)
class Shape:
    """One of the 35 onset x nucleus-kind x coda shapes."""

    onset_n: int  # 0..3
    nucleus: str  # "none" | "V" | "VC"
    coda_n: int  # 0..3
    family: str
    template: str
    label: str


def classify_family(parse: SyllableParse) -> str:
    """Return family name: unary | classical | remaining-axis | nucleus-coda | cluster | co."""
    onset = list(parse.onset)
    nuc = parse.nucleus
    coda = list(parse.coda)
    vl = v_letters()

    if parse.is_syllabic or (not onset and nuc and not coda):
        return "unary"
    if onset and not nuc and not coda:
        return "co" if len(onset) >= 2 else "unary"
    if len(onset) == 1 and nuc and not coda:
        return "classical"
    if len(onset) == 1 and nuc in vl and len(coda) == 1:
        return "remaining-axis"
    if not onset and nuc and coda:
        return "nucleus-coda"
    if onset and nuc:
        return "cluster"
    if onset and not nuc and coda:
        return "cluster"
    return "unknown"


def template_for(parse: SyllableParse) -> str:
    """Memo template id used for slot geometry."""
    fam = classify_family(parse)
    if fam == "unary":
        return "U"
    if fam == "classical":
        mode = INITIAL_MODE.get(parse.onset[0], "lr") if parse.onset else "lr"
        return "D-TB" if mode == "tb" else "D-LR"
    if fam == "remaining-axis":
        return "RA"
    if fam == "nucleus-coda":
        return "NC"
    if fam == "co":
        return "CO"
    return "CC"


def enumerate_shapes() -> list[Shape]:
    """All 35 shapes: 3 consonant-only + 16 with V + 16 with VC."""
    out: list[Shape] = []
    # no nucleus: [c], cc, ccc
    for on in (1, 2, 3):
        fam = "unary" if on == 1 else "co"
        tmpl = "U" if on == 1 else "CO"
        out.append(Shape(on, "none", 0, fam, tmpl, f"{'c'*on}"))
    for nuc in ("V", "VC"):
        for on in range(0, 4):
            for co in range(0, 4):
                if on == 0 and co == 0:
                    label = f"[{nuc.lower()}]"
                    fam, tmpl = "unary", "U"
                elif on == 1 and co == 0:
                    label = f"c[{nuc.lower()}]"
                    fam, tmpl = "classical", "D-LR"  # actual D-LR/D-TB depends on letter
                elif on == 1 and co == 1 and nuc == "V":
                    label = "c[v]c"
                    fam, tmpl = "remaining-axis", "RA"
                elif on == 0 and co >= 1:
                    label = f"[{nuc.lower()}]{'c'*co}"
                    fam, tmpl = "nucleus-coda", "NC"
                else:
                    label = f"{'c'*on}[{nuc.lower()}]{'c'*co}"
                    fam, tmpl = "cluster", "CC"
                out.append(Shape(on, nuc, co, fam, tmpl, label))
    return out


def assert_35() -> int:
    shapes = enumerate_shapes()
    n = len(shapes)
    if n != 35:
        raise AssertionError(f"expected 35 shapes, got {n}")
    return n


@dataclass(frozen=True)
class Slot:
    template: str
    role: str  # onset | nucleus | coda | unary_mark | unary_letter
    index: int
    height: int
    box: tuple[float, float, float, float]  # x,y,w,h in unit square


def slots_for_template(
    template: str,
    onset_n: int = 1,
    coda_n: int = 0,
    nucleus: bool = True,
    *,
    onset_mode: str = "lr",
) -> list[Slot]:
    """L0 equal-split slots for a template. Origin top-left, y down.

    For CC with a lone onset, ``onset_mode="tb"`` nests the classical dual in the
    left 2/3 (same proportions as remaining-axis); ``"lr"`` keeps equal columns.
    """
    slots: list[Slot] = []
    if template == "U":
        slots.append(Slot("U", "unary_mark", 0, 1, (0.0, 0.0, 1.0, 0.3)))
        slots.append(Slot("U", "unary_letter", 0, 1, (0.0, 0.3, 1.0, 0.7)))
        return slots
    if template == "D-LR":
        return [
            Slot("D-LR", "onset", 0, 1, (0.0, 0.0, 0.5, 1.0)),
            Slot("D-LR", "nucleus", 0, 1, (0.5, 0.0, 0.5, 1.0)),
        ]
    if template == "D-TB":
        return [
            Slot("D-TB", "onset", 0, 1, (0.0, 0.0, 1.0, 0.5)),
            Slot("D-TB", "nucleus", 0, 1, (0.0, 0.5, 1.0, 0.5)),
        ]
    if template == "RA":
        return [
            Slot("RA", "onset", 0, 1, (0.0, 0.0, 1 / 3, 1.0)),
            Slot("RA", "nucleus", 0, 1, (1 / 3, 0.0, 1 / 3, 1.0)),
            Slot("RA", "coda", 0, 1, (2 / 3, 0.0, 1 / 3, 1.0)),
        ]
    if template == "NC":
        # nucleus left, coda stack right
        slots.append(Slot("NC", "nucleus", 0, 1, (0.0, 0.0, 0.5, 1.0)))
        h = max(coda_n, 1)
        for i in range(h):
            slots.append(Slot("NC", "coda", i, h, (0.5, i / h, 0.5, 1 / h)))
        return slots
    if template == "CO":
        h = max(onset_n, 1)
        for i in range(h):
            slots.append(Slot("CO", "onset", i, h, (0.0, i / h, 1.0, 1 / h)))
        return slots
    # CC: columns onset | nucleus | coda, empty sides collapse.
    # Lone tb onset: nest dual in left 2/3 (RA-compatible), coda stack in right 1/3.
    if template == "CC" and onset_n == 1 and nucleus and coda_n and onset_mode == "tb":
        slots.append(Slot("CC", "onset", 0, 1, (0.0, 0.0, 2 / 3, 0.5)))
        slots.append(Slot("CC", "nucleus", 0, 1, (0.0, 0.5, 2 / 3, 0.5)))
        h = coda_n
        for i in range(h):
            slots.append(Slot("CC", "coda", i, h, (2 / 3, i / h, 1 / 3, 1 / h)))
        return slots
    cols = []
    if onset_n:
        cols.append("onset")
    if nucleus:
        cols.append("nucleus")
    if coda_n:
        cols.append("coda")
    if not cols:
        cols = ["nucleus"]
    w = 1.0 / len(cols)
    for ci, col in enumerate(cols):
        x = ci * w
        if col == "onset":
            h = onset_n
            for i in range(h):
                slots.append(Slot("CC", "onset", i, h, (x, i / h, w, 1 / h)))
        elif col == "coda":
            h = coda_n
            for i in range(h):
                slots.append(Slot("CC", "coda", i, h, (x, i / h, w, 1 / h)))
        else:
            slots.append(Slot("CC", "nucleus", 0, 1, (x, 0.0, w, 1.0)))
    return slots


def enumerate_all_slots() -> list[dict]:
    """Every distinct (template, role, index, height) from the 35 families."""
    seen: dict[tuple, dict] = {}
    for sh in enumerate_shapes():
        tmpl = sh.template
        if tmpl == "D-LR":
            # also emit D-TB classical twin
            for t in ("D-LR", "D-TB"):
                for s in slots_for_template(t, sh.onset_n, sh.coda_n, sh.nucleus != "none"):
                    key = (s.template, s.role, s.index, s.height)
                    seen[key] = {
                        "template": s.template,
                        "role": s.role,
                        "index": s.index,
                        "height": s.height,
                        "box": list(s.box),
                        "shape": sh.label,
                    }
            continue
        if tmpl == "CC" and sh.onset_n == 1 and sh.coda_n >= 1 and sh.nucleus != "none":
            # Record both lone-onset modes so boxes do not overwrite each other.
            for mode in ("lr", "tb"):
                for s in slots_for_template(
                    tmpl, sh.onset_n, sh.coda_n, True, onset_mode=mode
                ):
                    key = (s.template, s.role, s.index, s.height, mode, tuple(s.box))
                    seen[key] = {
                        "template": s.template,
                        "role": s.role,
                        "index": s.index,
                        "height": s.height,
                        "box": list(s.box),
                        "shape": sh.label,
                        "onset_mode": mode,
                    }
            continue
        for s in slots_for_template(tmpl, sh.onset_n, sh.coda_n, sh.nucleus != "none"):
            key = (s.template, s.role, s.index, s.height)
            seen[key] = {
                "template": s.template,
                "role": s.role,
                "index": s.index,
                "height": s.height,
                "box": list(s.box),
                "shape": sh.label,
            }
    return list(seen.values())
