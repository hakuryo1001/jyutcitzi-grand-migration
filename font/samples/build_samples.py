#!/usr/bin/env python3
"""Regenerate example corpora under examples/ and demo-data.json for the explorer."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable, to_ids, to_johab, classify_family
from jczspec.families import template_for
from jczspec.inventory import (
    CONS_LETTERS,
    FINALS,
    INITIAL_MODE,
    TONE_ATOMS,
    TONES_HORIZONTAL,
    UNARY_MARK,
    V_FINALS,
    CONSONANT_ATOMS,
    FINAL_ATOMS,
)
from jczspec.johab import letter_cp, JCZ_JOINER, JCZ_JOINER_ZWJ

# Curated strip for examples/ paste files (not the explorer grid).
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

FACE_URLS = {
    "source-han-sans-regular": (
        "Jyutcitzi Johab Sans",
        "JCZJohabSans",
        "../dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf",
    ),
    "source-han-serif-regular": (
        "Jyutcitzi Johab Serif",
        "JCZJohabSerif",
        "../dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf",
    ),
    "pmingliu": (
        "Jyutcitzi Johab PMingLiU",
        "JCZJohabPMing",
        "../dist/pmingliu/JyutcitziJohabPmingliu-Regular.ttf",
    ),
}


def _roman_for_consonant(atom: str) -> str:
    for rom, ch in CONS_LETTERS.items():
        if ch == atom:
            return rom
    if atom == "五":
        return "m*"
    return "?"


def _romans_for_final(atom: str) -> list[str]:
    return [rom for rom, ch in FINALS.items() if ch == atom]


def inventory_payload() -> dict:
    consonants = []
    for atom in CONSONANT_ATOMS:
        consonants.append({
            "atom": atom,
            "roman": _roman_for_consonant(atom),
            "role": "C",
            "cp": letter_cp(atom),
            "mode": INITIAL_MODE.get(atom, "lr"),
            "char": chr(letter_cp(atom)),
        })
    finals_v = []
    finals_vc = []
    seen = set()
    for rom, atom in FINALS.items():
        if atom in seen:
            # keep first roman as primary; still list alts
            continue
        seen.add(atom)
        roms = _romans_for_final(atom)
        primary = roms[0]
        kind = "V" if primary in V_FINALS else "VC"
        row = {
            "atom": atom,
            "roman": primary,
            "romans": roms,
            "role": "F",
            "kind": kind,
            "cp": letter_cp(atom),
            "char": chr(letter_cp(atom)),
        }
        if kind == "V":
            finals_v.append(row)
        else:
            finals_vc.append(row)
    # catch any FINAL_ATOMS missed
    for atom in FINAL_ATOMS:
        if atom in seen:
            continue
        row = {
            "atom": atom,
            "roman": "?",
            "romans": [],
            "role": "F",
            "kind": "V",
            "cp": letter_cp(atom),
            "char": chr(letter_cp(atom)),
        }
        finals_v.append(row)
    tones = []
    for digit, atom in TONES_HORIZONTAL.items():
        tones.append({
            "digit": digit,
            "atom": atom,
            "roman": digit,
            "role": "T",
            "cp": ord(atom),
            "char": atom,
        })
    extra_labels = {"\u0302": "^", "\u030c": "ˇ"}
    for atom in TONE_ATOMS:
        if atom in extra_labels:
            tones.append({
                "digit": extra_labels[atom],
                "atom": atom,
                "roman": extra_labels[atom],
                "role": "T",
                "cp": ord(atom),
                "char": atom,
            })
    return {
        "joiner": JCZ_JOINER,
        "unary_mark": {
            "atom": UNARY_MARK,
            "roman": "U",
            "role": "U",
            "cp": letter_cp(UNARY_MARK),
            "char": chr(letter_cp(UNARY_MARK)),
        },
        "tones": tones,
        "consonants": consonants,
        "finals_v": finals_v,
        "finals_vc": finals_vc,
    }


def curated_entries() -> list[dict]:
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
    rows = curated_entries()
    # Imported here: lab_inventory imports inventory_payload from this module.
    from lab.inventory_api import lab_inventory

    inv = lab_inventory()
    samples = Path(__file__).parent
    examples = REPO / "examples"
    examples.mkdir(parents=True, exist_ok=True)

    (examples / "johab-paste.txt").write_text(
        "\n".join(r["johab"] for r in rows) + "\n", encoding="utf-8"
    )

    lines = ["# Jyutcitzi johab samples (curated strip)\n"]
    for r in rows:
        lines.append(
            f"# {r['roman']}\tfamily={r['family']}\ttemplate={r['template']}\tids={r['ids']}\n"
            f"{r['johab']}\n"
        )
    (examples / "johab.txt").write_text("\n".join(lines), encoding="utf-8")

    hdr = "roman\tletters\tfamily\ttemplate\tids\tjohab\tcodepoints\twrap\n"
    body = "".join(
        f"{r['roman']}\t{r['letters']}\t{r['family']}\t{r['template']}\t{r['ids']}\t"
        f"{r['johab']}\t{r['codepoints']}\t{r['wrap'] or ''}\n"
        for r in rows
    )
    (examples / "johab.tsv").write_text(hdr + body, encoding="utf-8")

    faces = []
    for bid, (label, css, url) in FACE_URLS.items():
        faces.append({
            "id": bid,
            "label": label,
            "family_css": css,
            "url": url,
        })

    by_fam: dict[str, list] = {}
    for r in rows:
        by_fam.setdefault(r["family"], []).append(r)

    demo = {
        "faces": faces,
        "inventory": inv,
        "cases": rows,
        "by_family": by_fam,
        "page_size": 200,
    }
    (samples / "demo-data.json").write_text(
        json.dumps(demo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    n_sem = sum(len(v) for v in (inv.get("semanophores_by_wrap") or {}).values())
    n_exp = sum(len(v) for v in (inv.get("experimental_by_wrap") or {}).values())
    print(
        f"curated={len(rows)} consonants={len(inv['consonants'])} "
        f"finals_v={len(inv['finals_v'])} finals_vc={len(inv['finals_vc'])} "
        f"wraps={len(inv.get('wraps') or [])} semanophores={n_sem} "
        f"experimental={n_exp} "
        f"-> examples/ + samples/demo-data.json"
    )


if __name__ == "__main__":
    main()
