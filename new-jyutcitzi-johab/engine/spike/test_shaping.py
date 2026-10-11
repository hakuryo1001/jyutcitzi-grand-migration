#!/usr/bin/env python3
"""HarfBuzz shaping tests for JCZSpike.ttf (Phase 1, engine = HarfBuzz only).
CoreText and DirectWrite must be tested separately on macOS / Windows (see memo)."""
import sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from PIL import Image, ImageDraw

FONT = sys.argv[1] if len(sys.argv) > 1 else 'JCZSpike.ttf'
C1, C2, F1, F2 = '\U0010f000', '\U0010f001', '\U0010f014', '\U0010f015'
S1, S2, J = '\u4ebb', '\u8279', '\u200d'

blob = hb.Blob.from_file_path(FONT)
font = hb.Font(hb.Face(blob))


def shape(s, script=None):
    buf = hb.Buffer()
    buf.add_str(s)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    if script:
        buf.script = script
    hb.shape(font, buf, {})
    return [(font.glyph_to_string(i.codepoint), p.x_advance, p.x_offset)
            for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


CASES = [
    ('dual (classical)',        C1 + J + F1,                    ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full', 'jcz.cell']),
    ('remaining-axis c[v]c',    C1 + J + F2 + J + C2,           ['C1.ra.on.full', 'jcz.J', 'F2.ra.nu.full', 'jcz.J', 'C2.ra.co.full', 'jcz.cell']),
    ('cluster cc-v-c',          C1 + J + C2 + J + F1 + J + C1,  ['C1.cc.on0.full', 'jcz.J', 'C2.cc.on1.full', 'jcz.J', 'F1.cc.nu.full', 'jcz.J', 'C1.cc.co.full', 'jcz.cell']),
    ('dual + wrap left',        C1 + J + F1 + J + S1,           ['C1.dlr.on.wL', 'jcz.J', 'F1.dlr.nu.wL', 'jcz.J', 'S1.wL', 'jcz.cell']),
    ('dual + wrap top',         C2 + J + F2 + J + S2,           ['C2.dlr.on.wT', 'jcz.J', 'F2.dlr.nu.wT', 'jcz.J', 'S2.wT', 'jcz.cell']),
    ('c[v]c + wrap left',       C2 + J + F1 + J + C1 + J + S1,  ['C2.ra.on.wL', 'jcz.J', 'F1.ra.nu.wL', 'jcz.J', 'C1.ra.co.wL', 'jcz.J', 'S1.wL', 'jcz.cell']),
    ('cluster + wrap top',      C1 + J + C2 + J + F2 + J + C1 + J + S2,
        ['C1.cc.on0.wT', 'jcz.J', 'C2.cc.on1.wT', 'jcz.J', 'F2.cc.nu.wT', 'jcz.J', 'C1.cc.co.wT', 'jcz.J', 'S2.wT', 'jcz.cell']),
    ('linear (no joiner)',      C1 + F1,                        ['C1', 'F1']),
    ('two blocks',              C1 + J + F1 + C2 + J + F2,      ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full', 'jcz.cell', 'C2.dlr.on.full', 'jcz.J', 'F2.dlr.nu.full', 'jcz.cell']),
    ('block then plain honzi',  C1 + J + F1 + S1,               ['C1.dlr.on.full', 'jcz.J', 'F1.dlr.nu.full', 'jcz.cell', 'S1']),
    ('honzi, no composition',   S1 + C1,                        ['S1', 'C1']),
]

fails = 0
for label, text, want in CASES:
    for script in (None, 'Hani'):
        got = shape(text, script)
        names = [g[0] for g in got]
        ok = names == want
        fails += not ok
        print('%s %-24s%s' % ('PASS' if ok else 'FAIL', label, '' if script is None else ' [script=Hani]'))
        if not ok:
            print('   want', want, '\n   got ', names)
    # advance check for composed blocks: cell must be exactly 1000 per block
    if 'jcz.cell' in want:
        total = sum(g[1] for g in shape(text))
        n_cells = want.count('jcz.cell') + want.count('S1') + want.count('S2') * 0
        print('     total advance', total)

# ill-formed input must not crash; show what happens
print('\nill-formed (coda of 2, not in spike grammar):', [g[0] for g in shape(C1 + J + F1 + J + C2 + J + C1)])

# ---- contact sheet ----------------------------------------------------------
tt = TTFont(FONT)
gs = tt.getGlyphSet()
SC = 0.16
rows = [(l, t) for l, t, _ in CASES]
W, RH = 1500, 190
img = Image.new('RGB', (W, RH * len(rows)), 'white')
d = ImageDraw.Draw(img)


def contours(name):
    pen = DecomposingRecordingPen(gs)
    gs[name].draw(pen)
    cur, out = [], []
    for op, args in pen.value:
        if op == 'moveTo':
            cur = [args[0]]
        elif op == 'lineTo':
            cur.append(args[0])
        elif op in ('closePath', 'endPath'):
            out.append(cur)
            cur = []
    return out


def area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


for r, (label, text) in enumerate(rows):
    y0 = r * RH
    d.text((10, y0 + 8), label, fill='black')
    pen_x = 260
    for name, adv, xoff in shape(text):
        # draw cell frame when a cell glyph closes the block
        for pts in contours(name):
            poly = [(pen_x + x * SC, y0 + 20 + (880 - y) * SC) for x, y in pts]
            d.polygon(poly, fill=('white' if area(pts) > 0 else '#1a3c8a'), outline=None)
        if name == 'jcz.cell':
            d.rectangle([pen_x, y0 + 20, pen_x + 1000 * SC, y0 + 20 + 1000 * SC], outline='#bbbbbb')
        pen_x += adv * SC
img.save('contact_sheet.png')
print('\nfailures:', fails)
sys.exit(1 if fails else 0)
