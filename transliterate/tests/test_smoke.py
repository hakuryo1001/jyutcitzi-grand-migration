#!/usr/bin/env python3
"""Smoke / snapshot checks for transliterate (no middle-dot delimiters)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

import sqlite3

from transliterate import jyutping_to_jcz, transliterate
from jczspec.johab import JCZ_JOINER
from jczspec.parse import parse_syllable
from words_to_jyutping import word_to_jyutping


def test_jyutping_units():
    ids = jyutping_to_jcz("baa1", mode="ids")
    assert "\u00b7" not in ids
    assert ids == "\u2ff1\u6bd4\u4e4d\u0315"
    johab = jyutping_to_jcz("baa1", mode="johab")
    assert JCZ_JOINER not in johab
    assert 0x10B000 <= ord(johab[0]) <= 0x10DFFF
    assert any(c in "\u00af\u00b4`\u207c\u02dd\uff9e\u0304\u0301\u0300\u0308\u030b\u0315\u3099" for c in johab)
    linear = jyutping_to_jcz("baa1", mode="johab_linear")
    assert JCZ_JOINER not in linear
    assert "\u6bd4" in linear and "\u4e4d" in linear
    packed = jyutping_to_jcz("sdw", mode="johab")
    assert JCZ_JOINER not in packed
    assert 0x10B000 > ord(packed[0]) or ord(packed[0]) > 0x10DFFF
    dual = jyutping_to_jcz("sdwenfs", mode="ids")
    assert dual == "\u2ff2\u2ff3\u53b6\u5927\u79be\u5186\u2ff1\u592b\u53b6"
    assert "\u00b7" not in dual


def test_english_r_is_wl():
    assert parse_syllable("baa1", dual=False)
    con = sqlite3.connect(PKG / "cmudict.db")
    try:
        outs = word_to_jyutping("red", cur_cmu=con.cursor())
    finally:
        con.close()
    assert outs == ["wlet"]
    assert "r" not in outs[0]
    assert parse_syllable(outs[0])


def test_sample_snippet():
    text = "\u5582\uff0c\u4f60\u597d\u3002"
    out_ids = transliterate(text, mode="ids", orthography="honzi_jcz")
    out_johab = transliterate(text, mode="johab", orthography="honzi_jcz")
    assert "\u00b7" not in out_ids and "\u00b7" not in out_johab
    assert "\u4f60\u597d" in out_ids or "\u4f60" in out_ids
    assert out_ids != text


if __name__ == "__main__":
    test_jyutping_units()
    test_english_r_is_wl()
    try:
        test_sample_snippet()
    except ModuleNotFoundError as e:
        print("skip full transliterate (missing dep):", e)
    print("ok")
