#!/usr/bin/env python3
"""gw / kw are whole-slot letters only — not stack atoms."""

from __future__ import annotations

import sys

from jczspec import parse_syllable, to_ids


def _primary(syl: str):
    parses = parse_syllable(syl, dual=False)
    if not parses:
        return None
    return parses[0]


def main() -> int:
    fails: list[str] = []

    def expect(
        syl: str,
        onset: tuple[str, ...],
        nuc: str,
        coda: tuple[str, ...],
        ids: str | None = None,
    ) -> None:
        p = _primary(syl)
        if p is None:
            fails.append(f"PARSE missing {syl!r}")
            return
        got = (p.onset, p.nucleus, p.coda)
        want = (onset, nuc, coda)
        if got != want:
            fails.append(f"PARSE {syl!r}: got={got} want={want}")
            return
        if ids is not None:
            got_ids = to_ids(p)
            if got_ids != ids:
                fails.append(f"IDS {syl!r}: got={got_ids!r} want={ids!r}")

    def reject(syl: str) -> None:
        if _primary(syl) is not None:
            fails.append(f"PARSE should reject {syl!r}")

    # Classical / whole-slot
    expect("gwaa", ("古",), "乍", (), "⿰古乍")
    expect("kwok", ("夸",), "乇", ())
    # Lone lr onset + coda uses ⿲ (not nested like 臼)
    expect("gwas", ("古",), "下", ("厶",), "⿲古下厶")
    # Whole-slot coda
    expect("aagw", (), "乍", ("古",), "⿰乍古")
    # Longer onsets decompose; gw/kw are not stack atoms
    expect("sgwaa", ("厶", "丩", "禾"), "乍", (), "⿰⿳厶丩禾乍")
    expect("skw", ("厶", "臼", "禾"), "", ())
    expect("ngw", ("乂", "禾"), "", ())
    # Four segmental consonants
    reject("gwgw")
    reject("kwkw")

    print(f"failures: {len(fails)}")
    for msg in fails:
        print(" ", msg)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
