#!/usr/bin/env python3
"""Backspace, copy, and a following syllable for every shape × tone × radical.

AppKit NSTextView is the text engine TextEdit uses. HarfBuzz and CoreText
check that each commit is one advance-1000 square and that the next square
stays a second square.

    .venv/bin/python font/tests/editing/run_matrix.py

Prints PASS only when every case passed. Failures land in
font/engine/results/editing-matrix.md.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import hashlib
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
DIST_FACES = (
    ("Jyutcitzi Johab Sans", REPO / "font" / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf"),
    ("Jyutcitzi Johab Serif", REPO / "font" / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf"),
    ("Jyutcitzi Johab PMingLiU", FONT),
)
SWIFT = HERE / "test_appkit_editing.swift"
LUA_DIR = REPO / "rime" / "lua"
REPORT = REPO / "font" / "engine" / "results" / "editing-matrix.md"
SECOND_CP = 0x4EBB

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

sys.path.insert(0, str(HERE))
from corpus import (  # noqa: E402
    SECOND_RADICAL,
    Exemplar,
    commit_text,
    find_exemplars,
    hex_cps,
    iter_commits,
    radicals,
    second_square,
    with_tone,
)


def _utf16_units(text: str) -> list[int]:
    units: list[int] = []
    for ch in text:
        o = ord(ch)
        if o <= 0xFFFF:
            units.append(o)
        else:
            o -= 0x10000
            units.append(0xD800 + (o >> 10))
            units.append(0xDC00 + (o & 0x3FF))
    return units


class Engines:
    """HarfBuzz and CoreText with the face loaded once."""

    def __init__(self, path: Path) -> None:
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont

        self.hb = hb
        self.order = TTFont(path, lazy=True).getGlyphOrder()
        blob = hb.Blob.from_file_path(str(path))
        self.hb_font = hb.Font(hb.Face(blob))
        self.ct = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreText"))
        self.cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
        self._bind()
        self.ct_font = self._open_font(path)

    def _bind(self) -> None:
        cf, ct = self.cf, self.ct
        CFIndex = ctypes.c_long
        self.CFIndex = CFIndex
        cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
        cf.CFURLCreateFromFileSystemRepresentation.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, CFIndex, ctypes.c_bool,
        ]
        ct.CTFontManagerCreateFontDescriptorsFromURL.restype = ctypes.c_void_p
        ct.CTFontManagerCreateFontDescriptorsFromURL.argtypes = [ctypes.c_void_p]
        cf.CFArrayGetCount.restype = CFIndex
        cf.CFArrayGetCount.argtypes = [ctypes.c_void_p]
        cf.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
        cf.CFArrayGetValueAtIndex.argtypes = [ctypes.c_void_p, CFIndex]
        ct.CTFontCreateWithFontDescriptor.restype = ctypes.c_void_p
        ct.CTFontCreateWithFontDescriptor.argtypes = [
            ctypes.c_void_p, ctypes.c_double, ctypes.c_void_p,
        ]
        cf.CFStringCreateWithCharacters.restype = ctypes.c_void_p
        cf.CFStringCreateWithCharacters.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint16), CFIndex,
        ]
        cf.CFDictionaryCreate.restype = ctypes.c_void_p
        cf.CFDictionaryCreate.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            CFIndex,
            ctypes.c_void_p,
            ctypes.c_void_p,
        ]
        cf.CFAttributedStringCreate.restype = ctypes.c_void_p
        cf.CFAttributedStringCreate.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        ct.CTLineCreateWithAttributedString.restype = ctypes.c_void_p
        ct.CTLineCreateWithAttributedString.argtypes = [ctypes.c_void_p]
        ct.CTLineGetTypographicBounds.restype = ctypes.c_double
        ct.CTLineGetTypographicBounds.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double),
        ]
        ct.CTLineGetGlyphRuns.restype = ctypes.c_void_p
        ct.CTLineGetGlyphRuns.argtypes = [ctypes.c_void_p]
        ct.CTRunGetGlyphCount.restype = CFIndex
        ct.CTRunGetGlyphCount.argtypes = [ctypes.c_void_p]

        class CGPoint(ctypes.Structure):
            _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

        class CGSize(ctypes.Structure):
            _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]

        class CFRange(ctypes.Structure):
            _fields_ = [("location", CFIndex), ("length", CFIndex)]

        self.CGPoint = CGPoint
        self.CGSize = CGSize
        self.CFRange = CFRange
        ct.CTRunGetGlyphs.argtypes = [ctypes.c_void_p, CFRange, ctypes.POINTER(ctypes.c_uint16)]
        ct.CTRunGetAdvances.argtypes = [ctypes.c_void_p, CFRange, ctypes.POINTER(CGSize)]
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        self.k_font = ctypes.cast(
            ctypes.c_void_p.in_dll(ct, "kCTFontAttributeName"), ctypes.c_void_p
        ).value

    def _open_font(self, path: Path) -> int:
        raw = str(path.resolve()).encode()
        url = self.cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
        descs = self.ct.CTFontManagerCreateFontDescriptorsFromURL(url)
        if not descs or self.cf.CFArrayGetCount(descs) < 1:
            raise RuntimeError(f"no font descriptors in {path}")
        desc = self.cf.CFArrayGetValueAtIndex(descs, 0)
        font = self.ct.CTFontCreateWithFontDescriptor(desc, 1000.0, None)
        if not font:
            raise RuntimeError(f"CTFontCreateWithFontDescriptor failed for {path}")
        return font

    def names(self, gids: list[int]) -> list[str]:
        order = self.order
        n = len(order)
        return [order[g] if 0 <= g < n else f"gid{g}" for g in gids]

    def shape_hb(self, text: str) -> dict:
        hb = self.hb
        buf = hb.Buffer()
        buf.add_str(text)
        buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, {})
        advances = [float(p.x_advance) for p in buf.glyph_positions]
        return {
            "gids": [int(i.codepoint) for i in buf.glyph_infos],
            "advances": advances,
            "width": sum(advances),
        }

    def shape_ct(self, text: str) -> dict:
        cf, ct = self.cf, self.ct
        units = _utf16_units(text)
        buf = (ctypes.c_uint16 * len(units))(*units)
        cf_str = cf.CFStringCreateWithCharacters(None, buf, len(units))
        keys = (ctypes.c_void_p * 1)(self.k_font)
        vals = (ctypes.c_void_p * 1)(self.ct_font)
        attrs = cf.CFDictionaryCreate(None, keys, vals, 1, None, None)
        attr_str = cf.CFAttributedStringCreate(None, cf_str, attrs)
        line = ct.CTLineCreateWithAttributedString(attr_str)
        try:
            if not line:
                raise RuntimeError("CTLineCreateWithAttributedString failed")
            ascent = ctypes.c_double()
            descent = ctypes.c_double()
            leading = ctypes.c_double()
            width = float(
                ct.CTLineGetTypographicBounds(
                    line, ctypes.byref(ascent), ctypes.byref(descent), ctypes.byref(leading)
                )
            )
            gids: list[int] = []
            advances: list[float] = []
            runs = ct.CTLineGetGlyphRuns(line)
            if runs:
                for ri in range(int(cf.CFArrayGetCount(runs))):
                    run = cf.CFArrayGetValueAtIndex(runs, ri)
                    n = int(ct.CTRunGetGlyphCount(run))
                    if n <= 0:
                        continue
                    glyphs = (ctypes.c_uint16 * n)()
                    adv = (self.CGSize * n)()
                    rng = self.CFRange(0, n)
                    ct.CTRunGetGlyphs(run, rng, glyphs)
                    ct.CTRunGetAdvances(run, rng, adv)
                    for i in range(n):
                        gids.append(int(glyphs[i]))
                        advances.append(float(adv[i].width))
            return {"gids": gids, "advances": advances, "width": width}
        finally:
            if line:
                cf.CFRelease(line)
            if attr_str:
                cf.CFRelease(attr_str)
            if attrs:
                cf.CFRelease(attrs)
            if cf_str:
                cf.CFRelease(cf_str)


def _lua_check(exemplars: list[Exemplar], radical: str) -> list[str]:
    """One toneless commit and one tone-1 commit per shape must match Lua."""
    lua = shutil.which("lua") or shutil.which("luajit")
    if not lua:
        return ["lua is not installed"]
    from jczspec.selectors import pair_for

    pair = pair_for(radical)
    rows: list[tuple[str, str, str]] = []
    for exemplar in exemplars:
        for digit in ("", "1"):
            expect = commit_text(with_tone(exemplar.parse, digit), radical)
            # The IME parses the stem, then with_tone. A digit glued onto the
            # romanization is not how Squirrel applies a tone.
            rows.append((exemplar.roman, digit or "0", hex_cps(expect)))
    if not pair:
        return [f"no selector pair for {radical!r}"]
    script = r"""
