"""Validate and normalize data/semanophores/all.json."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any, Iterator

from .encoding import ladder

REPO = Path(__file__).resolve().parents[1]
ALL_JSON = REPO / "data" / "semanophores" / "all.json"

# Kangxi Radicals block U+2F00..U+2FDF — host fonts often lack cmap.
KANGXI_LO, KANGXI_HI = 0x2F00, 0x2FDF

# Published x-ladder, then names the ladder does not offer. A new family
# belongs at the end of spec/encoding.json, not between these.
_UNPUBLISHED_SLOTS = ["s-cup", "s-left-parentheses"]
SLOT_ORDER = list(ladder()) + [s for s in _UNPUBLISHED_SLOTS if s not in ladder()]

# Preferred thickness key order; any other class keys follow in file order.
THICKNESS_ORDER = ("thin", "medium", "thick")


def _suggest_nfkc(ch: str) -> str | None:
    n = unicodedata.normalize("NFKC", ch)
    return n if n != ch else None


def _strip_one(r: Any) -> str | None:
    if not isinstance(r, str):
        return None
    ch = r.strip()
    return ch if len(ch) == 1 else None


def _class_keys(groups: dict) -> list[str]:
    return [k for k in THICKNESS_ORDER if k in groups] + [
        k for k in groups if k not in THICKNESS_ORDER
    ]


def iter_slot_radicals(
    slot_value: Any,
) -> Iterator[tuple[str | None, str | None, Any]]:
    """Yield (thickness, char, raw) for a slot value.

    thickness is None for a plain radical list. char is None when raw is invalid.
    """
    if isinstance(slot_value, list):
        for r in slot_value:
            yield None, _strip_one(r), r
        return
    if isinstance(slot_value, dict):
        for thickness in _class_keys(slot_value):
            arr = slot_value.get(thickness)
            if not isinstance(arr, list):
                yield thickness, None, arr
                continue
            for r in arr:
                yield thickness, _strip_one(r), r
        return
    yield None, None, slot_value


def flatten_slot_radicals(slot_value: Any) -> list[str]:
    """Ordered unique radicals from a list or class object (first wins)."""
    seen: list[str] = []
    for _thickness, ch, _raw in iter_slot_radicals(slot_value):
        if ch is not None and ch not in seen:
            seen.append(ch)
    return seen


def slot_by_class(slot_value: Any) -> dict[str, list[str]] | None:
    """Return thickness → radicals, or None when the slot is a plain list."""
    if not isinstance(slot_value, dict):
        return None
    out: dict[str, list[str]] = {}
    for thickness in _class_keys(slot_value):
        arr = slot_value.get(thickness)
        if not isinstance(arr, list):
            out[thickness] = []
            continue
        seen: list[str] = []
        for r in arr:
            ch = _strip_one(r)
            if ch is not None and ch not in seen:
                seen.append(ch)
        out[thickness] = seen
    return out


def load_classified_inventory(path: Path | None = None) -> dict[str, Any]:
    """Load all.json as ordered slots, radicals per slot, unclassified, and pair set.

    Slot values may be a radical list or a thin/medium/thick object. In-slot
    duplicates are dropped (first wins). Cross-slot duplicates are kept
    (README: never eliminate duplicates across categories); pair_allowed still
    accepts every listed (char, wrap).
    """
    path = path or ALL_JSON
    data = json.loads(path.read_text(encoding="utf-8"))
    classified = data.get("classified") or {}
    slots: list[dict[str, Any]] = []
    radicals_by_slot: dict[str, list[str]] = {}
    pair_set: set[tuple[str, str]] = set()
    char_to_slots: dict[str, list[str]] = {}
    thickness_of: dict[tuple[str, str], str | None] = {}

    # Preserve IDC file order, then slots within each IDC in SLOT_ORDER then remainder.
    for idc, groups in classified.items():
        if not isinstance(groups, dict):
            continue
        ordered = [s for s in SLOT_ORDER if s in groups] + [
            s for s in groups if s not in SLOT_ORDER
        ]
        for slot in ordered:
            slot_value = groups.get(slot)
            if not isinstance(slot_value, (list, dict)):
                continue
            by_class = slot_by_class(slot_value)
            records: list[dict[str, Any]] = []
            seen: list[str] = []
            for thickness, ch, _raw in iter_slot_radicals(slot_value):
                if ch is None or ch in seen:
                    continue
                seen.append(ch)
                records.append({"char": ch, "thickness": thickness})
                pair_set.add((ch, slot))
                thickness_of[(ch, slot)] = thickness
                char_to_slots.setdefault(ch, [])
                if slot not in char_to_slots[ch]:
                    char_to_slots[ch].append(slot)
            radicals_by_slot[slot] = seen
            slots.append(
                {
                    "idc": idc,
                    "slot": slot,
                    "radicals": list(seen),
                    "records": records,
                    "by_class": by_class,
                }
            )

    unc_raw = data.get("unclassified", [])
    unclassified: list[str] = []
    if isinstance(unc_raw, list):
        for r in unc_raw:
            ch = _strip_one(r)
            if ch is not None and ch not in unclassified:
                unclassified.append(ch)

    return {
        "slots": slots,
        "radicals_by_slot": radicals_by_slot,
        "unclassified": unclassified,
        "pair_set": pair_set,
        "char_to_slots": char_to_slots,
        "thickness_of": thickness_of,
        "path": str(path),
    }


def thickness_for(
    char: str, wrap: str, path: Path | None = None
) -> str | None:
    """Thickness class for (char, wrap), or None if plain-list / unknown.

    A retired radical keeps the thickness recorded in the ledger.
    """
    if not char or not wrap or wrap == "full":
        return None
    inv = load_classified_inventory(path)
    hit = inv["thickness_of"].get((char, wrap))
    if hit:
        return hit
    if path is not None:
        return None
    try:
        from .semanophore_ledger import ledger_row
    except Exception:
        return None
    row = ledger_row(char)
    if row and row.get("slot") == wrap:
        th = row.get("thickness")
        return th if isinstance(th, str) else None
    return None


def pair_allowed(char: str, wrap: str, path: Path | None = None) -> bool:
    """True when (char, wrap) appears under classified in all.json."""
    if not char or not wrap or wrap == "full":
        return False
    inv = load_classified_inventory(path)
    return (char, wrap) in inv["pair_set"]


def default_slot_for(char: str, path: Path | None = None) -> str | None:
    """First classified slot for char (SLOT_ORDER), or None if unclassified / unknown."""
    if not char:
        return None
    inv = load_classified_inventory(path)
    slots = inv["char_to_slots"].get(char) or []
    return slots[0] if slots else None


def _check_radical(
    problems: list[str],
    *,
    loc: str,
    i: int,
    r: Any,
    seen: set[str],
    classified_locs: dict[str, list[str]],
    host_cmaps: list[set[int]],
) -> None:
    if not isinstance(r, str) or not r.strip():
        problems.append(f"{loc}[{i}]: empty or non-string")
        return
    ch = r.strip()
    if len(ch) != 1:
        problems.append(f"{loc}[{i}]: not a single codepoint {ch!r}")
        return
    if ch in seen:
        problems.append(f"{loc}: in-slot duplicate {ch!r}")
    seen.add(ch)
    classified_locs.setdefault(ch, []).append(loc)
    cp = ord(ch)
    nfkc = unicodedata.normalize("NFKC", ch)
    if nfkc != ch:
        problems.append(
            f"nfkc-unstable {loc}: {ch!r} (U+{cp:04X}) normalizes to {nfkc!r}"
        )
    if KANGXI_LO <= cp <= KANGXI_HI:
        alt = _suggest_nfkc(ch)
        problems.append(
            f"{loc}: Kangxi-block U+{cp:04X} {ch!r}"
            + (f" → suggest {alt!r}" if alt else "")
        )
    for ci, cmap in enumerate(host_cmaps or []):
        if cp not in cmap:
            problems.append(f"{loc}: U+{cp:04X} {ch!r} missing from host[{ci}]")


def check_semanophores(
    path: Path | None = None,
    *,
    host_fonts: list[Path] | None = None,
) -> list[str]:
    """Return a list of problem strings (empty = ok). Does not rewrite the file."""
    path = path or ALL_JSON
    problems: list[str] = []
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        problems.append(f"JSON parse error at line {e.lineno} col {e.colno}: {e.msg}")
        return problems

    if "classified" not in data:
        problems.append("missing top-level 'classified'")
        return problems

    host_cmaps: list[set[int]] = []
    if host_fonts:
        try:
            from fontTools.ttLib import TTFont
        except ImportError:
            host_fonts = None
        if host_fonts:
            for fp in host_fonts:
                if fp.exists():
                    cmap = TTFont(str(fp)).getBestCmap() or {}
                    host_cmaps.append(set(cmap.keys()))

    # char → list of "idc/slot" locations (classified); class is not a new slot.
    classified_locs: dict[str, list[str]] = {}
    for idc, groups in data["classified"].items():
        if not isinstance(groups, dict):
            problems.append(f"{idc}: expected object of slots")
            continue
        for slot, slot_value in groups.items():
            base_loc = f"{idc}/{slot}"
            if isinstance(slot_value, list):
                seen: set[str] = set()
                for i, r in enumerate(slot_value):
                    _check_radical(
                        problems,
                        loc=base_loc,
                        i=i,
                        r=r,
                        seen=seen,
                        classified_locs=classified_locs,
                        host_cmaps=host_cmaps,
                    )
                continue
            if isinstance(slot_value, dict):
                seen_slot: set[str] = set()
                for thickness in _class_keys(slot_value):
                    arr = slot_value.get(thickness)
                    loc = f"{base_loc}/{thickness}"
                    if not isinstance(arr, list):
                        problems.append(f"{loc}: expected array")
                        continue
                    for i, r in enumerate(arr):
                        _check_radical(
                            problems,
                            loc=loc,
                            i=i,
                            r=r,
                            seen=seen_slot,
                            classified_locs=classified_locs,
                            host_cmaps=host_cmaps,
                        )
                continue
            problems.append(f"{base_loc}: expected array or class object")

    for ch, locs in classified_locs.items():
        # Collapse class paths to idc/slot for cross-slot reporting.
        slot_locs = []
        for loc in locs:
            parts = loc.split("/")
            if len(parts) >= 2:
                slot_locs.append(f"{parts[0]}/{parts[1]}")
            else:
                slot_locs.append(loc)
        uniq = list(dict.fromkeys(slot_locs))
        if len(uniq) > 1:
            problems.append(
                f"cross-slot duplicate {ch!r} in {', '.join(uniq)}"
            )

    _check_ladder(problems, data)
    _check_spatial_rules(problems, path)

    unc = data.get("unclassified", [])
    if not isinstance(unc, list):
        problems.append("unclassified: expected array")
    else:
        unc_seen: set[str] = set()
        for i, r in enumerate(unc):
            ch = _strip_one(r)
            if ch is None:
                if isinstance(r, str) and r.strip():
                    problems.append(f"unclassified[{i}]: not a single codepoint {r!r}")
                continue
            if ch in unc_seen:
                problems.append(f"unclassified: duplicate {ch!r}")
            unc_seen.add(ch)
            if ch in classified_locs:
                slot_locs = list(
                    dict.fromkeys(
                        "/".join(loc.split("/")[:2]) for loc in classified_locs[ch]
                    )
                )
                problems.append(
                    f"classified+unclassified overlap {ch!r} "
                    f"(classified: {', '.join(slot_locs)})"
                )
    return problems


def _check_spatial_rules(problems: list[str], path: Path) -> None:
    """An existing radical keeps the slot and thickness recorded in the ledger.

    A radical the ledger does not yet name may be appended. Absence from this
    file is retirement, which the ledger records without moving the row.
    """
    from .semanophore_ledger import load_ledger

    ledger = load_ledger().get("radicals") or {}
    if not ledger:
        return
    inv = load_classified_inventory(path)
    for ch, slots in inv["char_to_slots"].items():
        row = ledger.get(ch)
        if not isinstance(row, dict):
            continue
        dictated = row.get("slot")
        if slots != [dictated]:
            problems.append(
                f"spatial rule changed {ch!r}: ledger slot {dictated}, "
                f"inventory {slots}"
            )
            continue
        thickness = inv["thickness_of"].get((ch, dictated))
        if thickness != row.get("thickness"):
            problems.append(
                f"spatial rule changed {ch!r}: ledger thickness "
                f"{row.get('thickness')}, inventory {thickness}"
            )


def _listed_slots(data: dict) -> list[str]:
    """Slot names in the same order load_classified_inventory emits them."""
    found: list[str] = []
    classified = data.get("classified") or {}
    if not isinstance(classified, dict):
        return found
    for groups in classified.values():
        if not isinstance(groups, dict):
            continue
        ordered = [s for s in SLOT_ORDER if s in groups] + [
            s for s in groups if s not in SLOT_ORDER
        ]
        for slot in ordered:
            if slot not in found:
                found.append(slot)
    return found


def _check_ladder(problems: list[str], data: dict) -> None:
    """The file's slot order may only extend the published ladder at the end."""
    published = list(ladder())
    found = _listed_slots(data)
    if found[: len(published)] != published:
        problems.append(
            "ladder is not an append-only extension of spec/encoding.json: "
            + " ".join(found)
        )


