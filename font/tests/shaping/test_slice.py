#!/usr/bin/env python3
"""Shaping tests for the P1 slice font + lang-tag invariance."""

from __future__ import annotations

import sys
from pathlib import Path

import uharfbuzz as hb

PKG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PKG.parent))
from jczspec.johab import JCZ_JOINER, JCZ_JOINER_ZWJ

# Full Sans face (classical caches + dedicated joiner). Legacy slice TTFs are stale.
FONT = PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf"

# seats from letters.json
C1, C2 = "\U0010f000", "\U0010f001"  # 比 并
F1, F2 = "\U0010f014", "\U0010f015"  # 乍 介
S1, S2 = "\U000F73E6", "\u8279"  # mirror of 亻; the hanzi scalar is the donor outline
J = JCZ_JOINER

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
    # Classical duals prefer single-glyph caches (Hangul analogue).
    ("dual 比乍 TB cache", C1 + J + F1, ["jcz.pre.D-TB.u6BD4.u4E4D"]),
    ("dual 并乍 LR cache", C2 + J + F1, ["jcz.pre.D-LR.u5E76.u4E4D"]),
    # Extended templates: last-slot advance, no jcz.cell.
    (
        "ra 并介并",
        C2 + J + F2 + J + C2,
        [
            "jcz.v.u5E76.RA.on.full",
            "jcz.J",
            "jcz.v.u4ECB.RA.nu_lr.full",
            "jcz.J",
            "jcz.v.u5E76.RA.co.full",
        ],
    ),
    (
        "wrap left 比乍+亻 cache",
        C1 + J + F1 + J + S1,
        ["jcz.pre.D-TB.u6BD4.u4E4D.s_left"],
    ),
    ("linear", C1 + F1, ["jcz.L.u6BD4", "jcz.L.u4E4D"]),
    # ZWJ alias still shapes via same jcz.J glyph / classical cache.
    ("dual ZWJ alias", C1 + JCZ_JOINER_ZWJ + F1, ["jcz.pre.D-TB.u6BD4.u4E4D"]),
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