package.path = [[LUA_DIR]] .. "/?.lua;" .. package.path
local enc = require("jcz_encode")
local function unhex(s)
  local t = {}
  for h in s:gmatch("[^.]+") do
    t[#t + 1] = utf8.char(tonumber(h, 16))
  end
  return table.concat(t)
end
local function hexify(s)
  local t = {}
  for _, cp in utf8.codes(s) do
    t[#t + 1] = string.format("%X", cp)
  end
  return table.concat(t, ".")
end
local vs = unhex(arg[1])
for line in io.lines() do
  local roman, digit = line:match("^([^\t]+)\t([^\t]+)$")
  local parses = enc.parse_syllable(roman, true)
  local parts = {}
  for _, p in ipairs(parses) do
    local toned = digit == "0" and p or enc.with_tone(p, digit)
    parts[#parts + 1] = hexify(enc.wrap_johab(enc.to_johab_commit(toned), "", vs))
  end
  io.write(roman, "\t", digit, "\t", table.concat(parts, ","), "\n")
end
"""
    script = script.replace("LUA_DIR", str(LUA_DIR))
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as handle:
        handle.write(script)
        path = handle.name
    payload = "".join(f"{roman}\t{digit}\n" for roman, digit, _expect in rows)
    try:
        proc = subprocess.run(
            [lua, path, hex_cps(pair)],
            input=payload,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        Path(path).unlink(missing_ok=True)
    if proc.returncode != 0:
        return [f"lua encoder failed: {proc.stderr.strip()}"]
    got = {}
    for line in proc.stdout.splitlines():
        roman, digit, rest = line.split("\t", 2)
        got[(roman, digit)] = set(filter(None, rest.split(",")))
    mismatches = []
    for roman, digit, expect in rows:
        if expect not in got.get((roman, digit), set()):
            mismatches.append(
                f"{roman} tone {digit} python {expect} lua {sorted(got.get((roman, digit), ()))}"
            )
    return mismatches


def _radical_count(names: list[str], cp: int) -> int:
    stem = f"{cp:04X}"
    slot = f"jcz.s.{stem}."
    sem = f"jcz.sem.{stem}."
    return sum(1 for name in names if slot in name or sem in name)


def _shape_problem(
    engines: Engines,
    text: str,
    radical_cp: int,
    carriers: int,
    width: float,
    *,
    pair: bool,
) -> list[str]:
    problems = []
    for engine, detail in (
        ("hb", engines.shape_hb(text)),
        ("ct", engines.shape_ct(text)),
    ):
        names = engines.names(detail["gids"])
        n = sum(1 for adv in detail["advances"] if abs(adv - 1000.0) < 1.0)
        got = detail["width"]
        count = _radical_count(names, radical_cp)
        need = 2 if pair and radical_cp == SECOND_CP else 1
        neighbour = _radical_count(names, SECOND_CP) if pair else need
        bits = []
        if n != carriers:
            bits.append(f"carriers {n}!={carriers}")
        if abs(got - width) >= 1.0:
            bits.append(f"width {got:.1f}!={width:.0f}")
        if count < need:
            bits.append(f"radical U+{radical_cp:04X} ×{count}")
        if pair and neighbour < 1:
            bits.append("neighbour radical missing")
        if any(name == ".notdef" or name.startswith("gid") for name in names):
            bits.append("missing glyph")
        if bits:
            problems.append(f"{engine}: " + ", ".join(bits))
    return problems


def _write_report(
    exemplars: list[Exemplar],
    n_radicals: int,
    lua_bad: list[str],
    appkit_cases: int,
    appkit_fails: list[str],
    shape_fails: list[str],
    elapsed: float,
) -> None:
    total = len(exemplars) * 9 * n_radicals
    clean = not lua_bad and not appkit_fails and not shape_fails and appkit_cases == total
    lines = [
        "# Editing matrix",
        "",
        "- Date: 2026-12-11",
        "- Face: JyutcitziJohabPmingliu-Regular",
        f"- Squares: {total} ({len(exemplars)} shapes × 9 tones × {n_radicals} radicals)",
        f"- Lua commit check: {len(exemplars) * 2 - len(lua_bad)}/{len(exemplars) * 2}",
        f"- AppKit cases: {appkit_cases}, failures: {len(appkit_fails)}",
        f"- Shaping failures: {len(shape_fails)}",
        f"- Elapsed: {elapsed:.0f}s",
        "- Neighbour typed after each square: `baa` + 亻",
        "",
        "## Exemplars",
        "",
    ]
    for exemplar in exemplars:
        kind = "seat" if _is_seat(exemplar) else "packed"
        lines.append(f"- `{exemplar.shape.label}` {exemplar.roman} ({kind})")
    lines.append("")
    if lua_bad:
        lines.append("## Lua mismatches")
        lines.append("")
        for row in lua_bad[:200]:
            lines.append(f"- {row}")
        if len(lua_bad) > 200:
            lines.append(f"- … {len(lua_bad) - 200} more")
        lines.append("")
    if appkit_fails:
        lines.append("## AppKit failures")
        lines.append("")
        for row in appkit_fails[:200]:
            lines.append(f"- {row}")
        if len(appkit_fails) > 200:
            lines.append(f"- … {len(appkit_fails) - 200} more")
        lines.append("")
    if shape_fails:
        lines.append("## Shaping failures")
        lines.append("")
        for row in shape_fails[:200]:
            lines.append(f"- {row}")
        if len(shape_fails) > 200:
            lines.append(f"- … {len(shape_fails) - 200} more")
        lines.append("")
    if clean:
        lines.append("PASS")
    else:
        lines.append("FAIL")
    lines.append("")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def _is_seat(exemplar: Exemplar) -> bool:
    from jczspec.syllable_seat import compose

    return compose(exemplar.parse) is not None


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _cf_string(cf, text: str) -> int:
    units = _utf16_units(text)
    buf = (ctypes.c_uint16 * len(units))(*units)
    return cf.CFStringCreateWithCharacters(None, buf, len(units))


def _read_cf_string(cf, ptr: int) -> str:
    CFIndex = ctypes.c_long

    class CFRange(ctypes.Structure):
        _fields_ = [("location", CFIndex), ("length", CFIndex)]

    cf.CFStringGetLength.restype = CFIndex
    cf.CFStringGetLength.argtypes = [ctypes.c_void_p]
    n = int(cf.CFStringGetLength(ptr))
    buf = (ctypes.c_uint16 * n)()
    cf.CFStringGetCharacters.argtypes = [ctypes.c_void_p, CFRange, ctypes.POINTER(ctypes.c_uint16)]
    cf.CFStringGetCharacters(ptr, CFRange(0, n), buf)
    return "".join(chr(unit) for unit in buf)


def installed_font_mismatches() -> list[str]:
    """Family name to file, the way TextEdit and Squirrel pick a face.

    The resolved file has to be the same bytes as the dist build. A running
    app can still be drawing an older copy it loaded before that file changed.
    """
    ct = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreText"))
    cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
    ct.CTFontCreateWithName.restype = ctypes.c_void_p
    ct.CTFontCreateWithName.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_void_p]
    ct.CTFontCopyAttribute.restype = ctypes.c_void_p
    ct.CTFontCopyAttribute.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    ct.CTFontCopyFamilyName.restype = ctypes.c_void_p
    ct.CTFontCopyFamilyName.argtypes = [ctypes.c_void_p]
    cf.CFURLGetFileSystemRepresentation.restype = ctypes.c_bool
    cf.CFURLGetFileSystemRepresentation.argtypes = [
        ctypes.c_void_p, ctypes.c_bool, ctypes.c_char_p, ctypes.c_long,
    ]
    cf.CFStringCreateWithCharacters.restype = ctypes.c_void_p
    cf.CFStringCreateWithCharacters.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint16), ctypes.c_long,
    ]
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    url_attr = ctypes.c_void_p(
        ctypes.cast(ctypes.c_void_p.in_dll(ct, "kCTFontURLAttribute"), ctypes.c_void_p).value
    )
    problems = []
    for family, dist in DIST_FACES:
        name = _cf_string(cf, family)
        font = ct.CTFontCreateWithName(name, 12.0, None)
        got_family = _read_cf_string(cf, ct.CTFontCopyFamilyName(font)) if font else ""
        url = ct.CTFontCopyAttribute(font, url_attr) if font else None
        path_buf = ctypes.create_string_buffer(4096)
        ok = bool(url) and cf.CFURLGetFileSystemRepresentation(url, True, path_buf, 4096)
        resolved = Path(path_buf.value.decode()) if ok else None
        if got_family != family or resolved is None or not resolved.is_file():
            problems.append(f"{family}: resolved {got_family!r} at {resolved}")
        elif _file_hash(resolved) != _file_hash(dist):
            problems.append(f"{family}: {resolved} is not the dist build {dist}")
        else:
            print(f"installed {family} -> {resolved}", flush=True)
        for ptr in (name, font, url):
            if ptr:
                cf.CFRelease(ptr)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="stop after N squares (smoke)")
    args = parser.parse_args()
    if not FONT.is_file():
        print(f"missing font {FONT}", file=sys.stderr)
        return 1
    font_bad = installed_font_mismatches()
    if font_bad:
        for row in font_bad:
            print(row, file=sys.stderr)
        return 1

    started = time.monotonic()
    exemplars = find_exemplars()
    rads = radicals()
    print(f"exemplars {len(exemplars)} radicals {len(rads)}", flush=True)
    for exemplar in exemplars:
        print(f"  {exemplar.shape.label} {exemplar.roman}", flush=True)

    lua_bad = _lua_check(exemplars, SECOND_RADICAL)
    if lua_bad:
        print(f"lua mismatches {len(lua_bad)}", flush=True)
        for row in lua_bad[:8]:
            print(f"  {row}", flush=True)
    else:
        print("lua commit check ok", flush=True)

    neighbour = second_square()
    corpus_path = Path(tempfile.mkstemp(prefix="jcz-edit-", suffix=".txt")[1])
    n = 0
    with corpus_path.open("w", encoding="utf-8") as handle:
        for label, square in iter_commits(exemplars, rads):
            handle.write(f"{label}\t{hex_cps(square)}\n")
            n += 1
            if args.limit and n >= args.limit:
                break
    print(f"corpus {n} -> {corpus_path}", flush=True)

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
                parts = line.split("\t")
                appkit_cases = int(parts[1])
            elif line.startswith("FAIL\t"):
                appkit_fails.append(line[5:].rstrip("\n").replace("\t", " "))

    reader = threading.Thread(target=_read_appkit, daemon=True)
    reader.start()

    engines = Engines(FONT)
    shape_fails: list[str] = []
    seen = 0
    for label, square in iter_commits(exemplars, rads):
        if args.limit and seen >= args.limit:
            break
        seen += 1
        radical = label.rsplit("|", 1)[-1]
        cp = ord(radical)
        for problem in _shape_problem(engines, square, cp, 1, 1000.0, pair=False):
            shape_fails.append(f"{label} one {problem}")
        for problem in _shape_problem(engines, square + neighbour, cp, 2, 2000.0, pair=True):
            shape_fails.append(f"{label} pair {problem}")
        if seen % 5000 == 0:
            print(f"shaped {seen} fails {len(shape_fails)}", flush=True)

    proc.wait()
    reader.join()
    corpus_path.unlink(missing_ok=True)
    if proc.returncode not in (0, 1):
        appkit_fails.append(f"swift exit {proc.returncode}")

    elapsed = time.monotonic() - started
    full = args.limit == 0
    if full:
        _write_report(exemplars, len(rads), lua_bad, appkit_cases, appkit_fails, shape_fails, elapsed)
        print(f"wrote {REPORT}", flush=True)
    clean = (
        full
        and not lua_bad
        and not appkit_fails
        and not shape_fails
        and appkit_cases == len(exemplars) * 9 * len(rads)
    )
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
