#!/usr/bin/env python3
"""TextEdit-model cascade probe: preference lists vs actual CTRun assignment.

Primary font only — no NSFontDescriptor.cascadeList. Cascade lists are
preference; the run dump is evidence. Johab-forced control is the GSUB oracle.

Usage (macOS, from repo root):
  PYTHONPATH=font python font/tests/shaping/test_textedit_cascade.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable  # noqa: E402
from jczspec.johab import JCZ_JOINER_ZWJ  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from jczspec.wrap_encode import encode_semanophore  # noqa: E402
from rime.tools.test_jcz_menu import LUA_DIR, RUNNER, _parse_menus  # noqa: E402
from tests.shaping.test_coretext import FONT, shape_coretext_detail  # noqa: E402

PRIMARIES = (
    "Helvetica",
    "Playfair Display",
    "PingFang SC",
)
CONTROL = "Jyutcitzi Johab Sans"
LANGUAGES = ("en", "zh-Hans", "zh-Hant")
POINT_SIZE = 22.0
WIDTH_TOL = 50.0
JOHAB_HINTS = ("JyutcitziJohab", "Jyutcitzi Johab")

SWIFT = r"""
import Foundation
import AppKit
import CoreText

struct Item: Decodable { let name: String; let text: String }
struct Payload: Decodable {
  let primaries: [String]
  let languages: [String]
  let pointSize: Double
  let items: [Item]
  let controlPrimary: String
}

let payload = try! JSONDecoder().decode(
  Payload.self, from: FileHandle.standardInput.readDataToEndOfFile())

func resolveFont(_ name: String, size: CGFloat) -> NSFont? {
  if let f = NSFont(name: name, size: size) { return f }
  let fam = NSFontDescriptor(fontAttributes: [.family: name])
  if let f = NSFont(descriptor: fam, size: size) { return f }
  let nm = NSFontDescriptor(fontAttributes: [.name: name])
  return NSFont(descriptor: nm, size: size)
}

func cascade(_ font: NSFont, lang: String) -> [String] {
  let langs = [lang as CFString] as CFArray
  guard let arr = CTFontCopyDefaultCascadeListForLanguages(
    font as CTFont, langs) as? [CTFontDescriptor]
  else { return [] }
  return arr.compactMap { desc -> String? in
    (CTFontDescriptorCopyAttribute(desc, kCTFontNameAttribute) as? String)
      ?? (CTFontDescriptorCopyAttribute(desc, kCTFontFamilyNameAttribute) as? String)
  }
}

func utf16Slice(_ text: String, loc: Int, len: Int) -> String {
  let ns = text as NSString
  let n = ns.length
  guard loc >= 0, len >= 0, loc + len <= n else { return "" }
  return ns.substring(with: NSRange(location: loc, length: len))
}

