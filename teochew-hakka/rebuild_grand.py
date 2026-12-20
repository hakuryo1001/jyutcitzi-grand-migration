#!/usr/bin/env python3
"""Compile composed Teochew and Hakka posters with the original Grand Migration font.

Usage: python3 rebuild_grand.py /path/to/jyutcitzi-grand-migration
Place the two *_grand_linear.tex files next to this script.
Requires LuaLaTeX (fontspec, luatexja-fontspec), Poppler for PNG; optional uharfbuzz
for strict one-cell shaping checks. No local glyph generation or font alteration.
"""
import argparse, pathlib, re, shutil, subprocess, sys, os

HERE = pathlib.Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('repo',type=pathlib.Path)
    ap.add_argument('--out',type=pathlib.Path,default=HERE/'composed')
    args=ap.parse_args(); repo=args.repo.resolve(); out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    font=repo/'font/dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf'
    if not font.is_file(): raise SystemExit(f'Original Grand Migration font is missing: {font}')
    if not (repo/'jczspec/rime_encode.py').is_file(): raise SystemExit('Not a Grand Migration repository.')
    sys.path.insert(0,str(repo))
    from jczspec.rime_encode import encode_syllable_johab, encode_syllable_johab_linear
    try:
        import uharfbuzz as hb
    except ImportError:
        hb=None
    if hb:
        face=hb.Face(font.read_bytes()); hf=hb.Font(face); hb.ot_font_set_funcs(hf)
    else:
        print('Optional uharfbuzz missing; skipping glyph-advance audit. Install pip install uharfbuzz for strict audit.')
    cache={}
    def encode(key):
        if key not in cache:
            values=encode_syllable_johab(key)
            if not values: raise ValueError(f'Grand Migration rejected {key!r}')
            text=values[0]  # Rime's classical-first bare composed candidate
            if hb:
                buf=hb.Buffer();buf.add_str(text);buf.guess_segment_properties();hb.shape(hf,buf)
                if any(i.codepoint==0 for i in buf.glyph_infos): raise ValueError(f'Missing glyph in {key!r}')
                adv=sum(p.x_advance for p in buf.glyph_positions)
                if abs(adv-face.upem)>1: raise ValueError(f'{key!r} shaped to {adv} instead of {face.upem} units')
            cache[key]=text
        return cache[key]
    # Test the canonical example from the Grand Migration README.
    assert encode('maa') == '\U0010B072', 'Unexpected Grand Migration seat; inspect repository revision.'
    # Rime suffix key v repeats N times to select tone N; Python encoder takes digit N.
    def replace(match):
        keys=match.group(1).split(); value=''.join(encode(k) for k in keys)
        return r'\J{'+match.group(1)+'}{'+value+'}'
    for language in ('teochew','hakka'):
        src=(HERE/f'{language}_grand_linear.tex').read_text(encoding='utf-8')
        src,n=re.subn(r'\\J\{([^{}]+)\}\{([^{}]*)\}',replace,src)
        assert n>100
        # Let HarfBuzz handle the original OpenType font, including continuation selectors.
        src=src.replace('fontspec,xeCJK,graphicx','fontspec,luatexja-fontspec,graphicx')
        src=src.replace(r'\setCJKmainfont{Noto Sans CJK TC}',r'\setmainjfont{Noto Sans CJK TC}')
        src=src.replace(r'\newCJKfontfamily\jcfont{Noto Serif CJK TC}',r'\newfontface\jcfont[Renderer=HarfBuzz,Path={'+font.parent.as_posix()+r'/}]{'+font.name+'}')
        src=src.replace(r'\newcommand{\J}[2]{{\jcfont #2}}',r'\newcommand{\J}[2]{\mbox{\jcfont #2}}')
        src=src.replace('LINEAR PROOF / 未組字校樣','JOHAB / 組字版')
        src=src.replace(' & Linear', ' & Johab')
        src=src.replace('frozen Jyutcitzi letters (linear proof until the original font is available)','original Grand Migration Johab output')
        src=src.replace('Tone digits for Hakka are pitch tags.','Source Hakka digits are pitch tags; JCZ uses the tone class table.')
        src=src.replace('LINEAR PROOF. The supplied rebuild_grand.py replaces J calls with the real','COMPOSED EDITION. The supplied rebuild_grand.py replaced J calls with the real')
        src=src.replace('jczspec.rime_encode outputs and sets the Grand Migration Johab font.','jczspec.rime_encode outputs and set the Grand Migration Johab font.')
        src=src.replace('\\fontsize{10}{12}\\selectfont #1','\\fontsize{15}{17}\\selectfont #1')
        dest=out/f'{language}_grand_composed.tex';dest.write_text(src,encoding='utf-8')
        if not shutil.which('lualatex'): raise SystemExit('LuaLaTeX unavailable; exact encoded TeX was written.')
        subprocess.run(['lualatex','-interaction=nonstopmode','-halt-on-error',f'-output-directory={out}',str(dest)],check=True,cwd=HERE)
        log=dest.with_suffix('.log').read_text(encoding='utf-8',errors='replace')
        if 'Missing character:' in log: raise SystemExit(f'Missing character reported; inspect {dest.with_suffix(".log")}')
        if shutil.which('pdftoppm'):
            subprocess.run(['pdftoppm','-png','-singlefile','-r','180',str(dest.with_suffix('.pdf')),str(dest.with_suffix(''))],check=True)
        print(f'{language}: {n} exact Johab substitutions; {len(cache)} distinct blocks checked')

if __name__=='__main__':main()
