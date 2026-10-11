#!/usr/bin/env python3
"""Shaping tests for the P1 slice font + lang-tag invariance."""

from __future__ import annotations

import sys
from pathlib import Path

import uharfbuzz as hb

PKG = Path(__file__).resolve().parents[2]
FONT = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohab-Slice.ttf"

# seats from letters.json
C1, C2 = "\U0010f000", "\U0010f001"  # 比 并
F1, F2 = "\U0010f014", "\U0010f015"  # 乍 介
S1, S2, J = "\u4ebb", "\u8279", "\u200d"

blob = hb.Blob.from_file_path(str(FONT))
font = hb.Font(hb.Face(blob))


def shape(s, script=None, language=None):
    buf = hb.Buffer()
    buf.add_str(s)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    if script:
        buf.script = script
    if language:
        buf.language = language
    hb.shape(font, buf, {})
    return [font.glyph_to_string(i.codepoint) for i in buf.glyph_infos]


CASES = [
    # 比 is ⿱ (D-TB); 并 is ⿰ (D-LR) — per INITIAL_MODE / ruleset
    ("dual 比乍 TB", C1 + J + F1, ["jcz.v.u6BD4.D-TB.on.full", "jcz.J", "jcz.v.u4E4D.D-TB.nu.full", "jcz.cell"]),
    ("dual 并乍 LR", C2 + J + F1, ["jcz.v.u5E76.D-LR.on.full", "jcz.J", "jcz.v.u4E4D.D-LR.nu.full", "jcz.cell"]),
    ("ra 并介并", C2 + J + F2 + J + C2, ["jcz.v.u5E76.RA.on.full", "jcz.J", "jcz.v.u4ECB.RA.nu.full", "jcz.J", "jcz.v.u5E76.RA.co.full", "jcz.cell"]),
    ("wrap left 比乍+亻", C1 + J + F1 + J + S1, ["jcz.v.u6BD4.D-TB.on.s_left", "jcz.J", "jcz.v.u4E4D.D-TB.nu.s_left", "jcz.J", "jcz.s.4EBB.s-left.k0", "jcz.cell"]),
    ("linear", C1 + F1, ["jcz.L.u6BD4", "jcz.L.u4E4D"]),
]

fails = 0
for label, text, want in CASES:
    for script in (None, "Hani"):
        got = shape(text, script)
        ok = got == want
        fails += not ok
        print(("PASS" if ok else "FAIL"), label, "" if script is None else "[Hani]")
        if not ok:
            print("  want", want)
            print("  got ", got)

# lang-tag invariance
print("=== lang tags ===")
base = shape(C1 + J + F1)
for lang in ("zh-Hant", "zh-HK", "zh-TW", "ja", "en"):
    got = shape(C1 + J + F1, language=lang)
    ok = got == base
    fails += not ok
    print(("PASS" if ok else "FAIL"), "lang", lang)

print("failures:", fails)
sys.exit(1 if fails else 0)
