"""Selector pairs: one index per radical, and the document upgrade."""

from __future__ import annotations

from jczspec import parse_syllable
from jczspec.johab import JCZ_JOINER, to_johab
from jczspec.selectors import codes, pair_for, radical_for_pair, upgrade_wraps
from jczspec.syllable_seat import compose
from jczspec.wrap_encode import encode_semanophore


def test_pair_roundtrip():
    pair = pair_for("亻")
    assert pair is not None and len(pair) == 2
    assert radical_for_pair(pair) == "亻"
    assert radical_for_pair(pair[0]) is None
    assert radical_for_pair(pair[1] + pair[0]) is None
    assert codes(0)[0] == 0xE0100


def test_upgrade_seat_and_letters():
    mirror = encode_semanophore("亻")
    pair = pair_for("亻")
    parse = parse_syllable("baa1")[0]
    seat = compose(parse)
    assert seat is not None and pair is not None
    legacy = seat + parse.tone + JCZ_JOINER + mirror
    upgraded, stats = upgrade_wraps(legacy)
    assert stats == {"seat": 1, "reseated": 0, "packed": 0, "open": 0}
    assert upgraded == seat + parse.tone + pair

    letters = to_johab(parse_syllable("baa")[0]) + JCZ_JOINER + mirror
    upgraded, stats = upgrade_wraps(letters)
    assert stats["reseated"] == 1
    assert upgraded == compose(parse_syllable("baa")[0]) + pair


def test_migrate_upgrades_joiner_beside_hanzi():
    from jczspec.migrate import migrate

    mirror = encode_semanophore("亻")
    pair = pair_for("亻")
    parse = parse_syllable("baa1")[0]
    seat = compose(parse)
    assert seat is not None and pair is not None
    legacy = seat + parse.tone + JCZ_JOINER + mirror + "漢"
    text, report = migrate(legacy)
    assert report == []
    assert text == seat + parse.tone + pair + "漢"
    unchanged, report = migrate(legacy, ids=True)
    assert report == []
    assert unchanged == legacy
