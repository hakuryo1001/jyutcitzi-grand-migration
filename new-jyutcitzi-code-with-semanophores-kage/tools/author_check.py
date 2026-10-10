#!/usr/bin/env python3
"""Report letter atoms missing from kage/buhin/letters.json; update LETTERS.md."""

from __future__ import annotations

import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from kage.db import BuhinDB, letter_name  # noqa: E402
from tools.build_kage_db import inventory_letters, PLACEHOLDER  # noqa: E402

LETTERS_MD = PKG / "kage" / "LETTERS.md"


def main() -> None:
    db = BuhinDB()
    glyphs = inventory_letters()
    rows = []
    missing = []
    stub = []
    for g in glyphs:
        name = letter_name(g)
        data = db.get(name)
        if data is None:
            status = "missing"
            missing.append(g)
        elif data == PLACEHOLDER:
            status = "placeholder"
            stub.append(g)
        else:
            status = "ok"
        rows.append((g, name, status))

    lines = [
        "# Letter atom checklist (`jcz-L-*`)",
        "",
        "Seeded from GlyphWiki via `tools/build_kage_db.py`. Review proportions in",
        "[kurgm/kage-editor](https://github.com/kurgm/kage-editor) for JCZ square use.",
        "",
        "| Glyph | Buhin | Status |",
        "| --- | --- | --- |",
    ]
    for g, name, status in rows:
        lines.append(f"| {g} | `{name}` | {status} |")
    lines.append("")
    lines.append(f"Total: {len(glyphs)} · ok: {len(glyphs) - len(missing) - len(stub)} · "
                 f"placeholder: {len(stub)} · missing: {len(missing)}")
    lines.append("")
    LETTERS_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {LETTERS_MD}")
    if missing:
        print(f"MISSING ({len(missing)}): {''.join(missing)}")
        sys.exit(1)
    if stub:
        print(f"PLACEHOLDER ({len(stub)}): {''.join(stub)}")
    else:
        print("all letter atoms present")


if __name__ == "__main__":
    main()
