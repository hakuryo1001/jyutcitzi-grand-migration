"""CLI: write-letters | enumerate-slots | enumerate-wraps | migrate | analytics-semanophores."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parent
REPO = PKG.parent
SPEC = REPO / "spec"


def cmd_write_letters(_: argparse.Namespace) -> int:
    from .johab import write_letters_json
    from .syllable_seat import write_indexes

    path = write_letters_json(SPEC / "letters.json")
    idx = write_indexes(SPEC / "seat_indexes.json")
    print(f"wrote {path}")
    print(f"wrote {idx}")
    return 0


def cmd_enumerate_slots(_: argparse.Namespace) -> int:
    from .families import assert_35, enumerate_all_slots, enumerate_shapes

    n = assert_35()
    shapes = [
        {
            "onset_n": s.onset_n,
            "nucleus": s.nucleus,
            "coda_n": s.coda_n,
            "family": s.family,
            "template": s.template,
            "label": s.label,
        }
        for s in enumerate_shapes()
    ]
    slots = enumerate_all_slots()
    out = {"shape_count": n, "shapes": shapes, "slots": slots, "slot_count": len(slots)}
    path = SPEC / "slots.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"shapes={n} slots={len(slots)} -> {path}")
    return 0


def cmd_enumerate_wraps(_: argparse.Namespace) -> int:
    from .semanophores import load_classified_inventory

    path_in = REPO / "data" / "semanophores" / "all.json"
    layout_path = REPO / "data" / "semanophores" / "layout.json"
    data = json.loads(path_in.read_text(encoding="utf-8"))
    classified = load_classified_inventory(path_in)
    layout = {}
    if layout_path.exists():
        layout = json.loads(layout_path.read_text(encoding="utf-8")).get("slots", {})

    def _q05(x: float) -> float:
        """Quantize to 0.05 grid (new wrap classes only)."""
        return round(x * 20) / 20.0

    def derived_inner(sem: list[float], gap: float, slot: str) -> list[float]:
        # Cell is unit square; subtract sem box along the primary axis.
        sx, sy, sw, sh = sem
        if slot in ("s-left", "s-left-parentheses"):
            raw = [sx + sw + gap, 0.0, max(0.05, 1.0 - (sx + sw + gap)), 1.0]
        elif slot in ("s-right",):
            raw = [0.0, 0.0, max(0.05, sx - gap), 1.0]
        elif slot in ("s-top", "s-cap"):
            raw = [0.0, sy + sh + gap, 1.0, max(0.05, 1.0 - (sy + sh + gap))]
        elif slot in ("s-bottom", "s-cup"):
            raw = [0.0, 0.0, 1.0, max(0.05, sy - gap)]
        else:
            # covers / surround / bottom-left support: nest phonetic inside sem
            raw = [
                sx + gap,
                sy + gap,
                max(0.05, sw - 2 * gap),
                max(0.05, sh - 2 * gap),
            ]
        return [_q05(v) for v in raw]

    # Fallback L0 inners when no layout.json
    INNER = {
        "s-left": [0.35, 0.0, 0.65, 1.0],
        "s-right": [0.0, 0.0, 0.65, 1.0],
        "s-top": [0.0, 0.35, 1.0, 0.65],
        "s-bottom": [0.0, 0.0, 1.0, 0.65],
        "s-surrounding": [0.2, 0.2, 0.6, 0.6],
        "s-cap": [0.06, 0.35, 0.88, 0.65],
        "s-cup": [0.06, 0.0, 0.88, 0.65],
        "s-left-parentheses": [0.28, 0.04, 0.72, 0.92],
        "s-top-left-cover": [0.24, 0.24, 0.76, 0.76],
        "s-top-right-cover": [0.0, 0.24, 0.76, 0.76],
        "s-bottom-left-support": [0.24, 0.0, 0.76, 0.76],
        "full": [0.0, 0.0, 1.0, 1.0],
    }
    DEFAULT_SEM = {
        "s-left": [0.0, 0.0, 0.33, 1.0],
        "s-right": [0.67, 0.0, 0.33, 1.0],
        "s-top": [0.0, 0.0, 1.0, 0.33],
        "s-bottom": [0.0, 0.67, 1.0, 0.33],
        "s-surrounding": [0.0, 0.0, 1.0, 1.0],
        "s-cap": [0.0, 0.0, 1.0, 0.33],
        "s-cup": [0.0, 0.67, 1.0, 0.33],
        "s-left-parentheses": [0.0, 0.0, 0.28, 1.0],
        "s-top-left-cover": [0.0, 0.0, 1.0, 1.0],
        "s-top-right-cover": [0.0, 0.0, 1.0, 1.0],
        "s-bottom-left-support": [0.0, 0.0, 1.0, 1.0],
    }
    slots = []
    unique = set()
    for row in classified["slots"]:
        slot = row["slot"]
        idc = row["idc"]
        rads = list(row["radicals"])
        unique.update(rads)
        cfg = layout.get(slot, {})
        sem = cfg.get("sem", DEFAULT_SEM.get(slot, [0, 0, 0.33, 1]))
        gap = float(cfg.get("gap", 0.02))
        tone_mode = cfg.get("tone_mode", "nest")
        if "inner" in cfg:
            inner = cfg["inner"]
        elif layout:
            inner = derived_inner(sem, gap, slot)
        else:
            inner = INNER.get(slot, INNER["full"])
        slots.append(
            {
                "idc": idc,
                "slot": slot,
                "radicals": rads,
                "count": len(rads),
                "by_class": row.get("by_class"),
                "sem": sem,
                "gap": gap,
                "inner": inner,
                "tone_mode": tone_mode,
                "radicals_overrides": cfg.get("radicals", {}),
                "subclasses": cfg.get("subclasses", []),
            }
        )
    unc = [r.strip() for r in data.get("unclassified", []) if r and str(r).strip()]
    unique.update(unc)
    out = {
        "slot_count": len(slots),
        "unique_radicals": len(unique),
        "unclassified": unc,
        "inner_classes": ["full"] + [s["slot"] for s in slots],
        "slots": slots,
    }
    from .wrap_encode import all_semanophore_rows, wrapslots_with_vs

    out = wrapslots_with_vs(out)
    path = SPEC / "wrapslots.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrap_slots={len(slots)} unique_radicals={len(unique)} -> {path}")

    # Sync font/engine/full.json semanophores from the classified inventory.
    full_path = REPO / "font" / "engine" / "full.json"
    if full_path.exists():
        full = json.loads(full_path.read_text(encoding="utf-8"))
        rows = all_semanophore_rows(out)
        full["semanophores"] = [
            {
                "char": r["char"],
                "cp": r["cp"],
                "wrap": r["wrap"],
                "vs_cp": r["vs_cp"],
                "is_default": r["is_default"],
            }
            for r in rows
        ]
        full["description"] = (
            f"Full phonetic johab inventory; {len(rows)} semanophores. "
            f"Placement is font data, not a variation selector."
        )
        # Match classified slots from all.json (keep "full" first).
        slot_ids = [s["slot"] for s in slots]
        full["wrap_classes"] = ["full"] + slot_ids
        full_path.write_text(
            json.dumps(full, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"synced semanophores={len(rows)} wrap_classes={full['wrap_classes']} -> {full_path}")
    return 0


def cmd_check_semanophores(args: argparse.Namespace) -> int:
    from .semanophores import check_semanophores, normalize_semanophores

    path = Path(args.path) if args.path else REPO / "data" / "semanophores" / "all.json"
    hosts = [Path(h) for h in (args.host or [])]
    problems = check_semanophores(path, host_fonts=hosts or None)
    for p in problems:
        print("PROBLEM:", p)
    if args.fix:
        out_path = Path(args.fix)
        cleaned = normalize_semanophores(path)
        out_path.write_text(
            json.dumps(cleaned, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"wrote normalized copy -> {out_path}")
    if any("JSON parse error" in p for p in problems):
        return 1
    # One placement per radical, an NFKC-unstable identity, or a ladder
    # reorder is an error. Other notes stay warnings unless --strict.
    if any(
        p.startswith(("cross-slot duplicate", "nfkc-unstable", "ladder"))
        for p in problems
    ):
        print(f"check-semanophores: {len(problems)} issue(s)")
        return 1
    if args.strict and problems:
        return 1
    print(f"check-semanophores: {len(problems)} issue(s)")
    return 0 if not any("JSON parse error" in p for p in problems) else 1


def cmd_write_geometry(_: argparse.Namespace) -> int:
    from .families import enumerate_shapes, slots_for_template
    from .inventory import INITIAL_MODE

    # Tone / cell / layout from designed.json (legacy rules.json + layout.json shim)
    rules_root = REPO / "font" / "rules"
    tones = {}
    cells = {}
    layout = {}
    for face_dir in sorted(p for p in rules_root.iterdir() if p.is_dir()):
        designed = face_dir / "designed.json"
        legacy = face_dir / "rules.json"
        src = designed if designed.exists() else legacy
        if not src.exists():
            continue
        data = json.loads(src.read_text(encoding="utf-8"))
        name = face_dir.name
        rel = f"font/rules/{name}/{src.name}"
        if "tone" in data:
            tones[name] = {**data["tone"], "source": f"{rel}#tone"}
        cell = data.get("cell") or {"frame": "ideo"}
        cells[name] = {**cell, "source": f"{rel}#cell"}
        if not layout and isinstance(data.get("layout"), dict):
            layout = data["layout"]
    if not layout:
        layout_path = REPO / "data" / "semanophores" / "layout.json"
        if layout_path.exists():
            layout = json.loads(layout_path.read_text(encoding="utf-8"))

    wrapslots_path = SPEC / "wrapslots.json"
    wraps = json.loads(wrapslots_path.read_text(encoding="utf-8")) if wrapslots_path.exists() else {}

    shapes_out = []
    for sh in enumerate_shapes():
        modes = ("lr", "tb") if sh.template in ("D-LR", "CC") else (None,)
        for mode in modes:
            tmpl = sh.template
            if tmpl == "D-LR" and mode == "tb":
                tmpl = "D-TB"
            elif tmpl == "D-LR":
                tmpl = "D-LR"
            slots = slots_for_template(
                tmpl if tmpl != "D-TB" else "D-TB",
                sh.onset_n,
                sh.coda_n,
                sh.nucleus != "none",
                onset_mode=mode or "lr",
            ) if tmpl != "D-LR" else slots_for_template(
                "D-LR", sh.onset_n, sh.coda_n, True, onset_mode="lr"
            )
            if sh.template == "D-LR":
                for t in ("D-LR", "D-TB"):
                    slots = slots_for_template(t, sh.onset_n, sh.coda_n, True)
                    shapes_out.append({
                        "label": sh.label,
                        "family": sh.family,
                        "template": t,
                        "source": "jczspec/families.py#slots_for_template",
                        "slots": [
                            {"role": s.role, "index": s.index, "box": list(s.box)}
                            for s in slots
                        ],
                    })
                break
            shapes_out.append({
                "label": sh.label,
                "family": sh.family,
                "template": tmpl,
                "onset_mode": mode,
                "source": "jczspec/families.py#slots_for_template",
                "slots": [
                    {"role": s.role, "index": s.index, "box": list(s.box)}
                    for s in slots
                ],
            })

    geo = {
        "convention": {
            "origin": "top-left",
            "y": "down",
            "unit": "em square [0,1]²",
            "nest": "outer∘inner → (ox+ix*ow, oy+iy*oh, iw*ow, ih*oh)",
            "compose_order": "slot ∘ wrap_inner ∘ FIT (when toned); tone at TONE box",
            "cell_frame": "unit boxes map into host ideo ink (cell.frame=ideo) or typo em",
        },
        "cells": cells,
        "tones": tones,
        "shapes": shapes_out,
        "wraps": wraps.get("slots", []),
        "layout_source": "data/semanophores/layout.json" if layout else None,
        "layout": layout,
    }
    path_json = SPEC / "geometry.json"
    path_json.write_text(json.dumps(geo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Human markdown
    md_lines = [
        "# Combination geometry",
        "",
        "Generated by `python -m jczspec.cli write-geometry`. Do not edit by hand — change",
        "`font/rules/*/rules.json`, `data/semanophores/layout.json`, or `jczspec/families.py`,",
        "then regenerate. Every number below is annotated with its source.",
        "",
        "## Convention",
        "",
        "- Unit square, origin **top-left**, y **down**.",
        "- `nest(outer, inner) = (ox+ix·ow, oy+iy·oh, iw·ow, ih·oh)`.",
        "- Composition order: phonetic slots → optional wrap inner → optional FIT; tone in TONE box.",
        "- Cell frame: unit boxes map into `cell.face` when declared, otherwise the host ideographic ink box (`cell.frame=ideo`) or typo em.",
        "",
        "## Cell frame (per face)",
        "",
    ]
    for base, c in cells.items():
        face = c.get("face")
        extra = f" face=`{face}`" if face else ""
        md_lines.append(f"- **{base}** frame=`{c.get('frame')}`{extra} — source `{c.get('source')}`")
    md_lines += ["", "## Tone (per face)", ""]
    for base, t in tones.items():
        md_lines.append(f"### {base}")
        md_lines.append("")
        md_lines.append(f"- FIT `{t.get('fit')}` — source `{t.get('source')}`")
        md_lines.append(f"- TONE `{t.get('box')}` — same")
        md_lines.append(f"- gap `{t.get('gap')}`")
        md_lines.append("")
    md_lines += ["## Phonetic templates (35 shapes)", ""]
    for sh in shapes_out[:40]:
        md_lines.append(
            f"- **{sh['label']}** / `{sh['template']}` "
            f"({sh['family']}) — `{sh['source']}`"
        )
        for s in sh["slots"]:
            md_lines.append(f"  - {s['role']}[{s['index']}] `{s['box']}`")
    if len(shapes_out) > 40:
        md_lines.append(f"- … ({len(shapes_out) - 40} more in `spec/geometry.json`)")
    md_lines += ["", "## Wrap slots", ""]
    for w in wraps.get("slots", []):
        md_lines.append(
            f"- **{w['slot']}** (`{w['idc']}`) sem=`{w.get('sem')}` "
            f"inner=`{w.get('inner')}` tone_mode=`{w.get('tone_mode')}` "
            f"count={w['count']}"
        )
    md_lines.append("")
    md_path = REPO / "wiki" / "geometry.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"wrote {path_json}")
    print(f"wrote {md_path}")
    return 0


def cmd_migrate(args: argparse.Namespace) -> int:
    from .migrate import format_report, migrate

    if args.path:
        data = Path(args.path).read_text(encoding="utf-8")
    else:
        data = sys.stdin.read()
    out, items = migrate(data, ids=args.ids)
    sys.stdout.write(out)
    report = format_report(items)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    elif report:
        sys.stderr.write(report)
    return 0


def cmd_analytics_semanophores(_: argparse.Namespace) -> int:
    from .semanophore_analytics import format_condensed_report, write_analytics

    path = write_analytics()
    report = json.loads(path.read_text(encoding="utf-8"))
    print(format_condensed_report(report))
    print(f"-> {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jczspec")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("write-letters").set_defaults(func=cmd_write_letters)
    sub.add_parser("enumerate-slots").set_defaults(func=cmd_enumerate_slots)
    sub.add_parser("enumerate-wraps").set_defaults(func=cmd_enumerate_wraps)
    p_check = sub.add_parser("check-semanophores")
    p_check.add_argument("--path", default=None)
    p_check.add_argument("--fix", default=None, help="write normalized copy here")
    p_check.add_argument("--host", action="append", default=[], help="host font for coverage")
    p_check.add_argument("--strict", action="store_true")
    p_check.set_defaults(func=cmd_check_semanophores)
    sub.add_parser("write-geometry").set_defaults(func=cmd_write_geometry)
    sub.add_parser("analytics-semanophores").set_defaults(
        func=cmd_analytics_semanophores
    )
    p_mig = sub.add_parser(
        "migrate",
        help="rewrite legacy private-use Jyutcitzi to the live commit",
    )
    p_mig.add_argument("path", nargs="?", default=None, help="UTF-8 file; default stdin")
    p_mig.add_argument("--ids", action="store_true", help="emit IDS instead of johab")
    p_mig.add_argument("--report", default=None, help="write unconverted rows here")
    p_mig.set_defaults(func=cmd_migrate)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
