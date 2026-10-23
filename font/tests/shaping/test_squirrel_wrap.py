#!/usr/bin/env python3
"""Assert Squirrel-like TextKit shapes seat+joiner+radical as one cell.

The geometry oracle uses a forced CTLine on the johab face. Squirrel draws
candidates with TextKit and a cascade font list. A green oracle does not by
itself prove the menu. This check covers that gap.

Usage (macOS, from repo root):
  PYTHONPATH=font python font/tests/shaping/test_squirrel_wrap.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable  # noqa: E402
from jczspec.johab import JCZ_JOINER_ZWJ, dedicated_joiner_cp  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from jczspec.wrap_encode import encode_semanophore  # noqa: E402

from tests.shaping.test_coretext import FONT, shape_coretext_detail  # noqa: E402

# Match rime/squirrel.custom.yaml (johab first). Cascade faces after the first
# may be missing on a given machine; the johab face alone must still compose.
FACE_CASCADE = [
    "Jyutcitzi Johab Sans",
    "Source Han Sans HC",
    "Source Han Sans TC",
    "PMingLiU",
]

WIDTH_TOL = 50.0

SWIFT_HELPER = r"""
import Foundation
import AppKit
import CoreText

struct Item: Decodable { let name: String; let text: String }
struct Payload: Decodable {
  let faces: [String]
  let pointSize: Double
  let items: [Item]
}

let data = FileHandle.standardInput.readDataToEndOfFile()
let payload = try! JSONDecoder().decode(Payload.self, from: data)

func decodeFonts(_ names: [String]) -> [NSFont] {
  var seen = Set<String>()
  var fonts = [NSFont]()
  for name in names {
    let trimmed = name.trimmingCharacters(in: .whitespaces)
    if seen.contains(trimmed) { continue }
    let desc = NSFontDescriptor(fontAttributes: [.name: trimmed])
    if let font = NSFont(descriptor: desc, size: 16) {
      fonts.append(font)
      seen.insert(trimmed)
    }
  }
  return fonts
}

func combineFonts(_ fonts: [NSFont], size: CGFloat) -> NSFont? {
  if fonts.isEmpty { return nil }
  if fonts.count == 1 { return fonts[0].withSize(size) }
  let attribute = [
    NSFontDescriptor.AttributeName.cascadeList: fonts[1...].map { $0.fontDescriptor }
  ]
  let fontDescriptor = fonts[0].fontDescriptor.addingAttributes(attribute)
  return NSFont(descriptor: fontDescriptor, size: size)
}

guard let font = combineFonts(decodeFonts(payload.faces), size: CGFloat(payload.pointSize)) else {
  fputs("no font from cascade\n", stderr)
  exit(1)
}

var out: [[String: Any]] = []
for item in payload.items {
  let attr = NSAttributedString(string: item.text, attributes: [.font: font])
  let line = CTLineCreateWithAttributedString(attr)
  let w = CTLineGetTypographicBounds(line, nil, nil, nil)
  let widthEm = Double(w) / payload.pointSize * 1000.0

  let storage = NSTextStorage(attributedString: attr)
  let layout = NSLayoutManager()
  let container = NSTextContainer(size: NSSize(width: 10000, height: 10000))
  container.lineFragmentPadding = 0
  layout.addTextContainer(container)
  storage.addLayoutManager(layout)
  layout.ensureLayout(for: container)
  let range = layout.glyphRange(for: container)
  let rect = layout.boundingRect(forGlyphRange: range, in: container)
  let tkEm = Double(rect.width) / payload.pointSize * 1000.0

  out.append([
    "name": item.name,
    "ct_em": widthEm,
    "tk_em": tkEm,
    "font": font.fontName,
  ])
}
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: out))
"""


def squirrel_widths(items: list[tuple[str, str]], point_size: float = 22.0) -> list[dict]:
    payload = {
        "faces": FACE_CASCADE,
        "pointSize": point_size,
        "items": [{"name": n, "text": t} for n, t in items],
    }
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f:
        f.write(SWIFT_HELPER)
        helper = Path(f.name)
    try:
        proc = subprocess.run(
            ["swift", str(helper)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
        )
    finally:
        helper.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"swift TextKit helper failed: {proc.stderr.decode()[:800]}"
        )
    return json.loads(proc.stdout.decode())


def _composed(width: float) -> bool:
    return abs(width - 1000.0) < WIDTH_TOL


def main() -> int:
    if sys.platform != "darwin":
        print("SKIP test_squirrel_wrap (not macOS)")
        return 0
    if not FONT.exists():
        print(f"MISSING font {FONT}")
        return 1

    p = parse_syllable("hiu", dual=True)[0]
    seat = to_johab_commit(p)
    radical = encode_semanophore("氵", "s-left")
    ded = chr(dedicated_joiner_cp())
    p_shou = parse_syllable("shou", dual=True)[0]
    shou = to_johab_commit(p_shou)
    she = encode_semanophore("舍", "s-left")

    cases = [
        ("bare_seat", seat),
        ("seat_zwj_rad", seat + JCZ_JOINER_ZWJ + radical),
        ("seat_ded_rad", seat + ded + radical),
        ("shou_zwj_she", shou + JCZ_JOINER_ZWJ + she),
    ]

    fails = 0
    print(f"font={FONT.name}")
    print("--- CTLine (oracle path, johab file) ---")
    for name, text in cases:
        d = shape_coretext_detail(FONT, text)
        ok = _composed(d["width"])
        print(
            ("PASS" if ok else "FAIL"),
            name,
            f"width={d['width']:.1f}",
            f"adv={d['advances']}",
        )
        fails += not ok

    print("--- Squirrel cascade (CTLine + TextKit) ---")
    try:
        rows = squirrel_widths(cases)
    except Exception as e:
        print(f"FAIL squirrel helper: {e}")
        return 1
    by_name = {r["name"]: r for r in rows}
    for name, _ in cases:
        row = by_name[name]
        ok_ct = _composed(float(row["ct_em"]))
        ok_tk = _composed(float(row["tk_em"]))
        ok = ok_ct and ok_tk
        print(
            ("PASS" if ok else "FAIL"),
            name,
            f"ct_em={row['ct_em']:.1f}",
            f"tk_em={row['tk_em']:.1f}",
            f"font={row['font']}",
        )
        fails += not ok

    # Menu contract: live wrap joiner stays U+200D; dedicated alias must also
    # compose (cmap → jcz.J) so a future TextKit-only ZWJ split has a fallback.
    if fails:
        print(f"FAIL {fails} check(s)")
        return 1
    print("PASS squirrel wrap menu shaping")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
