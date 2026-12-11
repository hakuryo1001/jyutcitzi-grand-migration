"""One live commit for every shape, tone, and radical.

A shape is one row of ``enumerate_shapes`` (35). The syllable is one the
parser really returns. The commit is what Squirrel inserts: ``to_johab_commit``
plus the radical's selector pair. A closed phonetic is a seat. An unseated
one is the first letter and one continuation selector per later letter. A
tone, when there is one, sits between the phonetic and the pair.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from jczspec.families import Shape, enumerate_shapes
from jczspec.inventory import CONS_LETTERS, TONES_DEFAULT, v_letters
from jczspec.parse import SyllableParse, parse_syllable
from jczspec.selectors import pair_for
from jczspec.syllable_seat import to_johab_commit
from jczspec.wrap_encode import all_semanophore_rows

TONES: tuple[str, ...] = ("", "1", "2", "3", "4", "5", "6", "7", "8")
SECOND_ROMAN = "baa"
SECOND_RADICAL = "亻"

_V = frozenset(v_letters())
_FINALS = None


def _final_glyphs() -> frozenset[str]:
    global _FINALS
    if _FINALS is None:
        from jczspec.inventory import FINALS

        _FINALS = frozenset(FINALS.values())
    return _FINALS


def shape_of(parse: SyllableParse) -> tuple[int, str, int] | None:
    """(onset count, nucleus kind, coda count) for one of the 35 shapes."""
    if parse.is_syllabic or not parse.nucleus and parse.coda:
        return None
    if not parse.nucleus:
        if not parse.onset:
            return None
        return (len(parse.onset), "none", 0)
    if parse.nucleus in _V:
        kind = "V"
    elif parse.nucleus in _final_glyphs():
        kind = "VC"
    else:
        return None
    return (len(parse.onset), kind, len(parse.coda))


@dataclass(frozen=True)
class Exemplar:
    shape: Shape
    roman: str
    parse: SyllableParse


def _onset_romans(n: int) -> list[str]:
    from jczspec.inventory import onset_letters

    keys = sorted(k for k in CONS_LETTERS if k not in ("gw", "kw"))
    if n == 0:
        return [""]
    if n == 1:
        found = []
        for key in sorted(set(keys) | {"gw", "kw", "ng"}):
            glyphs = onset_letters(key)
            if glyphs is not None and len(glyphs) == 1:
                found.append(key)
        return found
    if n == 2:
        return ["wl"] + [a + b for a in keys for b in keys]
    sample = [k for k in keys if len(k) == 1]
    return [a + b + c for a in sample for b in sample for c in sample]


def find_exemplars() -> list[Exemplar]:
    """One toneless parse per shape. Raises if the parser cannot produce one."""
    shapes = {(s.onset_n, s.nucleus, s.coda_n): s for s in enumerate_shapes()}
    found: dict[tuple[int, str, int], Exemplar] = {}

    def consider(roman: str) -> None:
        if len(found) == len(shapes):
            return
        for parse in parse_syllable(roman, dual=True):
            key = shape_of(parse)
            if key is None or key not in shapes or key in found:
                continue
            bare = replace(parse, tone="")
            found[key] = Exemplar(shapes[key], roman, bare)

    for n in (1, 2, 3):
        for roman in _onset_romans(n):
            consider(roman)
            if (n, "none", 0) in found:
                break

    finals = ["a", "aa", "e", "i", "o", "u", "yu", "oe", "am", "aam", "et", "ak", "ing", "oek", "yun"]
    codas = ["", "t", "p", "k", "m", "ng", "st", "pt", "bd", "sdt", "bdt", "pts", "std"]
    for onset_n in range(4):
        if all(key in found for key in shapes if key[0] == onset_n):
            continue
        for onset in _onset_romans(onset_n):
            if all(key in found for key in shapes if key[0] == onset_n):
                break
            for final in finals:
                for coda in codas:
                    consider(f"{onset}{final}{coda}")

    missing = [shapes[key].label for key in shapes if key not in found]
    if missing:
        raise RuntimeError("parser produced no syllable for: " + ", ".join(missing))
    return [found[(s.onset_n, s.nucleus, s.coda_n)] for s in enumerate_shapes()]


def with_tone(parse: SyllableParse, digit: str) -> SyllableParse:
    if not digit:
        return replace(parse, tone="")
    return replace(parse, tone=TONES_DEFAULT[digit])


def commit_text(parse: SyllableParse, radical: str) -> str:
    """Bytes Squirrel commits for this phonetic and radical."""
    pair = pair_for(radical)
    if not pair:
        raise KeyError(f"no selector pair for {radical!r}")
    return to_johab_commit(parse) + pair


def radicals() -> list[str]:
    return [row["char"] for row in all_semanophore_rows()]


def second_square() -> str:
    """The neighbour typed after every square: baa + 亻."""
    chosen = None
    for parse in parse_syllable(SECOND_ROMAN, dual=True):
        if shape_of(parse) == (1, "V", 0):
            chosen = replace(parse, tone="")
            break
    if chosen is None:
        raise RuntimeError(f"{SECOND_ROMAN} has no c[v] parse")
    return commit_text(chosen, SECOND_RADICAL)


def case_label(exemplar: Exemplar, digit: str, radical: str) -> str:
    tone = digit or "0"
    return f"{exemplar.shape.label}|{exemplar.roman}|{tone}|{radical}"


def iter_commits(exemplars: list[Exemplar], rads: list[str]):
    """Yield (label, square) for shape × tone × radical."""
    for exemplar in exemplars:
        for digit in TONES:
            parse = with_tone(exemplar.parse, digit)
            for radical in rads:
                yield case_label(exemplar, digit, radical), commit_text(parse, radical)


def hex_cps(text: str) -> str:
    return ".".join(f"{ord(ch):X}" for ch in text)
