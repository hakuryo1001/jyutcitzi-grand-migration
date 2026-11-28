#!/usr/bin/env python3
"""Smoke / snapshot checks for transliterate (no middle-dot delimiters)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from transliterate import jyutping_to_jcz, transliterate
from jczspec.johab import JCZ_JOINER


def test_jyutping_units():
    ids = jyutping_to_jcz("baa1", mode="ids")
    assert "\u00b7" not in ids
    assert ids == "\u2ff1\u6bd4\u4e4d\u00af"
    johab = jyutping_to_jcz("baa1", mode="johab")
    assert JCZ_JOINER in johab or len(johab) >= 2
    for ch in johab:
        assert ord(ch) >= 0x10F000 or ch in "\u00af\u00b4`\u207c\u02dd\uff9e" or ch == JCZ_JOINER
    dual = jyutping_to_jcz("sdwenfs", mode="ids")
    assert dual == "\u2ff2\u2ff3\u53b6\u5927\u79be\u5186\u2ff1\u592b\u53b6"
    assert "\u00b7" not in dual


def test_sample_snippet():
    text = "\u5582\uff0c\u4f60\u597d\u3002"
    out_ids = transliterate(text, mode="ids", orthography="honzi_jcz")
    out_johab = transliterate(text, mode="johab", orthography="honzi_jcz")
    assert "\u00b7" not in out_ids and "\u00b7" not in out_johab
    assert "\u4f60\u597d" in out_ids or "\u4f60" in out_ids
    assert out_ids != text


if __name__ == "__main__":
    test_jyutping_units()
    try:
        test_sample_snippet()
    except ModuleNotFoundError as e:
        print("skip full transliterate (missing dep):", e)
    print("ok")
