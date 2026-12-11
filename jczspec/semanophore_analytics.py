"""Analytics report for data/semanophores/all.json → analytics.json."""

from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from .semanophores import (
    ALL_JSON,
    REPO,
    SLOT_ORDER,
    THICKNESS_ORDER,
    load_classified_inventory,
)

ANALYTICS_JSON = REPO / "data" / "semanophores" / "analytics.json"
STROKES_JSON = REPO / "data" / "semanophores" / "unihan_strokes.json"
BUDGET_JSON = REPO / "font" / "dist" / "budget_report.json"


def _load_strokes(path: Path | None = None) -> dict[str, int]:
    path = path or STROKES_JSON
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = data.get("strokes") or {}
    out: dict[str, int] = {}
    for ch, n in raw.items():
        if isinstance(ch, str) and len(ch) == 1 and isinstance(n, int):
            out[ch] = n
    return out


def _stroke_stats(
    chars: list[str],
    strokes: dict[str, int],
    *,
    include_missing_list: bool = False,
) -> dict[str, Any]:
    vals = [strokes[c] for c in chars if c in strokes]
    missing = [c for c in chars if c not in strokes]
    out: dict[str, Any] = {
        "count_with_strokes": len(vals),
        "count_missing_strokes": len(missing),
        "avg_strokes": round(statistics.fmean(vals), 3) if vals else None,
        "median_strokes": statistics.median(vals) if vals else None,
        "min_strokes": min(vals) if vals else None,
        "max_strokes": max(vals) if vals else None,
    }
    if include_missing_list and missing:
        out["missing_strokes"] = missing
    return out


def _plane_bucket(cp: int) -> str:
    if cp <= 0xFFFF:
        return "BMP"
    if cp <= 0x1FFFF:
        return "SIP"  # Plane 2 (CJK Ext B–F mostly)
    if cp <= 0x2FFFF:
        return "TIP"  # Plane 3 (CJK Ext G+)
    return f"plane-{cp >> 16}"


