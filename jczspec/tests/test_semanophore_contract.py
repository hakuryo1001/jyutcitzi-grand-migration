"""Semanophore contract.

Committed text names the radical. Slot and thickness live in all.json.
A radical occupies one slot at a time. Encoding a different slot is refused.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from jczspec import parse_syllable, to_ids, to_johab, to_johab_linear
from jczspec.ids import import_ids
from jczspec.semanophores import check_semanophores, load_classified_inventory
from jczspec.wrap_encode import (
    MissingMirror,
    PUBLISHED_LADDER,
    decode_mirror,
    encode_semanophore,
    to_canonical,
)

REPO = Path(__file__).resolve().parents[2]


def _pua(ch: str) -> bool:
    cp = ord(ch)
    return (
        0xE000 <= cp <= 0xF8FF
        or 0xF0000 <= cp <= 0xFFFFD
        or 0x100000 <= cp <= 0x10FFFD
    )


def _idc(text: str) -> bool:
    """Ideographic description characters, U+2FF0–U+2FFB."""
    return any(0x2FF0 <= ord(ch) <= 0x2FFB for ch in text)


def test_ladder_matches_inventory() -> None:
    slots = tuple(s["slot"] for s in load_classified_inventory()["slots"])
    assert slots == PUBLISHED_LADDER


def test_encode_names_the_radical_only() -> None:
    bare = encode_semanophore("亻")
    own = encode_semanophore("亻", "s-left")
    assert bare == own == "\U000F73E6"
    try:
        encode_semanophore("亻", "s-bottom")
    except ValueError:
        pass
    else:
        raise AssertionError("a different slot was accepted")
    # Ext-B formula row. The old seat block no longer covers this address.
    assert encode_semanophore("𩠐") == "\U00109810"
    assert to_canonical(bare) == "亻"
    assert decode_mirror("\U0010B000") is None  # seat, not a mirror


def test_moving_a_slot_is_allowed() -> None:
    data = json.loads((REPO / "data/semanophores/all.json").read_text(encoding="utf-8"))
    left = data["classified"]["⿰"]["s-left"]["thin"]
    moved = left.pop(0)
    data["classified"]["⿱"]["s-bottom"]["thick"].append(moved)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "all.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        problems = check_semanophores(path)
    assert not any("spatial rule changed" in p for p in problems), problems
    assert not any(moved in p and "cross-slot" in p for p in problems), problems


def test_ids_import_strips_structure() -> None:
    parse = parse_syllable("baa", dual=True)[0]
    ids = to_ids(parse, wrapped_semanophore=("亻", "s-left"))
    assert ids.startswith("⿰")
    imported = import_ids(ids)
    assert "⿰" not in imported
    assert "亻" in imported
    assert not any(_pua(ch) for ch in imported)
    linear = to_johab_linear(parse, wrapped_semanophore="亻")
    assert linear.startswith("亻")
    assert not any(_pua(ch) for ch in linear)
    # Copy-out recovers the hanzi. A variation selector is not a placement pin.
    committed = to_johab(parse, wrapped_semanophore="亻")
    plain = to_canonical(committed + "\ufe00")
    assert "亻" in plain
    assert "\ufe00" in plain
    assert "\U000F73E6" not in plain


def test_linear_side_places_the_full_radical() -> None:
    from dataclasses import replace

    from jczspec.encoding import ladder, linear_sides
    from jczspec.families import classify_family
    from jczspec.johab import to_johab_linear_span

    sides = linear_sides()
    assert set(sides) == set(ladder())
    assert sides == {
        "s-left": "front",
        "s-right": "end",
        "s-top": "front",
        "s-bottom": "end",
        "s-surrounding": "front",
        "s-cap": "front",
        "s-top-left-cover": "front",
        "s-top-right-cover": "end",
        "s-bottom-left-support": "front",
    }

    parse = parse_syllable("baa", dual=True)[0]
    body = to_johab_linear(parse)
    assert to_johab_linear(parse, wrapped_semanophore="亻") == "亻" + body
    assert to_johab_linear(parse, wrapped_semanophore=("亻", "s-left")) == "亻" + body
    assert to_johab_linear(parse, wrapped_semanophore="艹") == "艹" + body
    assert to_johab_linear(parse, wrapped_semanophore="囗") == "囗" + body
    assert to_johab_linear(parse, wrapped_semanophore="門") == "門" + body
    assert to_johab_linear(parse, wrapped_semanophore="刂") == body + "刂"
    assert to_johab_linear(parse, wrapped_semanophore="灬") == body + "灬"
    assert to_johab_linear(parse, wrapped_semanophore="气") == body + "气"
    try:
        to_johab_linear(parse, wrapped_semanophore=("亻", "s-top"))
    except ValueError:
        pass
    else:
        raise AssertionError("a different slot was accepted")

    def first(syl: str):
        parses = parse_syllable(syl, dual=True)
        parses.sort(key=lambda p: 0 if classify_family(p) == "classical" else 1)
        return parses[0]

    parses = [first(syl) for syl in ("ei", "ai", "i", "sam")]
    span_body = "".join(to_johab_linear(p) for p in parses)
    span = to_johab_linear_span(parses, wrapped_semanophore="亻")
    assert span == "亻" + span_body
    assert span.count("亻") == 1
    toned = [replace(p, tone="\u0301") for p in parses]
    ended = to_johab_linear_span(toned, wrapped_semanophore="人")
    assert ended == span_body + "人"
    assert "\u0301" not in ended

    # Linear commits are hanzi. IDC stays on the IDS schema.
    linear_commits = (
        body,
        "亻" + body,
        "艹" + body,
        "囗" + body,
        "門" + body,
        body + "刂",
        body + "灬",
        body + "气",
        span,
        ended,
    )
    assert all(not _idc(text) for text in linear_commits)
    assert _idc(to_ids(parse, wrapped_semanophore="亻"))
    ids_schema = (REPO / "rime" / "jcz_johab_ids.schema.yaml").read_text(encoding="utf-8")
    johab_schema = (REPO / "rime" / "jcz_johab.schema.yaml").read_text(encoding="utf-8")
    assert "jcz_linear_span" not in ids_schema
    assert "lua_segmentor@jcz_linear_span" in johab_schema


def test_missing_mirror_refused() -> None:
    try:
        encode_semanophore("𮥶")
    except MissingMirror:
        return
    raise AssertionError("Extension F radical was committed as raw hanzi")


def test_cross_slot_is_an_error() -> None:
    payload = {
        "classified": {
            "⿰": {"s-left": ["亻"]},
            "⿱": {"s-bottom": ["亻"]},
        }
    }
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "all.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        problems = check_semanophores(path)
    assert any(p.startswith("cross-slot duplicate") for p in problems)


def main() -> int:
    fails = 0
    tests = [
        test_ladder_matches_inventory,
        test_encode_names_the_radical_only,
        test_moving_a_slot_is_allowed,
        test_ids_import_strips_structure,
        test_linear_side_places_the_full_radical,
        test_missing_mirror_refused,
        test_cross_slot_is_an_error,
    ]
    for fn in tests:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
            fails += 1
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
