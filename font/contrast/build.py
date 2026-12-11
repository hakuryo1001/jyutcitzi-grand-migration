#!/usr/bin/env python3
"""Compile the old-edition specimen and check it against shipping Sans.

Phonetics and seats are the shipping repertoire. The radicals are the first
menu page of each of the first four wrap families (ten candidates, the page
size in rime/default.custom.yaml):

  x     s-left    unchanged
  xx    s-right   same side, the other thickness
  xxx   s-top     moved to the bottom, thickness kept
  xxxx  s-bottom  missing, and so is every radical past those pages

The two thin radicals on the xx page become medium. The medium ones become
thin. A thin radical cannot get narrower.

The specimen is not a shipping face. It is written under font/dist/contrast/
and is not registered by the macOS installer. Shipping compiles keep reading
data/semanophores/all.json; this script points one compile at
font/contrast/old_inventory.json, which it rewrites from the rule above.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import NamedTuple

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

OLD_INVENTORY = PKG / "contrast" / "old_inventory.json"
ALL_JSON = REPO / "data" / "semanophores" / "all.json"
FULL = PKG / "engine" / "full.json"
OUT = PKG / "dist" / "contrast" / "JyutcitziJohabOld-Regular.ttf"
SANS = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf"
CONTRAST_JSON = PKG / "samples" / "contrast.json"
FAMILY = "Jyutcitzi Johab Old Specimen"
BASE = "source-han-sans-regular"
SYLLABLE = "baa"
OTHER = "zou"

# rime/default.custom.yaml "menu/page_size". N x's select wrap family N.
PAGE = 10
PAGE_SLOTS = ("s-left", "s-right", "s-top", "s-bottom")
SIZE = {"thin": 1, "medium": 2, "thick": 3}
BAND = {
    "s-left": "left",
    "s-right": "right",
    "s-top": "top",
    "s-bottom": "bottom",
}
# The other thickness on the xx page. Thin grows; medium and thick shrink.
OTHER_THICKNESS = {"thin": "medium", "medium": "thin", "thick": "medium"}
# These four must stay the page exemplars. A reorder of all.json fails here.
PINS = {
    "s-left": ("亻", "thin"),
    "s-right": ("乚", "medium"),
    "s-top": ("冖", "thin"),
    "s-bottom": ("一", "thin"),
}
LABELS = {
    "亻": "x, first page",
    "乚": "xx, first page",
    "冖": "xxx, first page",
    "一": "xxxx, first page",
}
EXEMPLARS = tuple(LABELS)


class Member(NamedTuple):
    char: str
    live_slot: str
    live_thickness: str
    old_slot: str | None
    old_thickness: str | None
    kind: str  # same, wider, thinner, moved, missing


def placement(inv: dict, char: str) -> dict | None:
    slots = inv["char_to_slots"].get(char) or []
    if not slots:
        return None
    slot = slots[0]
    return {"slot": slot, "thickness": inv["thickness_of"].get((char, slot))}


def place_text(row: dict | None) -> str | None:
    if row is None:
        return None
    if row["thickness"]:
        return f"{row['slot']}, {row['thickness']}"
    return row["slot"]


def fail(message: str) -> None:
    raise SystemExit(message)


def page_of(live: dict, slot: str) -> list[tuple[str, str]]:
    chars = live["radicals_by_slot"].get(slot) or []
    if len(chars) < PAGE:
        fail(f"{slot} lists {len(chars)} radicals; a menu page is {PAGE}")
    page = []
    for char in chars[:PAGE]:
        thickness = live["thickness_of"].get((char, slot))
        if thickness not in SIZE:
            fail(f"{char} on the {slot} page has thickness {thickness!r}")
        page.append((char, thickness))
    return page


def plan_edition(live: dict) -> list[Member]:
    """First page of x, xx, xxx, and xxxx, in menu order."""
    pages = {slot: page_of(live, slot) for slot in PAGE_SLOTS}
    for slot, (char, thickness) in PINS.items():
        page = pages[slot]
        if slot == "s-right":
            mediums = [pair for pair in page if pair[1] == "medium"]
            got = mediums[0] if mediums else None
        else:
            got = page[0]
        if got != (char, thickness):
            shown = f"{got[0]} {got[1]}" if got else "nothing"
            fail(
                f"the {slot} page exemplar is {shown}; "
                f"expected {char} {thickness}"
            )

    members: list[Member] = []
    for char, thickness in pages["s-left"]:
        members.append(Member(char, "s-left", thickness, "s-left", thickness, "same"))
    for char, thickness in pages["s-right"]:
        old_thickness = OTHER_THICKNESS[thickness]
        kind = "wider" if SIZE[old_thickness] > SIZE[thickness] else "thinner"
        members.append(
            Member(char, "s-right", thickness, "s-right", old_thickness, kind)
        )
    for char, thickness in pages["s-top"]:
        members.append(
            Member(char, "s-top", thickness, "s-bottom", thickness, "moved")
        )
    for char, thickness in pages["s-bottom"]:
        members.append(Member(char, "s-bottom", thickness, None, None, "missing"))
    return members


def write_inventory(members: list[Member]) -> None:
    from jczspec.ids import WRAP_IDC

    tree: dict[str, dict[str, dict[str, list[str]]]] = {}
    for member in members:
        if member.old_slot is None or member.old_thickness is None:
            continue
        idc = WRAP_IDC[member.old_slot]
        slot = tree.setdefault(idc, {}).setdefault(member.old_slot, {})
        slot.setdefault(member.old_thickness, []).append(member.char)
    classified: dict[str, dict] = {}
    for idc in ("⿰", "⿱"):
        if idc not in tree:
            continue
        classified[idc] = {}
        slot_order = ("s-left", "s-right") if idc == "⿰" else ("s-top", "s-bottom")
        for slot in slot_order:
            groups = tree[idc].get(slot)
            if not groups:
                continue
            classified[idc][slot] = {
                thickness: groups[thickness]
                for thickness in ("thin", "medium", "thick")
                if groups.get(thickness)
            }
    payload = {
        "note": (
            "Generated by font/contrast/build.py from the first menu page of "
            "x, xx, xxx, and xxxx. Do not edit by hand."
        ),
        "classified": classified,
    }
    OLD_INVENTORY.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def require_edition(live: dict, old: dict, members: list[Member]) -> None:
    expected = {member.char for member in members if member.old_slot}
    found: set[str] = set()
    for chars in old["radicals_by_slot"].values():
        found.update(chars)
    if found != expected:
        extra = "".join(sorted(found - expected))
        missing = "".join(sorted(expected - found))
        fail(f"old inventory drifted (extra {extra!r}, missing {missing!r})")
    for member in members:
        live_row = placement(live, member.char)
        want_live = {"slot": member.live_slot, "thickness": member.live_thickness}
        if live_row != want_live:
            fail(
                f"{member.char} is {place_text(live_row)} in all.json; "
                f"expected {place_text(want_live)}"
            )
        old_row = placement(old, member.char)
        if member.old_slot is None:
            if old_row is not None:
                fail(f"{member.char} is in the old inventory; the specimen must lack it")
            continue
        want_old = {"slot": member.old_slot, "thickness": member.old_thickness}
        if old_row != want_old:
            fail(
                f"{member.char} is {place_text(old_row)} in the old inventory; "
                f"expected {place_text(want_old)}"
            )


def manifest_for(members: list[Member]) -> dict:
    """Shipping Sans phonetics and seats, with the page radicals above."""
    full = json.loads(FULL.read_text(encoding="utf-8"))
    bases = full.get("bases") or {}
    if BASE not in bases:
        fail(f"{BASE} is not in {FULL}")
    rows = []
    for member in members:
        if member.old_slot is None:
            continue
        rows.append(
            {"char": member.char, "cp": ord(member.char), "wrap": member.old_slot}
        )
    return {
        "description": (
            "old-edition specimen: full phonetics, first menu page of "
            "x, xx, and xxx"
        ),
        "base": BASE,
        "consonants": full["consonants"],
        "finals": full["finals"],
        "unary_mark": full.get("unary_mark"),
        "semanophores": rows,
        "templates": full.get("templates"),
        "wrap_classes": ["full", "s-left", "s-right", "s-bottom"],
        "rules_level": full.get("rules_level") or "L0",
        "bases": {BASE: bases[BASE]},
    }


def compile_specimen(man: dict) -> dict:
    from build.compile_real import compile_real
    from build.inventory_path import use_inventory

    cfg = man["bases"][BASE]
    src = REPO / cfg["letter_source"]
    chars = REPO / cfg["chars_dir"] if cfg.get("chars_dir") else None
    special = REPO / cfg["special_dir"] if cfg.get("special_dir") else None
    fb = REPO / cfg["fallback_font"] if cfg.get("fallback_font") else None
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with use_inventory(OLD_INVENTORY):
        _path, report = compile_real(
            man,
            src,
            OUT,
            FAMILY,
            chars_dir=chars if chars and chars.exists() else None,
            special_dir=special if special and special.exists() else None,
            fallback_font=fb if fb and fb.exists() else None,
            base_id=BASE,
        )
    return report


def cell_of(report_path: Path) -> tuple[float, float, float, float]:
    from tests.shaping.test_geometry import cell_frame_from_report

    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))
    else:
        report = {}
    return cell_frame_from_report(report)


def sem_ink(font: Path, text: str):
    from tests.shaping.test_geometry import absolute_ink, shape_run

    glyphs, _script = shape_run(font, text)
    sems = [g for g in glyphs if g.name.startswith("jcz.s.")]
    if len(sems) != 1:
        names = ", ".join(g.name for g in glyphs) or "(empty)"
        fail(f"{font.name} shaped {text!r} to {len(sems)} radical glyphs: {names}")
    ink = absolute_ink(sems[0])
    if ink is None:
        fail(f"{font.name} radical glyph {sems[0].name} has no ink")
    return ink, glyphs


def band(ink: tuple[float, float, float, float], cell: tuple[float, float, float, float]) -> str:
    x0, y0, x1, y1 = ink
    cx0, cy0, cx1, cy1 = cell
    width = x1 - x0
    height = y1 - y0
    cell_w = cx1 - cx0
    cell_h = cy1 - cy0
    mid_x = (cx0 + cx1) / 2
    mid_y = (cy0 + cy1) / 2
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    if height > 0.55 * cell_h and width < 0.7 * cell_w:
        return "left" if cx < mid_x else "right"
    if width > 0.55 * cell_w and height < 0.7 * cell_h:
        return "bottom" if cy < mid_y else "top"
    return "other"


def width_of(ink: tuple[float, float, float, float]) -> float:
    return ink[2] - ink[0]


def check_member(font_old: Path, font_live: Path, cell_old, cell_live, member: Member, text: str) -> tuple[str, str]:
    old_ink, _old_glyphs = sem_ink(font_old, text)
    live_ink, _live_glyphs = sem_ink(font_live, text)
    old_band = band(old_ink, cell_old)
    live_band = band(live_ink, cell_live)
    want_live = BAND[member.live_slot]
    want_old = BAND[member.old_slot or member.live_slot]
    if member.kind == "moved":
        want_old = "bottom"
    if old_band != want_old or live_band != want_live:
        fail(
            f"{member.char} bands are old {old_band}, live {live_band}; "
            f"expected old {want_old}, live {want_live}"
        )
    if member.kind == "moved":
        return old_band, live_band
    old_w = width_of(old_ink)
    live_w = width_of(live_ink)
    if member.kind == "same":
        if abs(old_w - live_w) > max(30.0, 0.15 * live_w):
            fail(f"{member.char} widths differ (old {old_w:.0f}, live {live_w:.0f})")
    elif member.kind == "thinner":
        if old_w >= live_w * 0.9:
            fail(f"{member.char} should be narrower in the old font (old {old_w:.0f}, live {live_w:.0f})")
    elif member.kind == "wider":
        if old_w <= live_w * 1.1:
            fail(f"{member.char} should be wider in the old font (old {old_w:.0f}, live {live_w:.0f})")
    else:
        fail(f"no ink check for {member.char} ({member.kind})")
    return old_band, live_band


def check_missing(font_old: Path, font_live: Path, char: str, text: str, mirror_cp: int) -> None:
    from fontTools.ttLib import TTFont
    from tests.shaping.test_geometry import shape_run

    old_cmap = TTFont(str(font_old)).getBestCmap() or {}
    if mirror_cp in old_cmap:
        fail(f"the old font has a cmap entry for {char}")
    live_cmap = TTFont(str(font_live)).getBestCmap() or {}
    if mirror_cp not in live_cmap:
        fail(f"shipping Sans has no cmap entry for {char}")

    old_glyphs, _script = shape_run(font_old, text)
    names = [g.name for g in old_glyphs]
    if any(name.startswith("jcz.s.") for name in names):
        fail(f"the old font drew a radical for {char}: {', '.join(names)}")
    if not any(g.bbox and g.name != ".notdef" for g in old_glyphs):
        fail(
            f"the old font did not draw the phonetic of {char}: "
            + (", ".join(names) or "(empty)")
        )
    if not any(g.name == ".notdef" for g in old_glyphs):
        fail(f"the old font substituted a glyph for the missing mirror: {', '.join(names)}")

    live_glyphs, _script = shape_run(font_live, text)
    if not any(g.name.startswith("jcz.s.") for g in live_glyphs):
        shown = ", ".join(g.name for g in live_glyphs)
        fail(f"shipping Sans did not draw {char}: {shown}")


def drop_omitted_mirrors(font_path: Path, live: dict, present: set[str]) -> None:
    """Unmap mirrors of radicals this edition does not draw.

    A radical that is also a letter is already in the cmap as that letter.
    The compiler then aliases the radical's mirror to the letter glyph. The
    letter stays. The mirror has to go, or the missing radical would still
    paint.
    """
    from fontTools.ttLib import TTFont
    from jczspec.wrap_encode import mirror_cp

    omitted = set()
    for chars in live["radicals_by_slot"].values():
        for char in chars:
            if char in present:
                continue
            mirror = mirror_cp(ord(char))
            if mirror is not None:
                omitted.add(mirror)
    font = TTFont(str(font_path))
    for table in font["cmap"].tables:
        if table.format not in (4, 12):
            continue
        for cp in list(table.cmap):
            if cp in omitted:
                del table.cmap[cp]
    font.save(str(font_path))
    font.close()


def check_absent_mirrors(font_old: Path, live: dict, present: set[str]) -> None:
    """Every radical outside the three pages has no mirror in the old font."""
    from fontTools.ttLib import TTFont
    from jczspec.wrap_encode import encode_semanophore

    cmap = TTFont(str(font_old)).getBestCmap() or {}
    for chars in live["radicals_by_slot"].values():
        for char in chars:
            mirror = ord(encode_semanophore(char))
            if char in present:
                if mirror not in cmap:
                    fail(f"the old font has no cmap entry for {char}")
                continue
            if mirror in cmap:
                fail(f"the old font still draws {char}")


def check_other_syllable(font_old: Path, missing: str) -> None:
    """A syllable other than baa still draws its phonetic. The missing radical does not."""
    from jczspec.encoding import joiner_cp
    from jczspec.parse import parse_syllable
    from jczspec.syllable_seat import to_johab_commit
    from jczspec.wrap_encode import encode_semanophore
    from tests.shaping.test_geometry import shape_run

    parses = parse_syllable(OTHER)
    if not parses:
        fail(f"{OTHER} did not parse")
    seat = to_johab_commit(parses[0])
    bare, _script = shape_run(font_old, seat)
    bare_names = [g.name for g in bare]
    if not any(g.bbox and g.name != ".notdef" for g in bare):
        fail(f"{OTHER} did not draw a phonetic in the old font: {', '.join(bare_names) or '(empty)'}")
    if any(g.name == ".notdef" for g in bare):
        fail(f"{OTHER}'s unwrapped seat is missing a glyph in the old font: {', '.join(bare_names)}")

    text = seat + chr(joiner_cp()) + encode_semanophore(missing)
    wrapped, _script = shape_run(font_old, text)
    names = [g.name for g in wrapped]
    if any(name.startswith("jcz.s.") for name in names):
        fail(f"the old font drew a radical on {OTHER}+{missing}: {', '.join(names)}")
    if not any(g.bbox and g.name != ".notdef" for g in wrapped):
        fail(f"{OTHER}+{missing} did not draw a phonetic: {', '.join(names) or '(empty)'}")
    if not any(g.name == ".notdef" for g in wrapped):
        fail(f"{OTHER}+{missing} substituted a glyph for the missing mirror: {', '.join(names)}")


def commit_for(char: str) -> tuple[str, int]:
    from jczspec.encoding import joiner_cp
    from jczspec.parse import parse_syllable
    from jczspec.syllable_seat import to_johab_commit
    from jczspec.wrap_encode import encode_semanophore

    parse = parse_syllable(SYLLABLE)[0]
    mirror = encode_semanophore(char)
    text = to_johab_commit(parse) + chr(joiner_cp()) + mirror
    return text, ord(mirror)


def build_rows(live: dict, old: dict) -> list[dict]:
    rows = []
    for char in EXEMPLARS:
        text, mirror_cp = commit_for(char)
        old_row = placement(old, char)
        live_row = placement(live, char)
        supported = old_row is not None
        rows.append(
            {
                "char": char,
                "label": LABELS[char],
                "commit": text,
                "commit_cps": [ord(c) for c in text],
                "commit_hex": " ".join(f"U+{ord(c):04X}" for c in text),
                "mirror": f"U+{mirror_cp:04X}",
                "mirror_cp": mirror_cp,
                "old_placement": place_text(old_row),
                "live_placement": place_text(live_row),
                "supported": supported,
                "note": ""
                if supported
                else "The old edition has no glyph for this radical.",
            }
        )
    return rows


def write_contrast(rows: list[dict]) -> None:
    payload = {
        "family": FAMILY,
        "syllable": SYLLABLE,
        "inventory": "font/contrast/old_inventory.json",
        "ttf": "font/dist/contrast/JyutcitziJohabOld-Regular.ttf",
        "live_ttf": "font/dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf",
        "build": "python font/contrast/build.py",
        "rows": [
            {
                k: v
                for k, v in row.items()
                if k not in ("mirror_cp", "old_band", "live_band")
            }
            for row in rows
        ],
    }
    CONTRAST_JSON.parent.mkdir(parents=True, exist_ok=True)
    CONTRAST_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    loaded = json.loads(CONTRAST_JSON.read_text(encoding="utf-8"))
    for raw, back in zip(rows, loaded["rows"]):
        if [ord(c) for c in back["commit"]] != raw["commit_cps"]:
            fail(f"contrast.json did not round-trip the commit for {raw['char']}")
        if back["commit_cps"] != raw["commit_cps"]:
            fail(f"contrast.json dropped code points for {raw['char']}")
        if back.get("label") != raw["label"]:
            fail(f"contrast.json dropped the page label for {raw['char']}")


def main() -> None:
    from jczspec.semanophores import load_classified_inventory

    if not SANS.exists():
        fail(f"shipping Sans is missing: {SANS}")
    live = load_classified_inventory(ALL_JSON)
    members = plan_edition(live)
    write_inventory(members)
    old = load_classified_inventory(OLD_INVENTORY)
    require_edition(live, old, members)
    rows = build_rows(live, old)
    by_char = {row["char"]: row for row in rows}
    report = compile_specimen(manifest_for(members))
    if not OUT.exists():
        fail(f"compile did not write {OUT}")
    present = {member.char for member in members if member.old_slot}
    drop_omitted_mirrors(OUT, live, present)
    cell_old = cell_of(OUT.with_suffix(".report.json"))
    if not cell_old:
        cell_old = tuple(float(x) for x in report.get("cell_frame") or (0, 0, 1000, 1000))
    cell_live = cell_of(SANS.with_suffix(".report.json"))
    for member in members:
        text, mirror_cp = commit_for(member.char)
        if member.kind == "missing":
            check_missing(OUT, SANS, member.char, text, mirror_cp)
            continue
        old_band, live_band = check_member(OUT, SANS, cell_old, cell_live, member, text)
        row = by_char.get(member.char)
        if row is not None:
            row["old_band"] = old_band
            row["live_band"] = live_band
    check_absent_mirrors(OUT, live, present)
    missing_exemplar = next(member.char for member in members if member.char == "一")
    check_other_syllable(OUT, missing_exemplar)
    write_contrast(rows)
    for slot in PAGE_SLOTS:
        chars = "".join(
            member.char for member in members if member.live_slot == slot
        )
        print(f"{slot} {chars}")
    for row in rows:
        if row["supported"]:
            print(
                f"{row['label']} {row['char']} old {row['old_placement']} ({row['old_band']}) "
                f"live {row['live_placement']} ({row['live_band']})"
            )
        else:
            print(f"{row['label']} {row['char']} old missing, live {row['live_placement']}")
    print(f"wrote {OUT.relative_to(REPO)}")
    print(f"wrote {CONTRAST_JSON.relative_to(REPO)}")


if __name__ == "__main__":
    main()
