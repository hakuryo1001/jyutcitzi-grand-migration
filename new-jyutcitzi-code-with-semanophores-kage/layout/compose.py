"""Deterministic jyutcitzi SVG layout (ccc-[vc]-ccc / classical duals)."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

SIZE = 1000
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)

# Initial → preferred classical composition with a final.
INITIAL_MODE = {
    "比": "tb",
    "并": "lr",
    "文": "tb",
    "夫": "lr",
    "大": "tb",
    "天": "tb",
    "乃": "lr",
    "力": "lr",
    "止": "lr",
    "此": "tb",
    "厶": "tb",
    "央": "tb",
    "丩": "lr",
    "臼": "tb",
    "亾": "lr",
    "乂": "tb",
    "五": "tb",
    "古": "lr",
    "夸": "lr",
    "禾": "tb",
}


def _local(tag: str) -> str:
    if tag.startswith("{"):
        return tag.rsplit("}", 1)[-1]
    return tag


def load_inner(path: Path) -> list[ET.Element]:
    """Return deep-copied child elements of an atom SVG (paths, etc.)."""
    tree = ET.parse(path)
    root = tree.getroot()
    kids = []
    for child in list(root):
        kids.append(ET.fromstring(ET.tostring(child, encoding="unicode")))
    return kids


def _svg(groups: list[ET.Element], size: int = SIZE) -> ET.Element:
    # Do not set xmlns both via register_namespace and an attribute — FontForge rejects
    # "Attribute xmlns redefined".
    root = ET.Element(
        "svg",
        {
            "version": "1.1",
            "viewBox": f"0 0 {size} {size}",
            "width": str(size),
            "height": str(size),
        },
    )
    for g in groups:
        root.append(g)
    return root


def write_svg(root: ET.Element, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Serialize without duplicate xmlns.
    rough = ET.tostring(root, encoding="unicode")
    # Ensure single xmlns on root.
    if 'xmlns="http://www.w3.org/2000/svg"' not in rough:
        rough = rough.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    # Strip accidental double xmlns if ElementTree added one.
    rough = rough.replace(
        'xmlns="http://www.w3.org/2000/svg" xmlns="http://www.w3.org/2000/svg"',
        'xmlns="http://www.w3.org/2000/svg"',
    )
    dest.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + rough + "\n", encoding="utf-8")


def _group(children: list[ET.Element], transform: str) -> ET.Element:
    g = ET.Element("g", {"transform": transform})
    for ch in children:
        g.append(ch)
    return g


def stack_vertical(parts: list[list[ET.Element]], size: int = SIZE, gap: float = 4.0) -> list[ET.Element]:
    """Stack N parts in equal-height bands (onset/coda)."""
    n = len(parts)
    if n == 0:
        return []
    if n == 1:
        return [_group(parts[0], "translate(0,0)")]
    band = (size - gap * (n - 1)) / n
    scale_y = band / size
    groups = []
    for i, kids in enumerate(parts):
        y = i * (band + gap)
        # Scale about top of each band; keep full width.
        transform = f"translate(0,{y:.3f}) scale(1,{scale_y:.6f})"
        groups.append(_group(kids, transform))
    return groups


def row_columns(parts: list[list[ET.Element]], size: int = SIZE, gap: float = 4.0) -> list[ET.Element]:
    """Place N parts in equal-width columns (⿲)."""
    n = len(parts)
    if n == 0:
        return []
    if n == 1:
        return [_group(parts[0], "translate(0,0)")]
    col = (size - gap * (n - 1)) / n
    scale_x = col / size
    groups = []
    for i, kids in enumerate(parts):
        x = i * (col + gap)
        transform = f"translate({x:.3f},0) scale({scale_x:.6f},1)"
        groups.append(_group(kids, transform))
    return groups


def merge_two(
    left: list[ET.Element],
    right: list[ET.Element],
    mode: str,
    size: int = SIZE,
    offset: float = 5.0,
) -> list[ET.Element]:
    """Classical ⿰ / ⿱ dual (matches old make_chars 50/50 splits)."""
    assert mode in ("lr", "tb")
    if mode == "lr":
        half = size / 2
        sx = (half - offset) / size
        g1 = _group(left, f"translate({offset:.3f},0) scale({sx:.6f},1)")
        g2 = _group(right, f"translate({half:.3f},0) scale({sx:.6f},1)")
        return [g1, g2]
    half = size / 2
    sy = (half - offset) / size
    g1 = _group(left, f"translate(0,{offset:.3f}) scale(1,{sy:.6f})")
    g2 = _group(right, f"translate(0,{half:.3f}) scale(1,{sy:.6f})")
    return [g1, g2]


def compose_classical(
    initial_kids: list[ET.Element],
    final_kids: list[ET.Element],
    mode: str,
) -> ET.Element:
    return _svg(merge_two(initial_kids, final_kids, mode))


def compose_stack(parts: list[list[ET.Element]]) -> ET.Element:
    return _svg(stack_vertical(parts))


def compose_remaining_axis(
    initial: list[ET.Element],
    nucleus: list[ET.Element],
    coda: list[ET.Element],
    mode: str,
    size: int = SIZE,
    offset: float = 5.0,
) -> ET.Element:
    """c[v]c remaining-axis: classical dual by onset IDC, then ⿰ with coda.

    kis (tb): ⿰(⿱(臼子)厶) — stack on the left, coda as right column.
    paas (lr): ⿰(⿰(并乍)厶) — side-by-side dual on the left, coda as right column.
    """
    assert mode in ("lr", "tb")
    dual = ET.Element("g")
    for g in merge_two(initial, nucleus, mode, size=size, offset=offset):
        dual.append(g)
    return _svg(merge_two([dual], coda, "lr", size=size, offset=offset), size=size)


def compose_extended_v2(
    onset_atoms: list[list[ET.Element]],
    nucleus: list[ET.Element],
    coda_atoms: list[list[ET.Element]] | None = None,
    size: int = SIZE,
    gap: float = 4.0,
) -> ET.Element:
    """⿲ columns for cluster+nucleus(+coda) only — not single-onset c[v]c."""
    cols: list[ET.Element] = []

    def column_from_stack(atoms: list[list[ET.Element]]) -> ET.Element:
        inner = ET.Element("g")
        for g in stack_vertical(atoms, size=size, gap=gap):
            inner.append(g)
        return inner

    if onset_atoms:
        cols.append(
            column_from_stack(onset_atoms)
            if len(onset_atoms) > 1
            else _group(onset_atoms[0], "translate(0,0)")
        )
    cols.append(_group(nucleus, "translate(0,0)"))
    if coda_atoms:
        cols.append(
            column_from_stack(coda_atoms)
            if len(coda_atoms) > 1
            else _group(coda_atoms[0], "translate(0,0)")
        )

    n = len(cols)
    col_w = (size - gap * (n - 1)) / n
    scale_x = col_w / size
    placed: list[ET.Element] = []
    for i, col in enumerate(cols):
        x = i * (col_w + gap)
        wrapper = ET.Element(
            "g",
            {"transform": f"translate({x:.3f},0) scale({scale_x:.6f},1)"},
        )
        wrapper.append(col)
        placed.append(wrapper)
    return _svg(placed, size=size)


def compose_unary(
    mark: list[ET.Element],
    letter: list[ET.Element],
    size: int = SIZE,
    mark_frac: float = 0.28,
    gap: float = 4.0,
) -> ET.Element:
    """⿱ unary head (⺍ / 𭕄) over a lone letter."""
    mark_h = size * mark_frac
    body_h = size - mark_h - gap
    g_mark = _group(mark, f"translate(0,0) scale(1,{(mark_h / size):.6f})")
    g_body = _group(
        letter,
        f"translate(0,{(mark_h + gap):.3f}) scale(1,{(body_h / size):.6f})",
    )
    return _svg([g_mark, g_body], size=size)


def wrap_lr(semanophore: list[ET.Element], phonetic: list[ET.Element]) -> ET.Element:
    """⿰ semanophore | phonetic (library helper; not mass-exported)."""
    return _svg(merge_two(semanophore, phonetic, "lr"))


def wrap_tb(semanophore: list[ET.Element], phonetic: list[ET.Element]) -> ET.Element:
    """⿱ semanophore over phonetic."""
    return _svg(merge_two(semanophore, phonetic, "tb"))


# First-cut surround fractions (not finished typeface geometry).
_SURROUND_INNER = 0.62
_CAP_CUP_BAND = 0.38
_LEFT_BAND = 0.32
_CORNER_INNER = 0.68


def _scale_center(
    kids: list[ET.Element],
    scale: float,
    size: int = SIZE,
) -> ET.Element:
    """Scale about em centre (for surround insets)."""
    offset = size * (1.0 - scale) / 2.0
    return _group(
        kids,
        f"translate({offset:.3f},{offset:.3f}) scale({scale:.6f})",
    )


def _wrap_surround(
    radical: list[ET.Element],
    phonetic: list[ET.Element],
    size: int = SIZE,
    inner: float = _SURROUND_INNER,
) -> ET.Element:
    """⿴ — radical full, phonetic scaled and centred."""
    g_rad = _group(radical, "translate(0,0)")
    g_ph = _scale_center(phonetic, inner, size=size)
    return _svg([g_rad, g_ph], size=size)


def _wrap_cap(
    radical: list[ET.Element],
    phonetic: list[ET.Element],
    size: int = SIZE,
    band: float = _CAP_CUP_BAND,
) -> ET.Element:
    """⿵ — radical as top band, phonetic in the open bottom."""
    band_h = size * band
    body_h = size - band_h
    g_rad = _group(radical, f"translate(0,0) scale(1,{(band_h / size):.6f})")
    g_ph = _group(
        phonetic,
        f"translate(0,{band_h:.3f}) scale(1,{(body_h / size):.6f})",
    )
    return _svg([g_rad, g_ph], size=size)


def _wrap_cup(
    radical: list[ET.Element],
    phonetic: list[ET.Element],
    size: int = SIZE,
    band: float = _CAP_CUP_BAND,
) -> ET.Element:
    """⿶ — phonetic on top, radical as bottom cup band."""
    band_h = size * band
    body_h = size - band_h
    g_ph = _group(phonetic, f"translate(0,0) scale(1,{(body_h / size):.6f})")
    g_rad = _group(
        radical,
        f"translate(0,{body_h:.3f}) scale(1,{(band_h / size):.6f})",
    )
    return _svg([g_ph, g_rad], size=size)


def _wrap_left_paren(
    radical: list[ET.Element],
    phonetic: list[ET.Element],
    size: int = SIZE,
    band: float = _LEFT_BAND,
) -> ET.Element:
    """⿷ — radical as left band, phonetic inset right."""
    band_w = size * band
    body_w = size - band_w
    g_rad = _group(radical, f"translate(0,0) scale({(band_w / size):.6f},1)")
    g_ph = _group(
        phonetic,
        f"translate({band_w:.3f},0) scale({(body_w / size):.6f},1)",
    )
    return _svg([g_rad, g_ph], size=size)


def _wrap_corner(
    radical: list[ET.Element],
    phonetic: list[ET.Element],
    corner: str,
    size: int = SIZE,
    inner: float = _CORNER_INNER,
) -> ET.Element:
    """⿸ / ⿹ / ⿺ — radical full, phonetic inset into the open corner."""
    g_rad = _group(radical, "translate(0,0)")
    s = inner
    margin = size * (1.0 - s)
    if corner == "tl":  # ⿸ open bottom-right
        tx, ty = margin, margin
    elif corner == "tr":  # ⿹ open bottom-left
        tx, ty = 0.0, margin
    elif corner == "bl":  # ⿺ open top-right
        tx, ty = margin, 0.0
    else:
        raise ValueError(f"unknown corner {corner!r}")
    g_ph = _group(phonetic, f"translate({tx:.3f},{ty:.3f}) scale({s:.6f})")
    return _svg([g_rad, g_ph], size=size)


def wrap_one(
    idc: str,
    slot: str,
    radical_kids: list[ET.Element],
    phonetic_kids: list[ET.Element],
    size: int = SIZE,
) -> ET.Element:
    """One-layer semanophore wrap. First-cut geometry for ⿴–⿺.

    Phonetic is already a finished square (unary ⺍ already applied when needed).
    """
    r, p = radical_kids, phonetic_kids
    if idc == "⿰" and slot == "s-left":
        return _svg(merge_two(r, p, "lr", size=size), size=size)
    if idc == "⿰" and slot == "s-right":
        return _svg(merge_two(p, r, "lr", size=size), size=size)
    if idc == "⿱" and slot == "s-top":
        return _svg(merge_two(r, p, "tb", size=size), size=size)
    if idc == "⿱" and slot == "s-bottom":
        return _svg(merge_two(p, r, "tb", size=size), size=size)
    if idc == "⿴" and slot == "s-surrounding":
        return _wrap_surround(r, p, size=size)
    if idc == "⿵" and slot == "s-cap":
        return _wrap_cap(r, p, size=size)
    if idc == "⿶" and slot == "s-cup":
        return _wrap_cup(r, p, size=size)
    if idc == "⿷" and slot == "s-left-parentheses":
        return _wrap_left_paren(r, p, size=size)
    if idc == "⿸" and slot == "s-top-left-cover":
        return _wrap_corner(r, p, "tl", size=size)
    if idc == "⿹" and slot == "s-top-right-cover":
        return _wrap_corner(r, p, "tr", size=size)
    if idc == "⿺" and slot == "s-bottom-left-support":
        return _wrap_corner(r, p, "bl", size=size)
    raise ValueError(f"unknown wrap idc={idc!r} slot={slot!r}")


def wrap_ids(idc: str, radical: str, phonetic_ids: str) -> str:
    """IDS for one wrap: IDC + radical + finished phonetic IDS."""
    return f"{idc}{radical}{phonetic_ids}"


__all__ = [
    "INITIAL_MODE",
    "SIZE",
    "compose_classical",
    "compose_extended_v2",
    "compose_remaining_axis",
    "compose_stack",
    "compose_unary",
    "load_inner",
    "wrap_ids",
    "wrap_lr",
    "wrap_one",
    "wrap_tb",
    "write_svg",
]
