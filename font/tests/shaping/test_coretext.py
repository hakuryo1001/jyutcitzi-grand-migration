#!/usr/bin/env python3
"""CoreText shaping check for classical johab duals (macOS only).

Uses ctypes against the system CoreText framework (no PyObjC required).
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

from fontTools.ttLib import TTFont

from jczspec import parse_syllable, to_johab
from jczspec.inventory import TONE_ATOMS
from jczspec.johab import letter_cp

FONT = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf"
SERIF = PKG / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf"

CASES = [
    ("baa", 0),
    ("paa", 0),
    ("gwaa", 0),
    ("dei", 0),
]


def check_tone_ink(font_path: Path) -> list[str]:
    """T.mk.full and linear tone seats must sit under typo ascender, top-right."""
    fails: list[str] = []
    font = TTFont(str(font_path))
    glyf = font["glyf"]
    asc = int(font["OS/2"].sTypoAscender)
    for name in font.getGlyphOrder():
        if ".T.mk.full" not in name:
            continue
        g = glyf[name]
        if g.numberOfContours <= 0:
            fails.append(f"{name}: empty")
            continue
        if g.yMax > asc:
            fails.append(f"{name}: yMax={g.yMax} > asc={asc}")
        if g.yMin < asc - 350:
            fails.append(f"{name}: yMin={g.yMin} too low for top band")
        if g.xMin < 400:
            fails.append(f"{name}: xMin={g.xMin} not top-right")
    for atom in TONE_ATOMS:
        name = font.getBestCmap().get(ord(atom))
        if not name:
            fails.append(f"missing cmap for tone {atom!r} U+{ord(atom):04X}")
            continue
        g = glyf[name]
        if g.numberOfContours <= 0:
            fails.append(f"linear {name}: empty")
            continue
        if g.yMax > asc:
            fails.append(f"linear {name}: yMax={g.yMax} > asc={asc}")
    return fails


def _load_coretext():
    ct = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreText"))
    cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    return ct, cf


def shape_coretext(font_path: Path, text: str) -> tuple[int, float]:
    """Return (glyph_count, typographic_width) via CTLine."""
    ct, cf = _load_coretext()

    # CF types as void*
    CFIndex = ctypes.c_long
    CFRange = type("CFRange", (ctypes.Structure,), {})
    CFRange._fields_ = [("location", CFIndex), ("length", CFIndex)]

    cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
    cf.CFURLCreateFromFileSystemRepresentation.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, CFIndex, ctypes.c_bool
    ]
    ct.CTFontManagerCreateFontDescriptorsFromURL.restype = ctypes.c_void_p
    ct.CTFontManagerCreateFontDescriptorsFromURL.argtypes = [ctypes.c_void_p]
    cf.CFArrayGetCount.restype = CFIndex
    cf.CFArrayGetCount.argtypes = [ctypes.c_void_p]
    cf.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
    cf.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, CFIndex]
    ct.CTFontCreateWithFontDescriptor.restype = ctypes.c_void_p
    ct.CTFontCreateWithFontDescriptor.argtypes = [
        ctypes.c_void_p, ctypes.c_double, ctypes.c_void_p
    ]
    cf.CFStringCreateWithCharacters.restype = ctypes.c_void_p
    cf.CFStringCreateWithCharacters.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint16), CFIndex
    ]
    cf.CFDictionaryCreate.restype = ctypes.c_void_p
    # Use CFAttributedStringCreate with a simple path via NSAttributedString-less API:
    # CTFramesetter / CTLineCreateWithAttributedString needs a CFAttributedString.

    # Build UniChar buffer
    uni = (ctypes.c_uint16 * len(text))(*[ord(c) if ord(c) < 0x10000 else 0xFFFD for c in text])
    # For SPUA-B above BMP, need UTF-16 surrogate pairs
    units: list[int] = []
    for ch in text:
        o = ord(ch)
        if o <= 0xFFFF:
            units.append(o)
        else:
            o -= 0x10000
            units.append(0xD800 + (o >> 10))
            units.append(0xDC00 + (o & 0x3FF))
    buf = (ctypes.c_uint16 * len(units))(*units)
    cf_str = cf.CFStringCreateWithCharacters(None, buf, len(units))

    path_bytes = str(font_path.resolve()).encode()
    url = cf.CFURLCreateFromFileSystemRepresentation(None, path_bytes, len(path_bytes), False)
    descs = ct.CTFontManagerCreateFontDescriptorsFromURL(url)
    if not descs or cf.CFArrayGetCount(descs) < 1:
        raise RuntimeError(f"no font descriptors in {font_path}")
    desc = cf.CFArrayGetValueAtIndex(descs, 0)
    ct_font = ct.CTFontCreateWithFontDescriptor(desc, 1000.0, None)

    # kCTFontAttributeName is a CFString constant — look it up from the dylib.
    # Simpler path: CTFontCreatePathForGlyph per glyph after CTLine.
    ct.CTLineCreateWithAttributedString.restype = ctypes.c_void_p
    ct.CTLineCreateWithAttributedString.argtypes = [ctypes.c_void_p]

    # Build attributed string via CFAttributedStringCreate
    cf.CFAttributedStringCreate.restype = ctypes.c_void_p
    cf.CFAttributedStringCreate.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]

    # Dictionary with font — use CFDictionaryCreate with 1 key
    # Fetch kCTFontAttributeName symbol
    try:
        kCTFontAttributeName = ctypes.c_void_p.in_dll(ct, "kCTFontAttributeName")
    except ValueError:
        # Fall back: measure with CTTypesetterCreateWithAttributedStringLike via NS bridge skip
        # Use CTFontGetAdvancesForGlyphs after manual cmap — too heavy.
        raise RuntimeError("kCTFontAttributeName not found")

    keys = (ctypes.c_void_p * 1)(ctypes.cast(kCTFontAttributeName, ctypes.c_void_p).value)
    vals = (ctypes.c_void_p * 1)(ct_font)
    cf.CFDictionaryCreate.restype = ctypes.c_void_p
    cf.CFDictionaryCreate.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        CFIndex, ctypes.c_void_p, ctypes.c_void_p,
    ]
    attrs = cf.CFDictionaryCreate(None, keys, vals, 1, None, None)
    attr_str = cf.CFAttributedStringCreate(None, cf_str, attrs)
    line = ct.CTLineCreateWithAttributedString(attr_str)
    if not line:
        raise RuntimeError("CTLineCreateWithAttributedString failed")

    ct.CTLineGetGlyphCount.restype = CFIndex
    ct.CTLineGetGlyphCount.argtypes = [ctypes.c_void_p]
    n = int(ct.CTLineGetGlyphCount(line))

    ascent = ctypes.c_double()
    descent = ctypes.c_double()
    leading = ctypes.c_double()
    ct.CTLineGetTypographicBounds.restype = ctypes.c_double
    ct.CTLineGetTypographicBounds.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
    ]
    width = float(
        ct.CTLineGetTypographicBounds(
            line, ctypes.byref(ascent), ctypes.byref(descent), ctypes.byref(leading)
        )
    )
    return n, width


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
        # Classical dual → one cache glyph at 1000pt ≈ width 1000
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

    for fp in (FONT, SERIF):
        if not fp.exists():
            print(f"FAIL missing {fp}")
            fails += 1
            continue
        ink_fails = check_tone_ink(fp)
        if ink_fails:
            print(f"FAIL tone ink {fp.parent.name}: {ink_fails[:5]}")
            fails += 1
        else:
            print(f"PASS tone ink {fp.parent.name}")

    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
