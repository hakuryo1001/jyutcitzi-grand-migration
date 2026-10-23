#!/usr/bin/env python3
"""Shape the trim corpus: glyph names, positions, outline hashes.

Used before/after the bloat cut. The only allowed name-level difference is 𰃦.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_johab  # noqa: E402
from jczspec.semanophores import thickness_for  # noqa: E402
from jczspec.wrap_encode import encode_semanophore  # noqa: E402
from tests.shaping.test_geometry import SHAPE_ROMANS, TONE_DIGITS, build_corpus  # noqa: E402

ALLOWED_DIFF_RADICALS = {"𰃦"}


def _outline_hash(tt: TTFont, name: str) -> str:
    gs = tt.getGlyphSet()
    if name not in gs:
        return "missing"
    pen = DecomposingRecordingPen(gs)
    gs[name].draw(pen)
    blob = repr(pen.value).encode("utf-8")
    return hashlib.sha1(blob).hexdigest()[:16]


def _shape(hb_font, gid_to_name: dict[int, str], text: str) -> list[dict]:
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf)
    out = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True):
        name = gid_to_name.get(info.codepoint, f"gid{info.codepoint}")
        out.append({
            "name": name,
            "x": int(pos.x_offset),
            "y": int(pos.y_offset),
            "ax": int(pos.x_advance),
            "ay": int(pos.y_advance),
        })
    return out


def corpus_texts(sl: dict) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    by_wt: dict[tuple[str, str], dict] = {}
    for s in sl.get("semanophores") or []:
        th = thickness_for(s["char"], s["wrap"])
        if not th:
            continue
        by_wt.setdefault((s["wrap"], th), s)
    for roman, idx, tmpl in SHAPE_ROMANS:
        p = parse_syllable(roman, dual=True)[idx]
        johab = to_johab(p)
        for (wrap, th), sem in sorted(by_wt.items()):
            if wrap == "full":
                continue
            encoded = encode_semanophore(sem["char"], wrap)
            rows.append((f"{tmpl}/{wrap}/{th}/toneless", johab + "\u200d" + encoded))
            for digit, _mn in TONE_DIGITS:
                if not digit:
                    continue
                pt = parse_syllable(roman + digit, dual=True)[idx]
                rows.append(
                    (
                        f"{tmpl}/{wrap}/{th}/tone{digit}",
                        to_johab(pt) + "\u200d" + encoded,
                    )
                )
        rows.append((f"{tmpl}/full/toneless", johab))
    for case in build_corpus():
        rows.append((f"geom:{case['label']}", case["text"]))
    return rows


def snapshot(font_path: Path, sl: dict) -> dict:
    tt = TTFont(str(font_path))
    gid_to_name = {i: n for i, n in enumerate(tt.getGlyphOrder())}
    hashes: dict[str, str] = {}
    face = hb.Face(font_path.read_bytes())
    hb_font = hb.Font(face)
    recs = []
    for label, text in corpus_texts(sl):
        glyphs = _shape(hb_font, gid_to_name, text)
        for g in glyphs:
            if g["name"] not in hashes:
                hashes[g["name"]] = _outline_hash(tt, g["name"])
            g["hash"] = hashes[g["name"]]
        recs.append({"label": label, "text": text, "glyphs": glyphs})
    return {
        "font": str(font_path),
        "numGlyphs": int(tt["maxp"].numGlyphs),
        "records": recs,
    }


def compare(before: dict, after: dict) -> list[str]:
    errs: list[str] = []
    a = {r["label"]: r for r in before["records"]}
    b = {r["label"]: r for r in after["records"]}
    for label, rec in a.items():
        if any(ch in rec["text"] for ch in ALLOWED_DIFF_RADICALS):
            continue
        other = b.get(label)
        if other is None:
            errs.append(f"missing after: {label}")
            continue
        ga, gb = rec["glyphs"], other["glyphs"]
        if len(ga) != len(gb):
            errs.append(f"{label}: len {len(ga)} → {len(gb)}")
            continue
        for i, (x, y) in enumerate(zip(ga, gb, strict=True)):
            if x["hash"] != y["hash"] or (x["x"], x["y"], x["ax"], x["ay"]) != (
                y["x"],
                y["y"],
                y["ax"],
                y["ay"],
            ):
                errs.append(
                    f"{label}[{i}] {x['name']}≠{y['name']} "
                    f"pos {x['x'], x['y'], x['ax']} vs {y['x'], y['y'], y['ax']}"
                )
                break
    return errs


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("snap", "diff"))
    ap.add_argument("--font", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--before", type=Path)
    ap.add_argument("--after", type=Path)
    args = ap.parse_args()
    sl = json.loads((PKG / "engine" / "full.json").read_text(encoding="utf-8"))
    if args.cmd == "snap":
        data = snapshot(args.font, sl)
        dest = args.out or args.font.with_suffix(".corpus.json")
        dest.write_text(json.dumps(data), encoding="utf-8")
        print("wrote", dest, "records", len(data["records"]), "numGlyphs", data["numGlyphs"])
        return 0
    before = json.loads(args.before.read_text(encoding="utf-8"))
    after = json.loads(args.after.read_text(encoding="utf-8"))
    errs = compare(before, after)
    print("diffs", len(errs))
    for e in errs[:20]:
        print(" ", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
