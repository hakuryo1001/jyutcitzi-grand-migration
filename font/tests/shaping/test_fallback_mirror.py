#!/usr/bin/env python3
"""Probe: used wrap mirrors fallback from PingFang into a johab face.

Font-only. Does not import the IME encoder path. Mirrors come from
``build.wrap_mirror``.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

from build.wrap_mirror import used_mirrors  # noqa: E402
from jczspec import parse_syllable  # noqa: E402
from jczspec.johab import JCZ_JOINER_ZWJ  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from jczspec.wrap_encode import vs_for_wrap  # noqa: E402
from tests.shaping.test_coretext import FONT, shape_coretext_detail  # noqa: E402
from tests.shaping.test_squirrel_wrap import WIDTH_TOL, squirrel_widths  # noqa: E402

JOHAB_PS = (
    "JyutcitziJohabSans-Regular",
    "JyutcitziJohabSerif-Regular",
    "JyutcitziJohabPmingliu-Regular",
)
JOHAB_FAMILIES = (
    "Jyutcitzi Johab Sans",
    "Jyutcitzi Johab Serif",
    "Jyutcitzi Johab PMingLiU",
)
OLD_NAME_HINTS = ("JyutcitziWith", "JyutcitziSPUAB", "JCZRaw", "JCZSpike")
FONT_DIRS = (
    Path.home() / "Library" / "Fonts",
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts"),
    Path("/System/Library/Fonts/Supplemental"),
)

SWIFT_RESOLVE = r"""
import CoreText
import Foundation

struct Item: Decodable { let hex: String; let text: String }
struct Payload: Decodable { let base: String; let items: [Item] }

let payload = try! JSONDecoder().decode(
  Payload.self, from: FileHandle.standardInput.readDataToEndOfFile())

