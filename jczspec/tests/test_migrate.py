#!/usr/bin/env python3
"""Legacy private-use text rewrites to the live commit, or stays put."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from jczspec import parse_syllable, to_ids, to_johab_commit
from jczspec.migrate import migrate


def _letters(syllable: str, letters: str):
    return next(p for p in parse_syllable(syllable) if p.letters == letters)


class MigrateTest(unittest.TestCase):
    def test_unique_row_matches_parse_syllable(self) -> None:
        parsed = _letters("ingg", "丁丩")
        text, report = migrate(chr(0xF318))
        self.assertEqual(text, to_johab_commit(parsed))
        self.assertEqual(report, [])

    def test_ids_flag(self) -> None:
        parsed = _letters("ingg", "丁丩")
        text, report = migrate(chr(0xF318), ids=True)
        self.assertEqual(text, to_ids(parsed))
        self.assertEqual(report, [])

    def test_syllabic_with_tone(self) -> None:
        parsed = parse_syllable("m4")[0]
        text, report = migrate(chr(0xF000F))
        self.assertEqual(text, to_johab_commit(parsed))
        self.assertEqual(report, [])

    def test_conflict_stays(self) -> None:
        ch = chr(0xE015)
        text, report = migrate(ch)
        self.assertEqual(text, ch)
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0].reason, "conflict")

    def test_abandoned_atom_stays(self) -> None:
        ch = chr(0xF64A)
        text, report = migrate(ch)
        self.assertEqual(text, ch)
        self.assertEqual(report[0].glyph_id, "ㄖ丁")
        self.assertEqual(report[0].reason, "abandoned")

    def test_modern_seat_and_hanzi_pass_through(self) -> None:
        seat = to_johab_commit(parse_syllable("baa")[0])
        text = seat + "漢"
        out, report = migrate(text)
        self.assertEqual(out, text)
        self.assertEqual(report, [])


if __name__ == "__main__":
    unittest.main()
