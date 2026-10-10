"""Encode syllables for RIME johab dictionaries."""

from __future__ import annotations

from .parse import parse_syllable
from .johab import to_johab
from .ids import to_ids


def encode_syllable_johab(syllable: str, *, dual: bool = True) -> list[str]:
    return [to_johab(p) for p in parse_syllable(syllable, dual=dual)]


def encode_syllable_ids(syllable: str, *, dual: bool = True) -> list[str]:
    return [to_ids(p) for p in parse_syllable(syllable, dual=dual)]
