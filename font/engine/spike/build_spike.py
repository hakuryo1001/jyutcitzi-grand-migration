#!/usr/bin/env python3
"""Phase 1 engine spike for the Jyutcitzi johab-style font.

Builds JCZSpike.ttf with dummy geometric outlines. It proves, with real GSUB:
  * a joiner (dedicated SPUA-B; ZWJ alias) between letters marks one composed block
  * letters are swapped for pre-placed zero-advance slot variants that overlay
  * the last slot variant carries the 1000-unit cell advance (no jcz.cell insert)
  * a following semanophore changes the variant class (wrap), via look-ahead
  * no joiner -> plain linear letters (fallback)
Real letters, rules and templates replace the dummies later; the mechanism stays.
"""
import sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

UPM, ASC, DESC = 1000, 880, -120
H = ASC - DESC
PAD = 0.04

# ---- spike inventory -------------------------------------------------------
LETTERS = {            # name: (codepoint, role, dummy shape) — seats from spec/letters.json
    'C1': (0x10F000, 'C', 'solid'),   # 比
    'C2': (0x10F001, 'C', 'ring'),    # 并
    'F1': (0x10F014, 'F', 'tri'),     # 乍 (first final)
    'F2': (0x10F015, 'F', 'cross'),   # 介
}
SEMS = {               # name: (codepoint, default wrap class, dummy shape)
    'S1': (0x4EBB, 'wL', 'bars'),
    'S2': (0x8279, 'wT', 'diamond'),
}
JOINER = 0x200D
DEDICATED_JOINER = 0x10F04E  # reserved seat after letters; --dedicated-joiner
# templates: ordered list of (role, slot, box in unit square, origin top-left, v down)
TEMPLATES = {
    'dlr': [('C', 'on', (0, 0, .5, 1)), ('F', 'nu', (.5, 0, 1, 1))],
    'ra':  [('C', 'on', (0, 0, 1/3, 1)), ('F', 'nu', (1/3, 0, 2/3, 1)), ('C', 'co', (2/3, 0, 1, 1))],
    'cc':  [('C', 'on0', (0, 0, 1/3, .5)), ('C', 'on1', (0, .5, 1/3, 1)),
            ('F', 'nu', (1/3, 0, 2/3, 1)), ('C', 'co', (2/3, 0, 1, 1))],
}
WRAP_RECT = {'full': (0, 0, 1, 1), 'wL': (1/3, 0, 1, 1), 'wT': (0, 1/3, 1, 1)}
SEM_BOX = {'wL': (0, 0, 1/3, 1), 'wT': (0, 0, 1, 1/3)}


def to_font(b):
    u0, v0, u1, v1 = b
    return (u0 * UPM, ASC - v1 * H, u1 * UPM, ASC - v0 * H)


def padded(b):
    x0, y0, x1, y1 = b
    dx, dy = (x1 - x0) * PAD, (y1 - y0) * PAD
    return (x0 + dx, y0 + dy, x1 - dx, y1 - dy)


