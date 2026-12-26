"""Specials reservation, extra tones, and frozen Jyutping digits."""

from __future__ import annotations

import json
from pathlib import Path

from jczspec.encoding import (
    letter_range,
    load_encoding,
    reserved_spans,
    specials_range,
    span,
    unassigned_range,
)
from jczspec.inventory import (
    LEGACY_TONE_ATOMS,
    TONE_ATOMS,
    TONE_DRAW_ATOM,
    TONES_ALTERNATE,
    TONES_DEFAULT,
    tone_draw_atom,
)
from jczspec.johab import dedicated_joiner_cp

REPO = Path(__file__).resolve().parents[2]


def test_specials_span_is_512_and_clear() -> None:
    load_encoding()
    lo, hi = specials_range()
    assert (lo, hi) == (0x10F200, 0x10F3FF)
    assert hi - lo + 1 == 512
    assert span("specials") == (lo, hi)
    free_lo, free_hi = unassigned_range()
    assert free_lo == 0x10F400
    assert free_hi == 0x10FFFD
    for name, start, end in reserved_spans():
        if name == "specials":
            continue
        assert end < lo or start > hi
    letters_lo, letters_hi = letter_range()
    assert letters_hi < lo
    assert dedicated_joiner_cp() == 0x10F056
    assert not (0xF021 <= lo <= 0xF545)


def test_specials_assignments_stay_in_the_block() -> None:
    data = json.loads((REPO / "spec" / "specials.json").read_text(encoding="utf-8"))
    lo, hi = specials_range()
    cps = [int(row["cp"], 16) for row in data["assignments"]]
    assert cps == [0x10F200, 0x10F201, 0x10F202, 0x10F203]
    assert all(lo <= cp <= hi for cp in cps)
    ordinary = {0x87F9, 0x8766, 0x5572, 0x8C78, 0x9F99, 0x9F8D}
    assert ordinary.isdisjoint(cps)


def test_extra_tones_do_not_move_digits_or_legacy_seats() -> None:
    assert TONE_ATOMS[:8] == (
        "\u0315",
        "\u0301",
        "\u0300",
        "\u0308",
        "\u030b",
        "\u3099",
        "\u0304",
        "\u030e",
    )
    assert TONE_ATOMS[8:] == ("\u0302", "\u030c")
    assert set(TONES_DEFAULT) == set("12345678")
    assert set(TONES_ALTERNATE) == set("12345678")
    assert LEGACY_TONE_ATOMS == ("¯", "´", "`", "⁼", "˝", "ﾞ", "'", '"')
    assert "\u0302" not in TONE_DRAW_ATOM
    assert "\u030c" not in TONE_DRAW_ATOM
    assert tone_draw_atom("\u0302") == "\u0302"
    assert tone_draw_atom("\u030c") == "\u030c"
    letters = json.loads((REPO / "spec" / "letters.json").read_text(encoding="utf-8"))
    assert letters["joiner_live"] == "0x10f056"
    assert letters["tones_live"][-2:] == ["0x302", "0x30c"]
