#!/usr/bin/env python3
"""Menu-order checks for jcz_spell + jcz_wrap_filter (offline Lua, no Memory).

Asserts:
  * init does not require Memory (Squirrel / librime 1.7.3)
  * every classical-parse syllable has the classical seat first (or its wrap)
  * x keys: candidate 1 is the classical seat plus that family's selector pair
  * bare classical seat still appears before linear
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LUA_DIR = REPO / "rime" / "lua"

sys.path.insert(0, str(REPO))

from jczspec.families import classify_family  # noqa: E402
from jczspec.inventory import FINALS, ONSETS  # noqa: E402
from jczspec.johab import (  # noqa: E402
    dedicated_joiner_cp,
    to_johab_linear,
    to_johab_linear_span,
)
from jczspec.parse import parse_syllable  # noqa: E402
from jczspec.semanophores import load_classified_inventory  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from jczspec.wrap_encode import mirror_cp  # noqa: E402

RUNNER = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
-- Memory is intentionally undefined (librime 1.7.3).
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, text = text, comment = cmt or ""}
end
function yield(c)
  yielded[#yielded + 1] = c
end

local spell = require("jcz_spell")
local filt = require("jcz_wrap_filter")
local env = {engine = {schema = {schema_id = "jcz_johab"}}}
spell.init(env)

local function hexes(text)
  local bits = {}
  for _, cp in utf8.codes(text) do
    bits[#bits + 1] = string.format("%X", cp)
  end
  return table.concat(bits, " ")
end

local function run_menu(input)
  yielded = {}
  spell.func(input, {start = 0, _end = #input}, env)
  local raw = yielded
  local i = 0
  local src = {
    iter = function()
      return function()
        i = i + 1
        return raw[i]
      end
    end,
  }
  yielded = {}
  filt(src, env)
  return yielded
end

for line in io.lines() do
  if line ~= "" then
    local ok, cands_or_err = pcall(run_menu, line)
    if not ok then
      io.write("ERR\t" .. line .. "\t" .. tostring(cands_or_err) .. "\n")
    else
      io.write("IN\t" .. line .. "\n")
      for n, c in ipairs(cands_or_err) do
        io.write(
          string.format("C\t%d\t%s\t%s\t%s\n", n, c.type, hexes(c.text), c.comment)
        )
      end
      io.write("END\n")
    end
  end
end
"""

