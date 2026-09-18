"""Extract PUA cmap occupancy and ink (non-empty outlines) from a font."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from .ranges import (
    BMP_PUA,
    GOETSU_BAND,
    GOETSU_BAND_END,
    GOETSU_BAND_START,
    SPUA_A,
    SPUA_B,
    bucket_counts,
    hex_cp,
    is_goetsuese_grid_hole,
    is_pua,
    occupied_blocks,
    range_bucket,
)


def glyph_has_ink(font: TTFont, glyph_set: Any, name: str | None) -> bool:
    if not name or name == ".notdef":
        return False
    if "glyf" in font:
        glyf = font["glyf"]
        if name not in glyf:
            return False
        try:
            g = glyf[name]
        except Exception:
            return False
        if g.isComposite():
            return bool(getattr(g, "components", None))
        return int(getattr(g, "numberOfContours", 0) or 0) > 0
    try:
        glyph = glyph_set[name]
    except (KeyError, TypeError):
        return False
    pen = BoundsPen(glyph_set)
    try:
        glyph.draw(pen)
    except Exception:
        return False
    return pen.bounds is not None


def extract_occupancy(font_path: Path | str, *, label: str) -> dict[str, Any]:
    path = Path(font_path)
    font = TTFont(str(path))
    try:
        cmap = font.getBestCmap() or {}
        glyph_set = font.getGlyphSet()
        glyphs: dict[str, dict[str, Any]] = {}
        ink: list[int] = []
        cmap_pua: list[int] = []

        pua_items = [(cp, name) for cp, name in cmap.items() if is_pua(cp)]
        for index, (cp, name) in enumerate(pua_items, start=1):
            cmap_pua.append(cp)
            has_ink = glyph_has_ink(font, glyph_set, name)
            if index % 5000 == 0:
                print(f"  {label}: {index}/{len(pua_items)} PUA cmap entries", flush=True)
            width = None
            try:
                width = int(glyph_set[name].width)
            except Exception:
                width = None
            glyphs[hex_cp(cp)] = {
                "name": name,
                "has_ink": has_ink,
                "width": width,
                "bucket": range_bucket(cp),
            }
            if has_ink:
                ink.append(cp)

        empty_in_band = [
            hex_cp(cp)
            for cp in GOETSU_BAND
            if cp not in cmap or not glyphs.get(hex_cp(cp), {}).get("has_ink")
        ]
        grid_holes_in_cmap = [
            hex_cp(cp) for cp in sorted(cmap_pua) if is_goetsuese_grid_hole(cp)
        ]
        grid_holes_with_ink = [
            hex_cp(cp) for cp in sorted(ink) if is_goetsuese_grid_hole(cp)
        ]

        ink_set = set(ink)
        cmap_set = set(cmap_pua)
        return {
            "meta": {
                "label": label,
                "font": str(path),
                "font_name": path.name,
                "cmap_pua_count": len(cmap_set),
                "ink_pua_count": len(ink_set),
                "empty_mapped_pua": len(cmap_set) - len(ink_set),
                "goetsuese_band": f"{hex_cp(GOETSU_BAND_START)}..{hex_cp(GOETSU_BAND_END)}",
                "goetsuese_band_slots": len(GOETSU_BAND),
                "goetsuese_band_cmap": sum(1 for cp in cmap_set if cp in GOETSU_BAND),
                "goetsuese_band_ink": sum(1 for cp in ink_set if cp in GOETSU_BAND),
                "goetsuese_band_empty": len(empty_in_band),
                "ink_by_bucket": bucket_counts(ink_set),
                "cmap_by_bucket": bucket_counts(cmap_set),
                "ink_blocks": occupied_blocks(ink_set),
            },
            "ink_codepoints": sorted(ink_set),
            "cmap_codepoints": sorted(cmap_set),
            "empty_in_goetsuese_band": empty_in_band,
            "grid_holes_in_cmap": grid_holes_in_cmap,
            "grid_holes_with_ink": grid_holes_with_ink,
            "glyphs": glyphs,
        }
    finally:
        font.close()


def occupancy_summary(data: dict[str, Any]) -> str:
    meta = data["meta"]
    lines = [
        f"{meta['label']}: {meta['font_name']}",
        f"  cmap PUA: {meta['cmap_pua_count']}",
        f"  ink PUA:  {meta['ink_pua_count']}",
        f"  mapped but empty: {meta['empty_mapped_pua']}",
        f"  Goetsuese band ink: {meta['goetsuese_band_ink']} / {meta['goetsuese_band_slots']} "
        f"(empty {meta['goetsuese_band_empty']})",
        f"  ink by bucket: {meta['ink_by_bucket']}",
    ]
    return "\n".join(lines)


def compare_occupancy(
    goetsu: dict[str, Any],
    jcz: dict[str, Any],
    jcz_new: dict[str, Any] | None = None,
) -> dict[str, Any]:
    goetsu_ink = set(goetsu["ink_codepoints"])
    jcz_ink = set(jcz["ink_codepoints"])
    goetsu_cmap = set(goetsu["cmap_codepoints"])
    jcz_cmap = set(jcz["cmap_codepoints"])

    goetsu_only = sorted(goetsu_ink - jcz_ink)
    jcz_only = sorted(jcz_ink - goetsu_ink)
    both_ink = sorted(goetsu_ink & jcz_ink)
    jcz_ink_goetsu_empty = jcz_only
    goetsu_ink_jcz_empty = goetsu_only

    def split_buckets(cps: list[int]) -> dict[str, int]:
        return bucket_counts(cps)

    def examples(cps: list[int], n: int = 8) -> list[str]:
        return [hex_cp(cp) for cp in cps[:n]]

    band_jcz_only = [cp for cp in jcz_only if cp in GOETSU_BAND]
    band_goetsu_only = [cp for cp in goetsu_only if cp in GOETSU_BAND]
    band_both = [cp for cp in both_ink if cp in GOETSU_BAND]

    jcz_new_ink: list[int] = []
    jcz_new_meta: dict[str, Any] = {}
    if jcz_new is not None:
        jcz_new_ink = sorted(jcz_new["ink_codepoints"])
        bmp_spua_a = [cp for cp in jcz_new_ink if cp in BMP_PUA or cp in SPUA_A]
        spua_b = [cp for cp in jcz_new_ink if cp in SPUA_B]
        jcz_new_meta = {
            "jcz_new_font": jcz_new["meta"]["font"],
            "jcz_new_ink": len(jcz_new_ink),
            "jcz_new_by_bucket": split_buckets(jcz_new_ink),
            "jcz_new_bmp_or_spua_a": len(bmp_spua_a),
            "jcz_new_spua_b": len(spua_b),
            "jcz_new_examples": examples(jcz_new_ink),
            "seat_move_ok": len(bmp_spua_a) == 0 and len(spua_b) > 0,
        }

    return {
        "meta": {
            "goetsu_font": goetsu["meta"]["font"],
            "jcz_font": jcz["meta"]["font"],
            "goetsu_ink": len(goetsu_ink),
            "jcz_ink": len(jcz_ink),
            "goetsu_only": len(goetsu_only),
            "jcz_only": len(jcz_only),
            "both_ink": len(both_ink),
            "jcz_ink_goetsu_empty": len(jcz_ink_goetsu_empty),
            "goetsu_ink_jcz_empty": len(goetsu_ink_jcz_empty),
            "cmap_only_goetsu": len(goetsu_cmap - jcz_cmap),
            "cmap_only_jcz": len(jcz_cmap - goetsu_cmap),
            "cmap_both": len(goetsu_cmap & jcz_cmap),
            "goetsu_only_by_bucket": split_buckets(goetsu_only),
            "jcz_only_by_bucket": split_buckets(jcz_only),
            "both_ink_by_bucket": split_buckets(both_ink),
            "goetsuese_band": {
                "goetsu_only": len(band_goetsu_only),
                "jcz_only": len(band_jcz_only),
                "both_ink": len(band_both),
                "jcz_only_examples": examples(band_jcz_only),
                "goetsu_only_examples": examples(band_goetsu_only),
                "both_examples": examples(band_both),
            },
            "examples": {
                "goetsu_only": examples(goetsu_only),
                "jcz_only": examples(jcz_only),
                "both_ink": examples(both_ink),
            },
            "hypothesis": {
                "jcz_has_exclusive_pua": len(jcz_only) > 0,
                "jcz_fills_goetsu_empty_slots": len(band_jcz_only) > 0,
                "shared_ink_exists": len(both_ink) > 0,
                "jcz_new_leaves_bmp_free": jcz_new_meta.get("seat_move_ok", False),
            },
            **jcz_new_meta,
        },
        "goetsu_only": goetsu_only,
        "jcz_only": jcz_only,
        "both_ink": both_ink,
        "jcz_new": jcz_new_ink,
    }


def frozen_occupancy_sets(comparison: dict[str, Any]) -> dict[str, Any]:
    """Compact tables shipped with the detector (no font dependency)."""
    counts = {
        "goetsu_only": comparison["meta"]["goetsu_only"],
        "jcz_only": comparison["meta"]["jcz_only"],
        "both_ink": comparison["meta"]["both_ink"],
    }
    if "jcz_new" in comparison:
        counts["jcz_new"] = len(comparison["jcz_new"])
    meta: dict[str, Any] = {
        "description": (
            "Inked PUA occupancy sets for Goetsuese vs old Jyutcitzi vs new SPUA-B detection."
        ),
        "goetsu_font": comparison["meta"]["goetsu_font"],
        "jcz_font": comparison["meta"]["jcz_font"],
        "counts": counts,
        "goetsu_only_by_bucket": comparison["meta"]["goetsu_only_by_bucket"],
        "jcz_only_by_bucket": comparison["meta"]["jcz_only_by_bucket"],
        "both_ink_by_bucket": comparison["meta"]["both_ink_by_bucket"],
        "hypothesis": comparison["meta"]["hypothesis"],
    }
    if comparison["meta"].get("jcz_new_font"):
        meta["jcz_new_font"] = comparison["meta"]["jcz_new_font"]
        meta["jcz_new_by_bucket"] = comparison["meta"].get("jcz_new_by_bucket", {})
        meta["seat_move_ok"] = comparison["meta"].get("seat_move_ok", False)
    return {
        "meta": meta,
        "goetsu_only": comparison["goetsu_only"],
        "jcz_only": comparison["jcz_only"],
        "both_ink": comparison["both_ink"],
        "jcz_new": comparison.get("jcz_new", []),
    }


def comparison_report(comparison: dict[str, Any]) -> str:
    m = comparison["meta"]
    band = m["goetsuese_band"]
    hyp = m["hypothesis"]
    lines = [
        "PUA occupancy comparison (three-way)",
        f"  Goetsuese ink: {m['goetsu_ink']}",
        f"  Old Jyutcitzi ink: {m['jcz_ink']}",
        f"  goetsu_only: {m['goetsu_only']}  {m['goetsu_only_by_bucket']}",
        f"  jcz_only:    {m['jcz_only']}  {m['jcz_only_by_bucket']}",
        f"  both_ink:    {m['both_ink']}  {m['both_ink_by_bucket']}",
        f"  Goetsuese band U+F021..U+F545:",
        f"    goetsu_only={band['goetsu_only']}  jcz_only={band['jcz_only']}  both={band['both_ink']}",
        f"    jcz_only examples: {band['jcz_only_examples']}",
        f"    goetsu_only examples: {band['goetsu_only_examples']}",
    ]
    if "jcz_new_ink" in m:
        lines.extend(
            [
                f"  New Jyutcitzi (SPUA-B) ink: {m['jcz_new_ink']}  {m.get('jcz_new_by_bucket', {})}",
                f"    BMP/SPUA-A ink (should be 0): {m.get('jcz_new_bmp_or_spua_a', '?')}",
                f"    SPUA-B ink: {m.get('jcz_new_spua_b', '?')}",
                f"    seat_move_ok: {m.get('seat_move_ok', False)}",
                f"    examples: {m.get('jcz_new_examples', [])}",
            ]
        )
    lines.extend(
        [
            "  Hypothesis:",
            f"    Old Jyutcitzi exclusive PUA: {hyp['jcz_has_exclusive_pua']}",
            f"    Old Jyutcitzi fills Goetsuese-empty slots: {hyp['jcz_fills_goetsu_empty_slots']}",
            f"    Shared-ink (ambiguous) codepoints: {hyp['shared_ink_exists']}",
            f"    New Jyutcitzi leaves BMP free: {hyp.get('jcz_new_leaves_bmp_free', False)}",
        ]
    )
    return "\n".join(lines)
