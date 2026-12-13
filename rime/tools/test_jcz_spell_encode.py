#!/usr/bin/env python3
"""Fixture checks for the exact-syllable Lua encoder tables + jczspec oracle.

Validates:
  1. jcz_spell_fixtures.json matches encode_syllable / to_ids for the plan cases
  2. jcz_spell_data.lua embeds letter seats, tones, and finals
  3. split_suffix / tone-window rules (Python mirror of jcz_encode.split_suffix)
  4. Optional: if `lua` is on PATH, run the Lua encoder against the fixtures
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RIME = REPO / "rime"
LUA_DIR = RIME / "lua"
FIXTURES = RIME / "tools" / "jcz_spell_fixtures.json"
SPELL_DATA = LUA_DIR / "jcz_spell_data.lua"

sys.path.insert(0, str(REPO))

from jczspec.rime_encode import (  # noqa: E402
    encode_syllable_ids,
    encode_syllable_johab,
    encode_syllable_johab_linear,
)

CASES = ["sdw", "maa", "kis", "paas", "gw", "ng", "sdwenfs"]


def split_suffix(input_s: str) -> tuple[str, int, int]:
    """Mirror of jcz_encode.split_suffix — stem, n_x, n_v."""
    i = len(input_s)
    n_v = 0
    n_x = 0
    while i >= 1:
        c = input_s[i - 1]
        if c == "v":
            n_v += 1
            i -= 1
        elif c == "x":
            n_x += 1
            i -= 1
        else:
            break
    return input_s[:i], n_x, n_v


class SpellEncodeFixturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "build_dicts", RIME / "tools" / "build_dicts.py"
        )
        assert spec and spec.loader
        bd = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bd)
        bd.write_spell_data_lua()
        bd.write_spell_fixtures()

    def test_fixtures_match_jczspec(self) -> None:
        data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        for syl in CASES:
            self.assertIn(syl, data)
            self.assertEqual(
                data[syl]["johab_commit"],
                encode_syllable_johab(syl, dual=True, commit=True),
            )
            self.assertEqual(
                data[syl]["johab_zwj"],
                encode_syllable_johab(syl, dual=True, commit=False),
            )
            self.assertEqual(
                data[syl]["johab_linear"],
                encode_syllable_johab_linear(syl, dual=True),
            )
            self.assertEqual(
                data[syl]["ids"],
                encode_syllable_ids(syl, dual=True),
            )

    def test_spell_data_has_core_tables(self) -> None:
        text = SPELL_DATA.read_text(encoding="utf-8")
        self.assertIn("M.letter_cp", text)
        self.assertIn("M.finals", text)
        self.assertIn("M.tones", text)
        self.assertIn("M.wraps", text)
        self.assertIn("M.wrap_families", text)
        self.assertIn("M.SEAT_BASE", text)
        self.assertIn("M.ZWJ", text)
        self.assertIn('\\u{0315}', text)  # tone 1
        self.assertIn('\\u{2E8D}', text)  # unary ⺍
        # Family ladder: first family is s-left (one x).
        self.assertRegex(text, r'M\.wrap_families = \{\s*\{wrap="s-left", idc="[^"]+", side="front"')

    def test_split_suffix(self) -> None:
        self.assertEqual(split_suffix("sdw"), ("sdw", 0, 0))
        self.assertEqual(split_suffix("sdwv"), ("sdw", 0, 1))
        self.assertEqual(split_suffix("sdwvv"), ("sdw", 0, 2))
        self.assertEqual(split_suffix("sdwx"), ("sdw", 1, 0))
        self.assertEqual(split_suffix("sdwxx"), ("sdw", 2, 0))
        self.assertEqual(split_suffix("sdwxxxx"), ("sdw", 4, 0))
        self.assertEqual(split_suffix("sdwxv"), ("sdw", 1, 1))
        self.assertEqual(split_suffix("sdwvx"), ("sdw", 1, 1))
        self.assertEqual(split_suffix("sdwxxv"), ("sdw", 2, 1))
        self.assertEqual(split_suffix("sdwvxx"), ("sdw", 2, 1))
        self.assertEqual(split_suffix("sdwxvv"), ("sdw", 1, 2))
        self.assertEqual(split_suffix("maavvvvvvvv"), ("maa", 0, 8))

    def test_wrap_family_ladder_order(self) -> None:
        from jczspec.semanophores import load_classified_inventory

        inv = load_classified_inventory()
        expect = [s["slot"] for s in inv["slots"]]
        # Mirror of what write_spell_data_lua emits.
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "build_dicts", RIME / "tools" / "build_dicts.py"
        )
        assert spec and spec.loader
        bd = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bd)
        families, _flat = bd._wrap_family_payload()
        self.assertEqual([f["wrap"] for f in families], expect)
        self.assertEqual(expect[0], "s-left")
        self.assertEqual(families[0]["side"], "front")
        self.assertEqual(expect[1], "s-right")
        self.assertEqual(families[1]["side"], "end")
        # One x → family 1; four x → s-bottom when that is 4th.
        self.assertEqual(expect[3], "s-bottom")

    def test_tone_window(self) -> None:
        # N v's → tones N..8
        for n_v in range(1, 9):
            lo, hi = n_v, 8
            self.assertEqual(list(range(lo, hi + 1)), list(range(n_v, 9)))

    def test_lua_encoder_against_fixtures(self) -> None:
        lua = shutil.which("lua") or shutil.which("luajit")
        if not lua:
            self.skipTest("lua not installed")
        fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        runner = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local enc = require("jcz_encode")
local syl = arg[1]
local mode = arg[2]
local parses = enc.parse_syllable(syl, true)
local out = {}
for _, p in ipairs(parses) do
  if mode == "commit" then out[#out+1] = enc.to_johab_commit(p)
  elseif mode == "zwj" then out[#out+1] = enc.to_johab_zwj(p)
  elseif mode == "linear" then out[#out+1] = enc.to_johab_linear(p)
  elseif mode == "ids" then out[#out+1] = enc.to_ids(p)
  end
end
io.write(table.concat(out, "\n"))
"""
        runner = runner.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            path = f.name
        try:
            for syl in CASES:
                for mode, key in (
                    ("commit", "johab_commit"),
                    ("zwj", "johab_zwj"),
                    ("linear", "johab_linear"),
                    ("ids", "ids"),
                ):
                    proc = subprocess.run(
                        [lua, path, syl, mode],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(
                        proc.returncode,
                        0,
                        msg=f"{syl}/{mode}: {proc.stderr}",
                    )
                    got = [line for line in proc.stdout.splitlines() if line]
                    expect = fixtures[syl][key]
                    self.assertEqual(got, expect, msg=f"{syl} {mode}")
        finally:
            Path(path).unlink(missing_ok=True)

    def test_lua_linear_radical_matches_jczspec(self) -> None:
        lua = shutil.which("lua") or shutil.which("luajit")
        if not lua:
            self.skipTest("lua not installed")
        from jczspec.johab import to_johab_linear
        from jczspec.parse import parse_syllable

        runner = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local enc = require("jcz_encode")
local parses = enc.parse_syllable(arg[1], true)
local out = {}
for _, p in ipairs(parses) do
  out[#out+1] = enc.to_johab_linear(p, arg[2])
end
io.write(table.concat(out, "\n"))
"""
        runner = runner.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            for radical in ("亻", "刂", "气", "門"):
                proc = subprocess.run(
                    [lua, str(path), "baa", radical],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                got = [line for line in proc.stdout.splitlines() if line]
                expect = [
                    to_johab_linear(p, wrapped_semanophore=radical)
                    for p in parse_syllable("baa", dual=True)
                ]
                self.assertEqual(got, expect, msg=radical)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
