"""Algebraic SPUA-B seats for the closed set (Hangul-style compose/decompose).

Closed shapes: classical duals, remaining-axis c[v]c, unary, nucleus+one coda.
Extended clusters, stacks, multi-coda, and wraps are never seated.

Index tables freeze under spec/seat_indexes.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from .encoding import seat_base, seat_limit
from .families import classify_family
from .inventory import CONSONANT_ATOMS, FINAL_ATOMS, UNARY_MARK, v_letters
from .johab import JCZ_JOINER_ZWJ, to_johab
from .parse import SyllableParse

# Closed-set seats. The whole block is reserved in spec/encoding.json so the
# Ext-B mirror row (U+100000–U+10A6DF) and this block never meet.
SEAT_BASE = seat_base()

_REPO = Path(__file__).resolve().parents[1]
_INDEX_PATH = _REPO / "spec" / "seat_indexes.json"

_INDEX: dict | None = None


def _default_indexes() -> dict:
    consonants = [c for c in CONSONANT_ATOMS if c != "五"]
    finals = list(FINAL_ATOMS)
    vowels = sorted(v_letters())
    # Unary seats: every consonant/final that can take ⺍ (incl. 五).
    unary_letters = list(dict.fromkeys(list(CONSONANT_ATOMS) + finals))
    return {
        "base": SEAT_BASE,
        "consonants": consonants,
        "finals": finals,
        "vowels": vowels,
        "unary_letters": unary_letters,
        "ranges": {
            "dual": {"start": 0, "count": len(consonants) * len(finals)},
            "ra": {
                "start": len(consonants) * len(finals),
                "count": len(consonants) * len(vowels) * len(consonants),
            },
            "nc": {
                "start": (
                    len(consonants) * len(finals)
                    + len(consonants) * len(vowels) * len(consonants)
                ),
                "count": len(finals) * len(consonants),
            },
            "unary": {
                "start": (
                    len(consonants) * len(finals)
                    + len(consonants) * len(vowels) * len(consonants)
                    + len(finals) * len(consonants)
                ),
                "count": len(unary_letters),
            },
        },
    }


def load_indexes(path: Path | None = None) -> dict:
    global _INDEX
    p = path or _INDEX_PATH
    if _INDEX is not None and path is None:
        return _INDEX
    if p.exists():
        data = json.loads(p.read_text(encoding="utf-8"))
    else:
        data = _default_indexes()
    if int(data["base"]) != SEAT_BASE:
        raise RuntimeError(
            f"spec/seat_indexes.json base U+{int(data['base']):04X} "
            f"does not match spec/encoding.json U+{SEAT_BASE:04X}"
        )
    if path is None:
        _INDEX = data
    return data


def write_indexes(path: Path | None = None) -> Path:
    p = path or _INDEX_PATH
    data = _default_indexes()
    used = sum(r["count"] for r in data["ranges"].values())
    if SEAT_BASE + used - 1 > seat_limit():
        raise RuntimeError(
            f"closed set needs {used} seats from U+{SEAT_BASE:04X}, "
            f"past the seat block end U+{seat_limit():04X}"
        )
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    global _INDEX
    _INDEX = data
    return p


def seat_count() -> int:
    idx = load_indexes()
    return sum(r["count"] for r in idx["ranges"].values())


def is_closed_set(parse: SyllableParse) -> bool:
    """True when this phonetic (ignoring tone/wrap) has an algebraic seat."""
    fam = classify_family(parse)
    if fam == "classical":
        return (
            len(parse.onset) == 1
            and bool(parse.nucleus)
            and not parse.coda
            and parse.onset[0] in load_indexes()["consonants"]
            and parse.nucleus in load_indexes()["finals"]
        )
    if fam == "remaining-axis":
        return (
            len(parse.onset) == 1
            and bool(parse.nucleus)
            and len(parse.coda) == 1
            and parse.onset[0] in load_indexes()["consonants"]
            and parse.nucleus in load_indexes()["vowels"]
            and parse.coda[0] in load_indexes()["consonants"]
        )
    if fam == "nucleus-coda":
        return (
            not parse.onset
            and bool(parse.nucleus)
            and len(parse.coda) == 1
            and parse.nucleus in load_indexes()["finals"]
            and parse.coda[0] in load_indexes()["consonants"]
        )
    if fam == "unary":
        atom = parse.nucleus if parse.nucleus else (parse.onset[0] if parse.onset else "")
        return atom in load_indexes()["unary_letters"]
    return False


def compose_seat(parse: SyllableParse) -> int | None:
    """Return seat codepoint for a closed-set phonetic, or None."""
    if not is_closed_set(parse):
        return None
    idx = load_indexes()
    base = int(idx["base"])
    C, F, V, U = idx["consonants"], idx["finals"], idx["vowels"], idx["unary_letters"]
    ranges = idx["ranges"]
    fam = classify_family(parse)

    if fam == "classical":
        i = C.index(parse.onset[0])
        j = F.index(parse.nucleus)
        return base + ranges["dual"]["start"] + i * len(F) + j

    if fam == "remaining-axis":
        i = C.index(parse.onset[0])
        j = V.index(parse.nucleus)
        k = C.index(parse.coda[0])
        return (
            base
            + ranges["ra"]["start"]
            + i * len(V) * len(C)
            + j * len(C)
            + k
        )

    if fam == "nucleus-coda":
        j = F.index(parse.nucleus)
        k = C.index(parse.coda[0])
        return base + ranges["nc"]["start"] + j * len(C) + k

    if fam == "unary":
        atom = parse.nucleus if parse.nucleus else parse.onset[0]
        return base + ranges["unary"]["start"] + U.index(atom)

    return None


def decompose_seat(cp: int) -> str | None:
    """Expand a seat codepoint to letters+ZWJ spelling (no tone)."""
    idx = load_indexes()
    base = int(idx["base"])
    off = cp - base
    if off < 0 or off >= seat_count():
        return None
    C, F, V, U = idx["consonants"], idx["finals"], idx["vowels"], idx["unary_letters"]
    ranges = idx["ranges"]
    j = JCZ_JOINER_ZWJ

    def letter(atom: str) -> str:
        from .johab import letter_char

        return letter_char(atom)

    dual_end = ranges["dual"]["start"] + ranges["dual"]["count"]
    ra_end = ranges["ra"]["start"] + ranges["ra"]["count"]
    nc_end = ranges["nc"]["start"] + ranges["nc"]["count"]

    if off < dual_end:
        local = off - ranges["dual"]["start"]
        i, fj = divmod(local, len(F))
        return letter(C[i]) + j + letter(F[fj])

    if off < ra_end:
        local = off - ranges["ra"]["start"]
        i, rem = divmod(local, len(V) * len(C))
        vj, ck = divmod(rem, len(C))
        return letter(C[i]) + j + letter(V[vj]) + j + letter(C[ck])

    if off < nc_end:
        local = off - ranges["nc"]["start"]
        fj, ck = divmod(local, len(C))
        return letter(F[fj]) + j + letter(C[ck])

    local = off - ranges["unary"]["start"]
    if local < 0 or local >= len(U):
        return None
    return letter(UNARY_MARK) + j + letter(U[local])


def compose(parse: SyllableParse) -> str | None:
    """Seat character for closed-set phonetic (no tone), or None."""
    cp = compose_seat(parse)
    return chr(cp) if cp is not None else None


def decompose(text: str) -> str:
    """Replace any seat codepoints in text with letters+ZWJ spellings.

    Combining tones after seats are preserved.
    """
    idx = load_indexes()
    base = int(idx["base"])
    end = base + seat_count()
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if base <= cp < end:
            spelling = decompose_seat(cp)
            if spelling is not None:
                out.append(spelling)
                continue
        out.append(ch)
    return "".join(out)


def to_johab_commit(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | None = None,
) -> str:
    """IME commit form.

    A closed-set phonetic is one seat, plus the tone when there is one.
    An unseated phonetic is the first letter, one continuation selector per
    later letter, then the tone. The radical pair, when there is one, is
    appended by the IME after this phonetic. Wraps are never seated.
    """
    if wrapped_semanophore:
        return to_johab(parse, wrapped_semanophore=wrapped_semanophore)
    seat = compose(parse)
    if seat is None:
        spelled = to_johab(parse)
        from .continuations import pack_open

        packed = pack_open(spelled)
        return spelled if packed is None else packed
    if parse.tone:
        return seat + parse.tone
    return seat


def iter_all_seats() -> list[int]:
    base = int(load_indexes()["base"])
    return list(range(base, base + seat_count()))


def seat_expansion_pairs() -> list[tuple[int, str]]:
    """(seat_cp, decomposed spelling) for every seat — for font ccmp."""
    return [(cp, decompose_seat(cp) or "") for cp in iter_all_seats()]
