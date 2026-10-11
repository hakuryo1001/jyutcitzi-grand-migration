"""CLI: write-letters | enumerate-slots | enumerate-wraps."""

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
    path_in = REPO / "data" / "semanophores" / "all.json"
    raw = path_in.read_text(encoding="utf-8")
    data = json.loads(raw)
    # L0 equal-ish inner rectangles (phonetic region) per wrap slot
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
    slots = []
    unique = set()
    for idc, groups in data["classified"].items():
        for slot, radicals in groups.items():
            rads = [r.strip() for r in radicals if r and str(r).strip()]
            unique.update(rads)
            slots.append(
                {
                    "idc": idc,
                    "slot": slot,
                    "radicals": rads,
                    "count": len(rads),
                    "inner": INNER.get(slot, INNER["full"]),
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
    path = SPEC / "wrapslots.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrap_slots={len(slots)} unique_radicals={len(unique)} -> {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jczspec")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("write-letters").set_defaults(func=cmd_write_letters)
    sub.add_parser("enumerate-slots").set_defaults(func=cmd_enumerate_slots)
    sub.add_parser("enumerate-wraps").set_defaults(func=cmd_enumerate_wraps)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
