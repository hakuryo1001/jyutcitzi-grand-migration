#!/usr/bin/env python3
"""Complete the large Jyutcitzi reference datasets locally with internet access.

Usage: python3 download_and_complete_sources.py

Creates separate *_FULL.json files from raw sources, preserving source rows, plus
frequency-ranked graphical component candidates from IDS operands. No external
Python packages needed. It does not assert that every IDS operand is semantic or
indecomposable. Source licenses and terms remain applicable.
"""
from __future__ import annotations
import collections
import datetime
import json
import pathlib
import re
import urllib.request

OUTPUT = pathlib.Path(__file__).resolve().parent
OPERATORS = set('⿰⿱⿲⿳⿴⿵⿶⿷⿸⿹⿺⿻⿼⿽⿾⿿⿯')
RAW_URLS = {
    'CJKVI_IDS': 'https://raw.githubusercontent.com/cjkvi/cjkvi-ids/master/ids.txt',
    'BabelStone_IDS': 'https://raw.githubusercontent.com/mandel59/babelstone-ids/main/IDS.TXT',
    'Taiwan_CNS11643_decompositions': 'https://raw.githubusercontent.com/yintzuyuan/CNS11643-OpenData/main/Tables/Properties/CNS_component.txt',
    'Taiwan_CNS11643_component_reference': 'https://raw.githubusercontent.com/yintzuyuan/CNS11643-OpenData/main/Tables/Properties/CNS_component_ref.txt',
    'Taiwan_CNS11643_component_metadata': 'https://raw.githubusercontent.com/yintzuyuan/CNS11643-OpenData/main/Tables/Properties/CNS_component_word.txt',
    'GF0011_2009_all_radicals': 'https://raw.githubusercontent.com/zispace/hanzi-chars-ext/main/汉字部件/GF 0011-2009《汉字部首表》.txt',
    'GF0014_2009_named_514': 'https://raw.githubusercontent.com/zispace/hanzi-chars-ext/main/汉字部件/GF 0014-2009《现代常用字部件及部件名称规范》-现代常用字部件表.txt',
}


def save(name: str, data: dict) -> None:
    path = OUTPUT / f'{name}.json'
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'  wrote {path.name} ({data.get("record_count", "?")} records)')


def download(url: str) -> str:
    request = urllib.request.Request(url, headers={'User-Agent': 'Jyutcitzi-Inventory/1.0'})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read().decode('utf-8-sig')


def candidates_from_fields(rows, IDS_only=True):
    counts = collections.Counter()
    for row in rows:
        for field in row:
            if IDS_only and not any(c in OPERATORS for c in field):
                continue
            for char in field:
                if char in OPERATORS or char.isspace() or ord(char) < 0x2E80:
                    continue
                # These are possible IDS terminal/operand glyphs, not necessarily atomic.
                counts[char] += 1
    return [{'glyph': char, 'frequency': n, 'codepoint':f'U+{ord(char):04X}'}
            for char, n in counts.most_common()]


def run():
    for name, url in RAW_URLS.items():
        print('Fetching', name)
        try:
            source = download(url)
        except Exception as exc:
            print('  FAILED:', exc)
            continue
        lines = [l for l in source.splitlines() if l.strip() and not l.lstrip().startswith('#')]
        rows = [re.split(r'\t+', line) if '\t' in line else re.split(r'\s+', line.strip(), maxsplit=3) for line in lines]
        if name == 'GF0014_2009_named_514':
            records = []
            for columns in rows:
                if len(columns) < 4 or not columns[1].isdigit(): continue
                records.append({'glyph': columns[0], 'index': int(columns[1]),
                    'group': int(columns[2]), 'name': columns[3],
                    'examples': columns[4] if len(columns) > 4 else None})
        elif name == 'GF0011_2009_all_radicals':
            records = [{'glyph': c[0], 'stroke_label':c[1], 'classification':c[2]}
                for c in rows if len(c) >= 3]
        elif name == 'Taiwan_CNS11643_component_reference':
            records = [{'component_id': c[0], 'CNS_code':c[1] if len(c)>1 else None,
                    'unicode_hex':c[2] if len(c)>2 else None,
                    'glyph':c[3] if len(c)>3 else None,
                    'extra':c[4:] if len(c)>4 else []} for c in rows]
        elif name == 'Taiwan_CNS11643_component_metadata':
            records = [{'fields':c} for c in rows]
        elif name == 'Taiwan_CNS11643_decompositions':
            records = [{'fields':c} for c in rows]
        else:
            # Preserve every source line and tab-separated field, so none of the
            # per-character IDS data is lost to assumptions about file variants.
            records = [{'fields':c} for c in rows]
        save(name + '_FULL', {
            'source':name,'url':url,'downloaded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'record_count':len(records),'records':records,
            'note':'Full nonempty/noncomment source lines retained. Some source records contain multiple decompositions or private-use components.'})
        if name in ('CJKVI_IDS','BabelStone_IDS'):
            comps = candidates_from_fields([r['fields'][2:] if len(r['fields'])>2 else r['fields'] for r in records])
            save(name+'_unique_operand_candidates',{'source':name,'url':url,
                 'record_count':len(comps),'records':comps,
                 'note':'Unnormalized Unicode scalars in IDS-bearing fields; NOT an atomicity or semantic classification.'})

if __name__ == '__main__':
    run()
