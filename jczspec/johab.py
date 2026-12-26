"""SPUA-B letter seats and johab text encoding (letters + joiner + Mn tone)."""

from __future__ import annotations

import json
from pathlib import Path

from .encoding import joiner_cp, letter_range
from .inventory import (
    ALL_ATOMS,
    LEGACY_TONE_ATOMS,
    ROLE,
    TONE_ATOMS,
    TONE_DRAW_ATOM,
    TONE_MN_FROM_LEGACY,
    UNARY_MARK,
    tone_draw_atom,
)
from .parse import SyllableParse

# U+200D stays a cmap alias. The live joiner is the dedicated seat in spec/letters.json.
JCZ_JOINER_ZWJ = "\u200d"
JCZ_JOINER_ZWJ_CP = 0x200D
# Back-compat name for the ZWJ alias.
JCZ_JOINER_PROTOTYPE = JCZ_JOINER_ZWJ

LETTER_BASE = letter_range()[0]
LETTERS_PATH = Path(__file__).resolve().parents[1] / "spec" / "letters.json"


def _read_letters(path: Path | None = None) -> dict:
    path = path or LETTERS_PATH
    if not path.is_file():
        return {"letters": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _rows_to_table(data: dict) -> dict[str, int]:
    """atom → codepoint, plus ``__DEDICATED_JOINER__``, in file order."""
    table: dict[str, int] = {}
    for row in data.get("letters") or []:
        if row.get("role") == "J":
            table["__DEDICATED_JOINER__"] = int(row["cp"])
            continue
        atom = row.get("atom")
        if isinstance(atom, str):
            table[atom] = int(row["cp"])
    if "__DEDICATED_JOINER__" not in table:
        raise RuntimeError("spec/letters.json has no joiner row")
    return table


def _validate_table(table: dict[str, int]) -> None:
    missing = [atom for atom in ALL_ATOMS if atom not in table]
    if missing:
        raise RuntimeError(
            "spec/letters.json is missing "
            + " ".join(missing)
            + "; run write-letters to append them"
        )
    lo, hi = letter_range()
    joiner = table["__DEDICATED_JOINER__"]
    if joiner != joiner_cp():
        raise RuntimeError(
            f"joiner U+{joiner:04X} does not match spec/encoding.json U+{joiner_cp():04X}"
        )
    seen: dict[int, str] = {}
    for atom, cp in table.items():
        if not lo <= cp <= hi:
            raise RuntimeError(f"{atom} U+{cp:04X} is outside the letter block")
        prev = seen.get(cp)
        if prev is not None:
            raise RuntimeError(f"U+{cp:04X} is both {prev} and {atom}")
        seen[cp] = atom


def _table_with_appends(data: dict) -> dict[str, int]:
    """File rows, plus any inventory atom not yet assigned.

    New letters take the next free codepoint after the joiner, inside the
    letter block. Existing codepoints are never changed.
    """
    table = _rows_to_table(data)
    _lo, hi = letter_range()
    used = set(table.values())
    nxt = max(used) + 1
    for atom in ALL_ATOMS:
        if atom in table:
            continue
        while nxt in used:
            nxt += 1
        if nxt > hi:
            raise RuntimeError("letter block is full; spec/encoding.json has no room")
        table[atom] = nxt
        used.add(nxt)
        nxt += 1
    _validate_table(table)
    return table


def _seat_table() -> dict[str, int]:
    table = _rows_to_table(_read_letters())
    _validate_table(table)
    return table


_SEATS: dict[str, int] | None = None


def seats() -> dict[str, int]:
    global _SEATS
    if _SEATS is None:
        _SEATS = _seat_table()
    return _SEATS


def letter_cp(atom: str) -> int:
    """SPUA seat for a letter / unary / legacy tone atom."""
    if atom in TONE_DRAW_ATOM:
        # Live Mn mark: no SPUA seat; callers should use ord(atom).
        raise KeyError(f"Mn tone mark {atom!r} has no SPUA seat; use the codepoint")
    return seats()[atom]


def letter_char(atom: str) -> str:
    if atom in TONE_ATOMS or atom in TONE_DRAW_ATOM:
        return atom if atom in TONE_ATOMS else TONE_MN_FROM_LEGACY.get(atom, atom)
    return chr(letter_cp(atom))


def dedicated_joiner_cp() -> int:
    return seats()["__DEDICATED_JOINER__"]


# Live joiner. U+200D remains JCZ_JOINER_ZWJ, a cmap alias.
JCZ_JOINER_CP = dedicated_joiner_cp()
JCZ_JOINER = chr(JCZ_JOINER_CP)


def _normalize_wrap_arg(
    wrapped_semanophore: str | tuple[str, str] | None,
) -> tuple[str | None, str | None]:
    """Return (char, wrap). wrap may be None (= default slot for char)."""
    if wrapped_semanophore is None:
        return None, None
    if isinstance(wrapped_semanophore, tuple):
        ch, wrap = wrapped_semanophore
        return ch, wrap
    return wrapped_semanophore, None


def _phonetic_atoms(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
) -> list[str]:
    """Phonetic atoms for a block (no tone). Semanophore char is last when wrapped."""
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
    ch, _wrap = _normalize_wrap_arg(wrapped_semanophore)
    if ch:
        items.append(ch)
    return items


def _block_atoms(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
) -> list[str]:
    """Phonetic atoms (+ optional tone mark atom) for a block; no joiner."""
    items = _phonetic_atoms(parse, wrapped_semanophore=wrapped_semanophore)
    if parse.tone:
        items.append(parse.tone)
    return items


def _encode_atom(
    atom: str,
    *,
    wrapped_semanophore: str | tuple[str, str] | None,
) -> str:
    ch, wrap = _normalize_wrap_arg(wrapped_semanophore)
    if ch and atom == ch:
        from .wrap_encode import encode_semanophore

        return encode_semanophore(ch, wrap)
    if atom in TONE_ATOMS:
        return atom
    if atom in TONE_MN_FROM_LEGACY:
        return TONE_MN_FROM_LEGACY[atom]
    if atom in LEGACY_TONE_ATOMS:
        return TONE_MN_FROM_LEGACY.get(atom, atom)
    return letter_char(atom)


def to_johab(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
    use_dedicated_joiner: bool = True,
) -> str:
    """Encode a block as SPUA-B letters joined by J, then optional Mn tone.

    Live default joiner is the dedicated SPUA seat (cmap alias of ``jcz.J``).
    ``U+200D`` still maps to the same glyph; it splits into multiple johab
    CTRuns under Playfair / PingFang default cascade. Tone is a combining
    mark appended with no joiner.     ``wrapped_semanophore`` is a radical char,
    or ``(char, wrap_slot)``. The slot, when given, must be that radical's
    dictated slot. Committed text is the frozen display mirror only.
    Pass use_dedicated_joiner=False to emit ZWJ (old documents / alias tests).
    """
    j = chr(dedicated_joiner_cp()) if use_dedicated_joiner else JCZ_JOINER_ZWJ
    # Phonetics only (no wrap). FEA wrap rules expect:
    #   letters + J + … + [Mn tone] + J + radical[+VS]
    ch, wrap = _normalize_wrap_arg(wrapped_semanophore)
    phon_only = _phonetic_atoms(parse, wrapped_semanophore=None)
    chars = [_encode_atom(a, wrapped_semanophore=None) for a in phon_only]
    text = j.join(chars) if chars else ""
    if parse.tone:
        tone = parse.tone
        if tone in LEGACY_TONE_ATOMS:
            tone = TONE_MN_FROM_LEGACY[tone]
        text += tone
    if ch:
        from .wrap_encode import encode_semanophore

        sem = encode_semanophore(ch, wrap)
        text = text + j + sem if text else sem
    return text


def _linear_letters(parse: SyllableParse) -> str:
    """Hanzi letters and an Mn tone, with the unary mark omitted."""
    chars: list[str] = []
    for a in _block_atoms(parse, wrapped_semanophore=None):
        if a == UNARY_MARK:
            continue
        if a in TONE_ATOMS:
            chars.append(a)
        elif a in TONE_MN_FROM_LEGACY:
            chars.append(TONE_MN_FROM_LEGACY[a])
        elif a in LEGACY_TONE_ATOMS:
            chars.append(TONE_MN_FROM_LEGACY.get(a, a))
        else:
            chars.append(a)
    return "".join(chars)


def _attach_linear_radical(
    body: str,
    wrapped_semanophore: str | tuple[str, str] | None,
) -> str:
    """Place one real radical glyph before or after ``body``.

    The side is the radical's dictated slot in ``linear_side``. A caller-supplied
    slot that is not that slot is refused. The radical is the real character.
    """
    ch, wrap = _normalize_wrap_arg(wrapped_semanophore)
    if not ch:
        return body
    from .encoding import linear_side
    from .wrap_encode import dictated_slot

    slot = dictated_slot(ch)
    if wrap is not None and wrap != slot:
        raise ValueError(f"spatial rule for {ch!r} is {slot}, not {wrap}")
    if slot is None:
        raise ValueError(f"no spatial rule for {ch!r}")
    try:
        side = linear_side(slot)
    except KeyError as exc:
        raise ValueError(f"no linear side for slot {slot}") from exc
    if side == "front":
        return ch + body
    return body + ch


def to_johab_linear(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
) -> str:
    """Hanzi letters (+ Mn tone) with no joiner and no unary mark.

    Linear orthography is the letters themselves (禾, 円, 乍, …), not SPUA
    seats and not ⺍. A semanophore is the real radical, one full glyph, before
    the letters or after them. Composed commits stay on to_johab / to_johab_commit.
    """
    return _attach_linear_radical(_linear_letters(parse), wrapped_semanophore)


def to_johab_linear_span(
    parses: list[SyllableParse],
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
) -> str:
    """Toneless linear letters of each syllable, then one radical on its side.

    The caller picks one parse per syllable (classical when that parse exists).
    Tones on the parses are dropped. The radical is placed once for the span.
    """
    from dataclasses import replace

    body = "".join(to_johab_linear(replace(parse, tone="")) for parse in parses)
    return _attach_linear_radical(body, wrapped_semanophore)


def to_johab_spelling(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
    use_dedicated_joiner: bool = True,
) -> str:
    """Decomposed interchange form (alias of to_johab)."""
    return to_johab(
        parse,
        wrapped_semanophore=wrapped_semanophore,
        use_dedicated_joiner=use_dedicated_joiner,
    )


def _payload_from_table(table: dict[str, int]) -> dict:
    from .inventory import INITIAL_MODE

    rows = []
    for atom, cp in table.items():
        if atom == "__DEDICATED_JOINER__":
            rows.append(
                {
                    "atom": None,
                    "role": "J",
                    "cp": cp,
                    "cp_hex": hex(cp),
                    "name": "jcz.J.dedicated",
                    "note": "live dedicated joiner seat; U+200D remains a cmap alias",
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
                "idc": INITIAL_MODE.get(atom),
            }
        )
    tone_rows = [
        {
            "atom": mn,
            "role": "T",
            "cp": ord(mn),
            "cp_hex": hex(ord(mn)),
            "name": f"jcz.T.{ord(mn):04X}",
            "draw": tone_draw_atom(mn),
            "note": "live combining tone mark (Mn)",
        }
        for mn in TONE_ATOMS
    ]
    joiner = table["__DEDICATED_JOINER__"]
    return {
        "letter_base": LETTER_BASE,
        "joiner_live": hex(joiner),
        "joiner_prototype": hex(JCZ_JOINER_ZWJ_CP),
        "joiner_dedicated": hex(joiner),
        "tones_live": [hex(ord(m)) for m in TONE_ATOMS],
        "letters": rows,
        "tone_marks": tone_rows,
    }


def letters_json_payload() -> dict:
    return _payload_from_table(seats())


def write_letters_json(path: Path) -> Path:
    """Rewrite letters.json without renumbering.

    An inventory atom with no row is appended after the joiner. A codepoint
    already in the file stays on that atom.
    """
    global _SEATS
    table = _table_with_appends(_read_letters(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_payload_from_table(table), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _SEATS = None
    return path
