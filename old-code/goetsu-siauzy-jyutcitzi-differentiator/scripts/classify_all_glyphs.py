#!/usr/bin/env python3
"""Run detect() on every inked PUA glyph and sample multi-glyph strings."""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from goetsu_jcz_detect.detect import detect, load_occupancy_sets
from goetsu_jcz_detect.paths import data_dir
from goetsu_jcz_detect.ranges import hex_cp


def expected_label(cp: int, goetsu_only: set[int], jcz_only: set[int], both_ink: set[int]) -> str:
    if cp in goetsu_only:
        return "goetsuese"
    if cp in jcz_only:
        return "jyutcitzi"
    if cp in both_ink:
        return "ambiguous"
    return "none"


def classify_inventory(
    glyphs: list[dict],
    source: str,
    occupancy_path: Path,
    goetsu_only: set[int],
    jcz_only: set[int],
    both_ink: set[int],
) -> dict:
    counts: Counter[str] = Counter()
    expected_counts: Counter[str] = Counter()
    unexpected: list[dict] = []
    for item in glyphs:
        cp = int(item["cp"])
        expected = expected_label(cp, goetsu_only, jcz_only, both_ink)
        expected_counts[expected] += 1
        got = detect(item["char"], occupancy_path=occupancy_path)
        counts[got.label] += 1
        if got.label != expected:
            unexpected.append(
                {
                    "codepoint": hex_cp(cp),
                    "source": source,
                    "expected": expected,
                    "got": got.label,
                }
            )
    total = len(glyphs) or 1
    exclusive_key = "goetsuese" if source == "goetsuese" else "jyutcitzi"
    identifying = expected_counts[exclusive_key]
    shared = expected_counts["ambiguous"]
    return {
        "source": source,
        "total": len(glyphs),
        "detected": dict(counts),
        "expected": dict(expected_counts),
        "identifying_fraction": round(identifying / total, 4),
        "shared_fraction": round(shared / total, 4),
        "unexpected": unexpected[:50],
        "unexpected_count": len(unexpected),
    }


def sample_strings(
    glyphs: list[dict],
    source: str,
    occupancy_path: Path,
    *,
    length: int = 8,
    samples: int = 100,
    seed: int = 0,
) -> dict:
    rng = random.Random(seed)
    cps = [int(g["cp"]) for g in glyphs]
    if not cps:
        return {"source": source, "samples": 0, "labels": {}}
    labels: Counter[str] = Counter()
    for _ in range(samples):
        picked = [rng.choice(cps) for _ in range(length)]
        text = "".join(chr(cp) for cp in picked)
        labels[detect(text, occupancy_path=occupancy_path).label] += 1
    return {
        "source": source,
        "length": length,
        "samples": samples,
        "labels": dict(labels),
        "ambiguous_fraction": round(labels["ambiguous"] / samples, 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--samples", type=int, default=100)
    args = parser.parse_args()
    out_dir = args.data_dir or data_dir()
    occupancy_path = out_dir / "occupancy_sets.json"
    goetsu_only, jcz_only, both_ink = load_occupancy_sets(occupancy_path)
    goetsu_only_s, jcz_only_s, both_s = set(goetsu_only), set(jcz_only), set(both_ink)

    goetsu_glyphs = json.loads((out_dir / "glyphs-goetsu-siauzy.json").read_text(encoding="utf-8"))["glyphs"]
    jcz_glyphs = json.loads((out_dir / "glyphs-jyutcitzi.json").read_text(encoding="utf-8"))["glyphs"]

    goetsu_report = classify_inventory(
        goetsu_glyphs, "goetsuese", occupancy_path, goetsu_only_s, jcz_only_s, both_s
    )
    jcz_report = classify_inventory(
        jcz_glyphs, "jyutcitzi", occupancy_path, goetsu_only_s, jcz_only_s, both_s
    )
    goetsu_samples = sample_strings(goetsu_glyphs, "goetsuese", occupancy_path, samples=args.samples)
    jcz_samples = sample_strings(jcz_glyphs, "jyutcitzi", occupancy_path, samples=args.samples)

    report = {
        "per_glyph": {"goetsuese": goetsu_report, "jyutcitzi": jcz_report},
        "random_8mers": {"goetsuese": goetsu_samples, "jyutcitzi": jcz_samples},
    }
    dest = out_dir / "glyph-classification-report.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("Per-glyph census (coverage, not independent accuracy)")
    for block in (goetsu_report, jcz_report):
        print(
            f"  {block['source']}: n={block['total']} "
            f"identifying={block['identifying_fraction']} "
            f"shared={block['shared_fraction']} "
            f"detected={block['detected']} "
            f"unexpected={block['unexpected_count']}"
        )
    print("Random 8-mers from each inventory")
    for block in (goetsu_samples, jcz_samples):
        print(
            f"  {block['source']}: labels={block['labels']} "
            f"ambiguous_fraction={block['ambiguous_fraction']}"
        )
    print(f"Wrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
