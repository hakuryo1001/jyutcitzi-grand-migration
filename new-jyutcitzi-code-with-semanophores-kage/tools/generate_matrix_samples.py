#!/usr/bin/env python3
"""Compose the 350 matrix-covering sample SVGs listed in all.txt via KAGE."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from kage.db import BuhinDB, letter_name  # noqa: E402
from kage.recipe import recipe_phonetic  # noqa: E402
from kage.render import render_batch  # noqa: E402
from syllable import parse_all  # noqa: E402
from syllable.encode import to_ids  # noqa: E402

ALL_TXT = PKG / "all.txt"
SYL_OUT = PKG / "glyphs" / "kage"
SYL_COMPAT = PKG / "glyphs" / "syllables"


def safe_filename(glyph_id: str) -> str:
    return (
        glyph_id.replace("/", "_")
        .replace("\\", "_")
        .replace(" ", "_")
        .replace("`", "_tick")
        .replace("'", "_sq")
        .replace('"', "_dq")
    )


def read_all_txt(path: Path = ALL_TXT) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            raise ValueError(f"bad all.txt row (need 4 TSV fields): {raw!r}")
        rows.append(
            {
                "roman": parts[0],
                "letters": parts[1],
                "shape": parts[2],
                "family": parts[3],
            }
        )
    return rows


def seat_id(letters: str, family: str) -> str:
    if family.startswith("unary"):
        return f"{letters}`"
    return letters


def pick_parse(roman: str, letters: str):
    parses = parse_all(roman)
    for p in parses:
        if p.letters == letters:
            return p
    raise ValueError(f"no parse for {roman!r} matching letters={letters!r}")


def atom_path(char: str) -> Path:
    """Compat shim for gallery imports — KAGE atoms live under glyphs/kage-atoms."""
    return PKG / "glyphs" / "kage-atoms" / f"{char}.svg"


def main() -> None:
    db = BuhinDB()
    if letter_name("比") not in db:
        print("run tools/build_kage_db.py first", file=sys.stderr)
        sys.exit(1)
    SYL_OUT.mkdir(parents=True, exist_ok=True)
    SYL_COMPAT.mkdir(parents=True, exist_ok=True)

    jobs = []
    for row in read_all_txt():
        parse = pick_parse(row["roman"], row["letters"])
        ids = to_ids(parse)
        seat = seat_id(row["letters"], row["family"])
        try:
            name = recipe_phonetic(parse, db)
        except (KeyError, ValueError) as e:
            print(f"WARN {row['roman']} {row['letters']}: {e}")
            continue
        fn = safe_filename(seat) + ".svg"
        jobs.append({"name": name, "out": str(SYL_OUT / fn)})
        jobs.append({"name": name, "out": str(SYL_COMPAT / fn)})
        print(f"{row['roman']}\t{row['letters']}\t{ids}\t{name}")

    db.save_generated()
    by_out = {j["out"]: j for j in jobs}
    jobs = list(by_out.values())
    print(f"rendering {len(jobs)} matrix SVGs…")
    print(render_batch(db.as_dict(), jobs))


if __name__ == "__main__":
    main()
