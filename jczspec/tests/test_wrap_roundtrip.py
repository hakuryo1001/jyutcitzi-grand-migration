"""Round-trip: (parse, wrap) → johab / IDS → wrap metadata."""

from __future__ import annotations

from jczspec import parse_syllable, to_ids, to_johab
from jczspec.ids import import_ids
from jczspec.wrap_encode import (
    all_semanophore_rows,
    decode_mirror,
    encode_semanophore,
    to_canonical,
)


def test_default_encode_bare():
    rows = [r for r in all_semanophore_rows() if r["char"] == "亻"]
    assert rows and rows[0]["is_default"]
    enc = encode_semanophore("亻", rows[0]["wrap"])
    assert enc == encode_semanophore("亻")
    assert enc == "\U000F73E6"
    try:
        encode_semanophore("亻", "s-bottom")
    except ValueError:
        pass
    else:
        raise AssertionError("a different slot was accepted")
    assert decode_mirror(enc) == "亻"
    assert to_canonical(enc) == "亻"
    assert to_canonical(enc + "\ufe00") == "亻\ufe00"
    assert decode_mirror("\U000F0000") is None


def test_one_slot_per_radical():
    left = encode_semanophore("女", "s-left")
    try:
        encode_semanophore("女", "s-right")
    except ValueError:
        pass
    else:
        raise AssertionError("女 was given a second slot")
    assert import_ids(to_ids(parse_syllable("baa", dual=True)[0], wrapped_semanophore=("女", "s-left"))).find("女") != -1
    assert left


def test_johab_wrap_order():
    p = parse_syllable("baa1", dual=True)[0]
    text = to_johab(p, wrapped_semanophore="亻")
    # tone before wrap joiner: … Mn + live joiner + radical
    from jczspec.johab import dedicated_joiner_cp

    live = chr(dedicated_joiner_cp())
    assert live + "\U000F73E6" in text or "\u200d\U000F73E6" in text or text.endswith(
        "\U000F73E6"
    )
    # Mn (U+0315) should appear before the radical
    i_tone = text.find("\u0315")
    i_rad = text.find("\U000F73E6")
    assert i_tone != -1 and i_rad != -1 and i_tone < i_rad


def test_ids_wrap():
    p = parse_syllable("baa", dual=True)[0]
    ids = to_ids(p, wrapped_semanophore=("亻", "s-left"))
    assert ids.startswith("⿰亻")
    ids_r = to_ids(p, wrapped_semanophore=("攵", "s-right"))
    assert ids_r.startswith("⿰") and ids_r.endswith("攵")


def main() -> int:
    fails = 0
    for fn in (
        test_default_encode_bare,
        test_one_slot_per_radical,
        test_johab_wrap_order,
        test_ids_wrap,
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
