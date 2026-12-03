"""Semanophores shipped since edition 1.

Edition 1 is the first published list: the active rows in
``data/semanophores/all.json`` at that cut. After edition 1 the ledger only
grows. A radical leaves the input method by becoming ``retired``; the font
keeps drawing it. ``superseded_by`` draws the replacement's outline under
the old mirror.
"""

from __future__ import annotations

import json
from pathlib import Path

from .semanophores import load_classified_inventory
from .wrap_encode import MissingMirror, mirror_cp

REPO = Path(__file__).resolve().parents[1]
LEDGER_PATH = REPO / "spec" / "semanophore_ledger.json"


def _empty() -> dict:
    return {
        "edition": 1,
        "note": (
            "Edition 1 is the first published list. After this edition the "
            "ledger only grows. Mirrors, slots, and thicknesses never change. "
            "Status and superseded_by may. A row is never removed. Adding a "
            "radical appends one slot and one thickness."
        ),
        "radicals": {},
    }


def load_ledger(path: Path | None = None) -> dict:
    path = path or LEDGER_PATH
    if not path.is_file():
        return _empty()
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("radicals", {})
    return data


def radical_set(path: Path | None = None) -> set[str]:
    return set(load_ledger(path).get("radicals") or {})


def ledger_row(char: str, path: Path | None = None) -> dict | None:
    row = (load_ledger(path).get("radicals") or {}).get(char)
    return row if isinstance(row, dict) else None


def replacement_atom(char: str, path: Path | None = None) -> str | None:
    """Outline to draw when this radical was superseded."""
    row = ledger_row(char, path)
    if not row:
        return None
    other = row.get("superseded_by")
    if isinstance(other, str) and len(other) == 1 and other != char:
        return other
    return None


def _mirror_field(char: str) -> str:
    m = mirror_cp(ord(char))
    if m is None:
        raise MissingMirror(f"no display mirror for {char!r} (U+{ord(char):04X})")
    return f"U+{m:04X}"


# Historical files used slot names the published ladder does not offer.
# The current font draws those radicals in the nearest published slot.
_UNPUBLISHED_SLOT = {
    "s-left-parentheses": "s-left",
    "s-cup": "s-bottom",
}


def _live_thickness(slot: str) -> str | None:
    """A thickness this slot already draws, so a retired radical can join it."""
    from collections import Counter

    counts: Counter[str] = Counter()
    for group in load_classified_inventory()["slots"]:
        if group["slot"] != slot:
            continue
        for rec in group.get("records") or []:
            th = rec.get("thickness")
            if isinstance(th, str):
                counts[th] += 1
    for th in ("medium", "thin", "thick"):
        if counts[th]:
            return th
    return None


def _place_row(row: dict) -> dict:
    """Give a radical a slot and thickness the current font can draw."""
    from .wrap_encode import PUBLISHED_LADDER

    out = dict(row)
    slot = out.get("slot")
    if slot not in PUBLISHED_LADDER:
        slot = _UNPUBLISHED_SLOT.get(slot, "s-left")
        out["slot"] = slot
    if not isinstance(out.get("thickness"), str):
        live = _live_thickness(slot)
        if live:
            out["thickness"] = live
    return out


def _active_rows() -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for slot in load_classified_inventory()["slots"]:
        wrap = slot["slot"]
        for rec in slot.get("records") or []:
            ch = rec["char"]
            rows[ch] = {
                "mirror": _mirror_field(ch),
                "slot": wrap,
                "thickness": rec.get("thickness"),
                "status": "active",
            }
    return rows


def sync_ledger(existing: dict | None = None) -> dict:
    """Merge the current inventory into the ledger.

    Raises if a mirror would change or a row would disappear.
    """
    old = existing if existing is not None else load_ledger()
    old_rows = dict(old.get("radicals") or {})
    active = _active_rows()
    merged: dict[str, dict] = {}
    for ch, prev in old_rows.items():
        merged[ch] = dict(prev)
    for ch, row in active.items():
        prev = merged.get(ch)
        if prev is not None and prev.get("mirror") != row["mirror"]:
            raise ValueError(
                f"mirror for {ch!r} changed from {prev.get('mirror')} to {row['mirror']}"
            )
        if prev is not None and prev.get("slot") != row["slot"]:
            raise ValueError(
                f"slot for {ch!r} changed from {prev.get('slot')} to {row['slot']}"
            )
        if prev is not None and prev.get("thickness") != row.get("thickness"):
            raise ValueError(
                f"thickness for {ch!r} changed from {prev.get('thickness')} "
                f"to {row.get('thickness')}"
            )
        kept = {}
        if prev and prev.get("superseded_by"):
            kept["superseded_by"] = prev["superseded_by"]
        merged[ch] = _place_row({**row, **kept})
    for ch, row in list(merged.items()):
        if ch not in active and row.get("status") != "retired":
            row["status"] = "retired"
        if ch not in active:
            # Retirement flips status. It does not rewrite the slot or thickness.
            merged[ch] = row
    missing = [ch for ch in old_rows if ch not in merged]
    if missing:
        raise ValueError(f"ledger rows removed: {''.join(missing)}")
    return {
        "edition": old.get("edition") or _empty()["edition"],
        "note": _empty()["note"],
        "radicals": merged,
    }


def assert_superset(base: dict, new: dict) -> None:
    """``new`` keeps every radical and mirror from ``base``."""
    old_rows = base.get("radicals") or {}
    new_rows = new.get("radicals") or {}
    for ch, prev in old_rows.items():
        row = new_rows.get(ch)
        if row is None:
            raise AssertionError(f"ledger dropped {ch!r}")
        if row.get("mirror") != prev.get("mirror"):
            raise AssertionError(
                f"mirror for {ch!r} changed from {prev.get('mirror')} to {row.get('mirror')}"
            )
        if row.get("slot") != prev.get("slot"):
            raise AssertionError(
                f"slot for {ch!r} changed from {prev.get('slot')} to {row.get('slot')}"
            )
        if row.get("thickness") != prev.get("thickness"):
            raise AssertionError(
                f"thickness for {ch!r} changed from {prev.get('thickness')} "
                f"to {row.get('thickness')}"
            )


def write_ledger(data: dict, path: Path | None = None) -> Path:
    path = path or LEDGER_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    # Stable key order: codepoint.
    radicals = data.get("radicals") or {}
    ordered = {
        ch: radicals[ch]
        for ch in sorted(radicals, key=lambda c: ord(c) if len(c) == 1 else 0)
    }
    out = {
        "edition": data.get("edition") or _empty()["edition"],
        "note": data.get("note") or _empty()["note"],
        "radicals": ordered,
    }
    path.write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path


