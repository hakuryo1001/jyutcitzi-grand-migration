"""SPUA-B letter seats and johab text encoding (letters + joiner)."""

from __future__ import annotations

import json
from pathlib import Path

from .inventory import ALL_ATOMS, CONSONANT_ATOMS, FINAL_ATOMS, ROLE, UNARY_MARK
from .parse import SyllableParse

# Prototype joiner (D3). Dedicated SPUA-B joiner is a build switch.
JCZ_JOINER = "\u200d"
JCZ_JOINER_CP = 0x200D

LETTER_BASE = 0x10F000
# Layout: consonants, finals, unary mark, reserved dedicated joiner seat.
DEDICATED_JOINER_OFFSET = len(ALL_ATOMS)  # one past last letter


def _seat_table() -> dict[str, int]:
    table: dict[str, int] = {}
    cp = LETTER_BASE
    for a in CONSONANT_ATOMS:
        table[a] = cp
        cp += 1
    for a in FINAL_ATOMS:
        table[a] = cp
        cp += 1
    table[UNARY_MARK] = cp
    cp += 1
    table["__DEDICATED_JOINER__"] = LETTER_BASE + DEDICATED_JOINER_OFFSET
    return table


_SEATS: dict[str, int] | None = None


def seats() -> dict[str, int]:
    global _SEATS
    if _SEATS is None:
        _SEATS = _seat_table()
    return _SEATS


def letter_cp(atom: str) -> int:
    return seats()[atom]


def letter_char(atom: str) -> str:
    return chr(letter_cp(atom))


def dedicated_joiner_cp() -> int:
    return seats()["__DEDICATED_JOINER__"]


def to_johab(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | None = None,
    use_dedicated_joiner: bool = False,
) -> str:
    """Encode a block as SPUA-B letters joined by J; optional J + semanophore."""
    j = chr(dedicated_joiner_cp()) if use_dedicated_joiner else JCZ_JOINER
    items: list[str] = []
    fam_needs_unary = (
        parse.is_syllabic
        or (not parse.onset and parse.nucleus and not parse.coda)
        or (len(parse.onset) == 1 and not parse.nucleus and not parse.coda)
    )
    if fam_needs_unary:
        atom = parse.nucleus if parse.nucleus else parse.onset[0]
        items = [UNARY_MARK, atom]
    else:
        items = list(parse.onset)
        if parse.nucleus:
            items.append(parse.nucleus)
        items.extend(parse.coda)
    chars = [letter_char(a) for a in items]
    text = j.join(chars)
    if wrapped_semanophore:
        text = text + j + wrapped_semanophore
    if parse.tone:
        text = text + parse.tone
    return text


def letters_json_payload() -> dict:
    rows = []
    for atom, cp in seats().items():
        if atom == "__DEDICATED_JOINER__":
            rows.append(
                {
                    "atom": None,
                    "role": "J",
                    "cp": cp,
                    "cp_hex": hex(cp),
                    "name": "jcz.J.dedicated",
                    "note": "reserved dedicated joiner seat (D3 fallback)",
                }
            )
            continue
        rows.append(
            {
                "atom": atom,
                "role": ROLE[atom],
                "cp": cp,
                "cp_hex": hex(cp),
                "name": f"jcz.L.{atom}",
                "idc": None,
            }
        )
    # attach classical IDC for consonants
    from .inventory import INITIAL_MODE

    for r in rows:
        if r["atom"] in INITIAL_MODE:
            r["idc"] = INITIAL_MODE[r["atom"]]
    return {
        "letter_base": LETTER_BASE,
        "joiner_prototype": hex(JCZ_JOINER_CP),
        "letters": rows,
    }


def write_letters_json(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(letters_json_payload(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path
