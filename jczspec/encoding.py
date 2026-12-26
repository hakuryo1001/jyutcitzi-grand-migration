"""Load the normative private-use map from spec/encoding.json.

Every codepoint decision is in that file. This module only reads it and
checks that the ranges do not overlap.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ENCODING_PATH = REPO / "spec" / "encoding.json"

_DATA: dict | None = None


def _hex(value: str | int) -> int:
    if isinstance(value, int):
        return value
    return int(value, 16)


def _overlap(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def load_encoding() -> dict:
    global _DATA
    if _DATA is None:
        _DATA = json.loads(ENCODING_PATH.read_text(encoding="utf-8"))
        _validate(_DATA)
    return _DATA


def edition() -> int:
    return int(load_encoding()["edition"])


def mirror_blocks() -> tuple[tuple[int, int, int, str], ...]:
    rows = []
    for row in load_encoding()["mirror_blocks"]:
        rows.append(
            (_hex(row["start"]), _hex(row["end"]), _hex(row["base"]), row["name"])
        )
    return tuple(rows)


def reserved_spans() -> list[tuple[str, int, int]]:
    out = []
    for row in load_encoding()["reserved_spans"]:
        out.append((row["name"], _hex(row["start"]), _hex(row["end"])))
    return out


def span(name: str) -> tuple[int, int]:
    for label, lo, hi in reserved_spans():
        if label == name:
            return lo, hi
    raise KeyError(name)


def spill_range() -> tuple[int, int]:
    row = load_encoding()["spill"]
    return _hex(row["base"]), _hex(row["limit"])


def seat_base() -> int:
    lo, _hi = span("seats")
    return lo


def seat_limit() -> int:
    _lo, hi = span("seats")
    return hi


def letter_range() -> tuple[int, int]:
    return span("letters")


def specials_range() -> tuple[int, int]:
    return span("specials")


def unassigned_range() -> tuple[int, int]:
    row = load_encoding()["unassigned"]
    return _hex(row["start"]), _hex(row["end"])


def joiner_cp() -> int:
    return _hex(load_encoding()["letters"]["joiner"])


def selector_block() -> tuple[int, int]:
    """(start, count) of the ideographic variation selectors that name radicals."""
    row = load_encoding()["selectors"]
    return _hex(row["start"]), int(row["count"])


def ladder() -> tuple[str, ...]:
    return tuple(load_encoding()["ladder"])


def linear_sides() -> dict[str, str]:
    """Slot → ``front`` or ``end``, in ladder order."""
    raw = load_encoding()["linear_side"]
    return {slot: raw[slot] for slot in ladder()}


def linear_side(slot: str) -> str:
    """``front`` (before the phonetic string) or ``end`` (after it)."""
    side = load_encoding()["linear_side"].get(slot)
    if side not in ("front", "end"):
        raise KeyError(slot)
    return side


def mirror_image(start: int, end: int, base: int) -> tuple[int, int]:
    return base, base + (end - start)


def _validate(data: dict) -> None:
    images: list[tuple[str, tuple[int, int]]] = []
    for row in data["mirror_blocks"]:
        start, end, base = _hex(row["start"]), _hex(row["end"]), _hex(row["base"])
        if end < start:
            raise ValueError(f"mirror block {row['name']} ends before it starts")
        images.append((row["name"], mirror_image(start, end, base)))
    for i, (name, image) in enumerate(images):
        for other, other_image in images[i + 1 :]:
            if _overlap(image, other_image):
                raise ValueError(f"mirror rows {name} and {other} overlap")

    reserved = [
        (row["name"], (_hex(row["start"]), _hex(row["end"])))
        for row in data["reserved_spans"]
    ]
    for i, (name, image) in enumerate(reserved):
        if image[1] < image[0]:
            raise ValueError(f"reserved span {name} ends before it starts")
        for other, other_image in reserved[i + 1 :]:
            if _overlap(image, other_image):
                raise ValueError(f"reserved spans {name} and {other} overlap")
        for block, block_image in images:
            if _overlap(image, block_image):
                raise ValueError(f"mirror row {block} overlaps reserved span {name}")

    spill = (_hex(data["spill"]["base"]), _hex(data["spill"]["limit"]))
    if spill[1] < spill[0]:
        raise ValueError("spill pool ends before it starts")
    for name, image in reserved:
        if _overlap(spill, image):
            raise ValueError(f"spill pool overlaps reserved span {name}")
    for block, image in images:
        if _overlap(spill, image):
            raise ValueError(f"spill pool overlaps mirror row {block}")

    joiner = _hex(data["letters"]["joiner"])
    letter_lo, letter_hi = next(image for name, image in reserved if name == "letters")
    if not letter_lo <= joiner <= letter_hi:
        raise ValueError("joiner is outside the letter block")

    unassigned = data.get("unassigned")
    if unassigned:
        free = (_hex(unassigned["start"]), _hex(unassigned["end"]))
        if free[1] < free[0]:
            raise ValueError("unassigned span ends before it starts")
        for name, image in reserved:
            if _overlap(free, image):
                raise ValueError(f"unassigned span overlaps reserved span {name}")
        for block, image in images:
            if _overlap(free, image):
                raise ValueError(f"unassigned span overlaps mirror row {block}")
        if _overlap(free, spill):
            raise ValueError("unassigned span overlaps spill pool")

    if not data.get("ladder"):
        raise ValueError("the x-ladder is empty")

    sides = data.get("linear_side")
    if not isinstance(sides, dict):
        raise ValueError("linear_side must map every ladder slot to front or end")
    ladder_slots = tuple(data["ladder"])
    missing = [slot for slot in ladder_slots if slot not in sides]
    extra = [slot for slot in sides if slot not in ladder_slots]
    if missing or extra:
        detail = ""
        if missing:
            detail += " missing " + " ".join(missing)
        if extra:
            detail += " extra " + " ".join(extra)
        raise ValueError("linear_side must cover the x-ladder exactly;" + detail)
    for slot in ladder_slots:
        side = sides[slot]
        if side not in ("front", "end"):
            raise ValueError(
                f"linear_side[{slot}] must be front or end, not {side!r}"
            )
