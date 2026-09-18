#!/usr/bin/env python3
"""Smoke / snapshot checks for new transliterate (no · delimiters)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(PKG.parent / "new-jyutcitzi-code"))

from transliterate import jyutping_to_jcz, transliterate


def test_jyutping_units():
    assert "·" not in jyutping_to_jcz("baa1", mode="ids")
    assert jyutping_to_jcz("baa1", mode="ids") == "⿱比乍¯"
    font = jyutping_to_jcz("baa1", mode="font")
    assert len(font) == 1 and ord(font) >= 0x100000
    dual = jyutping_to_jcz("sdwenfs", mode="ids")
    assert dual == "⿲⿳厶大禾円⿱夫厶"
    assert "·" not in dual


def test_sample_snippet():
    # Short Cantonese sentence — mouth radicals become JCZ; others stay Honzi.
    text = "喂，你好。"
    out_ids = transliterate(text, mode="ids", orthography="honzi_jcz")
    out_font = transliterate(text, mode="font", orthography="honzi_jcz")
    assert "·" not in out_ids and "·" not in out_font
    assert "你好" in out_ids or "你" in out_ids
    # 喂 has mouth radical → should be encoded, not left as 喂 in jcz path for mouth chars
    assert out_ids != text


if __name__ == "__main__":
    test_jyutping_units()
    try:
        test_sample_snippet()
    except ModuleNotFoundError as e:
        print("skip full transliterate (missing dep):", e)
    print("ok")
