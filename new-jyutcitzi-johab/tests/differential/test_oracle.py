#!/usr/bin/env python3
"""Differential test: fresh jczspec vs old syllable encoder (oracle).

Disagreements are logged to docs/assumptions.md and resolved against the ruleset.
"""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO / "new-jyutcitzi-code-with-semanophores-kage"))

from jczspec import parse_syllable, to_ids, classify_family  # noqa: E402
from jczspec.families import enumerate_shapes  # noqa: E402
from jczspec.inventory import CONSONANT_ATOMS, FINAL_ATOMS  # noqa: E402

from syllable.parse import parse_syllable as old_parse  # noqa: E402
from syllable.encode import to_ids as old_to_ids  # noqa: E402

ASSUMPTIONS = PKG / "docs" / "assumptions.md"

# (a) Fixed ruleset cases
FIXED = [
    "kis",
    "paas",
    "sdwenfs",  # both parses
    "ei",  # AI surface: unary
    "aai",
    "mwui",
    "baa",
    "m",
    "ng",
    "sam",  # dual VC split
    "sm",
    "zzz",
]


def append_assumption(msg: str) -> None:
    with ASSUMPTIONS.open("a", encoding="utf-8") as f:
        f.write(f"\n- {msg}\n")


def compare_case(syl: str) -> list[str]:
    fails = []
    new_ps = parse_syllable(syl, dual=True)
    old_ps = old_parse(syl, dual=True)
    new_keys = {(p.onset, p.nucleus, p.coda, p.is_syllabic) for p in new_ps}
    old_keys = {(p.onset, p.nucleus, p.coda, p.is_syllabic) for p in old_ps}
    if new_keys != old_keys:
        msg = f"PARSE disagree {syl!r}: new={new_keys} old={old_keys}"
        fails.append(msg)
        append_assumption(msg)
    # match by letters
    old_by = {p.letters: p for p in old_ps}
    for p in new_ps:
        op = old_by.get(p.letters)
        if op is None:
            continue
        ni, oi = to_ids(p), old_to_ids(op)
        if ni != oi:
            msg = f"IDS disagree {syl!r} letters={p.letters!r}: new={ni!r} old={oi!r}"
            fails.append(msg)
            append_assumption(msg)
    return fails


def sample_shapes() -> list[str]:
    """One romanization sample per shape family label."""
    # hand-picked romanizations covering families
    return [
        "aa",  # unary V
        "aam",  # unary VC / dual
        "s",  # unary c — need composed: use bare? parse as onset-only
        "baa",  # classical
        "baam",  # classical c[vc]
        "kis",  # RA
        "as",  # NC [v]c
        "ams",  # NC [vc]c
        "sdaa",  # cluster cc[v]
        "sdwenfs",  # cluster ccc
        "sm",  # co cc
        "zzz",  # co ccc
    ]


def main() -> int:
    fails: list[str] = []
    print("=== fixed cases ===")
    for syl in FIXED:
        f = compare_case(syl)
        status = "FAIL" if f else "PASS"
        print(f"{status} {syl}")
        fails.extend(f)
    print("=== shape samples ===")
    for syl in sample_shapes():
        f = compare_case(syl)
        status = "FAIL" if f else "PASS"
        print(f"{status} {syl}")
        fails.extend(f)
    # shape count
    n = len(enumerate_shapes())
    print(f"shapes={n}")
    if n != 35:
        fails.append(f"shape count {n} != 35")
    print(f"\nfailures: {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
