"""Encode syllables for RIME / transliterate (ids or johab)."""

from __future__ import annotations

from .parse import parse_syllable
from .johab import to_johab, to_johab_linear
from .ids import to_ids
from .syllable_seat import to_johab_commit


def encode_syllable_johab(
    syllable: str,
    *,
    dual: bool = True,
    vertical_tones: bool = False,
    commit: bool = True,
) -> list[str]:
    """Johab encoding. commit=True uses algebraic seats for the closed set."""
    enc = to_johab_commit if commit else to_johab
    return [
        enc(p)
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
    commit: bool = True,
) -> list[str]:
    """mode: 'ids' | 'johab' | 'johab_linear'.

    johab is the composed commit: a seat, or the packed spelling
    (first letter, one continuation per later letter, then the tone).
    johab_linear is the Chinese characters of the letters themselves.
    ids is the description sequence. The joiner spelling is what the
    font expands a commit into; new text does not emit it.
    """
    del commit  # johab is always the commit. Joiner text stays on to_johab.
    if mode == "johab":
        return encode_syllable_johab(
            syllable, dual=dual, vertical_tones=vertical_tones, commit=True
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
