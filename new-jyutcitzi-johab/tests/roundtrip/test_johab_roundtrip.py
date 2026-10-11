#!/usr/bin/env python3
"""Round-trip: romanization -> johab text -> letters; IDS consistency."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_ids, to_johab, JCZ_JOINER
from jczspec.johab import seats

CASES = ["kis", "paas", "baa", "ei", "aai", "mwui", "m", "sdwenfs", "sm", "zzz"]


def main() -> int:
    seat_rev = {cp: a for a, cp in seats().items() if a != "__DEDICATED_JOINER__"}
    fails = 0
    for syl in CASES:
        for p in parse_syllable(syl):
            j = to_johab(p)
            ids = to_ids(p)
            # strip tone marks for letter recovery
            body = j
            for t in "¯´`⁼˝ﾞ'\"":
                body = body.replace(t, "")
            atoms = []
            for ch in body.split(JCZ_JOINER):
                if not ch:
                    continue
                cp = ord(ch)
                if cp in seat_rev:
                    atoms.append(seat_rev[cp])
                else:
                    # semanophore or unknown
                    atoms.append(ch)
            # expected atoms from parse
            fam_unary = (
                p.is_syllabic
                or (not p.onset and p.nucleus and not p.coda)
                or (len(p.onset) == 1 and not p.nucleus and not p.coda)
            )
            if fam_unary:
                expect = ["⺍", p.nucleus or p.onset[0]]
            else:
                expect = list(p.onset) + ([p.nucleus] if p.nucleus else []) + list(p.coda)
            ok = atoms == expect
            fails += not ok
            print(("PASS" if ok else "FAIL"), syl, p.letters, ids, atoms)
            if not ok:
                print("  expect", expect)
    # all.txt sample if present
    all_txt = REPO / "new-jyutcitzi-code-with-semanophores-kage" / "all.txt"
    if all_txt.exists():
        n = 0
        for line in all_txt.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            roman = line.split("\t")[0]
            for p in parse_syllable(roman):
                _ = to_johab(p)
                _ = to_ids(p)
                n += 1
        print(f"all.txt encodes ok: {n} parses")
    print("failures:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
