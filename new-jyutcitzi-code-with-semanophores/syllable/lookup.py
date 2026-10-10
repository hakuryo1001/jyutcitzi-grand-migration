"""Load glyph_id → SPUA-B maps (identity is glyph_id, not codepoint)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

_PKG = Path(__file__).resolve().parents[1]
_DEFAULT_GLYPH_JSON = _PKG / "maps" / "glyph-id.json"
_DEFAULT_EXTRA = _PKG / "maps" / "extra-extended.json"


@dataclass
class GlyphMaps:
    """glyph_id → new codepoint (int)."""

    by_id: dict[str, int] = field(default_factory=dict)
    base: int = 0x100000

    def get(self, glyph_id: str) -> int | None:
        return self.by_id.get(glyph_id)

    def chr(self, glyph_id: str) -> str | None:
        cp = self.get(glyph_id)
        return chr(cp) if cp is not None else None


_CACHE: GlyphMaps | None = None


def load_maps(
    glyph_json: Path | None = None,
    extra_json: Path | None = None,
    *,
    reload: bool = False,
) -> GlyphMaps:
    global _CACHE
    if _CACHE is not None and not reload and glyph_json is None and extra_json is None:
        return _CACHE

    path = glyph_json or _DEFAULT_GLYPH_JSON
    data = json.loads(path.read_text(encoding="utf-8"))
    by_id: dict[str, int] = {}
    for gid, info in data.get("glyphs", {}).items():
        cp = info.get("new_cp")
        if cp is not None:
            by_id[gid] = int(cp)

    extra_path = extra_json or _DEFAULT_EXTRA
    if extra_path.exists():
        extra = json.loads(extra_path.read_text(encoding="utf-8"))
        for gid, hex_cp in extra.items():
            if isinstance(hex_cp, str):
                by_id[gid] = int(hex_cp, 16)
            else:
                by_id[gid] = int(hex_cp)

    # Aliases: new inventory uses 乂 / 五; legacy seats still keyed as 爻 / m` / ng`.
    aliases: dict[str, int] = {}
    for gid, cp in by_id.items():
        if "爻" in gid:
            alt = gid.replace("爻", "乂")
            if alt not in by_id:
                aliases[alt] = cp
    by_id.update(aliases)
    if "m`" in by_id and "五`" not in by_id:
        by_id["五`"] = by_id["m`"]
    if "ng`" in by_id and "乂`" not in by_id:
        by_id["乂`"] = by_id["ng`"]
    # Toned m` / ng` → 五`MARK / 乂`MARK
    for gid, cp in list(by_id.items()):
        if gid.startswith("m`") and len(gid) > 2:
            alt = "五`" + gid[2:]
            by_id.setdefault(alt, cp)
        if gid.startswith("ng`") and len(gid) > 3:
            alt = "乂`" + gid[3:]
            by_id.setdefault(alt, cp)

    maps = GlyphMaps(by_id=by_id, base=int(data.get("base", "0x100000"), 16) if isinstance(data.get("base"), str) else data.get("base", 0x100000))
    if glyph_json is None and extra_json is None:
        _CACHE = maps
    return maps
