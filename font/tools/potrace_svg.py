"""Bake a potrace SVG transform into plain path data.

``load_svg_glyph`` reads ``path`` ``d`` attributes and ignores ``transform``.
Potrace writes y-up coordinates under ``translate(0, height) scale(0.1, -0.1)``.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path


_TOKEN = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)")


def _tokens(d: str) -> list[str]:
    return [a or b for a, b in _TOKEN.findall(d)]


def _apply(x: float, y: float, height: float) -> tuple[float, float]:
    return 0.1 * x, height - 0.1 * y


def bake_potrace_svg(src: Path, dest: Path) -> None:
    tree = ET.parse(src)
    root = tree.getroot()
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    vb = (root.get("viewBox") or "0 0 100 100").replace(",", " ").split()
    width, height = float(vb[2]), float(vb[3])
    group = next((el for el in root.iter("g") if el.get("transform")), None)
    paths = [el.get("d") for el in root.iter("path") if el.get("d")]
    baked: list[str] = []
    for d in paths:
        toks = _tokens(d)
        i = 0
        cx = cy = 0.0
        start = (0.0, 0.0)
        cmd = "M"
        out: list[str] = []

        def take(n: int) -> list[float]:
            nonlocal i
            vals = [float(toks[i + k]) for k in range(n)]
            i += n
            return vals

        while i < len(toks):
            if toks[i].isalpha():
                cmd = toks[i]
                i += 1
                if cmd in "Zz":
                    out.append("Z")
                    cx, cy = start
                    continue
            rel = cmd.islower()
            c = cmd.upper()
            if c == "M":
                x, y = take(2)
                if rel:
                    x += cx
                    y += cy
                cx, cy = x, y
                start = (cx, cy)
                X, Y = _apply(cx, cy, height) if group is not None else (cx, cy)
                out.append(f"M {X:.3f} {Y:.3f}")
                cmd = "l" if rel else "L"
            elif c == "L":
                x, y = take(2)
                if rel:
                    x += cx
                    y += cy
                cx, cy = x, y
                X, Y = _apply(cx, cy, height) if group is not None else (cx, cy)
                out.append(f"L {X:.3f} {Y:.3f}")
            elif c == "C":
                vals = take(6)
                pts = []
                for k in range(0, 6, 2):
                    x, y = vals[k], vals[k + 1]
                    if rel:
                        x += cx
                        y += cy
                    pts.append((x, y))
                cx, cy = pts[-1]
                flat = []
                for x, y in pts:
                    X, Y = _apply(x, y, height) if group is not None else (x, y)
                    flat.extend((X, Y))
                out.append(
                    "C "
                    + " ".join(f"{v:.3f}" for v in flat)
                )
            else:
                raise ValueError(f"unsupported potrace command {cmd}")
        baked.append(" ".join(out))

    body = "".join(f'<path d="{d}"/>' for d in baked)
    dest.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width:g} {height:g}">'
        f'<g fill="black">{body}</g></svg>\n',
        encoding="utf-8",
    )
