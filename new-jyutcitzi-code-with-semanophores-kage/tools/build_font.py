#!/usr/bin/env python3
"""
Build Jyutcitzi SPUA-B font.

1. Remap existing precomposed glyphs from the legacy TTF onto U+100000+ via maps.
2. Import newly composed SVGs (extended sandwich layouts, etc.) with FontForge.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

PKG = Path(__file__).resolve().parents[1]  # new-jyutcitzi-code/
REPO = PKG.parent
LEGACY_TTF = (
    REPO
    / "old-code/jyutcitzi-code/font/fonts/SourceHanSerifTC/Regular"
    / "JyutcitziWithSourceHanSerifTCRegular.ttf"
)
GLYPH_ID_JSON = PKG / "maps/glyph-id.json"
# Prefer pure-KAGE SVGs; fall back to compat syllables/ copy.
SYL_DIR = PKG / "glyphs/kage"
SYL_DIR_FALLBACK = PKG / "glyphs/syllables"
OUT_TTF = PKG / "fonts/JyutcitziSPUAB-Regular.ttf"
OUT_INTERMEDIATE = PKG / "fonts/_remapped_tmp.ttf"

NEW_BASE = 0x100000
NEW_END = 0x10FFFD

INITIALS = [
    "比",
    "并",
    "文",
    "夫",
    "大",
    "天",
    "乃",
    "力",
    "止",
    "此",
    "厶",
    "央",
    "丩",
    "臼",
    "亾",
    "乂",
    "古",
    "夸",
    "禾",
]
FINALS = [
    "乍",
    "介",
    "丂",
    "彡",
    "万",
    "生",
    "甲",
    "压",
    "百",
    "下",
    "兮",
    "久",
    "今",
    "云",
    "亙",
    "十",
    "乜",
    "仄",
    "旡",
    "丌",
    "了",
    "壬",
    "円",
    "正",
    "夾",
    "叐",
    "尺",
    "子",
    "么",
    "欠",
    "千",
    "丁",
    "頁",
    "必",
    "夕",
    "个",
    "丐",
    "冇",
    "干",
    "王",
    "匃",
    "乇",
    "乎",
    "会",
    "本",
    "工",
    "末",
    "玉",
    "居",
    "丈",
    "勺",
    "句",
    "卂",
    "𥘅",
    "仒",
    "元",
    "乙",
]
# Glyphs not in the legacy TTF (or needing remaining-axis / new short-a forms).
# Matrix samples in all.txt are merged in below (source of truth for those seats).
_EXTENDED_BASE = [
    "厶大禾円夫厶",
    "厶大禾旡乃夫厶",
    "厶大禾乍臼厶",
    "厶大禾仄厶",
    "厶大禾百厶",
    "厶臼頁",
    "厶天乍",
    "厶亾禾生",
    "五禾乍",
    "止止止乍",
    "臼子厶",
    "并乍厶",
    "比彡厶",
    "臼子厶天",
    "厶天",
    "夫力",
    "厶五",
    "厶大禾",
    "厶五禾",
    "下`",
    "五`",
    "乂`",
]

ALL_TXT = PKG / "all.txt"


def _seats_from_all_txt() -> list[str]:
    """Unique glyph seats from matrix sample pack (all.txt)."""
    if not ALL_TXT.exists():
        return []
    seats: list[str] = []
    for raw in ALL_TXT.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        letters, family = parts[1], parts[3]
        seat = f"{letters}`" if family.startswith("unary") else letters
        if seat not in seats:
            seats.append(seat)
    return seats


def _merge_extended(base: list[str], extra: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for gid in base + extra:
        if gid not in seen:
            seen.add(gid)
            out.append(gid)
    return out


EXTENDED = _merge_extended(_EXTENDED_BASE, _seats_from_all_txt())


def safe_filename(glyph_id: str) -> str:
    return (
        glyph_id.replace("/", "_")
        .replace("\\", "_")
        .replace(" ", "_")
        .replace("`", "_tick")
        .replace("'", "_sq")
        .replace('"', "_dq")
    )


def remap_cmap() -> dict[str, int]:
    data = json.loads(GLYPH_ID_JSON.read_text(encoding="utf-8"))
    glyphs = data["glyphs"]

    font = TTFont(str(LEGACY_TTF), recalcBBoxes=False, recalcTimestamp=False)
    best = font.getBestCmap() or {}
    old_to_gname = dict(best)

    new_map: dict[int, str] = {}
    missing_old = 0
    for _name, info in glyphs.items():
        old_cp = info["old_cp"]
        new_cp = info["new_cp"]
        gname = old_to_gname.get(old_cp)
        if gname is None:
            missing_old += 1
            continue
        new_map[new_cp] = gname

    for table in font["cmap"].tables:
        if not hasattr(table, "cmap"):
            continue
        cmap = table.cmap
        for cp in list(cmap.keys()):
            if 0xE000 <= cp <= 0xF8FF or 0xF0000 <= cp <= 0xFFFFD:
                del cmap[cp]
        if table.format in (8, 10, 12, 13):
            for cp, gname in new_map.items():
                cmap[cp] = gname

    unicode_full = None
    for table in font["cmap"].tables:
        if table.platformID == 3 and table.platEncID == 10 and table.format == 12:
            unicode_full = table
            break
    if unicode_full is None:
        unicode_full = CmapSubtable.newSubtable(12)
        unicode_full.platformID = 3
        unicode_full.platEncID = 10
        unicode_full.language = 0
        unicode_full.cmap = {}
        font["cmap"].tables.append(unicode_full)

    base_cmap = {
        cp: gname
        for cp, gname in best.items()
        if not (0xE000 <= cp <= 0xF8FF or 0xF0000 <= cp <= 0xFFFFD)
    }
    base_cmap.update(new_map)
    unicode_full.cmap = base_cmap

    name = font["name"]
    family = "Jyutcitzi SPUA-B"
    full = "Jyutcitzi SPUA-B Regular"
    ps = "JyutcitziSPUAB-Regular"
    for rec in name.names:
        if rec.langID not in (0x409, 0x0):
            continue
        try:
            if rec.nameID in (1, 16):
                rec.string = family
            elif rec.nameID == 4:
                rec.string = full
            elif rec.nameID == 6:
                rec.string = ps
        except Exception:
            pass

    OUT_INTERMEDIATE.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(OUT_INTERMEDIATE))
    font.close()
    print(
        f"Remapped {len(new_map)} glyphs → {OUT_INTERMEDIATE} "
        f"(missing_old_cmap={missing_old})"
    )
    return {name: info["new_cp"] for name, info in glyphs.items()}


def _syl_path(gid: str) -> Path:
    fn = f"{safe_filename(gid)}.svg"
    primary = SYL_DIR / fn
    if primary.exists():
        return primary
    return SYL_DIR_FALLBACK / fn


def collect_import_jobs(glyph_to_cp: dict[str, int]) -> list[tuple[int, Path]]:
    """Import vows_cons overwrites, short-a (下) glyphs, and extended sandwiches.

    Classical onset+final outlines (except *下) still come from remapping.
    KAGE SVGs under glyphs/kage/ replace affine Source Han when present.
    """
    jobs: list[tuple[int, Path]] = []
    data = json.loads(GLYPH_ID_JSON.read_text(encoding="utf-8"))
    max_cp = max(info["new_cp"] for info in data["glyphs"].values())
    extra_cp = max_cp + 1
    extras_meta: dict[str, int] = {}
    finals_set = set(FINALS)
    initials_set = set(INITIALS)

    def allocate(gid: str, path: Path) -> None:
        nonlocal extra_cp
        if gid in glyph_to_cp:
            jobs.append((glyph_to_cp[gid], path))
        elif gid in extras_meta:
            jobs.append((extras_meta[gid], path))
        else:
            jobs.append((extra_cp, path))
            extras_meta[gid] = extra_cp
            extra_cp += 1

    # Zero-onset [v]-c / [vc]-c: overwrite remapped legacy stacks.
    vows_cons_n = 0
    for gid, info in data["glyphs"].items():
        letters = info.get("letters") or ""
        if len(letters) != 2:
            continue
        if letters[0] not in finals_set or letters[1] not in initials_set:
            continue
        if letters[0] == "下":
            continue  # handled below as new seats
        path = _syl_path(gid)
        if not path.exists():
            print(f"WARN missing vows_cons SVG: {gid}")
            continue
        jobs.append((info["new_cp"], path))
        vows_cons_n += 1
    print(f"vows_cons import jobs: {vows_cons_n}")

    # Short-a classical duals: initial + 下
    haa_n = 0
    for ini in INITIALS:
        gid = f"{ini}下"
        path = _syl_path(gid)
        if not path.exists():
            print(f"WARN missing short-a dual SVG: {gid}")
            continue
        allocate(gid, path)
        haa_n += 1
    # 下 + coda consonant
    for cons in INITIALS:
        gid = f"下{cons}"
        path = _syl_path(gid)
        if path.exists():
            allocate(gid, path)
            haa_n += 1
    print(f"short-a (下) import jobs: {haa_n}")

    for gid in EXTENDED:
        path = _syl_path(gid)
        if not path.exists():
            print(f"WARN missing extended SVG: {gid}")
            continue
        allocate(gid, path)

    if extras_meta:
        extras_path = PKG / "maps/extra-extended.json"
        extras_path.write_text(
            json.dumps(
                {k: hex(v) for k, v in extras_meta.items()},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Extra extended seats → {extras_path} ({len(extras_meta)})")
    return jobs


def fontforge_import(jobs: list[tuple[int, Path]]) -> None:
    py = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False)
    py.write("import fontforge\n")
    py.write(f'font = fontforge.open(r"{OUT_INTERMEDIATE}")\n')
    py.write(
        'font.familyname = "Jyutcitzi SPUA-B"\n'
        'font.fontname = "JyutcitziSPUAB-Regular"\n'
        'font.fullname = "Jyutcitzi SPUA-B Regular"\n'
        'font.weight = "Regular"\n'
    )
    for cp, path in jobs:
        py.write(f"g = font.createChar({cp}, 'u{cp:05X}')\n")
        py.write("g.clear()\n")
        py.write(f'g.importOutlines(r"{path}")\n')
        py.write("g.width = 1024\n")
    py.write(f'font.generate(r"{OUT_TTF}")\n')
    py.write("font.close()\n")
    py.close()

    print(f"FontForge importing {len(jobs)} SVGs…")
    subprocess.check_call(["fontforge", "-lang=py", "-script", py.name])
    print(f"Wrote {OUT_TTF}")


def main() -> None:
    if not LEGACY_TTF.exists():
        sys.exit(f"Missing legacy font: {LEGACY_TTF}")
    glyph_to_cp = remap_cmap()
    jobs = collect_import_jobs(glyph_to_cp)
    fontforge_import(jobs)

    font = TTFont(str(OUT_TTF))
    cmap = font.getBestCmap() or {}
    in_spuab = sum(1 for cp in cmap if NEW_BASE <= cp <= NEW_END)
    print(f"Verification: {in_spuab} SPUA-B cmap entries; total cmap {len(cmap)}")
    # Spot-check classical dual, vows_cons, and extended
    data = json.loads(GLYPH_ID_JSON.read_text(encoding="utf-8"))
    for gid in ("比乍", "了文", "乍比", "彡比"):
        cp = data["glyphs"].get(gid, {}).get("new_cp")
        if cp:
            print(f"  {gid} U+{cp:X} → {cmap.get(cp)}")
    extras = PKG / "maps/extra-extended.json"
    if extras.exists():
        for gid, hx in json.loads(extras.read_text(encoding="utf-8")).items():
            cp = int(hx, 16)
            print(f"  {gid} U+{cp:X} → {cmap.get(cp)}")
    font.close()


if __name__ == "__main__":
    main()
