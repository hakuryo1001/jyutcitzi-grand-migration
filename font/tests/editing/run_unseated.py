#!/usr/bin/env python3
"""Backspace, copy, and shaping for every unseated composite.

The 27 shapes with no seat, tones 0–8, bare and with every semanophore.
The bytes are what Squirrel's Lua encoder inserts. A bare syllable is 243
cases. With a radical it is those syllables times every semanophore.

    .venv/bin/python font/tests/editing/run_unseated.py

Prints PASS only when every case passed. Failures land in
font/engine/results/editing-unseated.md.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FONT = REPO / "font" / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf"
SWIFT = HERE / "test_appkit_editing.swift"
LUA_DIR = REPO / "rime" / "lua"
REPORT = REPO / "font" / "engine" / "results" / "editing-unseated.md"

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))

from corpus import (  # noqa: E402
    TONES,
    Exemplar,
    commit_text,
    find_exemplars,
    hex_cps,
    radicals,
    second_square,
    with_tone,
)
from jczspec.johab import to_johab  # noqa: E402
from jczspec.syllable_seat import is_closed_set, to_johab_commit  # noqa: E402
from run_matrix import Engines, installed_font_mismatches  # noqa: E402


def unseated(exemplars: list[Exemplar]) -> list[Exemplar]:
    rows = [row for row in exemplars if not is_closed_set(row.parse)]
    if len(rows) != 27:
        labels = ", ".join(row.shape.label for row in rows)
        raise RuntimeError(f"expected 27 unseated shapes, got {len(rows)}: {labels}")
    return rows


def _lua_check(rows: list[Exemplar], rads: list[str]) -> list[str]:
    """Lua's commit for every shape, tone, and radical must match Python."""
    lua = shutil.which("lua") or shutil.which("luajit")
    if not lua:
        return ["lua is not installed"]
    script = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local enc = require("jcz_encode")
