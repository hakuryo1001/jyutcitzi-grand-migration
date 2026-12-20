#!/usr/bin/env python3
"""Fail if any inventory or lab key is rejected by the Johab encoder.

Empty ``jcz_keys`` (the zero-initial row) are skipped. A space is two blocks;
each token must encode as a composed seat and as linear letters.

    PYTHONPATH=. python teochew-hakka/check_mapping.py
"""

from __future__ import annotations

import sys

from jczspec.inventory import FINALS, V_FINALS, v_letters
from jczspec.parse import parse_syllable

import spell

_VOWELS = v_letters()
_VC = {FINALS[roman] for roman in FINALS if roman not in V_FINALS}


def _proposal2(token: str, where: str, failures: list[str]) -> str:
    """Return ``vowel`` or ``consonant`` after checking the proposal-2 parse."""
    parses = parse_syllable(token)
    if not parses:
        failures.append(f"{where}: rejected key {token!r}")
        return "consonant"
    first = parses[0]
    chosen = spell.v_parse(token)
    nucleus = first.nucleus
    if nucleus in _VOWELS or nucleus in _VC:
        if chosen is None:
            failures.append(f"{where}: {token} has no [c][c][c][v][c][c][c] spelling")
            return "consonant"
        atoms = spell._phonetic_atoms(chosen)
        if chosen.nucleus not in _VOWELS or any(atom in _VC for atom in atoms):
            failures.append(f"{where}: {token} proposal 2 still uses a [vc] letter")
        if (chosen.onset, chosen.nucleus, chosen.coda) == (
            first.onset,
            first.nucleus,
            first.coda,
        ):
            try:
                if spell.jcz_ipa(token, "final", 2) != spell.jcz_ipa(token, "final", 1):
                    failures.append(f"{where}: {token} proposal 2 IPA drifted from proposal 1")
            except ValueError as exc:
                failures.append(f"{where}: {exc}")
        try:
            linear = spell.spell_token(token, 2)[1]
        except ValueError as exc:
            failures.append(f"{where}: {exc}")
            return "vowel"
        if any(char in _VC for char in linear):
            failures.append(f"{where}: {token} linear proposal 2 contains a [vc] letter")
        return "vowel"
    return "consonant"


def main() -> int:
    failures: list[str] = []
    counts = {lang: 0 for lang in spell.LANGUAGES}
    vowels = {lang: 0 for lang in spell.LANGUAGES}
    consonants = {lang: 0 for lang in spell.LANGUAGES}
    for lang in spell.LANGUAGES:
        for index, row in enumerate(spell.mapping_rows(lang), start=2):
            keys = (row.get("jcz_keys") or "").strip()
            expected = spell.jcz_ipa(keys, row.get("type") or "") if keys else ""
            stored = (row.get("jcz_ipa") or "").strip()
            if stored != expected:
                failures.append(
                    f"{lang} mapping line {index}: jcz_ipa {stored!r} != {expected!r}"
                )
        for where, keys in spell.keyed_cells(lang):
            for token in keys.split():
                counts[lang] += 1
                try:
                    spell.spell_token(token)
                except ValueError as exc:
                    failures.append(f"{where}: {exc}")
                kind = _proposal2(token, where, failures)
                if kind == "vowel":
                    vowels[lang] += 1
                else:
                    consonants[lang] += 1
    for lang, count in counts.items():
        print(
            f"{lang} {count} tokens, proposal 2: {vowels[lang]} with [v], "
            f"{consonants[lang]} consonant"
        )
    if failures:
        print(f"{len(failures)} rejected")
        for line in failures:
            print(line)
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
