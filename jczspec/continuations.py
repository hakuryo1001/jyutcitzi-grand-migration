"""Open-cluster spelling that deletes as one character.

The first letter stays a base. Each further letter is one variation selector
from spec/letter_continuations.json. The tone, when there is one, follows.
The radical pair follows that. Variation selectors extend the first letter, so
the square is one grapheme.

U+E0100 and U+E0101 are not used here. They begin radical pairs, and the font
consumes a radical pair before it reads a letter selector.
"""

from __future__ import annotations

import json
from pathlib import Path

from .inventory import TONE_ATOMS
from .johab import JCZ_JOINER, JCZ_JOINER_ZWJ, letter_cp, seats

REPO = Path(__file__).resolve().parents[1]
TABLE_PATH = REPO / "spec" / "letter_continuations.json"

_BY_ATOM: dict[str, int] | None = None
_BY_CP: dict[int, int] | None = None
_ATOM_BY_CP: dict[int, str] | None = None
_TONES = set(TONE_ATOMS)


def _load() -> dict[str, int]:
    global _BY_ATOM, _BY_CP
    if _BY_ATOM is not None:
        return _BY_ATOM
    data = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    by_atom: dict[str, int] = {}
    by_cp: dict[int, int] = {}
    seen_marks: set[int] = set()
    for row in data["assignments"]:
        atom = row["char"]
        cp = int(row["cp"], 16)
        mark = int(row["mark"], 16)
        if len(atom) != 1 or letter_cp(atom) != cp:
            raise AssertionError(f"continuation row {row!r} does not match its letter")
        if mark in (0xE0100, 0xE0101) or not 0xE0100 <= mark <= 0xE01EF:
            raise AssertionError(f"continuation mark U+{mark:04X} is outside the letter range")
        if mark in seen_marks:
            raise AssertionError(f"continuation mark U+{mark:04X} is used twice")
        by_atom[atom] = mark
        by_cp[cp] = mark
        seen_marks.add(mark)
    _BY_ATOM = by_atom
    _BY_CP = by_cp
    return _BY_ATOM


def mark_for(atom: str) -> int | None:
    if len(atom) != 1:
        return None
    return _load().get(atom)


def mark_for_cp(cp: int) -> int | None:
    _load()
    assert _BY_CP is not None
    return _BY_CP.get(cp)


def _atom_by_cp() -> dict[int, str]:
    global _ATOM_BY_CP
    if _ATOM_BY_CP is None:
        _ATOM_BY_CP = {
            cp: atom
            for atom, cp in seats().items()
            if atom != "__DEDICATED_JOINER__"
        }
    return _ATOM_BY_CP


def pack_open(phonetic: str) -> str | None:
    """Pack a joiner-spelled phonetic into first letter + continuation selectors.

    Returns None when the phonetic is a single letter or a letter has no selector.
    A trailing tone is kept after the selectors.
    """
    body = phonetic.replace(JCZ_JOINER_ZWJ, JCZ_JOINER)
    tones: list[str] = []
    while body and body[-1] in _TONES:
        tones.append(body[-1])
        body = body[:-1]
    parts = body.split(JCZ_JOINER) if body else []
    if len(parts) < 2:
        return None
    out = [parts[0]]
    by_cp = _atom_by_cp()
    for part in parts[1:]:
        if len(part) != 1:
            return None
        mark = mark_for(by_cp.get(ord(part), ""))
        if mark is None:
            return None
        out.append(chr(mark))
    out.extend(reversed(tones))
    return "".join(out)
