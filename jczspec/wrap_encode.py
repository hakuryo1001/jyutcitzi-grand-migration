"""Semanophore wrap encoding: display mirrors + VS for alternate slots.

Each radical has a default wrap (first slot it appears in, wrapslots order).
Alternate slots append a Variation Selector (U+FE00 = VS1, …).

Display (IME / font) is a block-offset mirror of the kanji. Canonical
(export / search / linear) is the real kanji.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC = REPO / "spec"

# Unicode VS1..VS16
VS_BASE = 0xFE00

# mirror = base + (cp - block_start). Existing bases never move.
# Ext B uses U+100000 (probe: mapped Ext B mirrors resolved to a johab face).
MIRROR_BLOCKS: tuple[tuple[int, int, int, str], ...] = (
    (0x4E00, 0x9FFF, 0xF732B, "unified"),
    (0x3400, 0x4DBF, 0xFC52B, "ext-a"),
    (0x2E80, 0x2EFF, 0xFDEEB, "radicals-sup"),
    (0x2F00, 0x2FDF, 0xFDF6B, "kangxi"),
    (0xF900, 0xFAFF, 0xFE04B, "compat"),
    (0x3000, 0x303F, 0xFE24B, "cjk-symbols"),
    (0x2B820, 0x2CEAF, 0x10B38E, "ext-e"),
    (0x30000, 0x3134F, 0x10CA1E, "ext-g"),
    (0x20000, 0x2A6DF, 0x100000, "ext-b"),
)

assert 0xF732B + (0x4EBB - 0x4E00) == 0xF73E6


def mirror_cp(cp: int) -> int | None:
    for start, end, base, _name in MIRROR_BLOCKS:
        if start <= cp <= end:
            return base + (cp - start)
    return None


def _known_semanophores(wrapslots: dict | None = None) -> set[str]:
    return set(radical_slot_map(wrapslots))


def decode_mirror(ch: str, wrapslots: dict | None = None) -> str | None:
    """Recover the kanji if ``ch`` is a known semanophore's display mirror."""
    if len(ch) != 1:
        return None
    cp = ord(ch)
    for start, end, base, _name in MIRROR_BLOCKS:
        size = end - start
        if base <= cp <= base + size:
            recovered = chr(start + (cp - base))
            if recovered in _known_semanophores(wrapslots):
                return recovered
            return None
    return None


def to_canonical(text: str, wrapslots: dict | None = None) -> str:
    """Replace display mirrors with the real kanji. Leave everything else."""
    out: list[str] = []
    for ch in text:
        rec = decode_mirror(ch, wrapslots)
        out.append(rec if rec is not None else ch)
    return "".join(out)


def to_display(char: str, wrap: str | None = None, wrapslots: dict | None = None) -> str:
    """IME / font form: mirror, plus VS when the slot is not the default."""
    wrapslots = wrapslots or load_wrapslots()
    if wrap is None:
        wrap = default_wrap(char, wrapslots) or "s-left"
    rec = decode_mirror(char, wrapslots)
    base = rec if rec is not None else char
    if len(base) != 1:
        return char
    m = mirror_cp(ord(base))
    body = chr(m) if m is not None else base
    vs = vs_for_wrap(base, wrap, wrapslots)
    return body if vs is None else body + vs

# Stable wrap order for VS assignment when a radical appears in multiple slots.
WRAP_ORDER = [
    "s-left",
    "s-right",
    "s-top",
    "s-bottom",
    "s-surrounding",
    "s-cap",
    "s-cup",
    "s-left-parentheses",
    "s-top-left-cover",
    "s-top-right-cover",
    "s-bottom-left-support",
]


def load_wrapslots() -> dict:
    path = SPEC / "wrapslots.json"
    if not path.exists():
        return {"slots": []}
    return json.loads(path.read_text(encoding="utf-8"))


def radical_slot_map(wrapslots: dict | None = None) -> dict[str, list[str]]:
    """radical → ordered list of wraps it participates in."""
    wrapslots = wrapslots or load_wrapslots()
    by_rad: dict[str, list[str]] = {}
    # Prefer WRAP_ORDER, then any remaining slots in file order.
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
    slots = radical_slot_map(wrapslots).get(char) or []
    return slots[0] if slots else None


def vs_for_wrap(char: str, wrap: str, wrapslots: dict | None = None) -> str | None:
    """Return VS char for (char, wrap), or None if wrap is the default (bare cp)."""
    slots = radical_slot_map(wrapslots).get(char) or []
    if not slots or wrap not in slots:
        return None
    idx = slots.index(wrap)
    if idx == 0:
        return None
    return chr(VS_BASE + (idx - 1))  # VS1 for second slot


def encode_semanophore(char: str, wrap: str | None = None, wrapslots: dict | None = None) -> str:
    """Display form of a wrapped radical (mirror + optional VS)."""
    return to_display(char, wrap, wrapslots)


def all_semanophore_rows(wrapslots: dict | None = None) -> list[dict]:
    """Flat list of {char, cp, wrap, vs, is_default} for the font / RIME."""
    wrapslots = wrapslots or load_wrapslots()
    rows: list[dict] = []
    by_rad = radical_slot_map(wrapslots)
    for char, wraps in sorted(by_rad.items(), key=lambda kv: ord(kv[0])):
        for i, wrap in enumerate(wraps):
            vs = None if i == 0 else chr(VS_BASE + (i - 1))
            rows.append(
                {
                    "char": char,
                    "cp": ord(char),
                    "wrap": wrap,
                    "vs": vs,
                    "vs_cp": ord(vs) if vs else None,
                    "is_default": i == 0,
                }
            )
    return rows


def wrapslots_with_vs(wrapslots: dict | None = None) -> dict:
    """Annotate wrapslots.json payload with per-slot VS index (1-based; 0 = default bare)."""
    wrapslots = wrapslots or load_wrapslots()
    by_rad = radical_slot_map(wrapslots)
    # Global slot → preferred VS index among multi-slot radicals (documentation).
    slot_vs: dict[str, int] = {}
    for wraps in by_rad.values():
        for i, w in enumerate(wraps):
            slot_vs.setdefault(w, i)
    out = dict(wrapslots)
    out["vs_base"] = hex(VS_BASE)
    out["wrap_vs_index"] = {w: slot_vs.get(w, 0) for w in WRAP_ORDER}
    out["note_vs"] = (
        "Per radical: first wrap in WRAP_ORDER is bare codepoint; "
        "later wraps append VS1, VS2, … (U+FE00+). RIME lists every (radical, wrap)."
    )
    return out
