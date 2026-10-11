"""Encode syllables for RIME / transliterate (ids or johab)."""

from __future__ import annotations

from .parse import parse_syllable
from .johab import to_johab, to_johab_linear
from .ids import to_ids


def encode_syllable_johab(
    syllable: str,
    *,
    dual: bool = True,
    vertical_tones: bool = False,
) -> list[str]:
    return [
        to_johab(p)
        for p in parse_syllable(syllable, dual=dual, vertical_tones=vertical_tones)
    ]


def encode_syllable_johab_linear(
    syllable: str,
    *,
    dual: bool = True,
    vertical_tones: bool = False,
) -> list[str]:
    return [
        to_johab_linear(p)
        for p in parse_syllable(syllable, dual=dual, vertical_tones=vertical_tones)
    ]


def encode_syllable_ids(
    syllable: str,
    *,
    dual: bool = True,
    vertical_tones: bool = False,
) -> list[str]:
    return [
        to_ids(p)
        for p in parse_syllable(syllable, dual=dual, vertical_tones=vertical_tones)
    ]


def encode_syllable(
    syllable: str,
    *,
    mode: str = "ids",
    dual: bool = True,
    vertical_tones: bool = False,
) -> list[str]:
    """mode: 'ids' | 'johab' | 'johab_linear'."""
    if mode == "johab":
        return encode_syllable_johab(
            syllable, dual=dual, vertical_tones=vertical_tones
        )
    if mode == "johab_linear":
        return encode_syllable_johab_linear(
            syllable, dual=dual, vertical_tones=vertical_tones
        )
    if mode == "ids":
        return encode_syllable_ids(
            syllable, dual=dual, vertical_tones=vertical_tones
        )
    raise ValueError(f"unknown mode {mode!r}; use 'ids', 'johab', or 'johab_linear'")
