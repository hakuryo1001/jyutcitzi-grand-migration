"""Tests for the shared syllable encoder (composed IDS, no middle-dot)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from syllable import encode_parse, encode_syllable, load_maps, parse_all
from syllable.encode import to_ids


def test_classical():
    maps = load_maps()
    p = parse_all("baa1")[0]
    enc = encode_parse(p, maps)
    assert enc.letters == "比乍"
    assert enc.ids == "⿱比乍¯"
    assert enc.font is not None and ord(enc.font) >= 0x100000
    assert "·" not in enc.ids


def test_dual_sdwenfs():
    parses = parse_all("sdwenfs")
    assert len(parses) == 2
    letters = {p.letters for p in parses}
    assert "厶大禾円夫厶" in letters
    assert "厶大禾旡乃夫厶" in letters
    ids = encode_syllable("sdwenfs", mode="ids")
    assert ids[0] == "⿲⿳厶大禾円⿱夫厶"
    assert ids[1] == "⿲⿳厶大禾旡⿳乃夫厶"
    for s in ids:
        assert "·" not in s


def test_syllabic():
    enc = encode_parse(parse_all("ng")[0])
    assert enc.font == "𠄡"
    assert enc.ids == "𠄡"


def test_unary_mark():
    assert encode_syllable("aa", mode="ids")[0] == "⿱⺍乍"
    assert encode_syllable("a", mode="ids")[0] == "⿱⺍下"
    assert encode_syllable("o", mode="ids")[0] == "⿱⺍个"
    assert encode_syllable("ik", mode="ids")[0] == "⿱⺍夕"
    assert encode_syllable("s", mode="ids")[0] == "⿱⺍厶"
    # linear has no ⺍
    assert encode_syllable("aa", mode="letters")[0] == "乍"
    assert encode_syllable("a", mode="letters")[0] == "下"


def test_short_a():
    p = parse_all("a")[0]
    assert p.nucleus == "下"
    assert p.letters == "下"
    # VC dual split uses 下 not 乍
    parses = parse_all("sam")
    letters = {p.letters for p in parses}
    assert "厶今" in letters
    assert "厶下文" in letters


def test_remaining_axis():
    assert encode_syllable("kis", mode="ids")[0] == "⿰⿱臼子厶"
    assert encode_syllable("paas", mode="ids")[0] == "⿱⿰并乍厶"
    assert encode_syllable("kis1", mode="ids")[0] == "⿰⿱臼子厶¯"


def test_vc_horizontal():
    assert encode_syllable("aab", mode="ids")[0] == "⿰乍比"
    assert encode_syllable("eum", mode="ids")[0] == "⿰了文"


def test_cc_ccc():
    assert encode_syllable("st", mode="ids")[0] == "⿱厶天"
    assert encode_syllable("fl", mode="ids")[0] == "⿰夫力"
    assert encode_syllable("sdw", mode="ids")[0] == "⿳厶大禾"


def test_no_middle_dot_anywhere():
    for syl in ("baa1", "sdwenfs", "sik6", "aa3", "gwong2", "a", "kis"):
        for mode in ("ids", "font", "letters"):
            for out in encode_syllable(syl, mode=mode):
                assert "·" not in out, (syl, mode, out)


def test_no_mandarin_extras():
    assert parse_all("raa") == []  # bare r dropped
    assert parse_all("vaa") == []  # bare v dropped
    assert parse_all("er") == []


if __name__ == "__main__":
    test_classical()
    test_dual_sdwenfs()
    test_syllabic()
    test_unary_mark()
    test_short_a()
    test_remaining_axis()
    test_vc_horizontal()
    test_cc_ccc()
    test_no_middle_dot_anywhere()
    test_no_mandarin_extras()
    print("ok")
