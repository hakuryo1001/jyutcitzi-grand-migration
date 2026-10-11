#!/usr/bin/env python3
"""Compare jczspec against the frozen legacy syllable-encoder oracle."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jczspec import parse_syllable, to_ids
from jczspec.families import enumerate_shapes

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ORACLE = FIXTURES / "legacy_oracle.json"


def _keys(parses) -> set[tuple]:
    return {(tuple(p.onset), p.nucleus, tuple(p.coda), p.is_syllabic) for p in parses}


def compare_case(syl: str, expected: dict) -> list[str]:
    fails: list[str] = []
    new_ps = parse_syllable(syl, dual=True)
    old_keys = {
        (
            tuple(p["onset"]),
            p["nucleus"],
            tuple(p["coda"]),
            p["is_syllabic"],
        )
        for p in expected["parses"]
    }
    if _keys(new_ps) != old_keys:
        fails.append(f"PARSE disagree {syl!r}: new={_keys(new_ps)} old={old_keys}")
    old_by = {p["letters"]: p for p in expected["parses"]}
    for p in new_ps:
        op = old_by.get(p.letters)
        if op is None:
            continue
        ni = to_ids(p)
        if ni != op["ids"]:
            fails.append(
                f"IDS disagree {syl!r} letters={p.letters!r}: new={ni!r} old={op['ids']!r}"
            )
    return fails


def main() -> int:
    data = json.loads(ORACLE.read_text(encoding="utf-8"))
    fails: list[str] = []
    print("=== fixed + shape cases ===")
    for case in data["fixed_and_shape_cases"]:
        f = compare_case(case["syllable"], case)
        status = "FAIL" if f else "PASS"
        print(f"{status} {case['syllable']}")
        fails.extend(f)
    n = len(enumerate_shapes())
    print(f"shapes={n}")
    if n != 35:
        fails.append(f"shape count {n} != 35")
    print(f"\nfailures: {len(fails)}")
    for msg in fails[:20]:
        print(" ", msg)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
