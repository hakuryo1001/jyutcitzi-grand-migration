#!/usr/bin/env python3
"""Canonicalise old mapping.txt and allocate SPUA-B seats."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]  # new-jyutcitzi-code/
REPO = PKG.parent
OLD_MAP = REPO / "old-code/jyutcitzi-code/font/fonts/mapping.txt"
OUT_JSON = PKG / "maps/glyph-id.json"
OUT_TSV = PKG / "maps/old-to-new.tsv"
OUT_CONFLICTS = PKG / "maps/conflicts.json"

NEW_BASE = 0x100000
TONE_CHARS = set("¯´`⁼˝ﾞ'\"")

# Prefer BMP seat when the same name appears twice.
PREFERRED_OLD = {
    "止`": 0xE008,
}


# Standalone letter forms use a trailing tick (比`, 乍`) — not a tone mark.
# Tone marks only attach to multi-letter (or multi-unit) syllable names.
STANDALONE_TICK = "`"


def split_tone(name: str) -> tuple[str, str, bool]:
    """Return (letters, tone, is_standalone)."""
    if not name:
        return name, "", False
    if name.endswith(STANDALONE_TICK) and name.count(STANDALONE_TICK) == 1:
        body = name[:-1]
        # Single graphical unit + tick → standalone atom (比`, ng`, 乍`).
        if len(body) <= 2 and not any(ch in body for ch in TONE_CHARS - {STANDALONE_TICK}):
            return body, "", True
    if name[-1] in TONE_CHARS:
        return name[:-1], name[-1], False
    return name, "", False


def load_rows(path: Path) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            hex_str, name = line.split(" ", 1)
            name = name.replace("oe", "居")
            rows.append((int(hex_str, 16), name))
    return rows


def canonicalise(rows: list[tuple[int, str]]) -> tuple[dict, dict]:
    """Return glyph_id inventory and conflict report."""
    by_name: dict[str, list[int]] = defaultdict(list)
    by_cp: dict[int, list[str]] = defaultdict(list)
    for cp, name in rows:
        by_name[name].append(cp)
        by_cp[cp].append(name)

    conflicts = {
        "duplicate_names": {},
        "duplicate_codepoints": {},
        "notes": [
            "0xe015 claimed by both ng_m and 乍` in the old map",
            "0xf828 lists many zhw/chw names due to hex_val vs hex_val_extend bug",
            "Identity is glyph_id (name); old_cp is best-effort",
        ],
    }

    inventory: dict[str, dict] = {}
    for name, cps in by_name.items():
        uniq = sorted(set(cps))
        if len(uniq) > 1:
            conflicts["duplicate_names"][name] = [hex(c) for c in uniq]
        if name in PREFERRED_OLD and PREFERRED_OLD[name] in uniq:
            old_cp = PREFERRED_OLD[name]
        else:
            # Prefer BMP PUA when available, else lowest codepoint.
            bmp = [c for c in uniq if 0xE000 <= c <= 0xF8FF]
            old_cp = min(bmp) if bmp else min(uniq)

        letters, tone, standalone = split_tone(name)
        # Special: ng_m is not a toneful syllable name.
        if name == "ng_m":
            letters, tone, standalone = "ng_m", "", False

        inventory[name] = {
            "glyph_id": name,
            "old_cp": old_cp,
            "old_cp_hex": hex(old_cp),
            "all_old_cps": [hex(c) for c in uniq],
            "letters": letters,
            "tone": tone,
            "standalone": standalone,
            "old_cp_ambiguous": len(by_cp[old_cp]) > 1,
        }

    for cp, names in by_cp.items():
        uniq_names = sorted(set(names))
        if len(uniq_names) > 1:
            conflicts["duplicate_codepoints"][hex(cp)] = uniq_names

    return inventory, conflicts


def allocate(inventory: dict[str, dict], base: int = NEW_BASE) -> dict[str, dict]:
    """Assign packed SPUA-B seats. Order: untoned first, then toned, then specials."""

    def sort_key(item: tuple[str, dict]) -> tuple:
        name, info = item
        tone = info["tone"]
        letters = info["letters"]
        standalone = info.get("standalone", False)
        # 0: untoned syllables, 1: standalone atoms, 2: toned, 3: specials
        if letters in ("ng_m",) or name.startswith("々"):
            tier = 3
        elif tone:
            tier = 2
        elif standalone:
            tier = 1
        else:
            tier = 0
        return (tier, letters, tone, name)

    next_cp = base
    for name, info in sorted(inventory.items(), key=sort_key):
        info["new_cp"] = next_cp
        info["new_cp_hex"] = hex(next_cp)
        next_cp += 1
    return inventory


def write_outputs(inventory: dict, conflicts: dict) -> None:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "base": hex(NEW_BASE),
                "count": len(inventory),
                "glyphs": inventory,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    # TSV: one row per glyph_id. For ambiguous old_cp, still emit the preferred pair;
    # also emit alternate old_cps pointing at the same new_cp when unambiguous names shared a seat.
    seen_old: dict[int, str] = {}
    lines = ["# old_cp\tnew_cp\tglyph_id\n"]
    for name, info in sorted(inventory.items(), key=lambda x: x[1]["new_cp"]):
        old_cp = info["old_cp"]
        new_cp = info["new_cp"]
        # Skip writing colliding old seats more than once as primary — first glyph_id wins for that old_cp.
        if old_cp in seen_old:
            lines.append(
                f"# CONFLICT skip duplicate old {hex(old_cp)} for {name}; kept {seen_old[old_cp]}\n"
            )
            continue
        seen_old[old_cp] = name
        lines.append(f"{hex(old_cp)}\t{hex(new_cp)}\t{name}\n")

    with OUT_TSV.open("w", encoding="utf-8") as f:
        f.writelines(lines)

    with OUT_CONFLICTS.open("w", encoding="utf-8") as f:
        json.dump(conflicts, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(inventory)} glyphs → {OUT_JSON}")
    print(f"Wrote TSV → {OUT_TSV}")
    print(f"Conflicts → {OUT_CONFLICTS}")
    print(
        f"new range {hex(NEW_BASE)} .. {hex(NEW_BASE + len(inventory) - 1)}"
    )


def main() -> None:
    rows = load_rows(OLD_MAP)
    inventory, conflicts = canonicalise(rows)
    inventory = allocate(inventory)
    write_outputs(inventory, conflicts)


if __name__ == "__main__":
    main()
