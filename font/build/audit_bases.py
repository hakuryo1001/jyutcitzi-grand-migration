#!/usr/bin/env python3
"""Re-run letter/radical coverage audit; print summary."""

from __future__ import annotations

import json
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]


def main() -> None:
    for path in sorted((PKG / "bases").glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        a = d.get("audit", {})
        print(
            f"{d['id']}: letters_missing={a.get('letters_missing_count')} "
            f"radicals_missing={a.get('radicals_missing_count')} "
            f"backend={d.get('backend')} redistributable={d.get('redistributable')}"
        )
        if a.get("letters_missing"):
            print("  missing letters:", "".join(a["letters_missing"]))
        if a.get("radicals_missing"):
            miss = a["radicals_missing"]
            print("  missing radicals:", "".join(miss[:20]), ("…" if len(miss) > 20 else ""))


if __name__ == "__main__":
    main()
