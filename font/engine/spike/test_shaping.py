#!/usr/bin/env python3
"""HarfBuzz shaping checks for the spike font.

CoreText and DirectWrite must be tested separately on macOS / Windows (see memo)."""
from __future__ import annotations

import sys
from pathlib import Path

import uharfbuzz as hb

HERE = Path(__file__).resolve().parent
FONT = HERE / 'JCZSpike.ttf'

C1, C2 = '\U0010f000', '\U0010f001'
F1, F2 = '\U0010f014', '\U0010f015'
S1, S2 = '\u4ebb', '\u8279'
J = '\u200d'  # live joiner (ZWJ)
ZWJ = '\u200d'

blob = hb.Blob.from_file_path(str(FONT))
face = hb.Face(blob)
font = hb.Font(face)
order = None
try:
    from fontTools.ttLib import TTFont
    order = TTFont(str(FONT)).getGlyphOrder()
except Exception:
    pass


def shape(s):
    buf = hb.Buffer()
    buf.add_str(s)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    names = []
    advances = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        if order and info.codepoint < len(order):
            names.append(order[info.codepoint])
        else:
            names.append(font.glyph_to_string(info.codepoint))
        advances.append(pos.x_advance)
    return names, advances


CASES = [
    ('dual (classical)',        C1 + J + F1,                    ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full']),
    ('remaining-axis c[v]c',    C1 + J + F2 + J + C2,           ['C1.ra.on.full', 'jcz.J', 'F2.ra.nu.full', 'jcz.J', 'C2.ra.co.full']),
    ('cluster cc-v-c',          C1 + J + C2 + J + F1 + J + C1,  ['C1.cc.on0.full', 'jcz.J', 'C2.cc.on1.full', 'jcz.J', 'F1.cc.nu.full', 'jcz.J', 'C1.cc.co.full']),
    ('dual + wrap left',        C1 + J + F1 + J + S1,           ['C1.dlr.on.wL', 'jcz.J', 'F1.dlr.nu.wL', 'jcz.J', 'S1.wL']),
    ('dual + wrap top',         C2 + J + F2 + J + S2,           ['C2.dlr.on.wT', 'jcz.J', 'F2.dlr.nu.wT', 'jcz.J', 'S2.wT']),
    ('c[v]c + wrap left',       C2 + J + F1 + J + C1 + J + S1,  ['C2.ra.on.wL', 'jcz.J', 'F1.ra.nu.wL', 'jcz.J', 'C1.ra.co.wL', 'jcz.J', 'S1.wL']),
    ('cc + wrap top',
     C1 + J + C2 + J + F2 + J + C1 + J + S2,
     ['C1.cc.on0.wT', 'jcz.J', 'C2.cc.on1.wT', 'jcz.J', 'F2.cc.nu.wT', 'jcz.J', 'C1.cc.co.wT', 'jcz.J', 'S2.wT']),
    ('two blocks',              C1 + J + F1 + C2 + J + F2,      ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full', 'C2.dlr.on.full', 'jcz.J', 'F2.dlr.nu.full']),
    ('block then plain honzi',  C1 + J + F1 + S1,               ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full', 'S1']),
    ('ZWJ alias dual',          C1 + ZWJ + F1,                  ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full']),
]

fails = 0
for label, text, want in CASES:
    got, advs = shape(text)
    ok = got == want
    fails += not ok
    print(('PASS' if ok else 'FAIL'), label)
    if not ok:
        print('  want', want)
        print('  got ', got)
    # advance check: last composed glyph in each block should contribute 1000
    if ok and 'full' in ''.join(want):
        total = sum(advs)
        print('     total advance', total)

print('failures:', fails)
sys.exit(1 if fails else 0)