func dumpLine(text: String, font: NSFont, pointSize: Double) -> [String: Any] {
  let attr = NSAttributedString(string: text, attributes: [.font: font])
  let line = CTLineCreateWithAttributedString(attr)
  var ascent: CGFloat = 0, descent: CGFloat = 0, leading: CGFloat = 0
  let w = CTLineGetTypographicBounds(line, &ascent, &descent, &leading)
  let widthEm = Double(w) / pointSize * 1000.0

  var runs: [[String: Any]] = []
  let runArr = CTLineGetGlyphRuns(line) as! [CTRun]
  for run in runArr {
    let count = CTRunGetGlyphCount(run)
    var gids = [CGGlyph](repeating: 0, count: count)
    var advs = [CGSize](repeating: .zero, count: count)
    CTRunGetGlyphs(run, CFRange(location: 0, length: 0), &gids)
    CTRunGetAdvances(run, CFRange(location: 0, length: 0), &advs)
    let range = CTRunGetStringRange(run)
    let slice = utf16Slice(text, loc: range.location, len: range.length)
    let scalars = slice.unicodeScalars.map { String(format: "%04X", $0.value) }
    let attrs = CTRunGetAttributes(run) as NSDictionary
    let runFont = attrs[kCTFontAttributeName] as! CTFont
    let ps = CTFontCopyPostScriptName(runFont) as String
    let family = CTFontCopyFamilyName(runFont) as String
    let advEm = advs.map { Double($0.width) / pointSize * 1000.0 }
    runs.append([
      "utf16_location": range.location,
      "utf16_length": range.length,
      "scalars": scalars,
      "glyph_count": count,
      "gids": gids.map { Int($0) },
      "advances_em": advEm,
      "ps": ps,
      "family": family,
    ])
  }

  let storage = NSTextStorage(attributedString: attr)
  let layout = NSLayoutManager()
  let container = NSTextContainer(size: NSSize(width: 10000, height: 10000))
  container.lineFragmentPadding = 0
  layout.addTextContainer(container)
  storage.addLayoutManager(layout)
  layout.ensureLayout(for: container)
  let gr = layout.glyphRange(for: container)
  let rect = layout.boundingRect(forGlyphRange: gr, in: container)
  let tkEm = Double(rect.width) / pointSize * 1000.0

  var tkFonts: [String] = []
  if gr.length > 0 {
    var i = gr.location
    let end = NSMaxRange(gr)
    while i < end {
      let ci = layout.characterIndexForGlyph(at: i)
      var ef = NSRange()
      if let f = storage.attribute(.font, at: ci, effectiveRange: &ef) as? NSFont {
        tkFonts.append(f.fontName)
      }
      i += 1
      if tkFonts.count > 32 { break }
    }
  }

  return [
    "declared_ps": font.fontName,
    "declared_family": font.familyName ?? "",
    "ct_em": widthEm,
    "tk_em": tkEm,
    "runs": runs,
    "tk_declared_fonts": Array(Set(tkFonts)).sorted(),
  ]
}

func dumpPrimary(_ name: String, size: CGFloat) -> [String: Any] {
  guard let font = resolveFont(name, size: size) else {
    return ["name": name, "resolved": false]
  }
  var cascades: [String: [String]] = [:]
  for lang in payload.languages {
    cascades[lang] = cascade(font, lang: lang)
  }
  var items: [String: Any] = [:]
  for item in payload.items {
    items[item.name] = dumpLine(text: item.text, font: font, pointSize: payload.pointSize)
  }
  return [
    "name": name,
    "resolved": true,
    "ps": font.fontName,
    "family": font.familyName ?? "",
    "cascades": cascades,
    "items": items,
  ]
}

