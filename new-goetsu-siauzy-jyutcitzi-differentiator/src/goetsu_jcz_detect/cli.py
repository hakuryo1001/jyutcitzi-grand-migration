"""CLI: classify text from stdin or arguments."""

from __future__ import annotations

import argparse
import json
import sys

from .detect import detect


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Detect whether PUA text is Goetsuese or font-encoded Jyutcitzi "
            "(old BMP/SPUA-A or new SPUA-B)."
        )
    )
    parser.add_argument("text", nargs="*", help="Text to classify (default: stdin)")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a one-liner")
    parser.add_argument("--occupancy", type=str, default=None, help="Path to occupancy_sets.json")
    args = parser.parse_args(argv)

    if args.text:
        text = " ".join(args.text)
    else:
        text = sys.stdin.read()

    result = detect(text, occupancy_path=args.occupancy)
    if args.json:
        json.dump(result.as_dict(), sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
    else:
        print(f"{result.label}\tconfidence={result.confidence}\tpua={result.pua_count}")
        if result.goetsu_exclusive:
            print("  goetsu_exclusive:", " ".join(result.goetsu_exclusive))
        if result.jcz_exclusive:
            print("  jcz_exclusive:", " ".join(result.jcz_exclusive))
        if result.jcz_new:
            print("  jcz_new:", " ".join(result.jcz_new))
        if result.shared:
            print("  shared:", " ".join(result.shared))
        if result.buckets:
            print("  buckets:", result.buckets)
        if result.hint:
            print("  hint:", result.hint)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
