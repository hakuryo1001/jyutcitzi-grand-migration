#!/usr/bin/env python3
"""Regenerate example corpora under examples/ and demo-data.json for the HTML page."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_ids, to_johab, classify_family
from jczspec.families import template_for
from jczspec.johab import JCZ_JOINER

# Union of oracle FIXED, sample_shapes, E1 CALIB, roundtrip
ROMANS = [
    "aa", "aam", "aai", "ams", "as",
    "baa", "baai", "baam", "paa", "paai", "paas",
    "ei", "kis", "m", "maa", "mwui", "nei", "ng",
    "s", "sam", "sdaa", "sdwenfs", "sm", "zzz",
]

WRAP_DEMOS = [
    ("baa", "亻"),
    ("kis", "艹"),
    ("paa", "亻"),
]


def entries() -> list[dict]:
    out = []
    seen = set()
    for roman in ROMANS:
        try:
            parses = parse_syllable(roman, dual=True)
        except Exception:
            continue
        for i, p in enumerate(parses):
            key = (roman, p.onset, p.nucleus, p.coda, p.is_syllabic)
            if key in seen:
                continue
            seen.add(key)
            label = roman if i == 0 else f"{roman}/alt"
            johab = to_johab(p)
            out.append({
                "roman": label,
                "base_roman": roman,
                "family": classify_family(p),
                "template": template_for(p),
                "ids": to_ids(p),
                "letters": "".join(list(p.onset) + ([p.nucleus] if p.nucleus else []) + list(p.coda)),
                "johab": johab,
                "codepoints": " ".join(f"U+{ord(c):04X}" for c in johab),
                "wrap": None,
            })
    for roman, sem in WRAP_DEMOS:
        parses = parse_syllable(roman, dual=True)
        if not parses:
            continue
        p = parses[0]
        johab = to_johab(p, wrapped_semanophore=sem)
        out.append({
            "roman": f"{roman}+{sem}",
            "base_roman": roman,
            "family": "wrap",
            "template": template_for(p),
            "ids": to_ids(p),
            "letters": "".join(list(p.onset) + ([p.nucleus] if p.nucleus else []) + list(p.coda)),
            "johab": johab,
            "codepoints": " ".join(f"U+{ord(c):04X}" for c in johab),
            "wrap": sem,
        })
    return out


def main() -> None:
    rows = entries()
    samples = Path(__file__).parent
    examples = REPO / "examples"
    examples.mkdir(parents=True, exist_ok=True)

    # paste: one johab line each
    (examples / "johab-paste.txt").write_text(
        "\n".join(r["johab"] for r in rows) + "\n", encoding="utf-8"
    )

    # annotated
    lines = ["# Jyutcitzi johab samples (full phonetic)\n"]
    for r in rows:
        lines.append(
            f"# {r['roman']}\tfamily={r['family']}\ttemplate={r['template']}\tids={r['ids']}\n"
            f"{r['johab']}\n"
        )
    (examples / "johab.txt").write_text("\n".join(lines), encoding="utf-8")

    # tsv catalogue
    hdr = "roman\tletters\tfamily\ttemplate\tids\tjohab\tcodepoints\twrap\n"
    body = "".join(
        f"{r['roman']}\t{r['letters']}\t{r['family']}\t{r['template']}\t{r['ids']}\t"
        f"{r['johab']}\t{r['codepoints']}\t{r['wrap'] or ''}\n"
        for r in rows
    )
    (examples / "johab.tsv").write_text(hdr + body, encoding="utf-8")

    # demo-data.json stays next to index.html (rendition payload)
    by_fam: dict[str, list] = {}
    for r in rows:
        by_fam.setdefault(r["family"], []).append(r)
    demo = {
        "faces": [
            {
                "id": "sans",
                "label": "Source Han Sans",
                "family_css": "JCZJohabSans",
                "url": "../dist/source-han-sans-regular/JyutcitziJohab-Regular.ttf",
            },
            {
                "id": "serif",
                "label": "Source Han Serif",
                "family_css": "JCZJohabSerif",
                "url": "../dist/source-han-serif-regular/JyutcitziJohab-Regular.ttf",
            },
            {
                "id": "pmingliu",
                "label": "PMingLiU",
                "family_css": "JCZJohabPMing",
                "url": "../dist/pmingliu/JyutcitziJohab-Regular.ttf",
            },
        ],
        "cases": rows,
        "by_family": by_fam,
    }
    (samples / "demo-data.json").write_text(
        json.dumps(demo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"cases={len(rows)} -> examples/{{johab.txt,johab-paste.txt,johab.tsv}} "
        f"+ samples/demo-data.json"
    )


if __name__ == "__main__":
    main()
