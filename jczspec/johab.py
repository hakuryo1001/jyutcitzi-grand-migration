"""SPUA-B letter seats and johab text encoding (letters + joiner + Mn tone)."""

from __future__ import annotations

import json
from pathlib import Path

from .inventory import (
    ALL_ATOMS,
    CONSONANT_ATOMS,
    FINAL_ATOMS,
    LEGACY_TONE_ATOMS,
    ROLE,
    TONE_ATOMS,
    TONE_DRAW_ATOM,
    TONE_MN_FROM_LEGACY,
    UNARY_MARK,
)
from .parse import SyllableParse

# Live joiner for RIME / transliterate / samples (invisible in linear fallback).
JCZ_JOINER_ZWJ = "\u200d"
JCZ_JOINER_ZWJ_CP = 0x200D
JCZ_JOINER = JCZ_JOINER_ZWJ
JCZ_JOINER_CP = JCZ_JOINER_ZWJ_CP
# Back-compat alias.
JCZ_JOINER_PROTOTYPE = JCZ_JOINER_ZWJ

LETTER_BASE = 0x10F000
# Layout: consonants, finals, unary, legacy tones, reserved dedicated joiner seat.
DEDICATED_JOINER_OFFSET = len(ALL_ATOMS)  # one past last letter/legacy-tone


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
    for a in LEGACY_TONE_ATOMS:
        table[a] = cp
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
    mark appended with no joiner. ``wrapped_semanophore`` is a radical char,
    or ``(char, wrap_slot)`` for a non-default slot (emits char + VS).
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


def to_johab_linear(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
) -> str:
    """Hanzi letters (+ Mn tone) with no joiner and no unary mark.

    Linear orthography is the letters themselves (禾, 円, 乍, …), not SPUA
    seats and not ⺍. Composed commits stay on to_johab / to_johab_commit.
    """
    ch, wrap = _normalize_wrap_arg(wrapped_semanophore)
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
    if ch:
        from .wrap_encode import vs_for_wrap

        selector = vs_for_wrap(ch, wrap) if wrap else None
        chars.append(ch if selector is None else ch + selector)
    return "".join(chars)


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
                    "note": "reserved dedicated joiner seat; live text uses ZWJ",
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
    from .inventory import INITIAL_MODE

    for r in rows:
        if r["atom"] in INITIAL_MODE:
            r["idc"] = INITIAL_MODE[r["atom"]]
    tone_rows = [
        {
            "atom": mn,
            "role": "T",
            "cp": ord(mn),
            "cp_hex": hex(ord(mn)),
            "name": f"jcz.T.{ord(mn):04X}",
            "draw": TONE_DRAW_ATOM[mn],
            "note": "live combining tone mark (Mn)",
        }
        for mn in TONE_ATOMS
    ]
    return {
        "letter_base": LETTER_BASE,
        "joiner_live": hex(dedicated_joiner_cp()),
        "joiner_prototype": hex(JCZ_JOINER_ZWJ_CP),
        "joiner_dedicated": hex(dedicated_joiner_cp()),
        "tones_live": [hex(ord(m)) for m in TONE_ATOMS],
        "letters": rows,
        "tone_marks": tone_rows,
    }


def write_letters_json(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(letters_json_payload(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path
