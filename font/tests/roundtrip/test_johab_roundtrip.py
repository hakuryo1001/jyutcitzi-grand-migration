#!/usr/bin/env python3
"""Round-trip: romanization -> johab text -> letters; seat compose/decompose."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_ids, to_johab
from jczspec.continuations import pack_open
from jczspec.inventory import TONE_ATOMS
from jczspec.johab import JCZ_JOINER_ZWJ, dedicated_joiner_cp, seats
from jczspec.syllable_seat import (
    compose,
    compose_seat,
    decompose,
    decompose_seat,
    is_closed_set,
    to_johab_commit,
)

CASES = [
    "kis", "paas", "baa", "baa1", "ei", "aai", "mwui", "m", "sdwenfs", "sm", "smik", "mm", "zzz",
]

# Stacks offer every m as 文, then as 五, then mixed. Lone m stays 五.
READING_ORDER = {
    "m": ["五"],
    "sm": ["厶文", "厶五"],
    "mwui": ["文禾会", "五禾会"],
    "mm": ["文文", "五五", "文五", "五文"],
    "smik": ["厶文夕", "厶五夕", "厶文子臼", "厶五子臼"],
}

TONE_SET = set(TONE_ATOMS)


def split_johab(j: str) -> list[str]:
    """Split letters+ZWJ(+Mn) into phonetic atoms + optional trailing tone."""
    seat_rev = {cp: a for a, cp in seats().items() if a != "__DEDICATED_JOINER__"}
    ded = chr(dedicated_joiner_cp())
    text = j.replace(ded, JCZ_JOINER_ZWJ)
    tone = ""
    if text and text[-1] in TONE_SET:
        tone = text[-1]
        text = text[:-1]
    atoms = []
    for ch in text.split(JCZ_JOINER_ZWJ):
        if not ch:
            continue
        cp = ord(ch)
        if cp in seat_rev:
            atoms.append(seat_rev[cp])
        else:
            atoms.append(ch)
    if tone:
        atoms.append(tone)
    return atoms


def main() -> int:
    fails = 0
    ded = chr(dedicated_joiner_cp())
    for syl in CASES:
        parses = parse_syllable(syl)
        if syl in READING_ORDER:
            got = [p.letters for p in parses]
            ok_order = got == READING_ORDER[syl]
            fails += not ok_order
            print(("PASS" if ok_order else "FAIL"), "readings", syl, got)
        for p in parses:
            j = to_johab(p)
            ids = to_ids(p)
            atoms = split_johab(j)
            fam_unary = (
                p.is_syllabic
                or (not p.onset and p.nucleus and not p.coda)
                or (len(p.onset) == 1 and not p.nucleus and not p.coda)
            )
            if fam_unary:
                expect = ["⺍", p.nucleus or p.onset[0]]
            else:
                expect = list(p.onset) + ([p.nucleus] if p.nucleus else []) + list(p.coda)
            if p.tone:
                expect.append(p.tone)
            ok = atoms == expect
            fails += not ok
            print(("PASS" if ok else "FAIL"), "spell", syl, p.letters, ids, atoms)
            if not ok:
                print("  expect", expect)

            # Seat round-trip for closed set
            if is_closed_set(p):
                cp = compose_seat(p)
                sp = decompose_seat(cp) if cp is not None else None
                # spelling without tone
                phon = to_johab(p)
                if p.tone and phon.endswith(p.tone):
                    phon = phon[: -len(p.tone)]
                # Seat FEA still expands with U+200D; live to_johab uses the
                # dedicated SPUA joiner. Compare after normalizing joiners.
                phon_z = phon.replace(ded, JCZ_JOINER_ZWJ)
                ok_seat = sp == phon_z and compose(p) is not None
                ok_rt = decompose(compose(p) or "") == phon_z
                commit = to_johab_commit(p)
                if p.tone:
                    ok_commit = commit == (compose(p) or "") + p.tone
                else:
                    ok_commit = commit == (compose(p) or "")
                ok_all = ok_seat and ok_rt and ok_commit
                fails += not ok_all
                print(
                    ("PASS" if ok_all else "FAIL"),
                    "seat",
                    syl,
                    hex(cp or 0),
                    "commit_len",
                    len(commit),
                )
            else:
                # Unseated: first letter, one continuation selector per later
                # letter, then the tone. Every phonetic letter has a selector,
                # including 五, so a joiner spelling is not a commit.
                spelled = to_johab(p)
                packed = pack_open(spelled)
                commit = to_johab_commit(p)
                ok_ext = (
                    packed is not None
                    and commit == packed
                    and ded not in commit
                )
                fails += not ok_ext
                print(("PASS" if ok_ext else "FAIL"), "ext", syl)

    all_txt = REPO / "examples" / "all.txt"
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
