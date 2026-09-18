#!/usr/bin/env python3
"""Classify a small hand corpus of Goetsuese, Jyutcitzi, mixed, and none strings."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from goetsu_jcz_detect.detect import detect
from goetsu_jcz_detect.paths import data_dir, goetsuese_mapping_json, repo_root
from goetsu_jcz_detect.ranges import hex_cp

GOETSU_PHRASES = [
    ("taon nyie", "當年"),
    ("taon nyiq", "當日"),
    ("zie se nyie", "前歲年"),
    ("gheu khe le", "去起來"),
    ("zaon he", "上海"),
    ("wu ngiu", "吳語"),
    ("wo yoq", "吳越"),
    ("yoq zhiq ku", "越絕歌"),
]


def transliterate_goetsuese(phrase: str, romanization: dict) -> str:
    chars: list[str] = []
    for token in phrase.split():
        entry = romanization.get(token)
        if not entry or not entry.get("char"):
            raise KeyError(f"no Goetsuese mapping for {token!r}")
        chars.append(entry["char"])
    return "".join(chars)


def extract_jyutcitzi_examples(ts_path: Path) -> list[str]:
    text = ts_path.read_text(encoding="utf-8")
    return re.findall(r'jyutcitzi:\s*"([^"]+)"', text)


def build_corpus(occupancy_path: Path) -> list[dict]:
    mapping = json.loads(goetsuese_mapping_json().read_text(encoding="utf-8"))
    romanization = mapping["romanization"]
    items: list[dict] = []

    for phrase, gloss in GOETSU_PHRASES:
        text = transliterate_goetsuese(phrase, romanization)
        items.append(
            {
                "id": f"goetsu-{phrase.replace(' ', '-')}",
                "hoped": "goetsuese",
                "expected_ok": ["goetsuese"],
                "text": text,
                "note": f"{phrase} = {gloss}",
            }
        )

    ts_path = (
        repo_root().parent
        / "goetsuese-master-app-monorepo"
        / "frontend"
        / "lib"
        / "natural-jyutping"
        / "examples.ts"
    )
    for i, text in enumerate(extract_jyutcitzi_examples(ts_path), start=1):
        if not text.strip():
            continue
        items.append(
            {
                "id": f"jcz-example-{i}",
                "hoped": "jyutcitzi",
                "expected_ok": ["jyutcitzi"],
                "text": text,
                "note": "copied from natural-jyutping/examples.ts jyutcitzi field",
            }
        )

    items.append(
        {
            "id": "none-hanzi",
            "hoped": "none",
            "expected_ok": ["none"],
            "text": "香港粵語吳越",
            "note": "hanzi only",
        }
    )
    items.append(
        {
            "id": "none-latin",
            "hoped": "none",
            "expected_ok": ["none"],
            "text": "taon nyie gi4 gat4",
            "note": "romanization only",
        }
    )

    sets = json.loads(occupancy_path.read_text(encoding="utf-8"))
    goetsu_only = sets["goetsu_only"]
    jcz_only = sets["jcz_only"]
    both = sets["both_ink"]
    if goetsu_only and jcz_only:
        mixed = chr(goetsu_only[0]) + chr(jcz_only[0])
        items.append(
            {
                "id": "mixed-exclusive",
                "hoped": "mixed",
                "expected_ok": ["mixed"],
                "text": mixed,
                "note": f"{hex_cp(goetsu_only[0])} + {hex_cp(jcz_only[0])}",
            }
        )
    if both:
        items.append(
            {
                "id": "ambiguous-shared-one",
                "hoped": "ambiguous",
                "expected_ok": ["ambiguous"],
                "text": chr(both[0]),
                "note": f"single shared-ink {hex_cp(both[0])}",
            }
        )
    if both and jcz_only:
        items.append(
            {
                "id": "overlap-plus-jcz-sure",
                "hoped": "jyutcitzi",
                "expected_ok": ["jyutcitzi"],
                "text": chr(both[0]) + chr(jcz_only[0]),
                "note": f"overlap {hex_cp(both[0])} + jcz-sure {hex_cp(jcz_only[0])}",
            }
        )
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args()
    out_dir = args.data_dir or data_dir()
    occupancy_path = out_dir / "occupancy_sets.json"

    items = build_corpus(occupancy_path)
    corpus_path = out_dir / "corpus.json"
    corpus_path.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    results = []
    mismatches = 0
    for item in items:
        got = detect(item["text"], occupancy_path=occupancy_path)
        allowed = item["expected_ok"]
        ok = got.label in allowed
        if not ok:
            mismatches += 1
        results.append(
            {
                "id": item["id"],
                "hoped": item["hoped"],
                "expected_ok": allowed,
                "got": got.label,
                "ok": ok,
                "confidence": got.confidence,
                "pua_count": got.pua_count,
                "buckets": got.buckets,
                "goetsu_exclusive": list(got.goetsu_exclusive),
                "jcz_exclusive": list(got.jcz_exclusive),
                "note": item.get("note"),
            }
        )
        mark = "OK" if ok else "FAIL"
        print(
            f"  [{mark}] {item['id']}: hoped={item['hoped']} got={got.label} "
            f"pua={got.pua_count} buckets={got.buckets}"
        )

    report = {
        "total": len(results),
        "mismatches": mismatches,
        "results": results,
    }
    dest = out_dir / "corpus-results.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(results) - mismatches}/{len(results)} matched expected labels")
    print(f"Wrote {corpus_path}")
    print(f"Wrote {dest}")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
