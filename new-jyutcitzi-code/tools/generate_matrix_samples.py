#!/usr/bin/env python3
"""Compose the 20 matrix-covering sample SVGs listed in all.txt."""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from layout.compose import (  # noqa: E402
    INITIAL_MODE,
    compose_classical,
    compose_extended_v2,
    compose_remaining_axis,
    compose_stack,
    compose_unary,
    load_inner,
    merge_two,
    write_svg,
)
from syllable import parse_all  # noqa: E402
from syllable.encode import to_ids  # noqa: E402

ALL_TXT = PKG / "all.txt"
ATOM_SRC = REPO / "old-code/jyutcitzi-code/font/fonts/SourceHanSerifTC/Regular/chars"
ATOMS_OUT = PKG / "glyphs/atoms"
SYL_OUT = PKG / "glyphs/syllables"


def atom_path(char: str) -> Path:
    if char == "下":
        local = ATOMS_OUT / "下.svg"
        if local.exists():
            return local
    if char == "居":
        oe = ATOM_SRC / "oe.svg"
        if oe.exists():
            return oe
    if char == "乂":
        local = ATOMS_OUT / "乂.svg"
        if local.exists():
            return local
        yi = ATOM_SRC / "乂.svg"
        if yi.exists():
            return yi
        return ATOM_SRC / "爻.svg"
    if char == "五":
        local = ATOMS_OUT / "五.svg"
        if local.exists():
            return local
        return ATOM_SRC / "五.svg"
    if char == "𭕄":
        p = ATOM_SRC / "𭕄.svg"
        if p.exists():
            return p
    local = ATOMS_OUT / f"{char}.svg"
    if local.exists():
        return local
    return ATOM_SRC / f"{char}.svg"


def load_atom(char: str):
    src = atom_path(char)
    if not src.exists():
        raise FileNotFoundError(src)
    return load_inner(src)


def load_unary_mark():
    return load_atom("𭕄")


def safe_filename(glyph_id: str) -> str:
    return (
        glyph_id.replace("/", "_")
        .replace("\\", "_")
        .replace(" ", "_")
        .replace("`", "_tick")
        .replace("'", "_sq")
        .replace('"', "_dq")
    )


def read_all_txt(path: Path = ALL_TXT) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            raise ValueError(f"bad all.txt row (need 4 TSV fields): {raw!r}")
        rows.append(
            {
                "roman": parts[0],
                "letters": parts[1],
                "shape": parts[2],
                "family": parts[3],
            }
        )
    return rows


def seat_id(letters: str, family: str) -> str:
    """Font / SVG seat: unary length-1 phonetics use legacy tick."""
    if family.startswith("unary"):
        return f"{letters}`"
    return letters


def pick_parse(roman: str, letters: str):
    parses = parse_all(roman)
    for p in parses:
        if p.letters == letters:
            return p
    raise ValueError(
        f"{roman!r}: no parse with letters={letters!r}; "
        f"got={[p.letters for p in parses]}"
    )


def _svg_from_groups(groups: list[ET.Element]) -> ET.Element:
    from layout.compose import SIZE, NS

    root = ET.Element(
        f"{{{NS}}}svg",
        {
            "xmlns": NS,
            "viewBox": f"0 0 {SIZE} {SIZE}",
            "width": str(SIZE),
            "height": str(SIZE),
        },
    )
    for g in groups:
        root.append(g)
    return root


def compose_nucleus_coda(nucleus: list[ET.Element], coda_atoms: list[list[ET.Element]]):
    """[v]c / [vc]c / [v]cc / [v]ccc — always ⿰ nucleus | stacked coda."""
    if len(coda_atoms) == 1:
        return compose_classical(nucleus, coda_atoms[0], "lr")
    from layout.compose import stack_vertical

    stacked = ET.Element("g")
    for g in stack_vertical(coda_atoms):
        stacked.append(g)
    return _svg_from_groups(merge_two(nucleus, [stacked], "lr"))


def compose_for_parse(parse, family: str) -> ET.Element:
    onset = list(parse.onset)
    nuc = parse.nucleus
    coda = list(parse.coda)
    fam = family.lower()

    if fam.startswith("unary") or parse.is_syllabic or (
        not onset and nuc and not coda
    ) or (len(onset) == 1 and not nuc and not coda):
        letter = nuc if (parse.is_syllabic or not onset) else onset[0]
        return compose_unary(load_unary_mark(), load_atom(letter))

    if "remaining-axis" in fam:
        mode = INITIAL_MODE.get(onset[0], "lr")
        return compose_remaining_axis(
            load_atom(onset[0]), load_atom(nuc), load_atom(coda[0]), mode
        )

    if "classical" in fam:
        mode = INITIAL_MODE.get(onset[0], "lr")
        left = load_atom(onset[0])
        if mode == "tb" and onset[0] == "乂":
            tb = ATOMS_OUT / "乂_tb.svg"
            if not tb.exists():
                tb = ATOM_SRC / "爻_tb.svg"
            if tb.exists():
                left = load_inner(tb)
        return compose_classical(left, load_atom(nuc), mode)

    if "nucleus" in fam or (not onset and nuc and coda):
        return compose_nucleus_coda(load_atom(nuc), [load_atom(c) for c in coda])

    # Cluster without nucleus: cc / ccc
    if onset and not nuc and not coda:
        if len(onset) == 2:
            mode = INITIAL_MODE.get(onset[0], "lr")
            return compose_classical(load_atom(onset[0]), load_atom(onset[1]), mode)
        return compose_stack([load_atom(c) for c in onset])

    # Cluster columns (onset + nucleus ± coda)
    if onset and nuc:
        onset_atoms = [load_atom(c) for c in onset]
        coda_atoms = [load_atom(c) for c in coda] if coda else None
        return compose_extended_v2(onset_atoms, load_atom(nuc), coda_atoms)

    raise ValueError(f"cannot compose family={family!r} parse={parse}")


def generate(rows: list[dict[str, str]] | None = None) -> int:
    rows = rows if rows is not None else read_all_txt()
    SYL_OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    print(f"{'#':>2}  {'roman':<10} {'seat':<14} {'shape':<14} {'family':<28} IDS")
    print("-" * 100)
    for i, row in enumerate(rows, 1):
        parse = pick_parse(row["roman"], row["letters"])
        ids = to_ids(parse)
        seat = seat_id(row["letters"], row["family"])
        svg = compose_for_parse(parse, row["family"])
        dest = SYL_OUT / f"{safe_filename(seat)}.svg"
        write_svg(svg, dest)
        print(
            f"{i:>2}  {row['roman']:<10} {seat:<14} {row['shape']:<14} "
            f"{row['family']:<28} {ids}"
        )
        n += 1
    return n


def main() -> None:
    n = generate()
    print(f"\nwrote {n} SVGs → {SYL_OUT}")


if __name__ == "__main__":
    main()
