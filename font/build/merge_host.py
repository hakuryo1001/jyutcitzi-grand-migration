"""Copy a hanzi donor's cmap into a compiled johab face.

Outlines are flattened to glyf and scaled into the johab em (1000). Code points
the johab cmap already owns — display mirrors, the joiner, private letter seats,
tones, space — are left alone. Phonetic-letter and radical scalars are free, so
the donor outline is what linear text draws. Host GSUB is not copied.

The merge is skipped, and the johab face is left unchanged, when the donor is
missing or when the new glyphs would pass the 16-bit ceiling minus the reserve.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.misc.transform import Transform
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from build.budget import CAP, RESERVE
from jczspec.encoding import specials_range

TARGET_UPM = 1000
ITERATION_MARK = 0x3005
# Bit 57 = CJK Symbols and Punctuation; bit 59 = CJK Unified Ideographs.
# ulUnicodeRange2 holds bits 32–63.
CJK_RANGE_MASK = (1 << (57 - 32)) | (1 << (59 - 32))


def _draw_scaled(glyphset, name: str, scale: float):
    """Flatten one donor glyph to a simple glyf outline in johab units.

    Composites and CFF cubics both come out as quadratic contours. Hints are
    dropped: TTGlyphPen does not record them.
    """
    ttpen = TTGlyphPen(None)
    pen = TransformPen(
        Cu2QuPen(RoundingPen(ttpen), max_err=1.0),
        Transform(scale, 0, 0, scale, 0, 0),
    )
    glyphset[name].draw(pen)
    # TTGlyphPen already installs an empty instruction program. Leaving it
    # empty drops donor hints; setting it to None breaks glyf compile.
    return ttpen.glyph()


def _ensure_format12(font: TTFont) -> None:
    """Format 4 cannot hold a full CJK cmap. Donor characters go in format 12.

    A face that only had a format-4 cmap (BMP tests) gets a format-12 table
    seeded with the mappings it already had, so getBestCmap stays complete.
    """
    for table in font["cmap"].tables:
        if table.format == 12 and (
            table.platformID == 0 or (table.platformID == 3 and table.platEncID == 10)
        ):
            return
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

    sub = CmapSubtable.newSubtable(12)
    sub.platformID = 3
    sub.platEncID = 10
    sub.language = 0
    sub.cmap = dict(font.getBestCmap() or {})
    font["cmap"].tables.append(sub)


def _unicode_tables(font: TTFont) -> list:
    tables = []
    for table in font["cmap"].tables:
        if table.format < 12:
            continue
        is_unicode = table.platformID == 0 or (
            table.platformID == 3 and table.platEncID in (1, 10)
        )
        if is_unicode:
            tables.append(table)
    return tables


def _map_codepoint(tables: list, cp: int, name: str) -> None:
    for table in tables:
        table.cmap[cp] = name


def _all_unicode_tables(font: TTFont) -> list:
    """Every Unicode cmap, including the BMP format-4 tables."""
    tables = []
    for table in font["cmap"].tables:
        is_unicode = table.platformID == 0 or (
            table.platformID == 3 and table.platEncID in (1, 10)
        )
        if is_unicode and table.format >= 4:
            tables.append(table)
    return tables


def _lsb(glyph) -> int:
    try:
        glyph.recalcBounds(None)
    except Exception:
        pass
    return int(getattr(glyph, "xMin", 0) or 0)


def merge_host(font: TTFont, donor_path: Path, *, label: str = "") -> dict:
    """Append donor cmap glyphs to ``font``.

    Returns a report. ``skipped`` means the johab cmap was not changed.
    ``added`` is the number of new glyph ids. ``mapped`` is the number of
    code points newly claimed, including aliases onto those glyphs.
    """
    who = label or str(donor_path)
    donor_path = Path(donor_path)
    if not donor_path.is_file():
        print(f"SKIP hanzi {who}: missing {donor_path}")
        return {
            "added": 0,
            "mapped": 0,
            "reserved": 0,
            "draw_fail": 0,
            "skipped": True,
            "reason": "missing",
            "source": str(donor_path),
        }

    donor = TTFont(str(donor_path))
    try:
        donor_cmap = donor.getBestCmap() or {}
        owned = set((font.getBestCmap() or {}))
        scale = TARGET_UPM / float(donor["head"].unitsPerEm)
        glyphset = donor.getGlyphSet()
        hmtx = donor["hmtx"].metrics
        upm = int(donor["head"].unitsPerEm)

        pending: list[tuple[int, str]] = []
        seen: dict[str, int] = {}
        reserved = 0
        special_lo, special_hi = specials_range()
        for cp, src_name in donor_cmap.items():
            if cp in owned or special_lo <= cp <= special_hi:
                reserved += 1
                continue
            if not src_name or src_name == ".notdef":
                continue
            if src_name in seen:
                pending.append((cp, src_name))
                continue
            seen[src_name] = cp
            pending.append((cp, src_name))

        n_new = len(seen)
        current = len(font.getGlyphOrder())
        if current + n_new + RESERVE > CAP:
            print(
                f"SKIP hanzi {who}: {current}+{n_new}+{RESERVE} > {CAP}"
            )
            return {
                "added": 0,
                "mapped": 0,
                "reserved": reserved,
                "draw_fail": 0,
                "skipped": True,
                "reason": "budget",
                "source": str(donor_path),
            }

        _ensure_format12(font)
        tables = _unicode_tables(font)
        if not tables:
            print(f"SKIP hanzi {who}: no format-12 cmap")
            return {
                "added": 0,
                "mapped": 0,
                "reserved": reserved,
                "draw_fail": 0,
                "skipped": True,
                "reason": "no format-12 cmap",
                "source": str(donor_path),
            }
        glyf = font["glyf"]
        metrics = font["hmtx"].metrics
        order = list(font.getGlyphOrder())
        taken = set(order)
        copied: dict[str, str] = {}
        added = 0
        mapped = 0
        draw_fail = 0

        for i, (cp, src_name) in enumerate(pending):
            new_name = copied.get(src_name)
            if new_name is None:
                try:
                    glyph = _draw_scaled(glyphset, src_name, scale)
                except Exception as exc:
                    draw_fail += 1
                    if draw_fail == 1:
                        print(
                            f"hanzi {who}: draw failed for U+{cp:04X} "
                            f"({src_name}): {exc}"
                        )
                    continue
                new_name = f"hz.u{cp:04X}"
                if new_name in taken:
                    n = 2
                    while f"{new_name}.{n}" in taken:
                        n += 1
                    new_name = f"{new_name}.{n}"
                try:
                    aw = int(hmtx[src_name][0])
                except KeyError:
                    aw = upm
                glyf[new_name] = glyph
                metrics[new_name] = (int(round(aw * scale)), _lsb(glyph))
                order.append(new_name)
                taken.add(new_name)
                copied[src_name] = new_name
                added += 1
                if added % 4000 == 0:
                    print(f"hanzi {who}: {added} glyphs")
            _map_codepoint(tables, cp, new_name)
            mapped += 1

        font.setGlyphOrder(order)
        font["maxp"].numGlyphs = len(order)
        maxp = font["maxp"]
        if hasattr(maxp, "recalc"):
            try:
                maxp.recalc(font)
            except Exception:
                pass
    finally:
        donor.close()

    print(
        f"hanzi {who}: added={added} mapped={mapped} reserved={reserved} "
        f"draw_fail={draw_fail} glyphs={len(font.getGlyphOrder())}"
    )
    return {
        "added": added,
        "mapped": mapped,
        "reserved": reserved,
        "draw_fail": draw_fail,
        "skipped": False,
        "reason": None,
        "source": str(donor_path),
    }


def claim_letter_scalars(font: TTFont, atoms: list[str]) -> list[str]:
    """Map letter characters the donor did not supply onto the letter glyph.

    Linear text is the honzi. A donor that lacks 亾 leaves that scalar empty,
    so the row drops the letter. The outline is already ``jcz.L.u4EBE``.
    A scalar the donor claimed stays the donor outline.
    """
    cmap = font.getBestCmap() or {}
    order = set(font.getGlyphOrder())
    _ensure_format12(font)
    tables = _all_unicode_tables(font)
    claimed: list[str] = []
    for atom in atoms:
        if len(atom) != 1:
            continue
        cp = ord(atom)
        if cmap.get(cp) not in (None, ".notdef"):
            continue
        name = f"jcz.L.u{cp:04X}"
        if name not in order:
            continue
        _map_codepoint(tables, cp, name)
        claimed.append(atom)
    if claimed:
        print("letter scalars claimed: " + " ".join(claimed))
    return claimed


def ensure_iteration_mark(
    font: TTFont,
    donor_path: Path | None = None,
    *,
    fallback_path: Path | None = None,
    label: str = "",
) -> dict:
    """Map U+3005 when the full host merge left it out.

    One glyph. The reserve that blocks a whole CJK cmap does not apply.
    The hanzi donor is tried first, then the fallback face.
    """
    who = label or "iteration"
    if ITERATION_MARK in (font.getBestCmap() or {}):
        return {"added": 0, "mapped": 0, "reason": "present", "source": None}

    chosen: tuple[TTFont, str, Path] | None = None
    opened: list[TTFont] = []
    try:
        for path in (donor_path, fallback_path):
            if path is None or not Path(path).is_file():
                continue
            donor = TTFont(str(path))
            opened.append(donor)
            src_name = (donor.getBestCmap() or {}).get(ITERATION_MARK)
            if src_name and src_name != ".notdef":
                chosen = (donor, src_name, Path(path))
                break
        if chosen is None:
            print(f"SKIP iteration {who}: no U+3005 donor")
            return {"added": 0, "mapped": 0, "reason": "missing", "source": None}

        donor, src_name, path = chosen
        if len(font.getGlyphOrder()) + 1 > CAP:
            print(f"SKIP iteration {who}: glyph ceiling")
            return {
                "added": 0,
                "mapped": 0,
                "reason": "ceiling",
                "source": str(path),
            }

        scale = TARGET_UPM / float(donor["head"].unitsPerEm)
        try:
            glyph = _draw_scaled(donor.getGlyphSet(), src_name, scale)
        except Exception as exc:
            print(f"SKIP iteration {who}: draw failed: {exc}")
            return {"added": 0, "mapped": 0, "reason": "draw", "source": str(path)}

        _ensure_format12(font)
        tables = _unicode_tables(font)
        if not tables:
            print(f"SKIP iteration {who}: no format-12 cmap")
            return {
                "added": 0,
                "mapped": 0,
                "reason": "no format-12 cmap",
                "source": str(path),
            }

        try:
            aw = int(donor["hmtx"].metrics[src_name][0])
        except KeyError:
            aw = int(donor["head"].unitsPerEm)
        new_name = f"hz.u{ITERATION_MARK:04X}"
        order = list(font.getGlyphOrder())
        taken = set(order)
        if new_name in taken:
            n = 2
            while f"{new_name}.{n}" in taken:
                n += 1
            new_name = f"{new_name}.{n}"
        font["glyf"][new_name] = glyph
        font["hmtx"].metrics[new_name] = (int(round(aw * scale)), _lsb(glyph))
        order.append(new_name)
        font.setGlyphOrder(order)
        font["maxp"].numGlyphs = len(order)
        _map_codepoint(tables, ITERATION_MARK, new_name)
        print(f"iteration {who}: U+3005 -> {new_name} from {path.name}")
        return {"added": 1, "mapped": 1, "reason": None, "source": str(path)}
    finally:
        for donor in opened:
            donor.close()


def apply_coverage_bits(os2, font: TTFont, *, embedded: bool) -> None:
    """Recalc Unicode and code-page bits from the cmap.

    A face that gained ordinary donor characters keeps the CJK range bits so
    Word and Font Book treat it as a CJK face. A stand-alone johab face still
    clears them: a handful of radical scalars would otherwise make every
    family show the same system 字.
    """
    os2.version = max(int(getattr(os2, "version", 0) or 0), 4)
    try:
        os2.recalcUnicodeRanges(font)
        os2.recalcCodePageRanges(font)
    except Exception:
        pass
    if embedded:
        os2.ulUnicodeRange2 |= CJK_RANGE_MASK
    else:
        os2.ulUnicodeRange2 &= ~CJK_RANGE_MASK
