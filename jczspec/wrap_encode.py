"""Semanophore wrap encoding.

Committed text names the radical by its frozen display mirror and nothing else.
Slot and thickness live in the font, not in the text. A variation selector after
a mirror is a reserved placement pin: nothing emits one, and the font draws it
as the bare radical.
"""

from __future__ import annotations

import json
from pathlib import Path

from .encoding import joiner_cp, ladder, mirror_blocks, pins, reserved_spans, spill_range

REPO = Path(__file__).resolve().parents[1]
SPEC = REPO / "spec"

# VS1. VS15 (U+FE0E) and VS16 (U+FE0F) are text/emoji presentation and are never pins.
VS_BASE = 0xFE00
EMOJI_VS = frozenset({0xFE0E, 0xFE0F})

# mirror = base + (cp - block_start). Rows live in spec/encoding.json.
# Blocks with no row (Ext C and later, and Ext E / Ext G) use the spill pool.
MIRROR_BLOCKS: tuple[tuple[int, int, int, str], ...] = mirror_blocks()

assert 0xF732B + (0x4EBB - 0x4E00) == 0xF73E6

# Old jyutcitzi documents. Not reused for mirrors.
LEGACY_SPUA_A = next(
    (lo, hi) for name, lo, hi in reserved_spans() if name == "legacy-spua-a"
)
SPILL_BASE, SPILL_LIMIT = spill_range()
SPILL_PATH = SPEC / "mirror_spill.json"

# Reserved pins, in x-ladder order. Nothing emits these.
# Later families take VS10–VS14 (U+FE09–U+FE0D), then U+E0100. Never VS15/VS16.
SLOT_PINS: tuple[tuple[str, int], ...] = pins()
PIN_CODEPOINTS: tuple[int, ...] = tuple(cp for _, cp in SLOT_PINS)
PUBLISHED_LADDER: tuple[str, ...] = ladder()

# Names the published ladder does not offer. They sort after it so a later
# family can only extend the ladder at the end.
WRAP_ORDER = list(PUBLISHED_LADDER) + [
    slot
    for slot in ("s-cup", "s-left-parentheses")
    if slot not in PUBLISHED_LADDER
]


class MissingMirror(ValueError):
    """A radical has no frozen display mirror, so it must not be committed."""


def _formula_mirror(cp: int) -> int | None:
    for start, end, base, _name in MIRROR_BLOCKS:
        if start <= cp <= end:
            return base + (cp - start)
    return None


def _formula_decode(cp: int) -> str | None:
    for start, end, base, _name in MIRROR_BLOCKS:
        size = end - start
        if base <= cp <= base + size:
            return chr(start + (cp - base))
    return None


def _reserved_spans() -> list[tuple[int, int]]:
    """Inclusive ranges a display mirror must not occupy.

    The whole declared block is reserved, including unused headroom, so a
    later letter or seat cannot land on a mirror.
    """
    return [(lo, hi) for _name, lo, hi in reserved_spans()]


def address_blocked(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in _reserved_spans())


def _load_spill() -> dict[str, int]:
    if not SPILL_PATH.is_file():
        return {}
    data = json.loads(SPILL_PATH.read_text(encoding="utf-8"))
    out: dict[str, int] = {}
    for row in data.get("assignments") or []:
        ch = row.get("char")
        raw = row.get("cp")
        if not isinstance(ch, str) or len(ch) != 1:
            continue
        cp = int(raw, 16) if isinstance(raw, str) else int(raw)
        out[ch] = cp
    return out


def _spill_by_cp() -> dict[int, str]:
    return {cp: ch for ch, cp in _load_spill().items()}


def mirror_cp(cp: int) -> int | None:
    """Frozen display mirror for a radical codepoint, or None."""
    formula = _formula_mirror(cp)
    if formula is not None and not address_blocked(formula):
        return formula
    return _load_spill().get(chr(cp))


def is_pin(cp: int) -> bool:
    if cp in EMOJI_VS:
        return False
    if 0xFE00 <= cp <= 0xFE0D:
        return True
    return 0xE0100 <= cp <= 0xE01EF


def pin_for_slot(slot: str) -> str | None:
    """Reserved selector for a slot. The encoder does not emit it."""
    for name, cp in SLOT_PINS:
        if name == slot:
            return chr(cp)
    return None


def _known_semanophores(wrapslots: dict | None = None) -> set[str]:
    known = set(radical_slot_map(wrapslots))
    try:
        from .semanophore_ledger import radical_set

        known |= radical_set()
    except Exception:
        pass
    return known


def decode_mirror(ch: str, wrapslots: dict | None = None) -> str | None:
    """Recover the kanji if ``ch`` is a known semanophore's display mirror."""
    if len(ch) != 1:
        return None
    cp = ord(ch)
    if address_blocked(cp):
        recovered = None
    else:
        recovered = _formula_decode(cp)
    if recovered is None:
        recovered = _spill_by_cp().get(cp)
    if recovered is None:
        return None
    if recovered in _known_semanophores(wrapslots):
        return recovered
    return None


def to_canonical(text: str, wrapslots: dict | None = None) -> str:
    """Replace display mirrors with the real kanji and drop placement pins."""
    out: list[str] = []
    for ch in text:
        if is_pin(ord(ch)):
            continue
        rec = decode_mirror(ch, wrapslots)
        out.append(rec if rec is not None else ch)
    return "".join(out)


