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
    m = encode_parse(parse_all("m")[0])
    assert m.letters == "五"
    assert m.ids == "⿱⺍五"
    assert encode_syllable("m", mode="letters")[0] == "五"

    ng = encode_parse(parse_all("ng")[0])
    assert ng.letters == "乂"
    assert ng.ids == "⿱⺍乂"
    assert encode_syllable("ng", mode="letters")[0] == "乂"

    # Onset ng (before vowel) is also 乂, classical dual
    assert encode_syllable("ngaa", mode="letters")[0] == "乂乍"
    assert encode_syllable("ngaa", mode="ids")[0] == "⿱乂乍"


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
    assert encode_syllable("paas", mode="ids")[0] == "⿰⿰并乍厶"
    assert encode_syllable("kis1", mode="ids")[0] == "⿰⿱臼子厶¯"


def test_cluster_not_remaining_axis():
    """c[vc]c and c[v]cc use ⿲ columns, not remaining-axis."""
    # baams → b + aam + s
    assert encode_syllable("baams", mode="ids")[0] == "⿲比彡厶"
    # Dual VC split of baams also yields b+aa+ms → remaining-axis? aa is V, coda ms is 2 → columns
    ids = encode_syllable("baams", mode="ids")
    assert "⿲比彡厶" in ids
    # kist → k + i + st (c[v]cc)
    assert encode_syllable("kist", mode="ids")[0] == "⿲臼子⿱厶天"


def test_vc_horizontal():
    assert encode_syllable("aab", mode="ids")[0] == "⿰乍比"
    assert encode_syllable("eum", mode="ids")[0] == "⿰了文"


def test_cc_ccc():
    assert encode_syllable("st", mode="ids")[0] == "⿱厶天"
    assert encode_syllable("fl", mode="ids")[0] == "⿰夫力"
    assert encode_syllable("sdw", mode="ids")[0] == "⿳厶大禾"
    assert encode_syllable("sbw", mode="ids")[0] == "⿳厶比禾"


def test_exhaustive_clusters():
    """Any ≤3-atom stack (incl. repeats); multi-atom m → 五."""
    # Repeats
    assert encode_syllable("zzzaa", mode="letters")[0] == "止止止乍"
    assert encode_syllable("zzzaa", mode="ids")[0] == "⿰⿳止止止乍"
    assert parse_all("accc")[0].letters == "下此此此"

    # Former samples still work
    assert encode_syllable("sgw", mode="letters")[0] == "厶古"
    assert encode_syllable("shw", mode="letters")[0] == "厶亾禾"
    assert encode_syllable("ngw", mode="letters")[0] == "乂禾"
    assert encode_syllable("sbw", mode="letters")[0] == "厶比禾"

    # m in multi-atom stacks → 五; classical single onset m → 文
    assert encode_syllable("sm", mode="letters")[0] == "厶五"
    assert encode_syllable("sm", mode="ids")[0] == "⿱厶五"
    assert encode_syllable("mwaa", mode="letters")[0] == "五禾乍"
    assert encode_syllable("smw", mode="letters")[0] == "厶五禾"
    assert encode_syllable("maa", mode="letters")[0] == "文乍"
    # VC dual coda m stays 文
    letters = {p.letters for p in parse_all("sam")}
    assert "厶下文" in letters

    # 4+ atoms rejected
    assert parse_all("zzzzaa") == []


def test_no_middle_dot_anywhere():
    for syl in ("baa1", "sdwenfs", "sik6", "aa3", "gwong2", "a", "kis", "m", "ng", "sm", "zzzaa"):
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
    test_cluster_not_remaining_axis()
    test_vc_horizontal()
    test_cc_ccc()
    test_exhaustive_clusters()
    test_no_middle_dot_anywhere()
    test_no_mandarin_extras()
    print("ok")