def poly(pen, pts):
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def draw(pen, shape, unit_box):
    x0, y0, x1, y1 = padded(to_font(unit_box))
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    if shape == 'solid':
        poly(pen, [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
    elif shape == 'ring':
        poly(pen, [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])
        w, h = (x1 - x0) * .28, (y1 - y0) * .28
        poly(pen, [(x0 + w, y0 + h), (x1 - w, y0 + h), (x1 - w, y1 - h), (x0 + w, y1 - h)])
    elif shape == 'tri':
        poly(pen, [(x0, y0), (xm, y1), (x1, y0)])
    elif shape == 'cross':
        tx, ty = (x1 - x0) * .17, (y1 - y0) * .17
        poly(pen, [(xm - tx, y0), (xm - tx, y1), (xm + tx, y1), (xm + tx, y0)])
        poly(pen, [(x0, ym - ty), (x0, ym + ty), (x1, ym + ty), (x1, ym - ty)])
    elif shape == 'bars':
        h = (y1 - y0) * .18
        poly(pen, [(x0, y0 + h), (x0, y0 + 2 * h), (x1, y0 + 2 * h), (x1, y0 + h)])
        poly(pen, [(x0, y1 - 2 * h), (x0, y1 - h), (x1, y1 - h), (x1, y1 - 2 * h)])
    elif shape == 'diamond':
        poly(pen, [(xm, y0), (x0, ym), (xm, y1), (x1, ym)])


def wrap_box(b, r):
    u0, v0, u1, v1 = b
    r0, s0, r1, s1 = r
    return (r0 + u0 * (r1 - r0), s0 + v0 * (s1 - s0), r0 + u1 * (r1 - r0), s0 + v1 * (s1 - s0))


def main(out='JCZSpike.ttf', use_dedicated_joiner=True):
    glyphs, adv, order = {}, {}, ['.notdef', 'jcz.J']
    j_cp = DEDICATED_JOINER if use_dedicated_joiner else JOINER
    cmap = {j_cp: 'jcz.J', JOINER: 'jcz.J', DEDICATED_JOINER: 'jcz.J'}

    def add(name, shape=None, box=None, advance=0):
        pen = TTGlyphPen(None)
        if shape:
            draw(pen, shape, box)
        glyphs[name] = pen.glyph()
        adv[name] = advance
        if name not in order:
            order.append(name)

    add('.notdef', 'ring', (0, 0, 1, 1), 1000)
    add('jcz.J')                       # invisible, zero advance; stays in the output

    for n, (cp, role, shape) in LETTERS.items():     # linear letters, half-em
        add(n, shape, (0, 0, .5, 1), 500)
        cmap[cp] = n
    for n, (cp, wc, shape) in SEMS.items():          # semanophore as plain honzi, full em
        add(n, shape, (0, 0, 1, 1), 1000)
        cmap[cp] = n

    atoms = {'C': [n for n, v in LETTERS.items() if v[1] == 'C'],
             'F': [n for n, v in LETTERS.items() if v[1] == 'F']}
    shape_of = {n: v[2] for n, v in LETTERS.items()}

    fea = ['languagesystem DFLT dflt;', 'languagesystem hani dflt;', '']
    fea += ['@C = [%s];' % ' '.join(atoms['C']), '@F = [%s];' % ' '.join(atoms['F'])]
    sem_class = {w: [n for n, v in SEMS.items() if v[1] == w] for w in SEM_BOX}
    for w, ns in sem_class.items():
        fea.append('@SEM_%s = [%s];' % (w, ' '.join(ns)))
    fea.append('')

    # variants and their lookups
    for t, items in TEMPLATES.items():
        for w, rect in WRAP_RECT.items():
            for i, (role, slot, box) in enumerate(items):
                last = i == len(items) - 1
                vnames = []
                for a in atoms[role]:
                    vn = '%s.%s.%s.%s' % (a, t, slot, w)
                    # Last unwrapped slot carries the cell advance.
                    adv_v = 1000 if (w == 'full' and last) else 0
                    add(vn, shape_of[a], wrap_box(box, rect), adv_v)
                    vnames.append(vn)
                fea.append('@V_%s_%s_%s = [%s];' % (t, slot, w, ' '.join(vnames)))
                fea.append('lookup SUB_%s_%s_%s { sub @%s by @V_%s_%s_%s; } SUB_%s_%s_%s;' %
                           (t, slot, w, role, t, slot, w, t, slot, w))
                if w == 'full' and last:
                    body = ' '.join('sub %s by %s;' % (a, v)
                                    for a, v in zip(atoms[role], vnames))
                    fea.append('lookup SUBC_%s_%s { %s } SUBC_%s_%s;' % (t, slot, body, t, slot))
    for w, box in SEM_BOX.items():
        body = []
        for n in sem_class[w]:
            vn = '%s.%s' % (n, w)
            add(vn, SEMS[n][2], box, 1000)  # wrap chain ends on sem variant
            body.append('sub %s by %s;' % (n, vn))
        fea.append('lookup SEMV_%s { %s } SEMV_%s;' % (w, ' '.join(body), w))
    fea.append('')

    # chain rules, longest pattern first, wrapped before unwrapped
    def rule(t, w):
        items, toks = TEMPLATES[t], []
        for i, (role, slot, box) in enumerate(items):
            last = i == len(items) - 1
            if w == 'full' and last:
                look = 'SUBC_%s_%s' % (t, slot)
            else:
                look = 'SUB_%s_%s_%s' % (t, slot, w)
            toks.append("@%s' lookup %s" % (role, look))
            if not last or w != 'full':
                toks.append("jcz.J'")
        if w != 'full':
            toks.append("@SEM_%s' lookup SEMV_%s" % (w, w))
        return 'sub ' + ' '.join(toks) + ';'

    by_len = sorted(TEMPLATES, key=lambda t: -len(TEMPLATES[t]))
    fea.append('feature ccmp {')
    for w in SEM_BOX:
        for t in by_len:
            fea.append('  ' + rule(t, w))
    for t in by_len:
        fea.append('  ' + rule(t, 'full'))
    fea.append('} ccmp;')

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    gt = fb.font['glyf']
    fb.setupHorizontalMetrics({n: (adv[n], getattr(gt[n], 'xMin', 0)) for n in order})
    fb.setupHorizontalHeader(ascent=ASC, descent=DESC)
    fb.setupNameTable({'familyName': 'JCZ Spike', 'styleName': 'Regular'})
    fb.setupOS2(sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0,
                usWinAscent=ASC, usWinDescent=-DESC)
    fb.setupPost()
    addOpenTypeFeaturesFromString(fb.font, '\n'.join(fea))
    fb.save(out)
    open(out.replace('.ttf', '.fea'), 'w').write('\n'.join(fea))
    print('glyphs:', len(order), '->', out)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a not in ('--dedicated-joiner', '--zwj-joiner')]
    # Default: dedicated SPUA joiner. Pass --zwj-joiner for the old prototype.
    dedicated = '--zwj-joiner' not in sys.argv[1:]
    out = args[0] if args else 'JCZSpike.ttf'
    main(out, use_dedicated_joiner=dedicated)
