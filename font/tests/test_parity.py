#!/usr/bin/env python3
"""Exact glyph-for-glyph parity against font/dist/_parity_baseline/.

No tolerance: coordinates, advances, cmap/UVS and GSUB/GPOS must match exactly.
A frozen design grid must reproduce builds bit-for-glyph; any tolerance would
hide the drift this gate exists to catch.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
BASELINE = PKG / "dist" / "_parity_baseline"

FACES = {
    "source-han-sans-regular": "JyutcitziJohabSans-Regular.ttf",
    "source-han-serif-regular": "JyutcitziJohabSerif-Regular.ttf",
    "pmingliu": "JyutcitziJohabPmingliu-Regular.ttf",
    "babelstone-han": "JyutcitziJohabBabelstone-Regular.ttf",
    "tw-kai": "JyutcitziJohabKai-Regular.ttf",
}


def _glyf_payload(font: TTFont) -> dict[str, object]:
    glyf = font["glyf"]
    out: dict[str, object] = {}
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g is None or getattr(g, "numberOfContours", 0) == 0:
            out[name] = {"contours": 0, "coords": (), "flags": (), "endPts": ()}
            continue
        if g.numberOfContours < 0:
            # Composite — compare component records exactly.
            comps = []
            for c in g.components:
                comps.append(
                    (
                        c.glyphName,
                        tuple(getattr(c, "transform", (1, 0, 0, 1, 0, 0))),
                        int(c.flags),
                    )
                )
            out[name] = {"composite": comps}
            continue
        coords = tuple((int(x), int(y)) for x, y in g.coordinates)
        flags = tuple(int(f) for f in g.flags)
        end_pts = tuple(int(e) for e in g.endPtsOfContours)
        out[name] = {
            "contours": int(g.numberOfContours),
            "coords": coords,
            "flags": flags,
            "endPts": end_pts,
        }
    return out


def _hmtx_payload(font: TTFont) -> dict[str, tuple[int, int]]:
    hmtx = font["hmtx"].metrics
    return {name: (int(w), int(lsb)) for name, (w, lsb) in hmtx.items()}


def _cmap_payload(font: TTFont) -> dict[str, object]:
    best = font.getBestCmap() or {}
    cmap = {str(cp): name for cp, name in sorted(best.items())}
    uvs: list[tuple[int, int | None, str | None]] = []
    for table in font["cmap"].tables:
        if getattr(table, "format", None) == 14:
            for base, entries in (table.uvsDict or {}).items():
                for vs, gname in entries:
                    uvs.append((int(base), int(vs) if vs is not None else None, gname))
    uvs.sort()
    return {"cmap": cmap, "uvs": uvs}


def _ot_payload(font: TTFont, tag: str) -> bytes | None:
    if tag not in font:
        return None
    return font[tag].compile(font)


def compare_fonts(baseline: Path, current: Path) -> list[str]:
    """Return a list of exact-mismatch descriptions (empty = pass)."""
    fails: list[str] = []
    a = TTFont(str(baseline))
    b = TTFont(str(current))

    order_a = a.getGlyphOrder()
    order_b = b.getGlyphOrder()
    if order_a != order_b:
        only_a = sorted(set(order_a) - set(order_b))
        only_b = sorted(set(order_b) - set(order_a))
        fails.append(
            f"glyph order/count: baseline={len(order_a)} current={len(order_b)} "
            f"only_baseline={only_a[:8]} only_current={only_b[:8]}"
        )

    ga, gb = _glyf_payload(a), _glyf_payload(b)
    shared = sorted(set(ga) & set(gb))
    for name in shared:
        if ga[name] != gb[name]:
            fails.append(f"glyf:{name}")
            if len(fails) > 40:
                fails.append("… truncated")
                break

    ha, hb = _hmtx_payload(a), _hmtx_payload(b)
    for name in sorted(set(ha) & set(hb)):
        if ha[name] != hb[name]:
            fails.append(f"hmtx:{name} {ha[name]} != {hb[name]}")
            if len([f for f in fails if f.startswith("hmtx:")]) > 20:
                break

    ca, cb = _cmap_payload(a), _cmap_payload(b)
    if ca != cb:
        fails.append("cmap/uvs mismatch")

    for tag in ("GSUB", "GPOS"):
        pa, pb = _ot_payload(a, tag), _ot_payload(b, tag)
        if pa != pb:
            fails.append(f"{tag} binary mismatch")

    return fails


class TestParity(unittest.TestCase):
    def test_baseline_exists(self) -> None:
        self.assertTrue(BASELINE.is_dir(), f"missing {BASELINE}")
        for base, name in FACES.items():
            p = BASELINE / name
            self.assertTrue(p.exists(), f"missing baseline {p}")

    def test_exact_parity_against_baseline(self) -> None:
        all_fails: dict[str, list[str]] = {}
        for base, name in FACES.items():
            cur = PKG / "dist" / base / name
            if not cur.exists():
                all_fails[base] = [f"missing current TTF {cur}"]
                continue
            fails = compare_fonts(BASELINE / name, cur)
            if fails:
                all_fails[base] = fails
        if all_fails:
            detail = "\n".join(
                f"  {base}: {'; '.join(fs[:12])}" for base, fs in all_fails.items()
            )
            self.fail(f"exact parity failed:\n{detail}")

    def test_budget_flat(self) -> None:
        """Glyph counts in reports must match the baseline TTFs' glyph orders."""
        for base, name in FACES.items():
            base_ttf = BASELINE / name
            report = PKG / "dist" / base / name.replace(".ttf", ".report.json")
            if not base_ttf.exists() or not report.exists():
                self.skipTest(f"missing {base_ttf} or {report}")
            n_base = len(TTFont(str(base_ttf)).getGlyphOrder())
            n_rep = int(json.loads(report.read_text(encoding="utf-8"))["glyphs"])
            self.assertEqual(
                n_rep,
                n_base,
                f"{base}: report glyphs={n_rep} != baseline glyphs={n_base}",
            )


if __name__ == "__main__":
    # Optional CLI: compare two TTFs exactly.
    if len(sys.argv) == 3 and sys.argv[1].endswith(".ttf"):
        fails = compare_fonts(Path(sys.argv[1]), Path(sys.argv[2]))
        if fails:
            print("FAIL", len(fails))
            for f in fails[:50]:
                print(" ", f)
            sys.exit(1)
        print("PASS exact")
        sys.exit(0)
    unittest.main()
