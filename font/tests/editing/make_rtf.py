#!/usr/bin/env python3
"""Write the editing-matrix squares as RTF for hand testing in TextEdit.

    .venv/bin/python font/tests/editing/make_rtf.py

examples/editing-matrix.rtf holds every square. examples/editing-matrix/
holds one file per shape. A Helvetica line names the shape, the romanization,
and the tone before each group of radicals.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT_ALL = REPO / "examples" / "editing-matrix.rtf"
OUT_DIR = REPO / "examples" / "editing-matrix"

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))

from corpus import TONES, find_exemplars, iter_commits, radicals  # noqa: E402


def _units(text: str) -> list[int]:
    units: list[int] = []
    for ch in text:
        cp = ord(ch)
        if cp <= 0xFFFF:
            units.append(cp)
        else:
            cp -= 0x10000
            units.append(0xD800 + (cp >> 10))
            units.append(0xDC00 + (cp & 0x3FF))
    return units


def rtf_text(text: str) -> str:
    """UTF-16 units as \\uN, with the trailing space only delimiting the word."""
    return "".join(f"\\u{unit} " for unit in _units(text))


def _header() -> str:
    return (
        r"{\rtf1\ansi\ansicpg1252" "\n"
        r"{\fonttbl{\f0\fnil\fcharset0 JyutcitziJohabPmingliu-Regular;}"
        r"{\f1\fswiss\fcharset0 Helvetica;}}" "\n"
        r"\paperw11900\paperh16840\margl720\margr720" "\n"
    )


def _group(label: str, squares: list[str]) -> str:
    body = r"\u32 ".join(rtf_text(square) for square in squares)
    return (
        f"\\pard\\f1\\fs24 {label}\\par\n"
        f"\\pard\\f0\\fs72 {body}\\par\n"
    )


def _label(shape: str, roman: str, digit: str) -> str:
    return f"{shape} {roman} tone {digit or '0'}"


def write_rtfs() -> tuple[int, int]:
    exemplars = find_exemplars()
    rads = radicals()
    by_shape: dict[str, list[tuple[str, list[str]]]] = {
        exemplar.shape.label: [] for exemplar in exemplars
    }
    roman = {exemplar.shape.label: exemplar.roman for exemplar in exemplars}
    current = None
    bucket: list[str] = []
    total = 0
    for label, square in iter_commits(exemplars, rads):
        shape, _roman, digit, _radical = label.split("|")
        key = (shape, digit)
        if key != current:
            if current is not None:
                by_shape[current[0]].append((_label(current[0], roman[current[0]], current[1]), bucket))
            current = key
            bucket = []
        bucket.append(square)
        total += 1
    if current is not None:
        by_shape[current[0]].append((_label(current[0], roman[current[0]], current[1]), bucket))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    parts = [_header()]
    files = 0
    for exemplar in exemplars:
        shape = exemplar.shape.label
        groups = by_shape[shape]
        chunk = _header() + "".join(_group(label, squares) for label, squares in groups) + "}\n"
        (OUT_DIR / f"{shape}.rtf").write_text(chunk, encoding="ascii")
        parts.append("".join(_group(label, squares) for label, squares in groups))
        files += 1
    parts.append("}\n")
    OUT_ALL.write_text("".join(parts), encoding="ascii")
    return total, files


def main() -> int:
    total, files = write_rtfs()
    print(f"squares {total} files {files} + {OUT_ALL}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
