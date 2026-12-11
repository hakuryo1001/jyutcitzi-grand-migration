"""Radical selector pairs.

A wrapped square that should delete as one character is the phonetic, the
tone, and two ideographic variation selectors. The pair names the radical.
The slot and the thickness stay the radical's rule. The joiner plus display
mirror still shapes.

Assignments live in spec/radical_selectors.json and are append-only.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from .encoding import selector_block
from .johab import JCZ_JOINER, JCZ_JOINER_ZWJ, dedicated_joiner_cp

REPO = Path(__file__).resolve().parents[1]
TABLE_PATH = REPO / "spec" / "radical_selectors.json"

_INDEX: dict[str, int] | None = None
_BY_PAIR: dict[tuple[int, int], str] | None = None
_SEAT_BY_SPELLING: dict[str, str] | None = None


class HalfSelector(ValueError):
    """One selector of a pair, with no radical to read."""


def _load() -> dict[str, int]:
    global _INDEX, _BY_PAIR
    if _INDEX is not None:
        return _INDEX
    data = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    start, count = selector_block()
    file_start = int(data["start"], 16)
    file_count = int(data["count"])
    if file_start != start or file_count != count:
        raise AssertionError(
            "spec/radical_selectors.json does not match the selector block "
            "in spec/encoding.json"
        )
    index: dict[str, int] = {}
    seen: dict[int, str] = {}
    for row in data["assignments"]:
        ch = row["char"]
        cp = int(row["cp"], 16)
        i = int(row["index"])
        if len(ch) != 1 or ord(ch) != cp:
            raise AssertionError(f"selector row {row!r} does not match its code point")
        if ch in index:
            raise AssertionError(f"radical {ch!r} has two selector indexes")
        if i in seen:
            raise AssertionError(f"selector index {i} is used twice")
        if i < 0 or i >= count * count:
            raise AssertionError(f"selector index {i} does not fit in the block")
        index[ch] = i
        seen[i] = ch
    if seen and set(seen) != set(range(len(seen))):
        raise AssertionError("selector indexes are not an append-only prefix")
    _INDEX = index
    _BY_PAIR = {codes(i): ch for ch, i in index.items()}
    return _INDEX


def codes(index: int) -> tuple[int, int]:
    """The two variation-selector code points for an assignment index."""
    start, count = selector_block()
    hi, lo = divmod(int(index), count)
    return start + hi, start + lo


def glyph_name(cp: int) -> str:
    return f"jcz.vs.{cp:05X}"


def index_for(char: str) -> int | None:
    if len(char) != 1:
        return None
    return _load().get(char)


def pair_for(char: str) -> str | None:
    """Two variation selectors naming this radical, or None when it has no index."""
    i = index_for(char)
    if i is None:
        return None
    a, b = codes(i)
    return chr(a) + chr(b)


def radical_for_pair(text: str) -> str | None:
    """The radical named by a two-selector string, or None."""
    if len(text) != 2:
        return None
    _load()
    assert _BY_PAIR is not None
    return _BY_PAIR.get((ord(text[0]), ord(text[1])))


def is_selector(cp: int) -> bool:
    start, count = selector_block()
    return start <= cp < start + count


def iter_pairs(semanophores: list[dict]):
    """Rows the font can rewrite: selectors plus the semanophore glyph name."""
    for s in semanophores:
        ch = s.get("char") or ""
        i = index_for(ch)
        if i is None:
            continue
        cp1, cp2 = codes(i)
        yield {
            "char": ch,
            "cp1": cp1,
            "cp2": cp2,
            "g1": glyph_name(cp1),
            "g2": glyph_name(cp2),
            "sem": f"jcz.sem.{int(s['cp']):04X}.{s['wrap']}",
        }


def selector_codepoints(semanophores: list[dict]) -> list[tuple[int, str]]:
    """Distinct (code point, glyph name) pairs these radicals need in the cmap."""
    found: dict[int, str] = {}
    for row in iter_pairs(semanophores):
        found[row["cp1"]] = row["g1"]
        found[row["cp2"]] = row["g2"]
    return sorted(found.items())


def missing_selectors(semanophores: list[dict]) -> list[str]:
    return [s["char"] for s in semanophores if index_for(s.get("char") or "") is None]


def _seat_by_spelling() -> dict[str, str]:
    global _SEAT_BY_SPELLING
    if _SEAT_BY_SPELLING is None:
        from .syllable_seat import decompose_seat, iter_all_seats

        joiner = chr(dedicated_joiner_cp())
        table: dict[str, str] = {}
        for cp in iter_all_seats():
            spelling = decompose_seat(cp)
            if not spelling:
                continue
            table[spelling.replace(JCZ_JOINER_ZWJ, joiner)] = chr(cp)
        _SEAT_BY_SPELLING = table
    return _SEAT_BY_SPELLING


def _to_seat(phonetic: str) -> tuple[str, str]:
    """Return (spelling, how) where how is seat, reseated, or open."""
    body = phonetic
    tones: list[str] = []
    while body and unicodedata.category(body[-1]) == "Mn":
        tones.append(body[-1])
        body = body[:-1]
    tone = "".join(reversed(tones))
    from .encoding import span

    lo, hi = span("seats")
    if len(body) == 1 and lo <= ord(body) <= hi:
        return body + tone, "seat"
    seat = _seat_by_spelling().get(body.replace(JCZ_JOINER_ZWJ, JCZ_JOINER))
    if seat is not None:
        return seat + tone, "reseated"
    return phonetic, "open"


def upgrade_wraps(text: str) -> tuple[str, dict[str, int]]:
    """Rewrite joiner + mirror wraps as a seat, when one exists, plus a selector pair.

    A letter cluster with no seat keeps its letters. The wrap joiner and the
    mirror still become the selector pair, attached to the last letter.
    """
    from .wrap_encode import decode_mirror

    stats = {"seat": 0, "reseated": 0, "packed": 0, "open": 0}
    out: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            out.append("".join(buf))
            buf.clear()

    chars = list(text)
    i = 0
    n = len(chars)
    while i < n:
        ch = chars[i]
        nxt = chars[i + 1] if i + 1 < n else ""
        if ch in (JCZ_JOINER, JCZ_JOINER_ZWJ) and decode_mirror(nxt):
            radical = decode_mirror(nxt)
            pair = pair_for(radical or "")
            phonetic = "".join(buf)
            buf.clear()
            spelling, how = _to_seat(phonetic)
            if pair is None or radical is None:
                stats["open"] += 1
                out.append(phonetic + ch + nxt)
            elif how == "open":
                from .continuations import pack_open

                packed = pack_open(phonetic)
                if packed is None:
                    stats["open"] += 1
                    out.append(phonetic + ch + nxt)
                else:
                    stats["packed"] = stats.get("packed", 0) + 1
                    out.append(packed + pair)
            else:
                stats[how] += 1
                out.append(spelling + pair)
            i += 2
            continue
        if ch.isspace() or (unicodedata.category(ch).startswith("L") and not _johab(ch)):
            flush()
            out.append(ch)
            i += 1
            continue
        buf.append(ch)
        i += 1
    flush()
    return "".join(out), stats


def _johab(ch: str) -> bool:
    cp = ord(ch)
    if is_selector(cp):
        return True
    if ch in (JCZ_JOINER, JCZ_JOINER_ZWJ):
        return True
    if unicodedata.category(ch) == "Mn":
        return True
    from .encoding import span

    for name in ("seats", "letters"):
        lo, hi = span(name)
        if lo <= cp <= hi:
            return True
    return False
