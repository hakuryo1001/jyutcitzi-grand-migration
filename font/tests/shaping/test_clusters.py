#!/usr/bin/env python3
"""Grapheme-cluster checks for seats + Mn tones (and record decomposed counts)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))

from jczspec import parse_syllable, to_johab
from jczspec.selectors import pair_for
from jczspec.syllable_seat import to_johab_commit

try:
    import regex as rx
except ImportError:
    rx = None


def clusters_py(s: str) -> list[str]:
    if rx is not None:
        return rx.findall(r"\X", s)
    # Fallback: naive — Mn sticks to previous; ZWJ sticks to previous.
    out: list[str] = []
    buf = ""
    for ch in s:
        cp = ord(ch)
        cat_mn = 0x0300 <= cp <= 0x036F or cp in (0x3099, 0x309A) or cp == 0x0315
        # Ideographic variation selectors extend the first letter.
        if ch == "\u200d" or cat_mn or 0xE0100 <= cp <= 0xE01EF:
            buf += ch
        else:
            if buf:
                out.append(buf)
            buf = ch
    if buf:
        out.append(buf)
    return out


def clusters_cf(s: str) -> list[str] | None:
    """macOS CoreFoundation grapheme ranges."""
    try:
        import ctypes
        import ctypes.util

        cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    except Exception:
        return None

    CFIndex = ctypes.c_long

    class CFRange(ctypes.Structure):
        _fields_ = [("location", CFIndex), ("length", CFIndex)]

    # UTF-16
    units: list[int] = []
    for ch in s:
        cp = ord(ch)
        if cp >= 0x10000:
            cp -= 0x10000
            units.append(0xD800 + (cp >> 10))
            units.append(0xDC00 + (cp & 0x3FF))
        else:
            units.append(cp)
    n = len(units)
    buf = (ctypes.c_uint16 * n)(*units)
    cf.CFStringCreateWithCharacters.restype = ctypes.c_void_p
    cf.CFStringCreateWithCharacters.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint16),
        CFIndex,
    ]
    cf.CFStringGetRangeOfComposedCharactersAtIndex.restype = CFRange
    cf.CFStringGetRangeOfComposedCharactersAtIndex.argtypes = [
        ctypes.c_void_p,
        CFIndex,
    ]
    cf.CFRelease.argtypes = [ctypes.c_void_p]

    cfstr = cf.CFStringCreateWithCharacters(None, buf, n)
    if not cfstr:
        return None
    ranges: list[tuple[int, int]] = []
    i = 0
    while i < n:
        r = cf.CFStringGetRangeOfComposedCharactersAtIndex(cfstr, i)
        ranges.append((r.location, r.length))
        i = r.location + r.length
    cf.CFRelease(cfstr)
    # Map UTF-16 ranges back roughly via codepoint iteration
    # For reporting, return Python \X instead when CF succeeds on seat+tone length.
    return [f"utf16[{a}:{a+b}]" for a, b in ranges]


def main() -> int:
    fails = 0
    cases = [
        ("baa", "seat"),
        ("baa1", "seat+tone"),
        ("kis", "seat"),
        ("ei", "seat"),
        ("sdwenfs", "decomposed"),
    ]
    print("=== cluster inventory ===")
    for syl, kind in cases:
        p = parse_syllable(syl, dual=False)[0]
        commit = to_johab_commit(p)
        spell = to_johab(p)
        c_commit = clusters_py(commit)
        c_spell = clusters_py(spell)
        print(f"{syl} ({kind})")
        print(f"  commit clusters={len(c_commit)} {c_commit!r}")
        print(f"  spell  clusters={len(c_spell)} {[hex(ord(x[0])) for x in c_spell]}")
        if kind.startswith("seat"):
            # seat or seat+Mn must be one cluster
            if len(c_commit) != 1:
                print("  FAIL expected 1 commit cluster")
                fails += 1
            else:
                print("  PASS commit is one cluster")
        else:
            # The joiner spelling stays several characters. The commit is one.
            if len(c_commit) != 1:
                print("  FAIL expected 1 commit cluster")
                fails += 1
            else:
                print("  PASS commit is one cluster")
            print(f"  RECORD joiner cluster count={len(c_spell)}")
        cf = clusters_cf(commit)
        if cf is not None:
            ok = len(cf) == 1
            print(("  PASS" if ok else "  FAIL"), "CFString ranges", cf)
            fails += not ok
    # Both letters of smik stack. 文 readings and 五 readings, bare and
    # wrapped, are each one grapheme. 八 and 貝 share 五's selector.
    print("smik (文 and 五 in the stack)")
    parses = parse_syllable("smik")
    got = [p.letters for p in parses]
    want = ["厶文夕", "厶五夕", "厶文子臼", "厶五子臼"]
    if got != want:
        print("  FAIL smik readings", got)
        fails += 1
    wraps = [("", None)] + [(pair_for(ch), ch) for ch in ("八", "貝")]
    for p in parse_syllable("smik"):
        for pair, radical in wraps:
            commit = to_johab_commit(p) + (pair or "")
            c_commit = clusters_py(commit)
            label = p.letters + ("" if radical is None else " " + radical)
            ok = len(c_commit) == 1 and "\U0010F056" not in commit
            print(
                ("  PASS" if ok else "  FAIL"),
                label,
                f"clusters={len(c_commit)}",
                " ".join(f"U+{ord(ch):04X}" for ch in commit),
            )
            fails += not ok
            cf = clusters_cf(commit)
            if cf is not None:
                ok_cf = len(cf) == 1
                print(("  PASS" if ok_cf else "  FAIL"), "CFString ranges", cf)
                fails += not ok_cf
    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
