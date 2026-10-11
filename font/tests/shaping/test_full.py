#!/usr/bin/env python3
"""Shaping tests for full phonetic johab fonts (all template families)."""

from __future__ import annotations

import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_johab
from jczspec.families import template_for

FONTS = [
    PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf",
    PKG / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf",
    PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
]

# (label, roman, parse_index, expect_template_prefix)
CASES = [
    ("unary ei", "ei", 0, "U"),
    ("classical TB baa", "baa", 0, "D-TB"),
    ("classical LR paa", "paa", 0, "D-LR"),
    ("RA kis", "kis", 0, "RA"),
    ("RA paas", "paas", 0, "RA"),
    ("NC as", "as", 0, "NC"),
    ("CO sm", "sm", 0, "CO"),
    ("CO zzz", "zzz", 0, "CO"),
    ("CC sdaa", "sdaa", 0, "CC"),
    ("CC mwui", "mwui", 0, "CC"),
    ("CC sdwenfs", "sdwenfs", 0, "CC"),
    ("CC sdwenfs/alt", "sdwenfs", 1, "CC"),
]


def shape_names(font_path: Path, text: str) -> list[str]:
    blob = hb.Blob.from_file_path(str(font_path))
    font = hb.Font(hb.Face(blob))
    order = TTFont(str(font_path)).getGlyphOrder()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    return [
        order[i.codepoint] if i.codepoint < len(order) else f"gid{i.codepoint}"
        for i in buf.glyph_infos
    ]


def main() -> int:
    fails = 0
    for fp in FONTS:
        if not fp.exists():
            print(f"MISSING font {fp}")
            fails += 1
            continue
        print(f"=== {fp.parent.name} ===")
        for label, roman, idx, tmpl in CASES:
            ps = parse_syllable(roman, dual=True)
            if idx >= len(ps):
                print(f"FAIL {label}: no parse idx {idx}")
                fails += 1
                continue
            p = ps[idx]
            got_tmpl = template_for(p)
            text = to_johab(p)
            names = shape_names(fp, text)
            has_cell = bool(names) and names[-1] == "jcz.cell"
            composed = any(n.startswith("jcz.v.") for n in names)
            ok = has_cell and composed and got_tmpl == tmpl
            status = "PASS" if ok else "FAIL"
            if not ok:
                fails += 1
            print(f"{status} {label} tmpl={got_tmpl} (want {tmpl}) glyphs={len(names)} cell={has_cell}")
            if not ok:
                print("   ", names[:10])
    print(f"failures: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
