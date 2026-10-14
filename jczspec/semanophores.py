"""Validate and normalize data/semanophores/all.json."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
ALL_JSON = REPO / "data" / "semanophores" / "all.json"

# Kangxi Radicals block U+2F00..U+2FDF — host fonts often lack cmap.
KANGXI_LO, KANGXI_HI = 0x2F00, 0x2FDF

# Stable slot order (matches wrap_encode.WRAP_ORDER / all.json keys).
SLOT_ORDER = [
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


def _suggest_nfkc(ch: str) -> str | None:
    n = unicodedata.normalize("NFKC", ch)
    return n if n != ch else None


def _strip_one(r: Any) -> str | None:
    if not isinstance(r, str):
        return None
    ch = r.strip()
    return ch if len(ch) == 1 else None


def load_classified_inventory(path: Path | None = None) -> dict[str, Any]:
    """Load all.json as ordered slots, radicals per slot, unclassified, and pair set.

    In-slot duplicates are dropped (first wins). Cross-slot duplicates are kept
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

    # Preserve IDC file order, then slots within each IDC in SLOT_ORDER then remainder.
    for idc, groups in classified.items():
        if not isinstance(groups, dict):
            continue
        ordered = [s for s in SLOT_ORDER if s in groups] + [
            s for s in groups if s not in SLOT_ORDER
        ]
        for slot in ordered:
            radicals = groups.get(slot) or []
            if not isinstance(radicals, list):
                continue
            seen: list[str] = []
            for r in radicals:
                ch = _strip_one(r)
                if ch is None or ch in seen:
                    continue
                seen.append(ch)
                pair_set.add((ch, slot))
                char_to_slots.setdefault(ch, [])
                if slot not in char_to_slots[ch]:
                    char_to_slots[ch].append(slot)
            radicals_by_slot[slot] = seen
            slots.append({"idc": idc, "slot": slot, "radicals": list(seen)})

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
        "path": str(path),
    }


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

    # char → list of "idc/slot" locations (classified)
    classified_locs: dict[str, list[str]] = {}
    for idc, groups in data["classified"].items():
        if not isinstance(groups, dict):
            problems.append(f"{idc}: expected object of slots")
            continue
        for slot, radicals in groups.items():
            if not isinstance(radicals, list):
                problems.append(f"{idc}/{slot}: expected array")
                continue
            seen: set[str] = set()
            for i, r in enumerate(radicals):
                if not isinstance(r, str) or not r.strip():
                    problems.append(f"{idc}/{slot}[{i}]: empty or non-string")
                    continue
                ch = r.strip()
                if len(ch) != 1:
                    problems.append(f"{idc}/{slot}[{i}]: not a single codepoint {ch!r}")
                    continue
                if ch in seen:
                    problems.append(f"{idc}/{slot}: in-slot duplicate {ch!r}")
                seen.add(ch)
                classified_locs.setdefault(ch, []).append(f"{idc}/{slot}")
                cp = ord(ch)
                if KANGXI_LO <= cp <= KANGXI_HI:
                    alt = _suggest_nfkc(ch)
                    problems.append(
                        f"{idc}/{slot}: Kangxi-block U+{cp:04X} {ch!r}"
                        + (f" → suggest {alt!r}" if alt else "")
                    )
                for ci, cmap in enumerate(host_cmaps or []):
                    if cp not in cmap:
                        problems.append(
                            f"{idc}/{slot}: U+{cp:04X} {ch!r} missing from host[{ci}]"
                        )

    for ch, locs in classified_locs.items():
        uniq = list(dict.fromkeys(locs))
        if len(uniq) > 1:
            problems.append(
                f"cross-slot duplicate {ch!r} in {', '.join(uniq)}"
            )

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
                problems.append(
                    f"classified+unclassified overlap {ch!r} "
                    f"(classified: {', '.join(dict.fromkeys(classified_locs[ch]))})"
                )
    return problems


def normalize_semanophores(path: Path | None = None) -> dict:
    """Parse (must succeed) and return a cleaned structure (dedupe in-slot, strip)."""
    path = path or ALL_JSON
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict = {"classified": {}, "unclassified": []}
    for idc, groups in data.get("classified", {}).items():
        out["classified"][idc] = {}
        for slot, radicals in groups.items():
            seen: list[str] = []
            for r in radicals:
                ch = _strip_one(r)
                if ch is not None and ch not in seen:
                    seen.append(ch)
            out["classified"][idc][slot] = seen
    for r in data.get("unclassified", []):
        ch = _strip_one(r)
        if ch is not None and ch not in out["unclassified"]:
            out["unclassified"].append(ch)
    return out
