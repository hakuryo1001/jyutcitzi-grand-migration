"""Every shipped semanophore still draws as one square.

HarfBuzz on Sans, Serif, and PMingLiU. CoreText on macOS for the same
strings against Sans. The text only names the radical; the slot comes
from the current inventory.
"""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
REPO = PKG.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(PKG))

import uharfbuzz as hb  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

from jczspec import parse_syllable, to_johab  # noqa: E402
from jczspec.semanophores import load_classified_inventory  # noqa: E402
from jczspec.wrap_encode import encode_semanophore  # noqa: E402
from tests.shaping.test_geometry import ShapedGlyph  # noqa: E402

FONTS = [
    PKG / "dist" / "source-han-sans-regular" / "JyutcitziJohabSans-Regular.ttf",
    PKG / "dist" / "source-han-serif-regular" / "JyutcitziJohabSerif-Regular.ttf",
    PKG / "dist" / "pmingliu" / "JyutcitziJohabPmingliu-Regular.ttf",
]
ROMANS = ["baa", "kis", "baams", "baa1"]


def _texts() -> list[str]:
    parses = []
    for rom in ROMANS:
        found = parse_syllable(rom, dual=True) or parse_syllable(rom)
        if not found:
            raise SystemExit(f"unparsed sample {rom}")
        parses.append(found[0])
    out = []
    for ch in load_classified_inventory()["char_to_slots"]:
        mirror = encode_semanophore(ch)
        for parse in parses:
            text = to_johab(parse, wrapped_semanophore=ch)
            if not text.endswith(mirror):
                raise SystemExit(f"{ch} text does not end with its mirror")
            out.append(text)
    return out


def _shape(font_path: Path, text: str, cache: dict) -> list[ShapedGlyph]:
    """Same positions as the geometry oracle, with the face loaded once."""
    loaded = cache.get(font_path)
    if loaded is None:
        blob = hb.Blob.from_file_path(str(font_path))
        face = hb.Face(blob)
        font = hb.Font(face)
        tt = TTFont(str(font_path))
        loaded = (font, tt.getGlyphOrder())
        cache[font_path] = loaded
        tt.close()
    font, order = loaded
    buf = hb.Buffer()
    buf.add_str(text)
    buf.flags = hb.BufferFlags.PRESERVE_DEFAULT_IGNORABLES
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    out: list[ShapedGlyph] = []
    pen_x = 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        gid = info.codepoint
        name = order[gid] if gid < len(order) else f"gid{gid}"
        out.append(
            ShapedGlyph(
                name=name,
                gid=gid,
                x=pen_x + pos.x_offset,
                y=pos.y_offset,
                ax=float(pos.x_advance),
                ay=float(pos.y_advance),
                bbox=None,
            )
        )
        pen_x += pos.x_advance
    return out


def _one_square(glyphs) -> str | None:
    carriers = [g for g in glyphs if g.ax]
    if len(carriers) != 1:
        return f"{len(carriers)} carriers"
    if abs(carriers[-1].ax - 1000) > 0.1:
        return f"advance {carriers[-1].ax}"
    if glyphs and glyphs[-1].name != carriers[-1].name:
        return "carrier is not last"
    if abs(sum(g.ax for g in glyphs) - 1000) > 0.1:
        return "cluster advance is not 1000"
    return None


def main() -> int:
    missing = [p for p in FONTS if not p.is_file()]
    if missing:
        print("SKIP fonts not built:", ", ".join(str(p) for p in missing))
        return 1
    texts = _texts()
    fails = 0
    cache: dict = {}
    for font in FONTS:
        bad = 0
        shown = 0
        for text in texts:
            glyphs = _shape(font, text, cache)
            err = _one_square(glyphs)
            if err:
                bad += 1
                if shown < 8:
                    print(f"FAIL {font.parent.name} {err} {text!r}")
                    shown += 1
        if bad:
            fails += 1
            print(f"FAIL {font.parent.name} {bad}/{len(texts)}")
        else:
            print(f"PASS {font.parent.name} {len(texts)} squares")

    if sys.platform == "darwin":
        from tests.shaping.test_coretext import shape_coretext

        bad = 0
        shown = 0
        for text in texts:
            _count, width = shape_coretext(FONTS[0], text)
            if abs(width - 1000) > 0.1:
                bad += 1
                if shown < 8:
                    print(f"FAIL coretext width {width} {text!r}")
                    shown += 1
        if bad:
            fails += 1
            print(f"FAIL coretext {bad}/{len(texts)}")
        else:
            print(f"PASS coretext {len(texts)} squares")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