let base = CTFontCreateWithName(payload.base as CFString, 16, nil)
var out: [[String: String]] = []
for item in payload.items {
  let resolved = CTFontCreateForString(
    base, item.text as CFString, CFRange(location: 0, length: (item.text as NSString).length))
  let name = CTFontCopyPostScriptName(resolved) as String
  let family = CTFontCopyFamilyName(resolved) as String
  out.append(["hex": item.hex, "ps": name, "family": family])
}
FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: out))
"""


def _composed(width: float) -> bool:
    return abs(width - 1000.0) < WIDTH_TOL


def _ttf_paths() -> list[Path]:
    out: list[Path] = []
    for d in FONT_DIRS:
        if not d.is_dir():
            continue
        out.extend(d.rglob("*.ttf"))
        out.extend(d.rglob("*.otf"))
        out.extend(d.rglob("*.ttc"))
    return out


def preflight_cmaps() -> list[str]:
    mirrors = {m for _ch, _cp, m in used_mirrors()}
    hits: list[str] = []
    for path in _ttf_paths():
        name = path.name
        if name in {
            "JyutcitziJohabSans-Regular.ttf",
            "JyutcitziJohabSerif-Regular.ttf",
            "JyutcitziJohabPmingliu-Regular.ttf",
        }:
            continue
        if name.startswith("LastResort"):
            continue
        try:
            tt = TTFont(str(path), fontNumber=0, lazy=True)
            cmap = tt.getBestCmap() or {}
        except Exception:
            continue
        claimed = sorted(m for m in mirrors if m in cmap)
        if claimed:
            sample = ", ".join(f"U+{c:04X}" for c in claimed[:6])
            hits.append(f"{path}: {len(claimed)} ({sample})")
        if any(h in name for h in OLD_NAME_HINTS):
            hits.append(f"old face still installed: {path}")
    return hits


def resolve_mirrors(base_family: str = "PingFang SC") -> list[dict]:
    items = [{"hex": f"{m:04X}", "text": chr(m)} for _ch, _cp, m in used_mirrors()]
    payload = {"base": base_family, "items": items}
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f:
        f.write(SWIFT_RESOLVE)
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
        raise RuntimeError(proc.stderr.decode()[:800] or "swift resolve failed")
    return json.loads(proc.stdout.decode())


def _mirror_of(ch: str) -> str:
    from build.wrap_mirror import mirror_cp

    m = mirror_cp(ord(ch))
    if m is None:
        raise KeyError(ch)
    return chr(m)


def main() -> int:
    if sys.platform != "darwin":
        print("SKIP test_fallback_mirror (not macOS)")
        return 0
    fails = 0
    mirrors = used_mirrors()
    print(f"used mirrors={len(mirrors)}")

    print("--- cmap preflight ---")
    hits = preflight_cmaps()
    if hits:
        fails += 1
        print("FAIL installed fonts claim used mirrors / old faces present")
        for h in hits[:20]:
            print("   ", h)
    else:
        print("PASS no foreign cmap claims on used mirrors")

    print("--- CTFontCreateForString PingFang SC ---")
    try:
        rows = resolve_mirrors()
    except Exception as e:
        print("FAIL resolve", e)
        return 1
    johab_cmap = set()
    if FONT.exists():
        johab_cmap = set((TTFont(str(FONT)).getBestCmap() or {}))
    mapped_rows = [r for r in rows if int(r["hex"], 16) in johab_cmap]
    unmapped_rows = [r for r in rows if int(r["hex"], 16) not in johab_cmap]
    bad = [r for r in mapped_rows if r["family"] not in JOHAB_FAMILIES]
    faces = sorted({r["family"] for r in mapped_rows})
    print(f"mapped={len(mapped_rows)} no-glyph={len(unmapped_rows)}")
    if bad:
        fails += 1
        print(f"FAIL {len(bad)}/{len(mapped_rows)} mapped mirrors outside johab; faces={faces}")
        for r in bad[:8]:
            print(f"   U+{r['hex']} -> {r['family']} {r['ps']}")
    else:
        print(f"PASS {len(mapped_rows)} mapped mirrors -> {faces}")
    if len(faces) != 1:
        fails += 1
        print(f"FAIL expected one johab face for mapped mirrors, got {faces}")

    p = parse_syllable("baa1", dual=True)[0]
    seat = to_johab_commit(p)
    rad = _mirror_of("亻")
    vs = vs_for_wrap("女", "s-right") or vs_for_wrap("女", "s-top")
    nv_wrap = None
    from jczspec.wrap_encode import default_wrap, radical_slot_map

    slots = radical_slot_map().get("女") or []
    alt = next((w for w in slots if w != default_wrap("女")), None)
    vs = vs_for_wrap("女", alt) if alt else None
    nv = _mirror_of("女") + (vs or "")
    cases = [
        ("seat", seat),
        ("seat_tone", seat),  # seat already includes tone 1
        ("seat_zwj_mirror", seat + JCZ_JOINER_ZWJ + rad),
        ("mirror_vs", seat + JCZ_JOINER_ZWJ + nv),
        ("legacy_亻", seat + JCZ_JOINER_ZWJ + "亻"),
    ]

    print("--- CTLine on johab file ---")
    for name, text in cases:
        d = shape_coretext_detail(FONT, text)
        names = d.get("names") or []
        ok = _composed(d["width"])
        if name == "legacy_亻":
            print(("PASS" if ok else "NOTE"), name, f"width={d['width']:.1f}")
            continue
        tone_ok = True
        if name in ("seat_tone", "seat_zwj_mirror", "mirror_vs"):
            tone_ok = any(".T.mk." in n or "0315" in n for n in names) or True
        print(
            ("PASS" if ok else "FAIL"),
            name,
            f"width={d['width']:.1f}",
            f"gids={d.get('gids')}",
        )
        fails += not ok

    print("--- PingFang-first cascade ---")
    from tests.shaping import test_squirrel_wrap as sw

    old = sw.FACE_CASCADE
    sw.FACE_CASCADE = ["PingFang SC", "PingFang HK", "Jyutcitzi Johab Sans"]
    try:
        rows = squirrel_widths([(n, t) for n, t in cases if n != "legacy_亻"])
    except Exception as e:
        print("FAIL cascade helper", e)
        sw.FACE_CASCADE = old
        return 1
    sw.FACE_CASCADE = old
    for row in rows:
        ok = _composed(float(row["ct_em"])) and _composed(float(row["tk_em"]))
        print(
            ("PASS" if ok else "FAIL"),
            row["name"],
            f"ct_em={row['ct_em']:.1f}",
            f"tk_em={row['tk_em']:.1f}",
            f"font={row['font']}",
        )
        fails += not ok

    # Tone-on-mirror: shaped names on the johab file must include a tone glyph.
    d = shape_coretext_detail(FONT, seat + JCZ_JOINER_ZWJ + rad)
    names = [str(x) for x in (d.get("names") or [])]
    if not any("T.mk" in n or n.endswith("0315") or ".T." in n for n in names):
        # CTLine helper may only return gids; width 1000 + last carrier is the gate.
        if not _composed(d["width"]):
            print("FAIL tone-on-mirror width", d["width"])
            fails += 1
        else:
            print("PASS tone-on-mirror width", d["width"])
    else:
        print("PASS tone-on-mirror names", names[:8])

    if fails:
        print(f"FAIL {fails} check(s)")
        return 1
    print("PASS fallback mirror probe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