FILTER_RUNNER = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, text = text, comment = cmt or ""}
end
function yield(c)
  yielded[#yielded + 1] = c
end
local filt = require("jcz_wrap_filter")
local seat = utf8.char(0x1091EA)
local raw = {
  Candidate("table", 0, 3, seat, "dict"),
  Candidate("jcz_spell", 0, 3, seat, ""),
  Candidate("jcz_linear", 0, 3, "LIN", "linear"),
}
local i = 0
local src = {
  iter = function()
    return function()
      i = i + 1
      return raw[i]
    end
  end,
}
filt(src, {})
for n, c in ipairs(yielded) do
  io.write(string.format("%d\t%s\t%s\n", n, c.type, c.comment))
end
"""

FAV_FILTER_RUNNER = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, text = text, comment = cmt or ""}
end
function yield(c)
  yielded[#yielded + 1] = c
end
local filt = require("jcz_wrap_filter")
local raw = {
  Candidate("jcz_favourite", 0, 3, "第二", ""),
  Candidate("jcz_favourite", 0, 3, "第一", ""),
  Candidate("jcz_spell", 0, 3, "第一", ""),
  Candidate("jcz_wrap", 0, 3, "WRAP", "s-left"),
  Candidate("jcz_linear", 0, 3, "LIN", "linear"),
}
local i = 0
local src = {
  iter = function()
    return function()
      i = i + 1
      return raw[i]
    end
  end,
}
filt(src, {})
for n, c in ipairs(yielded) do
  io.write(string.format("%d\t%s\t%s\n", n, c.type, c.text))
end
"""

REPEAT_RUNNER = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, start = s, _end = e, text = text, comment = cmt or ""}
end
function yield(c)
  yielded[#yielded + 1] = c
end

local repeat_filter = require("jcz_repeat")

local function hexes(text)
  local bits = {}
  for _, cp in utf8.codes(text) do
    bits[#bits + 1] = string.format("%X", cp)
  end
  return table.concat(bits, " ")
end

local function history(prev)
  return {
    empty = function() return prev == nil end,
    back = function() return { text = prev } end,
  }
end

local function run(prev, raw)
  yielded = {}
  local i = 0
  local src = {
    iter = function()
      return function()
        i = i + 1
        return raw[i]
      end
    end,
  }
  local env = { engine = { context = { commit_history = history(prev) } } }
  repeat_filter(src, env)
  return yielded
end

local function row(typ, text)
  return Candidate(typ, 0, 1, text, "")
end

local function emit(name, rows)
  io.write("CASE\t" .. name .. "\n")
  for n, c in ipairs(rows) do
    io.write(string.format("%d\t%s\t%s\t%s\n", n, c.type, hexes(c.text), c.comment))
  end
  io.write("END\n")
end

local seat = utf8.char(0x10B123)
local cluster = seat .. utf8.char(0x0301) .. utf8.char(0xE0100, 0xE0104)
local ren = utf8.char(0x4EBA)
local yan = utf8.char(0x4EC1)
local tin = utf8.char(0x5929)

emit("johab", run(seat, { row("jcz_spell", seat), row("jcz_linear", "LIN") }))
emit("cluster", run(cluster, { row("jcz_spell", cluster), row("jcz_spell", seat) }))
emit("honzi", run(ren, { row("hanzi", ren), row("hanzi", yan) }))
emit("miss", run(ren, { row("hanzi", tin) }))
emit("phrase", run(ren .. ren, { row("hanzi", ren) }))
emit("once", run(ren, { row("hanzi", ren), row("hanzi", ren) }))
"""

FAV_LOAD_RUNNER = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, text = text, comment = cmt or ""}
end
function yield(c)
  yielded[#yielded + 1] = c
end
local fav = require("jcz_favourites")
local env = {favourites_path = [[DICT_PATH]]}
fav.init(env)
fav.func("sdw", {start = 0, _end = 3}, env)
fav.func("other", {start = 0, _end = 5}, env)
for n, c in ipairs(yielded) do
  io.write(string.format("%d\t%s\t%s\n", n, c.type, c.text))
end
"""

GIGAT_MENU_RUNNER = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, text = text, comment = cmt or ""}
end
function yield(c)
  yielded[#yielded + 1] = c
end

local fav = require("jcz_favourites")
local spell = require("jcz_spell")
local filt = require("jcz_wrap_filter")
local env = {engine = {schema = {schema_id = "jcz_johab"}}}
fav.init(env)
spell.init(env)

local function hexes(text)
  local bits = {}
  for _, cp in utf8.codes(text) do
    bits[#bits + 1] = string.format("%X", cp)
  end
  return table.concat(bits, " ")
end

local function run_menu(input)
  yielded = {}
  fav.func(input, {start = 0, _end = #input}, env)
  spell.func(input, {start = 0, _end = #input}, env)
  local raw = yielded
  local i = 0
  local src = {
    iter = function()
      return function()
        i = i + 1
        return raw[i]
      end
    end,
  }
  yielded = {}
  filt(src, env)
  return yielded
end

for line in io.lines() do
  if line ~= "" then
    local ok, cands_or_err = pcall(run_menu, line)
    if not ok then
      io.write("ERR\t" .. line .. "\t" .. tostring(cands_or_err) .. "\n")
    else
      io.write("IN\t" .. line .. "\n")
      for n, c in ipairs(cands_or_err) do
        io.write(
          string.format("C\t%d\t%s\t%s\t%s\n", n, c.type, hexes(c.text), c.comment)
        )
      end
      io.write("END\n")
    end
  end
end
"""


def _hexes(text: str) -> str:
    return " ".join(f"{ord(ch):X}" for ch in text)


def _classical_seat(stem: str) -> str | None:
    for p in parse_syllable(stem):
        if classify_family(p) == "classical":
            return to_johab_commit(p)
    return None


def _classical_seat_toned(stem: str, digit: str) -> str | None:
    for p in parse_syllable(stem + digit):
        if classify_family(p) == "classical":
            return to_johab_commit(p)
    return None


def _first_wrap_payload(family_index: int) -> tuple[str, str, str]:
    """(wrap_name, mirror, selector pair) for wrap_families[family_index] (1-based)."""
    from jczspec.selectors import pair_for

    inv = load_classified_inventory()
    slot = inv["slots"][family_index - 1]
    rec = slot["records"][0]
    wrap = slot["slot"]
    char = rec["char"]
    m = mirror_cp(ord(char)) if len(char) == 1 else None
    display = chr(m) if m is not None else char
    return wrap, display, pair_for(char) or ""


def _classical_stems() -> list[str]:
    stems = ["zik", "sik", "bat", "gwaa"]
    seen = set(stems)
    for onset, letters in ONSETS.items():
        if len(letters) != 1:
            continue
        for final in FINALS:
            syl = onset + final
            if syl in seen:
                continue
            parses = parse_syllable(syl)
            if any(classify_family(p) == "classical" for p in parses):
                stems.append(syl)
                seen.add(syl)
    return stems


def _parse_menus(stdout: str) -> dict[str, list[dict]]:
    menus: dict[str, list[dict]] = {}
    cur: str | None = None
    for line in stdout.splitlines():
        if line.startswith("ERR\t"):
            raise AssertionError(f"lua menu error: {line}")
        if line.startswith("IN\t"):
            cur = line.split("\t", 1)[1]
            menus[cur] = []
            continue
        if line == "END":
            cur = None
            continue
        if line.startswith("C\t") and cur is not None:
            _, n, typ, hexes, cmt = line.split("\t", 4)
            menus[cur].append(
                {"n": int(n), "type": typ, "hexes": hexes, "comment": cmt}
            )
    return menus


class JczMenuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lua = shutil.which("lua") or shutil.which("luajit")
        if not cls.lua:
            raise unittest.SkipTest("lua not installed")
        cls.stems = _classical_stems()
        cls.suffixes = ("", "v", "vv", "x", "xx", "xv", "vx")
        keys: list[str] = []
        for stem in cls.stems:
            for suf in cls.suffixes:
                keys.append(stem + suf)
        runner = RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            cls.runner = Path(f.name)
        proc = subprocess.run(
            [cls.lua, str(cls.runner)],
            input="\n".join(keys) + "\n",
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            cls.runner.unlink(missing_ok=True)
            raise AssertionError(f"lua runner failed: {proc.stderr}")
        cls.menus = _parse_menus(proc.stdout)

    @classmethod
    def tearDownClass(cls) -> None:
        Path(getattr(cls, "runner", "")).unlink(missing_ok=True)

    def test_parse_zik_classical_first(self) -> None:
        parses = parse_syllable("zik")
        self.assertGreaterEqual(len(parses), 2)
        self.assertEqual(parses[0].kind, "classical")
        self.assertEqual(classify_family(parses[0]), "classical")

    def test_memory_undefined_does_not_error(self) -> None:
        self.assertIn("zik", self.menus)
        self.assertTrue(self.menus["zik"])

    def test_classical_first_every_key(self) -> None:
        wrap1_name, wrap1_char, wrap1_vs = _first_wrap_payload(1)
        wrap2_name, wrap2_char, wrap2_vs = _first_wrap_payload(2)
        self.assertEqual(wrap1_name, "s-left")
        self.assertEqual(wrap2_name, "s-right")
        self.assertEqual(ord(wrap1_char), 0xF73E6)

        for stem in self.stems:
            seat = _classical_seat(stem)
            self.assertIsNotNone(seat, msg=stem)
            seat_hex = _hexes(seat)
            seat_t1 = _classical_seat_toned(stem, "1")
            seat_t2 = _classical_seat_toned(stem, "2")
            self.assertIsNotNone(seat_t1, msg=stem)
            self.assertIsNotNone(seat_t2, msg=stem)

            for suf in self.suffixes:
                key = stem + suf
                rows = self.menus.get(key)
                self.assertTrue(rows, msg=f"no menu for {key}")
                first = rows[0]
                n_x = suf.count("x")
                n_v = suf.count("v")

                if n_x == 0:
                    expect = _hexes(seat_t1 if n_v == 1 else seat_t2 if n_v == 2 else seat)
                    self.assertEqual(first["type"], "jcz_spell", msg=key)
                    self.assertEqual(first["hexes"], expect, msg=key)
                else:
                    base = seat_t1 if n_v else seat
                    char, vs = (wrap1_char, wrap1_vs) if n_x == 1 else (wrap2_char, wrap2_vs)
                    expect = _hexes(base + vs if vs else base + chr(dedicated_joiner_cp()) + char)
                    self.assertEqual(first["type"], "jcz_wrap", msg=key)
                    self.assertEqual(first["hexes"], expect, msg=key)
                    # Bare classical seat still before linear.
                    types = [r["type"] for r in rows]
                    self.assertIn("jcz_spell", types, msg=key)
                    self.assertIn("jcz_linear", types, msg=key)
                    self.assertLess(types.index("jcz_spell"), types.index("jcz_linear"), msg=key)
                    bare = next(r for r in rows if r["type"] == "jcz_spell")
                    bare_hex = _hexes(seat_t1 if n_v else seat)
                    self.assertEqual(bare["hexes"], bare_hex, msg=key)

    def test_unseated_composites_pack(self) -> None:
        """Every unseated composite commits as one character, bare and wrapped."""
        sys.path.insert(0, str(REPO / "font" / "tests" / "editing"))
        from corpus import find_exemplars
        from jczspec.continuations import pack_open
        from jczspec.johab import to_johab
        from jczspec.syllable_seat import is_closed_set

        exemplars = [row for row in find_exemplars() if not is_closed_set(row.parse)]
        self.assertEqual(len(exemplars), 27)
        joiner = f"{dedicated_joiner_cp():X}"
        _, _, pair = _first_wrap_payload(1)
        self.assertTrue(pair)
        keys = [row.roman for row in exemplars] + [row.roman + "x" for row in exemplars]
        runner = RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                input="\n".join(keys) + "\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            menus = _parse_menus(proc.stdout)
        finally:
            path.unlink(missing_ok=True)
        for row in exemplars:
            spelled = to_johab(row.parse)
            packed = pack_open(spelled)
            commit = spelled if packed is None else packed
            self.assertNotIn(chr(dedicated_joiner_cp()), commit, msg=row.shape.label)
            bare = menus.get(row.roman) or []
            spells = [item for item in bare if item["type"] == "jcz_spell"]
            self.assertTrue(spells, msg=row.shape.label)
            for item in bare:
                self.assertNotIn(joiner, item["hexes"].split(), msg=row.shape.label)
            self.assertIn(_hexes(commit), [item["hexes"] for item in spells], msg=row.shape.label)
            wrapped = menus.get(row.roman + "x") or []
            wraps = [item for item in wrapped if item["type"] == "jcz_wrap"]
            self.assertIn(_hexes(commit + pair), [item["hexes"] for item in wraps], msg=row.shape.label)
            for item in wrapped:
                self.assertNotIn(joiner, item["hexes"].split(), msg=row.shape.label + "x")

    def test_smik_negator_packs(self) -> None:
        """五 and 文 inside a stack both pack. The shape census never used 五."""
        from jczspec.continuations import pack_open
        from jczspec.johab import to_johab

        parses = parse_syllable("smik")
        self.assertEqual(
            [p.letters for p in parses],
            ["厶文夕", "厶五夕", "厶文子臼", "厶五子臼"],
        )
        joiner = f"{dedicated_joiner_cp():X}"
        _, _, pair = _first_wrap_payload(1)
        self.assertTrue(pair)
        runner = RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                input="smik\nsmikx\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            menus = _parse_menus(proc.stdout)
        finally:
            path.unlink(missing_ok=True)
        spells = [item for item in menus.get("smik") or [] if item["type"] == "jcz_spell"]
        wraps = [item for item in menus.get("smikx") or [] if item["type"] == "jcz_wrap"]
        self.assertTrue(spells)
        for parse in parses:
            packed = pack_open(to_johab(parse))
            self.assertIsNotNone(packed, msg=parse.letters)
            commit = to_johab_commit(parse)
            self.assertEqual(commit, packed, msg=parse.letters)
            self.assertNotIn(joiner, _hexes(commit).split(), msg=parse.letters)
            self.assertIn(_hexes(commit), [item["hexes"] for item in spells], msg=parse.letters)
            self.assertIn(
                _hexes(commit + pair),
                [item["hexes"] for item in wraps],
                msg=parse.letters,
            )

    def test_sdwx_commits_selector_pair(self) -> None:
        """sdwx candidate 1 ends in the selector pair for 亻, not the hanzi or the mirror."""
        runner = RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            path = Path(f.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                input="sdwx\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            menus = _parse_menus(proc.stdout)
        finally:
            path.unlink(missing_ok=True)
        rows = menus.get("sdwx")
        self.assertTrue(rows, msg="no menu for sdwx")
        first = rows[0]
        self.assertEqual(first["type"], "jcz_wrap")
        from jczspec.selectors import pair_for

        pair = pair_for("亻")
        assert pair is not None
        cps = first["hexes"].split()
        self.assertNotIn("4EBB", cps)
        self.assertNotIn("F73E6", cps)
        self.assertEqual(cps[-2:], [f"{ord(pair[0]):X}", f"{ord(pair[1]):X}"])

    def _menu(self, keys: str) -> dict[str, list[dict]]:
        runner = RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                input=keys if keys.endswith("\n") else keys + "\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            return _parse_menus(proc.stdout)
        finally:
            path.unlink(missing_ok=True)

    def test_linear_semanophore_full_glyph(self) -> None:
        """x attaches the family's real radicals to linear text, front or end."""
        def classical_body(stem: str) -> str:
            parses = sorted(
                parse_syllable(stem, dual=True),
                key=lambda p: 0 if classify_family(p) == "classical" else 1,
            )
            return to_johab_linear(parses[0])

        menus = self._menu("sdwx\nsdwxx\nei'samx\nei'ai'i'samx\n")
        sdw = classical_body("sdw")
        left = [r for r in menus["sdwx"] if r["type"] == "jcz_linear"]
        self.assertEqual(menus["sdwx"][0]["type"], "jcz_wrap")
        self.assertTrue(left)
        self.assertEqual(left[0]["comment"], "linear")
        left_hexes = [r["hexes"] for r in left]
        self.assertEqual(left_hexes[0], _hexes("亻" + sdw))
        self.assertIn(_hexes(sdw), left_hexes)
        self.assertLess(left_hexes.index(_hexes("亻" + sdw)), left_hexes.index(_hexes(sdw)))

        right = [r for r in menus["sdwxx"] if r["type"] == "jcz_linear"]
        self.assertTrue(right)
        self.assertEqual(right[0]["hexes"], _hexes(sdw + "刂"))

        span_parses = []
        for stem in ("ei", "ai", "i", "sam"):
            parses = sorted(
                parse_syllable(stem, dual=True),
                key=lambda p: 0 if classify_family(p) == "classical" else 1,
            )
            span_parses.append(parses[0])
        body = to_johab_linear_span(span_parses)
        rows = menus["ei'ai'i'samx"]
        self.assertTrue(rows)
        self.assertTrue(all(r["type"] == "jcz_linear" for r in rows))
        self.assertEqual(rows[0]["hexes"], _hexes("亻" + body))
        self.assertEqual(rows[-1]["hexes"], _hexes(body))
        self.assertEqual(rows[0]["hexes"], _hexes(to_johab_linear_span(span_parses, wrapped_semanophore="亻")))

        ei_sam = [span_parses[0], span_parses[-1]]
        short_body = to_johab_linear_span(ei_sam)
        self.assertEqual(menus["ei'samx"][0]["hexes"], _hexes("亻" + short_body))

    def test_zik_plain_order(self) -> None:
        rows = self.menus["zik"]
        self.assertEqual(rows[0]["type"], "jcz_spell")
        self.assertEqual(rows[0]["hexes"], _hexes(_classical_seat("zik")))
        self.assertGreaterEqual(len(rows), 4)
        self.assertEqual(rows[1]["type"], "jcz_spell")
        self.assertEqual(rows[2]["type"], "jcz_linear")
        self.assertEqual(rows[2]["comment"], "linear")

    def test_filter_jcz_wins_dedupe(self) -> None:
        runner = FILTER_RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            path = Path(f.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            lines = [ln for ln in proc.stdout.splitlines() if ln]
            self.assertTrue(lines)
            self.assertTrue(lines[0].startswith("1\tjcz_spell"))
            self.assertNotIn("dict", proc.stdout)
        finally:
            path.unlink(missing_ok=True)

    def test_favourites_lead_and_win_dedupe(self) -> None:
        runner = FAV_FILTER_RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            path = Path(f.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            lines = [ln for ln in proc.stdout.splitlines() if ln]
            self.assertEqual(
                lines,
                [
                    "1\tjcz_favourite\t第二",
                    "2\tjcz_favourite\t第一",
                    "3\tjcz_wrap\tWRAP",
                    "4\tjcz_linear\tLIN",
                ],
            )
        finally:
            path.unlink(missing_ok=True)

    def test_repeat_mark_follows_the_same_character(self) -> None:
        runner = REPEAT_RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            path = Path(f.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        finally:
            path.unlink(missing_ok=True)
        cases: dict[str, list[tuple[str, str, str]]] = {}
        name = ""
        for line in proc.stdout.splitlines():
            if line.startswith("CASE\t"):
                name = line.split("\t", 1)[1]
                cases[name] = []
            elif line == "END":
                name = ""
            elif name:
                n, typ, hx, cmt = line.split("\t")
                cases[name].append((typ, hx, cmt))
        mark = f"{ord('々'):X}"
        seat = f"{0x10B123:X}"
        cluster = f"{0x10B123:X} {0x0301:X} {0xE0100:X} {0xE0104:X}"
        ren = f"{0x4EBA:X}"
        self.assertEqual(
            cases["johab"],
            [
                ("jcz_spell", seat, ""),
                ("repeat", mark, "同前"),
                ("jcz_linear", _hexes("LIN"), ""),
            ],
        )
        self.assertEqual(
            cases["cluster"],
            [
                ("jcz_spell", cluster, ""),
                ("repeat", mark, "同前"),
                ("jcz_spell", seat, ""),
            ],
        )
        self.assertEqual(cases["honzi"][0][0], "hanzi")
        self.assertEqual(cases["honzi"][1], ("repeat", mark, "同前"))
        self.assertEqual(cases["honzi"][2][0], "hanzi")
        self.assertEqual(cases["miss"], [("hanzi", f"{0x5929:X}", "")])
        self.assertEqual(
            cases["phrase"],
            [("hanzi", ren, ""), ("repeat", mark, "同前")],
        )
        self.assertEqual(
            [row[0] for row in cases["once"]],
            ["hanzi", "repeat", "hanzi"],
        )

    def test_favourites_table_matches_exact_code(self) -> None:
        dict_path = REPO / "rime" / "jcz_johab.favourites.dict.yaml"
        self.assertTrue(dict_path.is_file())
        with tempfile.NamedTemporaryFile(
            "w", suffix=".dict.yaml", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(
                "---\n"
                "name: jcz_johab.favourites\n"
                'version: "1"\n'
                "sort: original\n"
                "...\n"
                "# 例\tsdw\n"
                "第二\tsdw\n"
                "第一\tsdw\textra\n"
                "別處\tother\n"
            )
            fav_dict = Path(handle.name)
        runner = (
            FAV_LOAD_RUNNER.replace("LUA_DIR", str(LUA_DIR)).replace(
                "DICT_PATH", str(fav_dict)
            )
        )
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(runner)
            path = Path(f.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertEqual(
                [ln for ln in proc.stdout.splitlines() if ln],
                [
                    "1\tjcz_favourite\t第二",
                    "2\tjcz_favourite\t第一",
                    "3\tjcz_favourite\t別處",
                ],
            )
        finally:
            path.unlink(missing_ok=True)
            fav_dict.unlink(missing_ok=True)

    def test_gigat_spellings_lead(self) -> None:
        """Continuous gigat leads with the three stored spellings, in file order."""
        gi = chr(0x10B2C7)
        gat = chr(0x10B2BC)
        vs = chr(0xE0101) + chr(0xE0149)
        expected = [
            _hexes(gi + gat),
            _hexes(gi + vs + gat + vs),
            _hexes("言丩子言丩乜"),
        ]
        runner = GIGAT_MENU_RUNNER.replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                input="gigat\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            menus = _parse_menus(proc.stdout)
        finally:
            path.unlink(missing_ok=True)
        rows = menus.get("gigat") or []
        self.assertGreaterEqual(len(rows), 3)
        for row, hexes in zip(rows, expected):
            self.assertEqual(row["type"], "jcz_favourite")
            self.assertEqual(row["hexes"], hexes)

    def test_spaced_gigat_is_the_same_menu(self) -> None:
        """gi gat is one favourite segment. The 言 wrap stays candidate 2."""
        gi = chr(0x10B2C7)
        gat = chr(0x10B2BC)
        vs = chr(0xE0101) + chr(0xE0149)
        expected = [
            _hexes(gi + gat),
            _hexes(gi + vs + gat + vs),
            _hexes("言丩子言丩乜"),
        ]
        runner = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local yielded = {}
function Candidate(typ, s, e, text, cmt)
  return {type = typ, text = text, comment = cmt or "", start = s, finish = e}
end
function yield(c)
  yielded[#yielded + 1] = c
end
function Segment(s, e)
  return {start = s, _end = e, tags = nil}
end
Set = function(t) return t end
local fav = require("jcz_favourites")
local env = {engine = {schema = {schema_id = "jcz_johab"}}}
fav.init(env)
local claimed = {false}
local segmentation = {
  input = "gi gat",
  get_current_start_position = function() return 0 end,
  add_segment = function(_, seg)
    claimed[1] = true
    claimed.start = seg.start
    claimed.finish = seg._end
    return true
  end,
}
local cont = fav.segment(segmentation, env)
assert(cont == false, "span should claim and stop")
assert(claimed[1] and claimed.start == 0 and claimed.finish == 6)
-- Translator sees the whole spaced spelling as one segment.
fav.func("gi gat", {start = 0, _end = 6}, env)
local function hexes(text)
  local bits = {}
  for _, cp in utf8.codes(text) do
    bits[#bits + 1] = string.format("%X", cp)
  end
  return table.concat(bits, " ")
end
for n, c in ipairs(yielded) do
  io.write(string.format("%d\t%s\t%s\t%d\t%d\n", n, c.type, hexes(c.text), c.start, c.finish))
end
""".replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        lines = [ln for ln in proc.stdout.splitlines() if ln]
        self.assertGreaterEqual(len(lines), 3)
        for line, hexes in zip(lines, expected):
            _n, typ, got, start, finish = line.split("\t")
            self.assertEqual(typ, "jcz_favourite")
            self.assertEqual(got, hexes)
            self.assertEqual(start, "0")
            self.assertEqual(finish, "6")
        self.assertTrue(lines[1].split("\t")[2].startswith("10B2C7 E0101 E0149"))

    def test_favourites_dict_path_falls_back_to_home_rime(self) -> None:
        """Relative debug.getinfo still finds ~/Library/Rime favourites."""
        runner = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
-- Pretend Squirrel loaded us with a relative source by calling dict_path
-- after requiring; the real module's dict_path tries HOME.
local fav = require("jcz_favourites")
local path = fav.dict_path()
io.write(tostring(path) .. "\n")
local env = {}
fav.init(env)
local n = 0
for _ in pairs(env.by_code or {}) do n = n + 1 end
io.write(tostring(n) .. "\n")
local rows = env.by_code and env.by_code["gigat"]
io.write(tostring(rows and #rows or 0) .. "\n")
""".replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        lines = [ln for ln in proc.stdout.splitlines() if ln]
        self.assertGreaterEqual(len(lines), 3)
        self.assertTrue(lines[0].endswith("jcz_johab.favourites.dict.yaml"))
        self.assertGreaterEqual(int(lines[1]), 1)
        self.assertEqual(lines[2], "3")

    def test_ids_menu_drops_idc_and_uses_the_radical_character(self) -> None:
        """IDS commits the letters and the real radical, never U+2FF0–U+2FFB."""
        runner = RUNNER.replace(
            'schema_id = "jcz_johab"',
            'schema_id = "jcz_johab_ids"',
        ).replace("LUA_DIR", str(LUA_DIR))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
            handle.write(runner)
            path = Path(handle.name)
        try:
            proc = subprocess.run(
                [self.lua, str(path)],
                input="sdw\nsdwx\n",
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        menus = _parse_menus(proc.stdout)
        for key, rows in menus.items():
            self.assertTrue(rows, msg=key)
            for row in rows:
                for cp in row["hexes"].split():
                    self.assertFalse(0x2FF0 <= int(cp, 16) <= 0x2FFB, msg=row["hexes"])
        wraps = [r for r in menus["sdwx"] if r["type"] == "jcz_wrap"]
        self.assertTrue(wraps)
        self.assertTrue(wraps[0]["hexes"].startswith("4EBB "))
        self.assertNotIn("F73E6", wraps[0]["hexes"])
        bare = menus["sdw"][0]["hexes"].split()
        self.assertNotIn("4EBB", bare)
        self.assertNotIn("F73E6", bare)


if __name__ == "__main__":
    unittest.main()
