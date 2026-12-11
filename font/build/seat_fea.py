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


def iter_seat_rules(available: set[str] | None = None):
    """Seats whose spelling glyphs can be named.

    ``available`` is unset for a shipping compile, which keeps every seat.
    The old-edition specimen passes the glyphs it actually built, so a seat
    spelled with a letter the slice never drew is left out.
    """
    for cp in iter_all_seats():
        spelling = decompose_seat(cp)
        if not spelling:
            continue
        gnames = spelling_glyph_names(spelling)
        if not gnames:
            continue
        if available is not None and any(g not in available for g in gnames):
            continue
        yield cp, seat_glyph_name(cp), gnames


def generate_seat_fea(
    available: set[str] | None = None,
    *,
    sem_any: bool = True,
) -> str:
    """Expand seats, after dropping a wrap joiner whose radical was deleted.

    ``DROP_DANGLING_JOINER`` is defined before ``SEAT_EXPAND`` on purpose.
    HarfBuzz applies a feature's lookups in lookup-index order, so a joiner
    rule defined later never sees the seat glyphs.
    """
    seat_names: list[str] = []
    plain_rules: list[str] = []
    for _cp, sname, gnames in iter_seat_rules(available):
        seat_names.append(sname)
        plain_rules.append(f"  sub {sname} by {' '.join(gnames)};")

    # Ignore a real wrap (joiner + radical). Otherwise delete a joiner that
    # sits on a seat, or between a finished letter cluster and the next seat.
    drop = [
        "lookup DROP_DANGLING_JOINER {",
    ]
    if sem_any:
        drop.append("  ignore sub @SEATS jcz.J' @SEM_ANY;")
        drop.append("  ignore sub @SEATS @T jcz.J' @SEM_ANY;")
    drop.extend([
        "  sub @SEATS jcz.J' by NULL;",
        "  sub @SEATS @T jcz.J' by NULL;",
        "  sub jcz.J' @SEATS by NULL;",
        "} DROP_DANGLING_JOINER;",
    ])
    out = [
        "",
        "# --- Algebraic closed-set seats ---",
        f"@SEATS = [{' '.join(seat_names)}];",
        *drop,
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
    available: set[str] | None = None,
) -> int:
    """Add placeholder seat glyphs (advance 1000) and cmap entries.

    ``available`` unset registers every seat, as a shipping compile does.
    A set registers only seats whose letter glyphs are already in the font.
    """
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    n = 0
    load_indexes()
    empty = TTGlyphPen(None).glyph()
    if available is None:
        cps = iter_all_seats()
    else:
        cps = [cp for cp, _name, _gnames in iter_seat_rules(available)]
    for cp in cps:
        name = seat_glyph_name(cp)
        if name in glyphs:
            continue
        glyphs[name] = empty
        adv[name] = 1000
        order.append(name)
        cmap[cp] = name
        n += 1
    return n