var out: [String: Any] = [
  "point_size": payload.pointSize,
  "advance_unit": "em (1000 = 1 em at declared pointSize)",
  "primaries": payload.primaries.map { dumpPrimary($0, size: CGFloat(payload.pointSize)) },
  "control": dumpPrimary(payload.controlPrimary, size: CGFloat(payload.pointSize)),
]
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: out))
"""


def _ime_sdwx() -> tuple[str, str]:
    lua = shutil.which("lua") or shutil.which("luajit")
    if not lua:
        raise RuntimeError("lua not installed")
    runner = RUNNER.replace("LUA_DIR", str(LUA_DIR))
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
        f.write(runner)
        path = Path(f.name)
    try:
        proc = subprocess.run(
            [lua, str(path)],
            input="sdwx\n",
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        path.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or "lua sdwx failed")
    rows = _parse_menus(proc.stdout).get("sdwx") or []
    if not rows:
        raise RuntimeError("no sdwx menu")
    hexes = rows[0]["hexes"]
    text = "".join(chr(int(h, 16)) for h in hexes.split())
    return hexes, text


def _hexes(text: str) -> str:
    return " ".join(f"{ord(ch):X}" for ch in text)


def _is_johab(ps: str, family: str) -> bool:
    blob = f"{ps} {family}"
    return any(h in blob for h in JOHAB_HINTS)


def _composed_em(width: float) -> bool:
    return abs(width - 1000.0) < WIDTH_TOL


def _run_swift(items: list[tuple[str, str]]) -> dict:
    payload = {
        "primaries": list(PRIMARIES),
        "languages": list(LANGUAGES),
        "pointSize": POINT_SIZE,
        "controlPrimary": CONTROL,
        "items": [{"name": n, "text": t} for n, t in items],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f:
        f.write(SWIFT)
        helper = Path(f.name)
    try:
        proc = subprocess.run(
            ["swift", str(helper)],
            input=json.dumps(payload, ensure_ascii=False).encode(),
            capture_output=True,
            check=False,
        )
    finally:
        helper.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode()[:1200] or "swift probe failed")
    return json.loads(proc.stdout.decode())


def _summarize_item(item: dict) -> dict:
    runs = item.get("runs") or []
    fonts = [(r.get("family") or "", r.get("ps") or "") for r in runs]
    johab = [_is_johab(ps, fam) for fam, ps in fonts]
    return {
        "ct_em": item.get("ct_em"),
        "tk_em": item.get("tk_em"),
        "run_count": len(runs),
        "fonts": fonts,
        "all_johab": bool(runs) and all(johab),
        "multi_font": len({ps for _f, ps in fonts}) > 1,
        "gids": [r.get("gids") for r in runs],
        "scalars": [r.get("scalars") for r in runs],
    }


def main() -> int:
    if sys.platform != "darwin":
        print("SKIP test_textedit_cascade (not macOS)")
        return 0

    ime_hex, ime_text = _ime_sdwx()
    print(f"IME sdwx cand1: {ime_hex}")

    p = parse_syllable("baa", dual=True)[0]
    seat = to_johab_commit(p)
    mirror = encode_semanophore("亻", "s-left")
    items = [
        ("ime_sdwx", ime_text),
        ("seat_zwj_mirror", seat + JCZ_JOINER_ZWJ + mirror),
        ("legacy_亻", seat + JCZ_JOINER_ZWJ + "亻"),
        ("bare_seat", seat),
        ("mixed", "ab" + seat + JCZ_JOINER_ZWJ + mirror + "漢"),
    ]
    print("strings:")
    for n, t in items:
        print(f"  {n}: {_hexes(t)}")

    control_file = None
    if FONT.exists():
        control_file = shape_coretext_detail(FONT, items[1][1])
        print(
            "johab-file seat_zwj_mirror",
            f"width={control_file['width']:.1f}",
            f"gids={control_file.get('gids')}",
            f"names={control_file.get('names')}",
        )

    raw = _run_swift(items)
    out_json = PKG / "engine" / "results" / "textedit-cascade.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "ime_sdwx_hex": ime_hex,
        "strings": {n: _hexes(t) for n, t in items},
        "johab_file_control": {
            "width": None if control_file is None else control_file["width"],
            "gids": None if control_file is None else control_file.get("gids"),
            "names": None if control_file is None else control_file.get("names"),
        },
        "probe": raw,
    }
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {out_json}")

    print("--- cascades (preference) ---")
    for block in list(raw.get("primaries") or []) + [raw.get("control") or {}]:
        if not block.get("resolved"):
            print(f"  {block.get('name')}: UNRESOLVED")
            continue
        print(f"  {block.get('name')} -> {block.get('ps')}")
        for lang, names in (block.get("cascades") or {}).items():
            print(f"    {lang}: {len(names)}  first8={names[:8]}")

    print("--- runs (em @ pointSize; 1000 = 1 em) ---")
    for block in list(raw.get("primaries") or []) + [raw.get("control") or {}]:
        name = block.get("name")
        if not block.get("resolved"):
            continue
        print(f"  primary={name}")
        for key, _t in items:
            item = (block.get("items") or {}).get(key) or {}
            s = _summarize_item(item)
            print(
                f"    {key}: ct_em={s['ct_em']} tk_em={s['tk_em']} "
                f"runs={s['run_count']} multi={s['multi_font']} "
                f"all_johab={s['all_johab']} fonts={s['fonts']}"
            )
            for i, run in enumerate(item.get("runs") or []):
                print(
                    f"      run{i} {run.get('scalars')} "
                    f"gids={run.get('gids')} adv_em={run.get('advances_em')} "
                    f"{run.get('family')} {run.get('ps')}"
                )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
