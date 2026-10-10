#!/usr/bin/env python3
"""Generate JCZ syllable SVGs via KAGE (no Source Han affine compose)."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from kage.db import BuhinDB, letter_name  # noqa: E402
from kage.recipe import recipe_phonetic  # noqa: E402
from kage.render import render_batch  # noqa: E402
from syllable.inventory import CONS_LETTERS, FINALS, SYLLABIC_M, SYLLABIC_NG  # noqa: E402
from syllable.parse import SyllableParse  # noqa: E402

SYL_OUT = PKG / "glyphs" / "kage"
ATOMS_OUT = PKG / "glyphs" / "kage-atoms"
# Compat symlink target used by older gallery paths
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


def _parse(onset, nuc, coda=(), syllabic=False) -> SyllableParse:
    if isinstance(onset, str):
        onset = (onset,) if onset else ()
    if isinstance(coda, str):
        coda = (coda,) if coda else ()
    return SyllableParse(
        onset=tuple(onset),
        nucleus=nuc or "",
        coda=tuple(coda),
        tone="",
        is_syllabic=syllabic,
        kind="classical" if onset and nuc and not coda else "extended",
    )


def main() -> None:
    SYL_OUT.mkdir(parents=True, exist_ok=True)
    ATOMS_OUT.mkdir(parents=True, exist_ok=True)
    SYL_COMPAT.mkdir(parents=True, exist_ok=True)

    db = BuhinDB()
    if letter_name("比") not in db:
        print("letters.json empty — run: python3 tools/build_kage_db.py", file=sys.stderr)
        sys.exit(1)

    jobs: list[dict[str, str]] = []

    glyphs = set(CONS_LETTERS.values()) | set(FINALS.values()) | {
        SYLLABIC_M,
        SYLLABIC_NG,
        "⺍",
    }
    for g in sorted(glyphs, key=ord):
        name = letter_name(g)
        if name in db:
            jobs.append({"name": name, "out": str(ATOMS_OUT / f"{g}.svg")})

    initials = list(dict.fromkeys(CONS_LETTERS.values()))
    finals = list(FINALS.values())

    for g in initials + finals + [SYLLABIC_M, SYLLABIC_NG]:
        p = _parse([], g, syllabic=(g in (SYLLABIC_M, SYLLABIC_NG) and False))
        # bare / syllabic both get unary recipe when no onset
        if g in (SYLLABIC_M, SYLLABIC_NG):
            p = SyllableParse(
                onset=(), nucleus=g, coda=(), tone="", is_syllabic=True, kind="syllabic"
            )
        try:
            pname = recipe_phonetic(p, db)
        except (KeyError, ValueError) as e:
            print(f"WARN unary {g}: {e}")
            continue
        fn = safe_filename(g + "`") + ".svg"
        jobs.append({"name": pname, "out": str(SYL_OUT / fn)})
        jobs.append({"name": pname, "out": str(SYL_COMPAT / fn)})

    for ini in initials:
        for fin in finals:
            try:
                pname = recipe_phonetic(_parse([ini], fin), db)
            except (KeyError, ValueError) as e:
                print(f"WARN classical {ini}{fin}: {e}")
                continue
            fn = safe_filename(ini + fin) + ".svg"
            jobs.append({"name": pname, "out": str(SYL_OUT / fn)})
            jobs.append({"name": pname, "out": str(SYL_COMPAT / fn)})

    for fin in finals:
        for c in initials:
            try:
                pname = recipe_phonetic(_parse([], fin, [c]), db)
            except (KeyError, ValueError) as e:
                print(f"WARN vc {fin}{c}: {e}")
                continue
            fn = safe_filename(fin + c) + ".svg"
            jobs.append({"name": pname, "out": str(SYL_OUT / fn)})
            jobs.append({"name": pname, "out": str(SYL_COMPAT / fn)})

    examples = [
        _parse(["厶", "大", "禾"], "円", ["夫", "厶"]),
        _parse(["厶", "大", "禾"], "旡", ["乃", "夫", "厶"]),
        _parse(["厶", "大", "禾"], "乍", ["臼", "厶"]),
        _parse(["厶", "大", "禾"], "仄", ["厶"]),
        _parse(["厶", "大", "禾"], "百", ["厶"]),
        _parse(["厶", "臼"], "頁", []),
        _parse(["厶", "天"], "乍", []),
        _parse(["厶", "亾", "禾"], "生", []),
        _parse(["五", "禾"], "乍", []),
        _parse(["止", "止", "止"], "乍", []),
        _parse(["臼"], "子", ["厶"]),
        _parse(["并"], "乍", ["厶"]),
        _parse(["比"], "彡", ["厶"]),
        _parse(["臼"], "子", ["厶", "天"]),
        _parse(["厶", "天"], ""),
        _parse(["夫", "力"], ""),
        _parse(["厶", "五"], ""),
        _parse(["厶", "大", "禾"], ""),
        _parse(["厶", "五", "禾"], ""),
    ]
    for p in examples:
        try:
            pname = recipe_phonetic(p, db)
        except (KeyError, ValueError) as e:
            print(f"WARN extended {p.letters}: {e}")
            continue
        fn = safe_filename(p.letters) + ".svg"
        jobs.append({"name": pname, "out": str(SYL_OUT / fn)})
        jobs.append({"name": pname, "out": str(SYL_COMPAT / fn)})

    db.save_generated()
    # Deduplicate by out path (last wins)
    by_out = {j["out"]: j for j in jobs}
    jobs = list(by_out.values())
    print(f"rendering {len(jobs)} SVGs…")
    summary = render_batch(db.as_dict(), jobs)
    print(summary)
    print(f"SVGs → {SYL_OUT} (+ compat {SYL_COMPAT})")
    print(f"generated → {PKG / 'kage/buhin/generated.json'}")


if __name__ == "__main__":
    main()