local data = require("jcz_spell_data")
local function hexify(s)
  local t = {}
  for _, cp in utf8.codes(s) do
    t[#t + 1] = string.format("%X", cp)
  end
  return table.concat(t, ".")
end
for line in io.lines() do
  local roman, digit = line:match("^([^\t]+)\t([^\t]+)$")
  local parses = enc.parse_syllable(roman, true)
  local bare = {}
  local wraps = {}
  for _, p in ipairs(parses) do
    local toned = digit == "0" and p or enc.with_tone(p, digit)
    local commit = enc.to_johab_commit(toned)
    bare[#bare + 1] = hexify(commit)
    for _, family in ipairs(data.wrap_families or {}) do
      for _, item in ipairs(family.items or {}) do
        local vs = item.vs or ""
        if vs ~= "" then
          wraps[#wraps + 1] = hexify(enc.wrap_johab(commit, "", vs))
        end
      end
    end
  end
  io.write(roman, "\t", digit, "\t", table.concat(bare, ","), "\t", table.concat(wraps, ","), "\n")
end
"""
    script = script.replace("LUA_DIR", str(LUA_DIR))
    payload = "".join(
        f"{row.roman}\t{digit or '0'}\n" for row in rows for digit in TONES
    )
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
        handle.write(script)
        path = handle.name
    try:
        proc = subprocess.run(
            [lua, path],
            input=payload,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        Path(path).unlink(missing_ok=True)
    if proc.returncode != 0:
        return [f"lua encoder failed: {proc.stderr.strip()}"]
    got: dict[tuple[str, str], tuple[set[str], set[str]]] = {}
    for line in proc.stdout.splitlines():
        roman, digit, bare, wraps = line.split("\t", 3)
        got[(roman, digit)] = (
            set(filter(None, bare.split(","))),
            set(filter(None, wraps.split(","))),
        )
    mismatches = []
    for row in rows:
        for digit in TONES:
            tone = digit or "0"
            parse = with_tone(row.parse, digit)
            found = got.get((row.roman, tone))
            if found is None:
                mismatches.append(f"{row.shape.label} {row.roman} tone {tone} missing from lua")
                continue
            bare_set, wrap_set = found
            bare = hex_cps(to_johab_commit(parse))
            if bare not in bare_set:
                mismatches.append(
                    f"{row.shape.label} {row.roman} tone {tone} bare {bare} lua {sorted(bare_set)}"
                )
            for radical in rads:
                expect = hex_cps(commit_text(parse, radical))
                if expect not in wrap_set:
                    mismatches.append(
                        f"{row.shape.label} {row.roman} tone {tone} {radical} {expect}"
                    )
                    break
    return mismatches


def _ink(engines: Engines, text: str) -> dict[str, dict]:
    out = {}
    for engine, detail in (
        ("hb", engines.shape_hb(text)),
        ("ct", engines.shape_ct(text)),
    ):
        names = engines.names(detail["gids"])
        out[engine] = {
            "ink": [name for name in names if name != "jcz.J"],
            "raw": names,
            "carriers": sum(1 for adv in detail["advances"] if abs(adv - 1000.0) < 1.0),
            "width": detail["width"],
        }
    return out


def _problems(engines: Engines, text: str, joiner: str, radical: str, neighbour: str) -> list[str]:
    problems = []
    got = _ink(engines, text)
    other = _ink(engines, joiner)
    pair = _ink(engines, text + neighbour)
    cp = ord(radical) if radical else 0
    stem = f"{cp:04X}"
    for engine in ("hb", "ct"):
        bits = []
        side = got[engine]
        if side["carriers"] != 1 or abs(side["width"] - 1000.0) >= 1.0:
            bits.append(f"carriers {side['carriers']} width {side['width']:.1f}")
        if side["ink"] != other[engine]["ink"]:
            bits.append("glyphs differ from the joiner spelling")
        if any(name == ".notdef" or name.startswith("gid") for name in side["raw"]):
            bits.append("missing glyph")
        if radical:
            present = any(
                f"jcz.s.{stem}." in name or f"jcz.sem.{stem}." in name
                for name in side["raw"]
            )
            if not present:
                bits.append(f"radical U+{stem} missing")
        followed = pair[engine]
        if followed["carriers"] != 2 or abs(followed["width"] - 2000.0) >= 1.0:
            bits.append(f"next syllable carriers {followed['carriers']} width {followed['width']:.1f}")
        if bits:
            problems.append(f"{engine}: " + ", ".join(bits))
    return problems


def _write_report(
    rows: list[Exemplar],
    n_radicals: int,
    lua_bad: list[str],
    appkit_cases: int,
    appkit_fails: list[str],
    shape_fails: list[str],
    elapsed: float,
) -> None:
    bare = len(rows) * len(TONES)
    wrapped = bare * n_radicals
    total = bare + wrapped
    clean = not lua_bad and not appkit_fails and not shape_fails and appkit_cases == total
    lines = [
        "# Unseated composites",
        "",
        "- Date: 2026-12-11",
        "- Face: JyutcitziJohabPmingliu-Regular",
        f"- Shapes: {len(rows)}",
        f"- Bare syllables: {bare} ({len(rows)} shapes × {len(TONES)} tones)",
        f"- With a semanophore: {wrapped} ({bare} × {n_radicals} radicals)",
        f"- Lua mismatches: {len(lua_bad)}",
        f"- AppKit cases: {appkit_cases}, failures: {len(appkit_fails)}",
        f"- Shaping failures: {len(shape_fails)}",
        f"- Elapsed: {elapsed:.0f}s",
        "- Neighbour typed after each square: `baa` + 亻",
        "",
        "## Shapes",
        "",
    ]
    for row in rows:
        lines.append(f"- `{row.shape.label}` {row.roman}")
    lines.append("")
    for title, items in (
        ("Lua mismatches", lua_bad),
        ("AppKit failures", appkit_fails),
        ("Shaping failures", shape_fails),
    ):
        if not items:
            continue
        lines.append(f"## {title}")
        lines.append("")
        for item in items[:200]:
            lines.append(f"- {item}")
        if len(items) > 200:
            lines.append(f"- … {len(items) - 200} more")
        lines.append("")
    lines.append("PASS" if clean else "FAIL")
    lines.append("")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    if not FONT.is_file():
        print(f"missing font {FONT}", file=sys.stderr)
        return 1
    font_bad = installed_font_mismatches()
    if font_bad:
        for row in font_bad:
            print(row, file=sys.stderr)
        return 1

    started = time.monotonic()
    rows = unseated(find_exemplars())
    rads = radicals()
    print(f"unseated {len(rows)} radicals {len(rads)}", flush=True)
    for row in rows:
        print(f"  {row.shape.label} {row.roman}", flush=True)

    lua_bad = _lua_check(rows, rads)
    if lua_bad:
        print(f"lua mismatches {len(lua_bad)}", flush=True)
        for row in lua_bad[:8]:
            print(f"  {row}", flush=True)
    else:
        print("lua commit check ok", flush=True)

    neighbour = second_square()
    cases: list[tuple[str, str, str, str]] = []
    for row in rows:
        for digit in TONES:
            parse = with_tone(row.parse, digit)
            tone = digit or "0"
            bare = to_johab_commit(parse)
            joined = to_johab(parse)
            cases.append((f"{row.shape.label}|{row.roman}|{tone}|bare", bare, joined, ""))
            for radical in rads:
                cases.append(
                    (
                        f"{row.shape.label}|{row.roman}|{tone}|{radical}",
                        commit_text(parse, radical),
                        joined + commit_text(parse, radical)[len(bare):],
                        radical,
                    )
                )
    corpus_path = Path(tempfile.mkstemp(prefix="jcz-unseated-", suffix=".txt")[1])
    with corpus_path.open("w", encoding="utf-8") as handle:
        for label, square, _joined, _radical in cases:
            handle.write(f"{label}\t{hex_cps(square)}\n")
    print(f"corpus {len(cases)} -> {corpus_path}", flush=True)

    swift = shutil.which("swift")
    if not swift:
        print("swift is not installed", file=sys.stderr)
        return 1
    proc = subprocess.Popen(
        [swift, str(SWIFT), str(FONT), str(corpus_path), hex_cps(neighbour)],
        stdout=subprocess.PIPE,
        stderr=None,
        text=True,
    )
    appkit_fails: list[str] = []
    appkit_cases = 0

    def _read_appkit() -> None:
        nonlocal appkit_cases
        assert proc.stdout is not None
        for line in proc.stdout:
            if line.startswith("SUMMARY\t"):
                appkit_cases = int(line.split("\t")[1])
            elif line.startswith("FAIL\t"):
                appkit_fails.append(line[5:].rstrip("\n").replace("\t", " "))

    reader = threading.Thread(target=_read_appkit, daemon=True)
    reader.start()

    engines = Engines(FONT)
    shape_fails: list[str] = []
    for seen, (label, square, joined, radical) in enumerate(cases, start=1):
        for problem in _problems(engines, square, joined, radical, neighbour):
            shape_fails.append(f"{label} {problem}")
            if len(shape_fails) > 50:
                break
        if shape_fails and len(shape_fails) > 50:
            break
        if seen % 5000 == 0:
            print(f"shaped {seen} fails {len(shape_fails)}", flush=True)
    proc.wait()
    reader.join()
    corpus_path.unlink(missing_ok=True)
    if proc.returncode not in (0, 1):
        appkit_fails.append(f"swift exit {proc.returncode}")

    elapsed = time.monotonic() - started
    _write_report(rows, len(rads), lua_bad, appkit_cases, appkit_fails, shape_fails, elapsed)
    print(f"wrote {REPORT}", flush=True)
    total = len(rows) * len(TONES) * (1 + len(rads))
    clean = not lua_bad and not appkit_fails and not shape_fails and appkit_cases == total
    print(
        f"appkit {appkit_cases} fails {len(appkit_fails)} "
        f"shape fails {len(shape_fails)} lua {len(lua_bad)} {elapsed:.0f}s",
        flush=True,
    )
    if clean:
        print("PASS", flush=True)
        return 0
    print("FAIL", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