def _budget_by_wrap_thickness(
    budget_path: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Map wrap → thickness → {glyphs, radicals} from the first face's variant_table."""
    path = budget_path or BUDGET_JSON
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    faces = data.get("faces") or []
    if not faces:
        return {}
    face = faces[0]
    out: dict[str, dict[str, Any]] = {}
    for row in face.get("variant_table") or []:
        wrap = row.get("wrap")
        if not wrap or wrap == "full":
            continue
        th = row.get("thickness")
        key = th if th is not None else "unclassified"
        bucket = out.setdefault(wrap, {})
        bucket[key] = {
            "glyphs": row.get("glyphs"),
            "radicals": row.get("radicals"),
        }
    return {
        "_face": {
            "base": face.get("base"),
            "numGlyphs": face.get("numGlyphs"),
            "kinds": face.get("kinds"),
            "path": face.get("path"),
        },
        **{k: v for k, v in out.items() if not k.startswith("_")},
    }


def build_report(
    all_path: Path | None = None,
    strokes_path: Path | None = None,
    budget_path: Path | None = None,
) -> dict[str, Any]:
    inv = load_classified_inventory(all_path)
    strokes = _load_strokes(strokes_path)
    budget = _budget_by_wrap_thickness(budget_path)

    face_meta = budget.pop("_face", None) if budget else None

    placements: list[dict[str, Any]] = []
    for slot_rec in inv["slots"]:
        for rec in slot_rec["records"]:
            placements.append(
                {
                    "char": rec["char"],
                    "thickness": rec["thickness"],
                    "wrap": slot_rec["slot"],
                    "idc": slot_rec["idc"],
                }
            )

    unique_chars = sorted({p["char"] for p in placements}, key=ord)
    multi_slot = {
        ch: slots
        for ch, slots in inv["char_to_slots"].items()
        if len(slots) > 1
    }

    # --- by wrap ---
    by_wrap: dict[str, Any] = {}
    wrap_order = [s for s in SLOT_ORDER if any(p["wrap"] == s for p in placements)]
    wrap_order += sorted(
        {p["wrap"] for p in placements} - set(wrap_order)
    )
    for wrap in wrap_order:
        rows = [p for p in placements if p["wrap"] == wrap]
        chars = [p["char"] for p in rows]
        th_counts: dict[str, int] = Counter(
            (p["thickness"] if p["thickness"] is not None else "unclassified")
            for p in rows
        )
        th_order = [t for t in THICKNESS_ORDER if t in th_counts] + [
            t for t in th_counts if t not in THICKNESS_ORDER
        ]
        by_thickness: dict[str, Any] = {}
        for th in th_order:
            th_chars = [
                p["char"]
                for p in rows
                if (p["thickness"] if p["thickness"] is not None else "unclassified")
                == th
            ]
            entry: dict[str, Any] = {
                "semanophores": len(th_chars),
                **_stroke_stats(th_chars, strokes),
            }
            g = (budget.get(wrap) or {}).get(th)
            if g:
                entry["font_glyphs"] = g.get("glyphs")
                entry["font_radical_outlines"] = g.get("radicals")
            by_thickness[th] = entry
        wrap_entry: dict[str, Any] = {
            "idc": next(p["idc"] for p in rows),
            "semanophores": len(rows),
            "by_thickness": by_thickness,
            **_stroke_stats(chars, strokes),
        }
        # Drop duplicate stroke missing lists at wrap level if empty noise — keep summary
        if budget.get(wrap):
            wrap_entry["font_by_thickness"] = budget[wrap]
        by_wrap[wrap] = wrap_entry

    # --- by thickness (global) ---
    by_thickness_global: dict[str, Any] = {}
    th_keys = sorted(
        {
            (p["thickness"] if p["thickness"] is not None else "unclassified")
            for p in placements
        },
        key=lambda t: (
            THICKNESS_ORDER.index(t) if t in THICKNESS_ORDER else 99,
            t,
        ),
    )
    for th in th_keys:
        th_chars = [
            p["char"]
            for p in placements
            if (p["thickness"] if p["thickness"] is not None else "unclassified")
            == th
        ]
        # font glyphs: sum across wraps for this thickness (variant slots)
        glyph_sum = 0
        radical_sum = 0
        have_glyph = False
        for wrap, th_map in budget.items():
            if wrap.startswith("_"):
                continue
            g = th_map.get(th)
            if g and g.get("glyphs") is not None:
                glyph_sum += int(g["glyphs"])
                radical_sum += int(g.get("radicals") or 0)
                have_glyph = True
        entry = {
            "semanophores": len(th_chars),
            **_stroke_stats(th_chars, strokes),
        }
        if have_glyph:
            entry["font_glyphs_sum"] = glyph_sum
            entry["font_radical_outlines_sum"] = radical_sum
        by_thickness_global[th] = entry

    # --- by IDC ---
    by_idc: dict[str, Any] = {}
    for idc in sorted({p["idc"] for p in placements}):
        rows = [p for p in placements if p["idc"] == idc]
        wraps = sorted({p["wrap"] for p in rows})
        by_idc[idc] = {
            "semanophores": len(rows),
            "wraps": wraps,
            **_stroke_stats([p["char"] for p in rows], strokes),
        }

    # --- unicode distribution ---
    plane_counts = Counter(_plane_bucket(ord(c)) for c in unique_chars)
    # Extension-ish: CJK Unified Ideographs extensions via rough ranges
    ext_counts: Counter[str] = Counter()
    for c in unique_chars:
        cp = ord(c)
        if 0x4E00 <= cp <= 0x9FFF:
            ext_counts["CJK-URO"] += 1
        elif 0x3400 <= cp <= 0x4DBF:
            ext_counts["Ext-A"] += 1
        elif 0x20000 <= cp <= 0x2A6DF:
            ext_counts["Ext-B"] += 1
        elif 0x2A700 <= cp <= 0x2B73F:
            ext_counts["Ext-C"] += 1
        elif 0x2B740 <= cp <= 0x2B81F:
            ext_counts["Ext-D"] += 1
        elif 0x2B820 <= cp <= 0x2CEAF:
            ext_counts["Ext-E"] += 1
        elif 0x2CEB0 <= cp <= 0x2EBEF:
            ext_counts["Ext-F"] += 1
        elif 0x30000 <= cp <= 0x3134F:
            ext_counts["Ext-G"] += 1
        elif 0x31350 <= cp <= 0x323AF:
            ext_counts["Ext-H"] += 1
        elif 0x2EBF0 <= cp <= 0x2EE5F:
            ext_counts["Ext-I"] += 1
        elif 0x2E80 <= cp <= 0x2EFF:
            ext_counts["CJK-Radicals-Supplement"] += 1
        elif 0x2F00 <= cp <= 0x2FDF:
            ext_counts["Kangxi-Radicals"] += 1
        elif cp == 0x3007:
            ext_counts["CJK-Symbols"] += 1
        else:
            ext_counts[f"other-U+{cp:04X}"] += 1

    all_stroke_stats = _stroke_stats(
        unique_chars, strokes, include_missing_list=True
    )

    report: dict[str, Any] = {
        "source": str((all_path or ALL_JSON).relative_to(REPO)),
        "strokes_source": str(STROKES_JSON.relative_to(REPO)) if strokes else None,
        "totals": {
            "unique_semanophores": len(unique_chars),
            "slot_placements": len(placements),
            "wrap_families": len(by_wrap),
            "unclassified": len(inv["unclassified"]),
            "multi_slot_chars": len(multi_slot),
            "avg_strokes": all_stroke_stats["avg_strokes"],
            "median_strokes": all_stroke_stats["median_strokes"],
            "min_strokes": all_stroke_stats["min_strokes"],
            "max_strokes": all_stroke_stats["max_strokes"],
            "strokes_coverage": {
                "with": all_stroke_stats["count_with_strokes"],
                "missing": all_stroke_stats["count_missing_strokes"],
                "missing_chars": all_stroke_stats.get("missing_strokes") or [],
            },
        },
        "by_thickness": by_thickness_global,
        "by_wrap": by_wrap,
        "by_idc": by_idc,
        "unicode": {
            "planes": dict(plane_counts),
            "blocks": dict(sorted(ext_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        },
        "multi_slot": multi_slot,
    }
    if face_meta:
        report["font"] = {
            "note": "Glyph counts from font/dist/budget_report.json (first face). "
            "variants are phonetic×wrap design boxes; radicals are outline copies.",
            **face_meta,
            "inventory": (
                json.loads(BUDGET_JSON.read_text(encoding="utf-8")).get("radicals")
                if BUDGET_JSON.is_file()
                else None
            ),
        }
    return report


def write_analytics(
    out_path: Path | None = None,
    all_path: Path | None = None,
) -> Path:
    path = out_path or ANALYTICS_JSON
    report = build_report(all_path=all_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def inventory_chars(all_path: Path | None = None) -> list[str]:
    """Radicals in all.json order (slot, then thickness, then list order)."""
    inv = load_classified_inventory(all_path)
    out: list[str] = []
    seen: set[str] = set()
    for slot_rec in inv["slots"]:
        for rec in slot_rec["records"]:
            ch = rec["char"]
            if ch not in seen:
                seen.add(ch)
                out.append(ch)
    for ch in inv["unclassified"]:
        if ch not in seen:
            seen.add(ch)
            out.append(ch)
    return out


def _fmt_avg(avg: Any) -> str:
    if avg is None:
        return "—"
    return f"{avg:.3f}" if isinstance(avg, float) else str(avg)


def format_condensed_report(
    report: dict[str, Any],
    *,
    chars: list[str] | None = None,
    grid_cols: int = 40,
) -> str:
    """Terminal summary: totals, wraps, thickness, then a character grid."""
    t = report["totals"]
    cov = t.get("strokes_coverage") or {}
    lines: list[str] = [
        "semanophore inventory",
        f"  unique {t['unique_semanophores']}  "
        f"placements {t['slot_placements']}  "
        f"wraps {t['wrap_families']}  "
        f"unclassified {t['unclassified']}",
        f"  strokes avg {t['avg_strokes']}  "
        f"median {t['median_strokes']}  "
        f"min {t['min_strokes']}  max {t['max_strokes']}  "
        f"coverage {cov.get('with')}/{t['unique_semanophores']}",
    ]
    missing = cov.get("missing_chars") or []
    if missing:
        lines.append(f"  missing strokes  {''.join(missing)}")
    if t.get("multi_slot_chars"):
        lines.append(f"  multi-slot  {t['multi_slot_chars']}")

    wraps = report.get("by_wrap") or {}
    th_cols = list(THICKNESS_ORDER) + ["unclassified"]
    used_th = [
        name
        for name in th_cols
        if any(name in (row.get("by_thickness") or {}) for row in wraps.values())
    ]
    wrap_w = max((len(w) for w in wraps), default=4)
    wrap_w = max(wrap_w, len("wrap"))
    header = (
        f"  {'wrap':<{wrap_w}}  idc  {'n':>4}  {'avg':>6}"
        + "".join(f"  {name:>6}" for name in used_th)
    )
    lines.append("by wrap")
    lines.append(header)
    for wrap, row in wraps.items():
        th = row.get("by_thickness") or {}
        idc = row.get("idc") or "—"
        cells = "".join(
            f"  {th[name]['semanophores']:>6}" if name in th else f"  {'—':>6}"
            for name in used_th
        )
        lines.append(
            f"  {wrap:<{wrap_w}}  {idc:<3}  {row['semanophores']:>4}  "
            f"{_fmt_avg(row.get('avg_strokes')):>6}{cells}"
        )

    thick = report.get("by_thickness") or {}
    name_w = max((len(n) for n in thick), default=4)
    name_w = max(name_w, len("class"))
    lines.append("by thickness")
    lines.append(f"  {'class':<{name_w}}  {'n':>4}  {'avg':>6}")
    for name, row in thick.items():
        lines.append(
            f"  {name:<{name_w}}  {row['semanophores']:>4}  "
            f"{_fmt_avg(row.get('avg_strokes')):>6}"
        )

    unicode_blocks = (report.get("unicode") or {}).get("blocks") or {}
    if unicode_blocks:
        bits = "  ".join(f"{k} {v}" for k, v in unicode_blocks.items())
        lines.append(f"unicode  {bits}")

    chars = chars if chars is not None else inventory_chars()
    strokes = _load_strokes()
    chars = sorted(chars, key=lambda ch: (strokes.get(ch, 10_000), ord(ch)))
    lines.append(f"grid  {len(chars)}  (by strokes)")
    cols = max(1, grid_cols)
    for i in range(0, len(chars), cols):
        lines.append("".join(chars[i : i + cols]))
    return "\n".join(lines)