def _normalize_radical_list(radicals: Any) -> list[str]:
    seen: list[str] = []
    if not isinstance(radicals, list):
        return seen
    for r in radicals:
        ch = _strip_one(r)
        if ch is not None and ch not in seen:
            seen.append(ch)
    return seen


def normalize_semanophores(path: Path | None = None) -> dict:
    """Parse (must succeed) and return a cleaned structure (dedupe in-slot, strip).

    Class objects stay as thin/medium/thick objects; they are not flattened.
    """
    path = path or ALL_JSON
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict = {"classified": {}, "unclassified": []}
    for idc, groups in data.get("classified", {}).items():
        out["classified"][idc] = {}
        if not isinstance(groups, dict):
            continue
        for slot, slot_value in groups.items():
            if isinstance(slot_value, dict):
                classed: dict[str, list[str]] = {}
                seen_slot: set[str] = set()
                for thickness in _class_keys(slot_value):
                    cleaned: list[str] = []
                    for ch in _normalize_radical_list(slot_value.get(thickness)):
                        if ch in seen_slot:
                            continue
                        seen_slot.add(ch)
                        cleaned.append(ch)
                    classed[thickness] = cleaned
                out["classified"][idc][slot] = classed
            else:
                out["classified"][idc][slot] = _normalize_radical_list(slot_value)
    for r in data.get("unclassified", []):
        ch = _strip_one(r)
        if ch is not None and ch not in out["unclassified"]:
            out["unclassified"].append(ch)
    return out
