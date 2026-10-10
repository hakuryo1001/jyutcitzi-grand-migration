"""Parse / IDS structure → KAGE component recipes (99: boxes)."""

from __future__ import annotations

import json
from pathlib import Path

from .db import BuhinDB, letter_name, phonetic_name, wrap_name

BOXES_PATH = Path(__file__).resolve().parent / "boxes.json"


def _load_boxes() -> dict:
    return json.loads(BOXES_PATH.read_text(encoding="utf-8"))


def _ref(name: str, box: list[int], stretch: str = "0:0:0") -> str:
    x1, y1, x2, y2 = box
    sx, sy, sv = stretch.split(":")
    return f"99:0:0:{x1}:{y1}:{x2}:{y2}:{name}:{sx}:{sy}:{sv}"


def _join(parts: list[str]) -> str:
    return "$".join(parts)


def _v_split(n: int, gap: int, axis: str) -> list[list[int]]:
    canvas = 200
    if n <= 0:
        return []
    if n == 1:
        return [[0, 0, canvas, canvas]]
    total_gap = gap * (n - 1)
    band = (canvas - total_gap) // n
    boxes: list[list[int]] = []
    for i in range(n):
        if axis == "x":
            x1 = i * (band + gap)
            x2 = canvas if i == n - 1 else x1 + band
            boxes.append([x1, 0, x2, canvas])
        else:
            y1 = i * (band + gap)
            y2 = canvas if i == n - 1 else y1 + band
            boxes.append([0, y1, canvas, y2])
    return boxes


def _stack_vertical(names: list[str], boxes: dict) -> str:
    gap = boxes.get("stack_gap", 2)
    return _join([_ref(n, b) for n, b in zip(names, _v_split(len(names), gap, "y"))])


def _row_columns(names: list[str], boxes: dict) -> str:
    gap = boxes.get("column_gap", 2)
    return _join([_ref(n, b) for n, b in zip(names, _v_split(len(names), gap, "x"))])


def _classical_safe(a: str, b: str, mode: str, boxes: dict, need) -> str:
    if mode == "tb":
        return _join([
            _ref(need(a), boxes["tb"]["top"]),
            _ref(need(b), boxes["tb"]["bottom"]),
        ])
    return _join([
        _ref(need(a), boxes["lr"]["left"]),
        _ref(need(b), boxes["lr"]["right"]),
    ])


def recipe_phonetic(
    parse,
    db: BuhinDB,
    initial_mode: dict[str, str] | None = None,
) -> str:
    """Build KAGE data for a SyllableParse; register as jcz-P-{letters} on db."""
    from syllable.inventory import INITIAL_MODE, V_FINALS, FINALS

    boxes = _load_boxes()
    modes = initial_mode or INITIAL_MODE
    onset = list(parse.onset)
    nuc = parse.nucleus
    coda = list(parse.coda)
    letters = parse.letters
    name = phonetic_name(letters)

    v_letters = {FINALS[r] for r in V_FINALS if r in FINALS}

    def need(g: str) -> str:
        ln = letter_name(g)
        if ln not in db:
            raise KeyError(f"missing letter buhin {ln}")
        return ln

    # Unary / syllabic / bare nucleus
    if parse.is_syllabic or (not onset and nuc and not coda):
        data = _join([
            _ref(need("⺍"), boxes["unary"]["mark"]),
            _ref(need(nuc), boxes["unary"]["letter"]),
        ])
        db.push(name, data)
        return name

    if onset and not nuc and not coda:
        if len(onset) == 1:
            data = _join([
                _ref(need("⺍"), boxes["unary"]["mark"]),
                _ref(need(onset[0]), boxes["unary"]["letter"]),
            ])
        elif len(onset) == 2:
            mode = modes.get(onset[0], "lr")
            data = _classical_safe(onset[0], onset[1], mode, boxes, need)
        else:
            data = _stack_vertical([need(c) for c in onset], boxes)
        db.push(name, data)
        return name

    # Classical cv / c[vc]
    if len(onset) == 1 and nuc and not coda:
        mode = modes.get(onset[0], "lr")
        data = _classical_safe(onset[0], nuc, mode, boxes, need)
        db.push(name, data)
        return name

    # Remaining-axis: exact c[v]c
    if len(onset) == 1 and nuc in v_letters and len(coda) == 1:
        mode = modes.get(onset[0], "lr")
        inner_name = phonetic_name(onset[0] + nuc)
        if inner_name not in db:
            db.push(inner_name, _classical_safe(onset[0], nuc, mode, boxes, need))
        ra = boxes["remaining_axis_lr"]
        data = _join([
            _ref(inner_name, ra["inner_left"]),
            _ref(need(coda[0]), ra["coda"]),
        ])
        db.push(name, data)
        return name

    # [v]c… / [vc]c… — always horizontal
    if not onset and nuc and coda:
        if len(coda) == 1:
            data = _row_columns([need(nuc), need(coda[0])], boxes)
        else:
            gap = boxes.get("column_gap", 2)
            left = [0, 0, 100 - gap // 2, 200]
            right = [100 + gap // 2, 0, 200, 200]
            stack_name = phonetic_name("".join(coda))
            if stack_name not in db:
                db.push(stack_name, _stack_vertical([need(c) for c in coda], boxes))
            data = _join([_ref(need(nuc), left), _ref(stack_name, right)])
        db.push(name, data)
        return name

    # Cluster columns: onset + nucleus (± coda)
    if onset and nuc:
        parts: list[str] = []
        if len(onset) == 1:
            parts.append(need(onset[0]))
        else:
            oname = phonetic_name("".join(onset))
            if oname not in db:
                db.push(oname, _stack_vertical([need(c) for c in onset], boxes))
            parts.append(oname)
        parts.append(need(nuc))
        if coda:
            if len(coda) == 1:
                parts.append(need(coda[0]))
            else:
                cname = phonetic_name("".join(coda))
                if cname not in db:
                    db.push(cname, _stack_vertical([need(c) for c in coda], boxes))
                parts.append(cname)
        data = _row_columns(parts, boxes)
        db.push(name, data)
        return name

    # Onset + coda, no nucleus
    if onset and not nuc and coda:
        left = (
            need(onset[0])
            if len(onset) == 1
            else phonetic_name("".join(onset))
        )
        if len(onset) > 1 and left not in db:
            db.push(left, _stack_vertical([need(c) for c in onset], boxes))
        right = (
            need(coda[0])
            if len(coda) == 1
            else phonetic_name("".join(coda))
        )
        if len(coda) > 1 and right not in db:
            db.push(right, _stack_vertical([need(x) for x in coda], boxes))
        data = _row_columns([left, right], boxes)
        db.push(name, data)
        return name

    raise ValueError(f"cannot recipe parse letters={letters!r}")


def recipe_wrap_char(
    idc: str,
    slot: str,
    radical_char: str,
    radical_buhin: str,
    phonetic_buhin: str,
    letters: str,
    db: BuhinDB,
) -> str:
    """One-layer wrap around finished phonetic buhin."""
    boxes = _load_boxes()
    tmpl = boxes["wrap"].get(slot)
    if not tmpl:
        raise ValueError(f"no wrap template for slot={slot!r}")
    if slot in ("s-bottom", "s-right", "s-cup"):
        order = ("phonetic", "radical")
    else:
        order = ("radical", "phonetic")
    mapping = {"radical": radical_buhin, "phonetic": phonetic_buhin}
    parts = [_ref(mapping[k], tmpl[k]) for k in order]
    name = wrap_name(idc, radical_char, letters)
    db.push(name, _join(parts))
    return name
