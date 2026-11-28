"""FEA + glyph stubs for algebraic closed-set seats."""

from __future__ import annotations

from jczspec.johab import JCZ_JOINER_ZWJ, seats as letter_seats
from jczspec.syllable_seat import decompose_seat, iter_all_seats, load_indexes
from build.make_fea import atom_glyph


def seat_glyph_name(cp: int) -> str:
    return f"jcz.seat.{cp:05X}"


_REV: dict[int, str] | None = None


def _rev_seats() -> dict[int, str]:
    global _REV
    if _REV is None:
        _REV = {
            cp: a
            for a, cp in letter_seats().items()
            if a != "__DEDICATED_JOINER__"
        }
    return _REV


def spelling_glyph_names(spelling: str) -> list[str]:
    """Map SPUA letters+ZWJ spelling to glyph names (linear letters + jcz.J)."""
    if not spelling:
        return []
    rev = _rev_seats()
    parts = spelling.split(JCZ_JOINER_ZWJ)
    out: list[str] = []
    for i, part in enumerate(parts):
        if i:
            out.append("jcz.J")
        if not part:
            continue
        atom = rev.get(ord(part))
        if atom is None:
            continue
        out.append(atom_glyph(atom))
    return out


def generate_seat_fea() -> str:
    """Two lookups: expand seat→letters+J; toned context keeps following @T."""
    seat_names: list[str] = []
    plain_rules: list[str] = []
    for cp in iter_all_seats():
        spelling = decompose_seat(cp)
        if not spelling:
            continue
        gnames = spelling_glyph_names(spelling)
        if not gnames:
            continue
        sname = seat_glyph_name(cp)
        seat_names.append(sname)
        plain_rules.append(f"  sub {sname} by {' '.join(gnames)};")

    out = [
        "",
        "# --- Algebraic closed-set seats ---",
        f"@SEATS = [{' '.join(seat_names)}];",
        "lookup SEAT_EXPAND {",
    ]
    out.extend(plain_rules)
    out.append("} SEAT_EXPAND;")
    out.append("lookup SEAT_EXPAND_TONED {")
    out.append("  sub @SEATS' lookup SEAT_EXPAND @T;")
    out.append("} SEAT_EXPAND_TONED;")
    out.append("")
    return "\n".join(out)


def seat_fea_feature_prefix() -> str:
    """Lines to inject at the start of each ccmp/liga/rlig feature body."""
    return "  lookup SEAT_EXPAND_TONED;\n  lookup SEAT_EXPAND;\n"


def register_seat_glyphs(
    glyphs: dict,
    adv: dict,
    order: list[str],
    cmap: dict[int, str],
) -> int:
    """Add placeholder seat glyphs (advance 1000) and cmap entries."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    n = 0
    load_indexes()
    empty = TTGlyphPen(None).glyph()
    for cp in iter_all_seats():
        name = seat_glyph_name(cp)
        if name in glyphs:
            continue
        glyphs[name] = empty
        adv[name] = 1000
        order.append(name)
        cmap[cp] = name
        n += 1
    return n
