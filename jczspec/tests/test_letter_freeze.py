"""Letter codepoints come from spec/letters.json and are not renumbered."""

from __future__ import annotations

from jczspec.encoding import letter_range
from jczspec.inventory import ALL_ATOMS
from jczspec.johab import dedicated_joiner_cp, letters_json_payload, seats
from jczspec.syllable_seat import SEAT_BASE, seat_count, seat_limit


def test_every_atom_has_a_frozen_row() -> None:
    table = seats()
    missing = [atom for atom in ALL_ATOMS if atom not in table]
    assert missing == []
    cps = [table[atom] for atom in ALL_ATOMS]
    assert len(cps) == len(set(cps))
    lo, hi = letter_range()
    assert all(lo <= cp <= hi for cp in cps)
    assert table["比"] == 0x10F000
    assert table["乍"] == 0x10F014
    assert dedicated_joiner_cp() == 0x10F056
    assert lo <= dedicated_joiner_cp() <= hi


def test_payload_does_not_renumber() -> None:
    table = seats()
    payload = letters_json_payload()
    assert payload["joiner_live"] == "0x10f056"
    assert payload["joiner_dedicated"] == "0x10f056"
    for row in payload["letters"]:
        atom = row["atom"] if row["atom"] is not None else "__DEDICATED_JOINER__"
        assert row["cp"] == table[atom]


def test_seat_block_holds_the_closed_set() -> None:
    assert SEAT_BASE == 0x10B000
    assert SEAT_BASE + seat_count() - 1 <= seat_limit()


def main() -> int:
    fails = 0
    for fn in (
        test_every_atom_has_a_frozen_row,
        test_payload_does_not_renumber,
        test_seat_block_holds_the_closed_set,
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
