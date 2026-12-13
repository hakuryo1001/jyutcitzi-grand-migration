#!/usr/bin/env python3
"""Glyph budget gate: measured numGlyphs per built face vs the 16-bit ceiling."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

RESERVE = 1500
CAP = 65535
DIST = PKG / "dist"

SHIPPING = (
    "source-han-sans-regular",
    "source-han-serif-regular",
    "pmingliu",
    "babelstone-han",
    "tw-kai",
)

# Enclosure wraps ship one inner box per thickness. A structure-keyed dict
# (from a later lab Save) restores the glyph blow-up.
COLLAPSED_INNER_WRAPS = (
    "s-cap",
    "s-top-left-cover",
    "s-top-right-cover",
    "s-bottom-left-support",
)


def _count_radicals(all_json: Path) -> dict:
    data = json.loads(all_json.read_text(encoding="utf-8"))
    memberships = 0
    unique: set[str] = set()
    for groups in data.get("classified", {}).values():
        for radicals in groups.values():
            if isinstance(radicals, dict):
                for lst in radicals.values():
                    for r in lst or []:
                        if isinstance(r, str) and r.strip() and len(r.strip()) == 1:
                            memberships += 1
                            unique.add(r.strip())
            elif isinstance(radicals, list):
                for r in radicals:
                    if isinstance(r, str) and r.strip() and len(r.strip()) == 1:
                        memberships += 1
                        unique.add(r.strip())
    return {
        "memberships": memberships,
        "unique_radicals": len(unique),
        "radical_outlines": memberships + len(unique),
    }


def _face_ttf(base: str) -> Path | None:
    d = DIST / base
    if not d.is_dir():
        return None
    hits = sorted(p for p in d.glob("JyutcitziJohab*.ttf") if "Slice" not in p.name)
    return hits[0] if hits else None


def _measure_face(path: Path) -> dict:
    from fontTools.ttLib import TTFont

    tt = TTFont(str(path))
    n = int(tt["maxp"].numGlyphs)
    names = tt.getGlyphOrder()
    kinds: Counter[str] = Counter()
    for name in names:
        if name.startswith("jcz.seat."):
            kinds["seats"] += 1
        elif name.startswith("jcz.pre."):
            kinds["dual_cache"] += 1
        elif name.startswith("jcz.v."):
            kinds["variants"] += 1
        elif name.startswith("jcz.s.") or name.startswith("jcz.sem."):
            kinds["semanophores"] += 1
        elif name.startswith("jcz.L."):
            kinds["linear"] += 1
        elif name.startswith("hz."):
            kinds["hanzi"] += 1
        else:
            kinds["other"] += 1
    return {
        "path": str(path.relative_to(REPO)),
        "numGlyphs": n,
        "kinds": dict(kinds),
        "headroom": CAP - RESERVE - n,
        "pass": n + RESERVE <= CAP,
    }


def _structure_keyed_inners(base: str) -> list[str]:
    """Warn if a collapsed enclosure wrap regained per-structure inner boxes."""
    from build.geometry_docs import load_designed_doc

    hits: list[str] = []
    try:
        slots = (load_designed_doc(base).get("layout") or {}).get("slots") or {}
    except Exception:
        return hits
    for wrap in COLLAPSED_INNER_WRAPS:
        inners = (slots.get(wrap) or {}).get("inners") or {}
        if not isinstance(inners, dict):
            continue
        for th, val in inners.items():
            if isinstance(val, dict) and any(
                k for k in val if k not in ("*",) and isinstance(val[k], (list, tuple))
            ):
                keys = sorted(k for k in val if k != "*")
                hits.append(f"{wrap}/{th}: {', '.join(keys)}")
    return hits


def _variant_table(base: str) -> list[dict]:
    """Per wrap/thickness glyph counts from the current inventory (no TTF)."""
    from build.gen_variants import variants_for_inventory
    from jczspec.semanophores import thickness_for

    sl_path = PKG / "engine" / "full.json"
    if not sl_path.exists():
        return []
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    missing: set[str] = set()
    for report in (DIST / base).glob("JyutcitziJohab*Regular.report.json"):
        try:
            missing.update(json.loads(report.read_text(encoding="utf-8")).get("missing") or [])
        except Exception:
            pass
    atom_ok = (lambda ch, miss=missing: ch not in miss) if missing else None
    glyphs = variants_for_inventory(sl, base=base, atom_ok=atom_ok)
    members: Counter[tuple[str, str | None]] = Counter()
    for s in sl.get("semanophores") or []:
        w = s.get("wrap")
        th = thickness_for(s.get("char") or "", w or "")
        members[(w, th)] += 1
    first: dict[tuple[str, str | None], set[str]] = {}
    seen: set[str] = set()
    for g in glyphs:
        if g.get("kind") not in ("variant", "sem_var"):
            continue
        name = g["name"]
        if name in seen:
            continue
        seen.add(name)
        key = (g.get("wrap") or "full", g.get("thickness"))
        first.setdefault(key, set()).add(name)
    rows = []
    for (w, th), names in sorted(first.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        rows.append({
            "wrap": w,
            "thickness": th,
            "glyphs": len(names),
            "radicals": members.get((w, th), 0),
        })
    return rows


def compute_budget() -> dict:
    rad = _count_radicals(REPO / "data" / "semanophores" / "all.json")
    faces = []
    all_pass = True
    for base in SHIPPING:
        ttf = _face_ttf(base)
        if ttf is None:
            faces.append({"base": base, "error": "ttf missing"})
            all_pass = False
            continue
        m = _measure_face(ttf)
        m["base"] = base
        m["variant_table"] = _variant_table(base)
        keyed = _structure_keyed_inners(base)
        if keyed:
            m["structure_keyed_inners"] = keyed
        faces.append(m)
        if not m["pass"]:
            all_pass = False
    return {
        "reserve": RESERVE,
        "cap": CAP,
        "radicals": rad,
        "faces": faces,
        "pass": all_pass,
    }


def main() -> int:
    b = compute_budget()
    out = DIST / "budget_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(b, indent=2) + "\n", encoding="utf-8")
    flag = "PASS" if b["pass"] else "FAIL"
    print("=== glyph budget (measured) ===")
    for face in b["faces"]:
        if face.get("error"):
            print(f"{face['base']}: {face['error']}")
            continue
        print(
            f"{face['base']}: numGlyphs={face['numGlyphs']} "
            f"headroom={face['headroom']} (+{RESERVE} reserve) {flag if face['pass'] else 'FAIL'}"
        )
        kinds = face.get("kinds") or {}
        print(
            f"  seats={kinds.get('seats', 0)} variants={kinds.get('variants', 0)} "
            f"sem={kinds.get('semanophores', 0)} cache={kinds.get('dual_cache', 0)} "
            f"hanzi={kinds.get('hanzi', 0)}"
        )
        for row in face.get("variant_table") or []:
            th = row["thickness"] or "—"
            print(
                f"  {row['wrap']:28s} {th:7s} glyphs={row['glyphs']:<5} "
                f"radicals={row['radicals']}"
            )
        for keyed in face.get("structure_keyed_inners") or []:
            print(f"  WARN structure-keyed inner (lab Save can restore glyph bloat): {keyed}")
    print(f"ceiling={CAP} reserve={RESERVE} {flag}")
    print("wrote", out)
    return 0 if b["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
