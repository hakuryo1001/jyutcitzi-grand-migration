#!/usr/bin/env python3
"""Generate Stage 1B fit-compare sheets. See font/build/fit_compare.py."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from build.fit_compare import main

if __name__ == "__main__":
    raise SystemExit(main())
