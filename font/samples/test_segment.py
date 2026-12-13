#!/usr/bin/env python3
"""Python twin of font/samples/segment.js — one square per wrap.

Usage (from repo root):
  python font/samples/test_segment.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from jczspec import parse_syllable
from jczspec.johab import JCZ_JOINER_ZWJ, to_johab
from jczspec.syllable_seat import to_johab_commit

def _span(name: str) -> tuple[int, int]:
    data = json.loads((REPO / "spec" / "encoding.json").read_text(encoding="utf-8"))
    row = next(item for item in data["reserved_spans"] if item["name"] == name)
    return int(row["start"], 16), int(row["end"], 16)


def _mirror_spans() -> list[tuple[int, int]]:
    data = json.loads((REPO / "spec" / "encoding.json").read_text(encoding="utf-8"))
    spans = []
    for row in data["mirror_blocks"]:
        start, end, base = int(row["start"], 16), int(row["end"], 16), int(row["base"], 16)
        spans.append((base, base + (end - start)))
    spill = data["spill"]
    spans.append((int(spill["base"], 16), int(spill["limit"], 16)))
    return spans


SEAT_LO, SEAT_HI = _span("seats")
LETTER_LO, LETTER_HI = _span("letters")
MIRROR_SPANS = _mirror_spans()
_ENC = json.loads((REPO / "spec" / "encoding.json").read_text(encoding="utf-8"))
JOINER = chr(int(_ENC["letters"]["joiner"], 16))
ZWJ = JCZ_JOINER_ZWJ
MN = frozenset(
    ["\u0315", "\u0301", "\u0300", "\u0308", "\u030b", "\u3099", "\u0304", "\u030e"]
)
VS1 = "\ufe00"
# Extra wrap atoms in data/semanophores/all.json (SIP / TIP).
EXT_RADICAL = "\U00030002"  # 𰀂


def is_whitespace(ch: str) -> bool:
    return ch in (" ", "\n", "\t")


def is_vs(ch: str) -> bool:
    if not ch:
        return False
    cp = ord(ch)
    return 0xFE00 <= cp <= 0xFE0F


def is_seat(ch: str) -> bool:
    if not ch:
        return False
    cp = ord(ch)
    return SEAT_LO <= cp <= SEAT_HI


def is_joiner(ch: str) -> bool:
    return ch == ZWJ or ch == JOINER


def is_letter_or_radical(ch: str) -> bool:
    if not ch:
        return False
    if is_joiner(ch) or ch in MN or is_whitespace(ch) or is_vs(ch) or is_seat(ch):
        return False
    cp = ord(ch)
    if LETTER_LO <= cp <= LETTER_HI:
        return True
    if any(lo <= cp <= hi for lo, hi in MIRROR_SPANS):
        return True
    if cp == 0x3007:
        return True
    if 0x2E80 <= cp <= 0x2FDF:
        return True
    if 0x31C0 <= cp <= 0x31EF:
        return True
    if 0x3400 <= cp <= 0x4DBF:
        return True
    if 0x4E00 <= cp <= 0x9FFF:
        return True
    if 0xF900 <= cp <= 0xFAFF:
        return True
    if 0x20000 <= cp <= 0x2EE5F:
        return True
    if 0x30000 <= cp <= 0x323AF:
        return True
    return False


def is_ivs(ch: str) -> bool:
    if not ch:
        return False
    cp = ord(ch)
    return 0xE0100 <= cp <= 0xE01EF


def _consume_ivs(chars: list[str], i: int, buf: str) -> tuple[int, str]:
    while i < len(chars) and is_ivs(chars[i]):
        buf += chars[i]
        i += 1
    return i, buf


def _consume_wrap_tail(chars: list[str], i: int, buf: str) -> tuple[int, str]:
    if (
        i < len(chars)
        and is_joiner(chars[i])
        and i + 1 < len(chars)
        and is_letter_or_radical(chars[i + 1])
    ):
        buf += chars[i] + chars[i + 1]
        i += 2
        while i < len(chars) and chars[i] in MN:
            buf += chars[i]
            i += 1
    return i, buf


def _consume_mn(chars: list[str], i: int, buf: str) -> tuple[int, str]:
    while i < len(chars) and chars[i] in MN:
        buf += chars[i]
        i += 1
    return i, buf


def segment_squares(text: str) -> list[dict[str, str]]:
    units: list[dict[str, str]] = []
    chars = list(text)
    i = 0
    while i < len(chars):
        ch = chars[i]
        if is_whitespace(ch):
            units.append({"type": "ws", "text": ch})
            i += 1
            continue
        if is_letter_or_radical(ch):
            buf = ch
            i += 1
            while i < len(chars):
                if (
                    is_joiner(chars[i])
                    and i + 1 < len(chars)
                    and is_letter_or_radical(chars[i + 1])
                ):
                    buf += chars[i] + chars[i + 1]
                    i += 2
                    continue
                if chars[i] in MN or is_ivs(chars[i]):
                    buf += chars[i]
                    i += 1
                    continue
                break
            i, buf = _consume_ivs(chars, i, buf)
            i, buf = _consume_wrap_tail(chars, i, buf)
            units.append({"type": "square", "text": buf})
            continue
        if is_seat(ch):
            buf = ch
            i += 1
            i, buf = _consume_mn(chars, i, buf)
            i, buf = _consume_ivs(chars, i, buf)
            i, buf = _consume_wrap_tail(chars, i, buf)
            i, buf = _consume_mn(chars, i, buf)
            units.append({"type": "square", "text": buf})
            continue
        units.append({"type": "other", "text": ch})
        i += 1
    return units


def _squares(text: str) -> list[str]:
    return [u["text"] for u in segment_squares(text) if u["type"] == "square"]


def _commit(syl: str) -> str:
    return to_johab_commit(parse_syllable(syl, dual=True)[0])


def _johab(syl: str, wrap: str | tuple[str, str] | None = None) -> str:
    return to_johab(parse_syllable(syl, dual=True)[0], wrapped_semanophore=wrap)


def test_baa_seat() -> None:
    text = _commit("baa")
    assert is_seat(text), text
    squares = _squares(text)
    assert squares == [text], squares


def test_baa1_seat_mn() -> None:
    text = _commit("baa1")
    assert is_seat(text[0]) and any(c in MN for c in text), text
    squares = _squares(text)
    assert squares == [text], squares


def test_sdw_cluster() -> None:
    text = _johab("sdw")
    assert JOINER in text
    squares = _squares(text)
    assert squares == [text], squares


def test_baa_zwj_person() -> None:
    text = _commit("baa") + ZWJ + "亻"
    squares = _squares(text)
    assert squares == [text], squares


def test_shou_zwj_she() -> None:
    text = _johab("shou", wrap="舍")
    assert JOINER in text
    squares = _squares(text)
    assert squares == [text], squares


def test_vs_is_not_a_square() -> None:
    text = _commit("baa") + ZWJ + "女" + VS1
    squares = _squares(text)
    assert squares == [_commit("baa") + ZWJ + "女"], squares
    units = segment_squares(text)
    assert units[-1] == {"type": "other", "text": VS1}


def test_extension_radical() -> None:
    assert is_letter_or_radical(EXT_RADICAL)
    text = _johab("sdw") + ZWJ + EXT_RADICAL
    squares = _squares(text)
    assert squares == [text], squares


def test_two_squares_stay_two() -> None:
    a = _commit("baa")
    b = _commit("baa1")
    squares = _squares(a + b)
    assert squares == [a, b], squares
    wrapped = a + ZWJ + "亻"
    squares = _squares(wrapped + " " + b)
    assert squares == [wrapped, b], squares


def test_packed_unseated_is_one_square() -> None:
    text = _commit("sdw")
    assert JOINER not in text
    squares = _squares(text)
    assert squares == [text], squares


def test_seat_plus_selector_pair_is_one_square() -> None:
    from jczspec.selectors import pair_for

    text = _commit("baa") + (pair_for("亻") or "")
    assert JOINER not in text
    squares = _squares(text)
    assert squares == [text], squares


def test_js_ranges_match_spec() -> None:
    js = (Path(__file__).resolve().parent / "segment.js").read_text(encoding="utf-8")
    for cp in (SEAT_LO, SEAT_HI, LETTER_LO, LETTER_HI, ord(JOINER), 0xE0100, 0xE01EF):
        assert hex(cp) in js.lower(), hex(cp)
    for lo, hi in MIRROR_SPANS:
        assert hex(lo) in js.lower(), hex(lo)
        assert hex(hi) in js.lower(), hex(hi)


def main() -> int:
    fails = 0
    for fn in (
        test_baa_seat,
        test_baa1_seat_mn,
        test_sdw_cluster,
        test_baa_zwj_person,
        test_shou_zwj_she,
        test_vs_is_not_a_square,
        test_extension_radical,
        test_two_squares_stay_two,
        test_packed_unseated_is_one_square,
        test_seat_plus_selector_pair_is_one_square,
        test_js_ranges_match_spec,
    ):
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
            fails += 1
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