def encode_semanophore(
    char: str, wrap: str | None = None, wrapslots: dict | None = None
) -> str:
    """Display form of a radical. ``wrap`` is ignored: the font chooses placement.

    Raises MissingMirror when the radical has no frozen mirror. Never falls
    back to the raw hanzi (a host CJK face can peel that off the cluster).
    """
    del wrap  # slot is font data
    if not char:
        raise MissingMirror("empty semanophore")
    base = char
    if len(char) == 1:
        rec = decode_mirror(char, wrapslots)
        if rec is not None:
            base = rec
    if len(base) != 1:
        raise MissingMirror(f"not a single radical: {char!r}")
    m = mirror_cp(ord(base))
    if m is None:
        raise MissingMirror(f"no display mirror for {base!r} (U+{ord(base):04X})")
    return chr(m)


def load_wrapslots() -> dict:
    path = SPEC / "wrapslots.json"
    if not path.exists():
        return {"slots": []}
    return json.loads(path.read_text(encoding="utf-8"))


def radical_slot_map(wrapslots: dict | None = None) -> dict[str, list[str]]:
    """radical → ordered list of wraps it participates in."""
    wrapslots = wrapslots or load_wrapslots()
    by_rad: dict[str, list[str]] = {}
    slot_rows = {s["slot"]: s for s in wrapslots.get("slots") or []}
    ordered_slots = [s for s in WRAP_ORDER if s in slot_rows] + [
        s["slot"] for s in wrapslots.get("slots") or [] if s["slot"] not in WRAP_ORDER
    ]
    for slot in ordered_slots:
        for rad in slot_rows[slot].get("radicals") or []:
            ch = rad.strip()
            if len(ch) != 1:
                continue
            by_rad.setdefault(ch, [])
            if slot not in by_rad[ch]:
                by_rad[ch].append(slot)
    return by_rad


def default_wrap(char: str, wrapslots: dict | None = None) -> str | None:
    """Current font slot. Used by IDS export, not by committed text."""
    slots = radical_slot_map(wrapslots).get(char) or []
    return slots[0] if slots else None


def all_semanophore_rows(wrapslots: dict | None = None) -> list[dict]:
    """Flat list of {char, cp, wrap, mirror} for the font / RIME.

    One row per radical. Pins are not per-row: every mirror accepts every
    reserved pin as an alias of the bare glyph.
    """
    wrapslots = wrapslots or load_wrapslots()
    rows: list[dict] = []
    by_rad = radical_slot_map(wrapslots)
    for char, wraps in sorted(by_rad.items(), key=lambda kv: ord(kv[0])):
        wrap = wraps[0]
        m = mirror_cp(ord(char))
        rows.append(
            {
                "char": char,
                "cp": ord(char),
                "wrap": wrap,
                "mirror": m,
                "vs": None,
                "vs_cp": None,
                "is_default": True,
            }
        )
    return rows


def wrapslots_with_vs(wrapslots: dict | None = None) -> dict:
    """Annotate wrapslots with the reserved pin table. Pins are not emitted."""
    wrapslots = wrapslots or load_wrapslots()
    out = dict(wrapslots)
    out["pins"] = {slot: hex(cp) for slot, cp in SLOT_PINS}
    out["note_pins"] = (
        "Reserved placement pins, not emitted. Bare mirror means "
        "'wherever this font puts the radical'. VS15/VS16 are never pins."
    )
    return out


def assert_shipped_mirrors() -> None:
    """Every radical in all.json has one unblocked frozen mirror."""
    from .semanophores import load_classified_inventory

    seen: dict[int, str] = {}
    for slot in load_classified_inventory()["slots"]:
        for ch in slot["radicals"]:
            if len(ch) != 1:
                raise AssertionError(f"not a single codepoint: {ch!r}")
            m = mirror_cp(ord(ch))
            if m is None:
                raise AssertionError(f"no mirror for {ch!r} (U+{ord(ch):04X})")
            if address_blocked(m):
                raise AssertionError(f"mirror U+{m:04X} for {ch!r} is reserved")
            prev = seen.get(m)
            if prev is not None and prev != ch:
                raise AssertionError(f"U+{m:04X} mirrors both {prev!r} and {ch!r}")
            seen[m] = ch
    if SPILL_PATH.is_file():
        raw = json.loads(SPILL_PATH.read_text(encoding="utf-8"))
        file_base = int(raw.get("base", "0"), 16)
        file_limit = int(raw.get("limit", "0"), 16)
        if file_base != SPILL_BASE or file_limit != SPILL_LIMIT:
            raise AssertionError(
                "spec/mirror_spill.json does not match the spill range in spec/encoding.json"
            )
    spills = list(_load_spill().values())
    if spills != list(range(SPILL_BASE, SPILL_BASE + len(spills))):
        raise AssertionError(
            f"spill pool is not an append-only prefix of U+{SPILL_BASE:04X}"
        )
    if any(cp > SPILL_LIMIT for cp in spills):
        raise AssertionError("spill assignment is past the spill pool")
    if dedicated_joiner_ok() is False:
        raise AssertionError("joiner is outside the letter block or inside the spill pool")


def dedicated_joiner_ok() -> bool:
    """The joiner stays in the letter block and out of the spill pool."""
    from .johab import dedicated_joiner_cp

    joiner = dedicated_joiner_cp()
    if joiner != joiner_cp():
        return False
    if SPILL_BASE <= joiner <= SPILL_LIMIT:
        return False
    letter = next((lo, hi) for name, lo, hi in reserved_spans() if name == "letters")
    return letter[0] <= joiner <= letter[1]


assert_shipped_mirrors()
