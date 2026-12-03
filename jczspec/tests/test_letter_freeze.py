"""Letter codepoints and initial axes come from spec/letters.json and are frozen."""

from __future__ import annotations

import json
from pathlib import Path

from jczspec.encoding import letter_range
from jczspec.inventory import ALL_ATOMS, INITIAL_MODE
from jczspec.johab import LETTERS_PATH, dedicated_joiner_cp, letters_json_payload, seats
from jczspec.syllable_seat import SEAT_BASE, seat_count, seat_limit

# Edition literal. Regenerating letters.json is not a way to flip an axis.
EDITION_IDC = {
    "比": "tb",
    "并": "lr",
    "文": "tb",
    "夫": "lr",
    "大": "tb",
    "天": "tb",
    "乃": "lr",
    "力": "lr",
    "止": "lr",
    "此": "tb",
    "厶": "tb",
    "央": "tb",
    "丩": "lr",
    "臼": "tb",
    "亾": "lr",
    "乂": "tb",
    "五": "tb",
    "古": "lr",
    "夸": "lr",
    "禾": "tb",
}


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


def test_initial_axis_is_frozen() -> None:
    assert dict(INITIAL_MODE) == EDITION_IDC
    data = json.loads(Path(LETTERS_PATH).read_text(encoding="utf-8"))
    consonants = [row for row in data["letters"] if row.get("role") == "C"]
    assert {row["atom"] for row in consonants} == set(EDITION_IDC)
    for row in consonants:
        assert row["idc"] == EDITION_IDC[row["atom"]]


def test_seat_block_holds_the_closed_set() -> None:
    assert SEAT_BASE == 0x10B000
    assert SEAT_BASE + seat_count() - 1 <= seat_limit()


def main() -> int:
    fails = 0
    for fn in (
        test_every_atom_has_a_frozen_row,
        test_payload_does_not_renumber,
        test_initial_axis_is_frozen,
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
