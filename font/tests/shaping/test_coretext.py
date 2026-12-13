#!/usr/bin/env python3
"""CoreText shaping check for johab duals, seats, and wraps (macOS only).

Uses ctypes against the system CoreText framework (no PyObjC required).
Wrap / seat sweeps assert width 1000 and glyph-ID parity with HarfBuzz.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_johab
from jczspec.semanophores import load_classified_inventory
from jczspec.syllable_seat import to_johab_commit
from jczspec.wrap_encode import encode_semanophore

FONT = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf"
SERIF = PKG / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf"

CASES = [
    ("baa", 0),
    ("paa", 0),
    ("gwaa", 0),
    ("dei", 0),
]

# One sample per syllable shape family.
WRAP_SYLLABLES = [
    "baa",
    "hou",
    "gwaa",
    "kis",
    "paas",
    "aa",
    "m",
    "sdw",
    "dim",
    "hoeng",
]

ZWJ = "\u200d"


def _load_coretext():
    ct = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreText"))
    cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    return ct, cf


def _cfstring(cf, sref) -> str:
    """Decode a CFStringRef. ``sref`` is a copied string the caller owns."""
    if not sref:
        return ""
    n = int(cf.CFStringGetLength(sref))
    buf = ctypes.create_string_buffer(max(n * 4 + 1, 8))
    if not cf.CFStringGetCString(sref, buf, len(buf), 0x08000100):
        return ""
    return buf.value.decode("utf-8", "replace")


def _utf16_units(text: str) -> list[int]:
    units: list[int] = []
    for ch in text:
        o = ord(ch)
        if o <= 0xFFFF:
            units.append(o)
        else:
            o -= 0x10000
            units.append(0xD800 + (o >> 10))
            units.append(0xDC00 + (o & 0x3FF))
    return units


def shape_coretext(font_path: Path, text: str) -> tuple[int, float]:
    """Return (glyph_count, typographic_width) via CTLine."""
    detail = shape_coretext_detail(font_path, text)
    return len(detail["gids"]), detail["width"]


def shape_coretext_detail(font_path: Path, text: str) -> dict:
    """Return gids, advances (x), positions, and typographic width via CTLine/CTRun."""
    ct, cf = _load_coretext()

    CFIndex = ctypes.c_long

    cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
    cf.CFURLCreateFromFileSystemRepresentation.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        CFIndex,
        ctypes.c_bool,
    ]
    ct.CTFontManagerCreateFontDescriptorsFromURL.restype = ctypes.c_void_p
    ct.CTFontManagerCreateFontDescriptorsFromURL.argtypes = [ctypes.c_void_p]
    cf.CFArrayGetCount.restype = CFIndex
    cf.CFArrayGetCount.argtypes = [ctypes.c_void_p]
    cf.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
    cf.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, CFIndex]
    ct.CTFontCreateWithFontDescriptor.restype = ctypes.c_void_p
    ct.CTFontCreateWithFontDescriptor.argtypes = [
        ctypes.c_void_p,
        ctypes.c_double,
        ctypes.c_void_p,
    ]
    cf.CFStringCreateWithCharacters.restype = ctypes.c_void_p
    cf.CFStringCreateWithCharacters.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint16),
        CFIndex,
    ]
    cf.CFDictionaryCreate.restype = ctypes.c_void_p
    cf.CFAttributedStringCreate.restype = ctypes.c_void_p
    cf.CFAttributedStringCreate.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    ct.CTLineCreateWithAttributedString.restype = ctypes.c_void_p
    ct.CTLineCreateWithAttributedString.argtypes = [ctypes.c_void_p]
    ct.CTLineGetGlyphCount.restype = CFIndex
    ct.CTLineGetGlyphCount.argtypes = [ctypes.c_void_p]
    ct.CTLineGetTypographicBounds.restype = ctypes.c_double
    ct.CTLineGetTypographicBounds.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
    ]
    ct.CTLineGetGlyphRuns.restype = ctypes.c_void_p
    ct.CTLineGetGlyphRuns.argtypes = [ctypes.c_void_p]
    ct.CTRunGetGlyphCount.restype = CFIndex
    ct.CTRunGetGlyphCount.argtypes = [ctypes.c_void_p]
    ct.CTRunGetGlyphs.argtypes = [
        ctypes.c_void_p,
        ctypes.c_long * 2,  # CFRange as two longs
        ctypes.POINTER(ctypes.c_uint16),
    ]
    # CGPoint = two doubles; CGSize advances similarly.
    class CGPoint(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

    class CGSize(ctypes.Structure):
        _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]

    class CFRange(ctypes.Structure):
        _fields_ = [("location", CFIndex), ("length", CFIndex)]

    ct.CTRunGetGlyphs.argtypes = [
        ctypes.c_void_p,
        CFRange,
        ctypes.POINTER(ctypes.c_uint16),
    ]
    ct.CTRunGetPositions.argtypes = [
        ctypes.c_void_p,
        CFRange,
        ctypes.POINTER(CGPoint),
    ]
    ct.CTRunGetAdvances.argtypes = [
        ctypes.c_void_p,
        CFRange,
        ctypes.POINTER(CGSize),
    ]
    ct.CTRunGetAttributes.restype = ctypes.c_void_p
    ct.CTRunGetAttributes.argtypes = [ctypes.c_void_p]
    cf.CFDictionaryGetValue.restype = ctypes.c_void_p
    cf.CFDictionaryGetValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    ct.CTFontCopyPostScriptName.restype = ctypes.c_void_p
    ct.CTFontCopyPostScriptName.argtypes = [ctypes.c_void_p]
    cf.CFStringGetLength.restype = CFIndex
    cf.CFStringGetLength.argtypes = [ctypes.c_void_p]
    cf.CFStringGetCString.restype = ctypes.c_bool
    cf.CFStringGetCString.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        CFIndex,
        ctypes.c_uint32,
    ]

    units = _utf16_units(text)
    buf = (ctypes.c_uint16 * len(units))(*units)
    cf_str = cf.CFStringCreateWithCharacters(None, buf, len(units))

    path_bytes = str(font_path.resolve()).encode()
    url = cf.CFURLCreateFromFileSystemRepresentation(
        None, path_bytes, len(path_bytes), False
    )
    descs = ct.CTFontManagerCreateFontDescriptorsFromURL(url)
    if not descs or cf.CFArrayGetCount(descs) < 1:
        raise RuntimeError(f"no font descriptors in {font_path}")
    desc = cf.CFArrayGetValueAtIndex(descs, 0)
    ct_font = ct.CTFontCreateWithFontDescriptor(desc, 1000.0, None)

    try:
        kCTFontAttributeName = ctypes.c_void_p.in_dll(ct, "kCTFontAttributeName")
    except ValueError as e:
        raise RuntimeError("kCTFontAttributeName not found") from e

    keys = (ctypes.c_void_p * 1)(ctypes.cast(kCTFontAttributeName, ctypes.c_void_p).value)
    vals = (ctypes.c_void_p * 1)(ct_font)
    cf.CFDictionaryCreate.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p),
        CFIndex,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    attrs = cf.CFDictionaryCreate(None, keys, vals, 1, None, None)
    attr_str = cf.CFAttributedStringCreate(None, cf_str, attrs)
    line = ct.CTLineCreateWithAttributedString(attr_str)
    if not line:
        raise RuntimeError("CTLineCreateWithAttributedString failed")

    ascent = ctypes.c_double()
    descent = ctypes.c_double()
    leading = ctypes.c_double()
    width = float(
        ct.CTLineGetTypographicBounds(
            line, ctypes.byref(ascent), ctypes.byref(descent), ctypes.byref(leading)
        )
    )

    gids: list[int] = []
    advances: list[float] = []
    positions: list[tuple[float, float]] = []
    run_info: list[dict] = []
    runs = ct.CTLineGetGlyphRuns(line)
    if runs:
        n_runs = int(cf.CFArrayGetCount(runs))
        for ri in range(n_runs):
            run = cf.CFArrayGetValueAtIndex(runs, ri)
            n = int(ct.CTRunGetGlyphCount(run))
            if n <= 0:
                continue
            rng = CFRange(0, n)
            glyphs = (ctypes.c_uint16 * n)()
            pos = (CGPoint * n)()
            adv = (CGSize * n)()
            ct.CTRunGetGlyphs(run, rng, glyphs)
            ct.CTRunGetPositions(run, rng, pos)
            ct.CTRunGetAdvances(run, rng, adv)
            run_gids: list[int] = []
            run_adv: list[float] = []
            for i in range(n):
                gid = int(glyphs[i])
                aw = float(adv[i].width)
                run_gids.append(gid)
                run_adv.append(aw)
                gids.append(gid)
                advances.append(aw)
                positions.append((float(pos[i].x), float(pos[i].y)))
            ps = ""
            attrs = ct.CTRunGetAttributes(run)
            if attrs:
                run_font = cf.CFDictionaryGetValue(
                    attrs, ctypes.cast(kCTFontAttributeName, ctypes.c_void_p).value
                )
                if run_font:
                    ps = _cfstring(cf, ct.CTFontCopyPostScriptName(run_font))
            run_info.append({"ps": ps, "gids": run_gids, "advances": run_adv})

    return {
        "gids": gids,
        "advances": advances,
        "positions": positions,
        "width": width,
        "runs": run_info,
    }


def shape_harfbuzz(font_path: Path, text: str) -> dict:
    import uharfbuzz as hb

    blob = hb.Blob.from_file_path(str(font_path))
    face = hb.Face(blob)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    # Keep ZWJ in the glyph stream so wrap chains (… jcz.J @SEM) still match.
    # Matches test_geometry.shape_run; without this, toned unary wraps fall through
    # to the shorter full toneful rule and land at width 2000.
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    gids = [int(i.codepoint) for i in buf.glyph_infos]
    advances = [float(p.x_advance) for p in buf.glyph_positions]
    positions: list[tuple[float, float]] = []
    x = 0.0
    y = 0.0
    for p in buf.glyph_positions:
        positions.append((x + float(p.x_offset), y + float(p.y_offset)))
        x += float(p.x_advance)
        y += float(p.y_advance)
    return {
        "gids": gids,
        "advances": advances,
        "positions": positions,
        "width": sum(advances),
    }


def _family_samples() -> list[tuple[str, str, str | None]]:
    """One (wrap, encoded_radical, thickness) per family × thickness."""
    inv = load_classified_inventory()
    out: list[tuple[str, str, str | None]] = []
    for slot_info in inv["slots"]:
        wrap = slot_info["slot"]
        by_class = slot_info.get("by_class")
        if by_class:
            for th, chars in by_class.items():
                present = [c for c in chars if c != "𰃦"]
                if not present:
                    continue
                ch = present[0]
                out.append((wrap, encode_semanophore(ch, wrap), th))
        else:
            chars = slot_info.get("radicals") or []
            if not chars:
                continue
            ch = chars[0]
            out.append((wrap, encode_semanophore(ch, wrap), None))
    return out


def _carrier_ok(advances: list[float]) -> bool:
    """One advance-1000 glyph. It is last, or only zero advances follow it.

    A toned unwrapped cluster ends on the zero-advance tone. A wrap still
    ends on the semanophore.
    """
    carriers = [i for i, a in enumerate(advances) if abs(a - 1000.0) < 1.0]
    if len(carriers) != 1:
        return False
    return all(abs(a) < 1.0 for a in advances[carriers[0] + 1 :])


_GLYPH_ORDER: list[str] | None = None


def _glyph_order(font_path: Path) -> list[str]:
    global _GLYPH_ORDER
    if _GLYPH_ORDER is None:
        from fontTools.ttLib import TTFont

        _GLYPH_ORDER = TTFont(str(font_path)).getGlyphOrder()
    return _GLYPH_ORDER


def _ink_gids(font_path: Path, gids: list[int], advances: list[float]) -> list[int]:
    """Drop zero-advance joiners (jcz.J / space). Seat expansion leaves jcz.J on
    HarfBuzz and space on CoreText; both are invisible and do not affect ink."""
    order = _glyph_order(font_path)
    out: list[int] = []
    for gid, adv in zip(gids, advances):
        name = order[gid] if gid < len(order) else ""
        if abs(adv) < 1.0 and name in ("jcz.J", "space", ".null", ""):
            continue
        out.append(gid)
    return out


def _compose_ok(font_path: Path, ct: dict, hb: dict) -> bool:
    if abs(ct["width"] - 1000.0) >= 1.0:
        return False
    if not _carrier_ok(ct["advances"]):
        return False
    return _ink_gids(font_path, ct["gids"], ct["advances"]) == _ink_gids(
        font_path, hb["gids"], hb["advances"]
    )


def run_wrap_sweep(font_path: Path) -> int:
    """Sweep syllables × families × tones × (zwj|seat); assert width + HB parity."""
    samples = _family_samples()
    fails = 0
    total = 0
    for syl in WRAP_SYLLABLES:
        for tone in ("", "2"):
            keyed = f"{syl}{tone}" if tone else syl
            try:
                parses = parse_syllable(keyed, dual=True)
            except Exception:
                continue
            if not parses:
                continue
            p = parses[0]
            forms = [("zwj", to_johab(p)), ("seat", to_johab_commit(p))]
            for form_name, base in forms:
                # Bare composed: width 1000, carrier last.
                total += 1
                try:
                    ct = shape_coretext_detail(font_path, base)
                    hb = shape_harfbuzz(font_path, base)
                except Exception as e:
                    print(f"FAIL {keyed}/{form_name}/bare: {e}")
                    fails += 1
                    continue
                if not _compose_ok(font_path, ct, hb):
                    print(
                        f"FAIL {keyed}/{form_name}/bare "
                        f"ct_w={ct['width']:.1f} ct_g={ct['gids']} hb_g={hb['gids']} "
                        f"ct_adv={ct['advances']}"
                    )
                    fails += 1
                for wrap, encoded, th in samples:
                    text = base + ZWJ + encoded
                    total += 1
                    try:
                        ct = shape_coretext_detail(font_path, text)
                        hb = shape_harfbuzz(font_path, text)
                    except Exception as e:
                        print(
                            f"FAIL {keyed}/{form_name}/{wrap}/{th}: {e}"
                        )
                        fails += 1
                        continue
                    if not _compose_ok(font_path, ct, hb):
                        print(
                            f"FAIL {keyed}/{form_name}/{wrap}/{th} "
                            f"ct_w={ct['width']:.1f} ct_g={ct['gids']} "
                            f"hb_g={hb['gids']} ct_adv={ct['advances']}"
                        )
                        fails += 1
    print(f"wrap sweep: {total - fails}/{total} ok")
    return fails


def run_negator_m(font_paths: list[Path]) -> int:
    """五 packs, and 八 / 貝 still draw, even though they share U+E014F."""
    from fontTools.ttLib import TTFont

    from jczspec.selectors import pair_for

    fails = 0
    parses = parse_syllable("smik")
    if [p.letters for p in parses] != ["厶文夕", "厶五夕", "厶文子臼", "厶五子臼"]:
        print("FAIL smik readings", [p.letters for p in parses])
        return 1
    cases: list[tuple[str, str, str | None, str | None]] = []
    for parse in parses:
        letter = "4E94" if "五" in parse.letters else "6587"
        bare = to_johab_commit(parse)
        cases.append((parse.letters + " bare", bare, letter, None))
        for radical, needle in (("八", "516B"), ("貝", "8C9D")):
            cases.append(
                (parse.letters + " " + radical, bare + (pair_for(radical) or ""), letter, needle)
            )
    baa = to_johab_commit(parse_syllable("baa")[0])
    for radical, needle in (("八", "516B"), ("貝", "8C9D")):
        cases.append(("baa " + radical, baa + (pair_for(radical) or ""), None, needle))

    for font_path in font_paths:
        if not font_path.is_file():
            print("FAIL missing", font_path)
            fails += 1
            continue
        order = TTFont(str(font_path)).getGlyphOrder()
        for label, text, letter, radical in cases:
            if "\U0010F056" in text or not text:
                print("FAIL", font_path.name, label, "commit still joined")
                fails += 1
                continue
            hb = shape_harfbuzz(font_path, text)
            ct = shape_coretext_detail(font_path, text)

            def ink(gids: list[int], advances: list[float]) -> list[str]:
                names: list[str] = []
                for gid, adv in zip(gids, advances):
                    name = order[gid] if gid < len(order) else ""
                    if abs(adv) < 1.0 and name in ("jcz.J", "space", ".null", ""):
                        continue
                    names.append(name)
                return names

            hb_ink = ink(hb["gids"], hb["advances"])
            ct_ink = ink(ct["gids"], ct["advances"])
            blob = " ".join(hb_ink)
            ok = (
                _carrier_ok(hb["advances"])
                and _carrier_ok(ct["advances"])
                and abs(hb["width"] - 1000.0) < 1.0
                and abs(ct["width"] - 1000.0) < 1.0
                and hb_ink == ct_ink
            )
            if letter and letter not in blob:
                ok = False
            if radical and radical not in blob:
                ok = False
            if radical and letter is None and "4E94" in blob:
                ok = False
            print(
                ("PASS" if ok else "FAIL"),
                font_path.name,
                label,
                f"w={hb['width']:.0f}",
                blob,
            )
            fails += not ok
    return fails


def _ps_name(font) -> str:
    name = font["name"].getDebugName(6) or ""
    return name.strip()


def check_hanzi_embed(font_path: Path, *, required: bool) -> int:
    """漢 and 亻 are this face's donor glyphs.

    A face whose donor did not fit (BabelStone, a missing Kai) may lack 漢.
    That is a skip, not a failure, unless the face is one of the three
    shipping donors that do fit. 亻 is the same donor outline: linear text
    types the radical, and the fitted semanophore stays on the mirror.
    """
    from fontTools.ttLib import TTFont

    from build.merge_host import CJK_RANGE_MASK

    if not font_path.is_file():
        print(("FAIL" if required else "SKIP"), font_path.name, "missing")
        return 1 if required else 0
    tt = TTFont(str(font_path))
    cmap = tt.getBestCmap() or {}
    radical = cmap.get(0x4EBB, "")
    if not str(radical).startswith("hz."):
        print(("FAIL" if required else "SKIP"), font_path.name, f"U+4EBB glyph {radical!r}")
        return 1 if required else 0
    han = cmap.get(0x6F22)
    if not han or not str(han).startswith("hz."):
        print(("FAIL" if required else "SKIP"), font_path.name, "no embedded 漢")
        return 1 if required else 0
    if tt["OS/2"].ulUnicodeRange2 & CJK_RANGE_MASK != CJK_RANGE_MASK:
        print("FAIL", font_path.name, "CJK unicode-range bits clear")
        return 1
    detail = shape_coretext_detail(font_path, "漢字")
    order = tt.getGlyphOrder()
    expect = [order.index(cmap[ord(ch)]) for ch in "漢字"]
    runs = detail.get("runs") or []
    ps = _ps_name(tt)
    ok = (
        len(runs) == 1
        and runs[0]["ps"] == ps
        and detail["gids"] == expect
    )
    print(
        ("PASS" if ok else "FAIL"),
        font_path.name,
        f"runs={len(runs)}",
        f"ps={runs[0]['ps'] if runs else ''} want={ps}",
        f"gids={detail['gids']} want={expect}",
    )
    return 0 if ok else 1


def check_linear_semanophore(font_path: Path) -> int:
    """A linear radical is the donor kanji, full advance, before or after the letters."""
    from fontTools.ttLib import TTFont

    from jczspec.johab import to_johab_linear

    if not font_path.is_file():
        print("FAIL", font_path.name, "missing")
        return 1
    parse = parse_syllable("baa", dual=True)[0]
    samples = (
        ("front", to_johab_linear(parse, wrapped_semanophore="亻"), "亻"),
        ("end", to_johab_linear(parse, wrapped_semanophore="刂"), "刂"),
    )
    tt = TTFont(str(font_path))
    cmap = tt.getBestCmap() or {}
    order = tt.getGlyphOrder()
    fails = 0
    for label, text, radical in samples:
        n = len(text)
        expect: list[int] = []
        missing = False
        for ch in text:
            name = cmap.get(ord(ch))
            if not name or not str(name).startswith("hz."):
                print(
                    "FAIL",
                    font_path.name,
                    label,
                    f"U+{ord(ch):04X} glyph {name!r}",
                )
                fails += 1
                missing = True
                break
            expect.append(order.index(name))
        if missing:
            continue
        hb = shape_harfbuzz(font_path, text)
        ct = shape_coretext_detail(font_path, text)

        def full(detail: dict) -> bool:
            return (
                detail["gids"] == expect
                and len(detail["advances"]) == n
                and abs(detail["width"] - 1000.0 * n) < 1.0
                and all(abs(a - 1000.0) < 1.0 for a in detail["advances"])
            )

        placed = text.startswith(radical) if label == "front" else text.endswith(radical)
        ok = placed and full(hb) and full(ct)
        print(
            ("PASS" if ok else "FAIL"),
            font_path.name,
            "linear",
            label,
            f"n={n}",
            f"hb={hb['width']:.0f}",
            f"ct={ct['width']:.0f}",
        )
        fails += not ok
    return fails


def run_hanzi_faces() -> int:
    required = [
        FONT,
        SERIF,
        PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
    ]
    optional = [
        PKG / "dist" / "babelstone-han" / "JyutcitziJohabBabelstone-Regular.ttf",
        PKG / "dist" / "tw-kai" / "JyutcitziJohabKai-Regular.ttf",
    ]
    fails = 0
    for path in required:
        fails += check_hanzi_embed(path, required=True)
    for path in optional:
        fails += check_hanzi_embed(path, required=False)
    return fails


def main() -> int:
    if sys.platform != "darwin":
        print("SKIP coretext (not macOS)")
        return 0
    if not FONT.exists():
        print(f"MISSING font {FONT}")
        return 1

    fails = 0
    for roman, idx in CASES:
        ps = parse_syllable(roman, dual=True)
        text = to_johab(ps[idx])
        try:
            n, adv = shape_coretext(FONT, text)
        except Exception as e:
            print(f"FAIL {roman}: {e}")
            fails += 1
            continue
        ok = n <= 3 and 500.0 <= adv <= 1500.0
        print(("PASS" if ok else "FAIL"), roman, f"glyphs={n}", f"advance={adv:.1f}")
        if not ok:
            fails += 1

    for syl in ("baa1", "zou2"):
        tp = parse_syllable(syl, dual=True)[0]
        text = to_johab(tp)
        try:
            n, adv = shape_coretext(FONT, text)
            ok = n <= 5 and 500.0 <= adv <= 1500.0
            print(("PASS" if ok else "FAIL"), syl, f"glyphs={n}", f"advance={adv:.1f}")
            fails += not ok
        except Exception as e:
            print(f"FAIL {syl}: {e}")
            fails += 1

    p = parse_syllable("baa", dual=True)[0]
    dedicated = to_johab(p, use_dedicated_joiner=True)
    try:
        n, adv = shape_coretext(FONT, dedicated)
        ok = n <= 3 and 500.0 <= adv <= 1500.0
        print(
            ("PASS" if ok else "FAIL"),
            "baa dedicated-joiner alias",
            f"glyphs={n}",
            f"advance={adv:.1f}",
        )
        fails += not ok
    except Exception as e:
        print(f"FAIL baa dedicated-joiner alias: {e}")
        fails += 1

    try:
        n_h, w_h = shape_coretext(FONT, "漢字")
        n_j, w_j = shape_coretext(
            FONT, "漢字" + to_johab(parse_syllable("baa", dual=True)[0])
        )
        ok_mix = n_j >= n_h and w_j > w_h
        print(
            ("PASS" if ok_mix else "FAIL"),
            "Honzi+johab mix",
            f"honzi_n={n_h} mix_n={n_j} honzi_w={w_h:.1f} mix_w={w_j:.1f}",
        )
        fails += not ok_mix
    except Exception as e:
        print(f"FAIL Honzi+johab mix: {e}")
        fails += 1

    fails += check_linear_semanophore(FONT)
    fails += run_hanzi_faces()
    fails += run_wrap_sweep(FONT)
    fails += run_negator_m([FONT, SERIF, PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf"])

    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
