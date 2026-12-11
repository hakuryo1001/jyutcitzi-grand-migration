#!/usr/bin/env python3
"""Embedded hanzi stay on the johab face (Core Text), and 亻 stays johab."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_coretext import run_hanzi_faces


def main() -> int:
    fails = run_hanzi_faces()
    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
