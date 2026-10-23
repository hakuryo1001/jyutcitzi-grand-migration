"""Count glyphs the same way the shipping build does (variants_for_inventory)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from build.gen_variants import (
    CLASS_INNER,
    CLASS_INNER_STRUCTURE,
    THICKNESSES,
    resolve_class_inner,
    structure_id_for,
    variants_for_inventory,
)

PKG = Path(__file__).resolve().parents[1]
FULL = PKG / "engine" / "full.json"
CAP = 65535
RESERVE = 1500
# variants_for_inventory omits seats and classical dual caches; add them for headroom.
SEAT_AND_CACHE = 9102 + 1140
NEAR_UNITS = 20.0

_CACHE: dict[str, dict] = {}
_SL: dict | None = None


def _inventory() -> dict:
    global _SL
    if _SL is None:
        _SL = json.loads(FULL.read_text(encoding="utf-8"))
    return _SL


def _logical_region(name: str) -> tuple[str, str | None, str] | None:
    parts = name.split(".")
    if len(parts) < 6 or parts[0] != "jcz" or parts[1] != "v":
        return None
    template, slot, wkey = parts[3], parts[4], parts[5]
    th: str | None = None
    wrap_key = wkey
    for t in THICKNESSES:
        suffix = f"_{t}"
        if wkey.endswith(suffix):
            th = t
            wrap_key = wkey[: -len(suffix)]
            break
    wrap = wrap_key.replace("_", "-")
    return wrap, th, structure_id_for(template, slot)


def count_inventory(
    *,
    base: str | None,
    layout: dict | None = None,
    rules: dict | None = None,
) -> dict:
    sl = _inventory()
    glyphs = variants_for_inventory(sl, base=base, layout=layout, rules=rules)
    name_map: dict[str, str] = {}
    physical = 0
    for g in glyphs:
        if g.get("kind") == "meta":
            name_map = dict(g.get("name_map") or {})
            continue
        physical += 1
    phys_regions: dict[str, set[tuple[str, str | None, str]]] = defaultdict(set)
    for logical, phys in name_map.items():
        parsed = _logical_region(logical)
        if parsed:
            phys_regions[phys].add(parsed)
    exclusive: dict[str, int] = defaultdict(int)
    for _phys, regs in phys_regions.items():
        if len(regs) == 1:
            wrap, th, structure = next(iter(regs))
            exclusive[f"{wrap}|{th or ''}|{structure}"] += 1
    return {
        "glyphs": physical,
        "exclusive": dict(exclusive),
        "name_map": name_map,
    }


def _effective_box(wrap: str, thickness: str | None, structure: str | None):
    return tuple(resolve_class_inner(wrap, thickness, structure))


def _units_apart(a, b) -> float:
    return max(abs(float(a[i]) - float(b[i])) for i in range(4)) * 1000.0


def nearby_regions(
    wrap: str,
    thickness: str | None,
    structure: str | None,
    *,
    wraps: list[str],
    units: float = NEAR_UNITS,
) -> list[dict]:
    target = _effective_box(wrap, thickness, structure)
    same_wrap: list[dict] = []
    other: list[dict] = []
    seen: set[tuple] = set()
    candidates: list[tuple[str, str | None, str | None]] = []
    for w in wraps:
        ths: list[str | None] = [None]
        if any((w, t) in CLASS_INNER or (w, t, "*") in CLASS_INNER_STRUCTURE for t in THICKNESSES):
            ths = list(THICKNESSES)
        structures = {structure or "*"}
        for (_ww, _tt, st) in CLASS_INNER_STRUCTURE:
            if _ww == w:
                structures.add(st)
        for th in ths:
            for st in structures:
                candidates.append((w, th, st if st != "*" else None))
    for w, th, st in candidates:
        key = (w, th, st)
        if key in seen or (w == wrap and th == thickness and st == structure):
            continue
        seen.add(key)
        box = _effective_box(w, th, st)
        d = _units_apart(target, box)
        if d > units:
            continue
        row = {
            "wrap": w,
            "thickness": th,
            "structure": st,
            "key": (
                f"layout.slots.{w}.inners.{th}.{st}"
                if th and st
                else f"layout.slots.{w}.inners.{th}"
                if th
                else f"layout.slots.{w}.inner"
            ),
            "box": list(box),
            "max_units": round(d, 2),
        }
        (same_wrap if w == wrap else other).append(row)
    same_wrap.sort(key=lambda r: (r["max_units"], str(r["thickness"]), str(r["structure"])))
    other.sort(key=lambda r: (r["max_units"], r["wrap"]))
    return same_wrap + other


def budget_payload(
    *,
    base: str,
    scratch_layout: dict,
    scratch_rules: dict,
    repo_layout: dict | None,
    repo_rules: dict | None,
    etag: str,
    selected: dict | None = None,
    wraps: list[str] | None = None,
) -> dict:
    cache_key = f"{base}:{etag}"
    cached = _CACHE.get(cache_key)
    if cached is None:
        scratch = count_inventory(base=base, layout=scratch_layout, rules=scratch_rules)
        repo = count_inventory(base=base, layout=repo_layout, rules=repo_rules)
        scratch_total = scratch["glyphs"] + SEAT_AND_CACHE
        repo_total = repo["glyphs"] + SEAT_AND_CACHE
        cached = {
            "scratch_glyphs": scratch_total,
            "repo_glyphs": repo_total,
            "delta": scratch_total - repo_total,
            "headroom": CAP - RESERVE - scratch_total,
            "reserve": RESERVE,
            "cap": CAP,
            "exclusive": scratch["exclusive"],
            "etag": etag,
            "_scratch_layout": scratch_layout,
            "_scratch_rules": scratch_rules,
        }
        _CACHE.clear()
        _CACHE[cache_key] = cached
    out = {
        k: v
        for k, v in cached.items()
        if not k.startswith("_")
    }
    out["ok"] = True
    if selected:
        wrap = selected.get("wrap")
        th = selected.get("thickness")
        structure = selected.get("structure")
        if wrap:
            own = 0
            for k, n in cached["exclusive"].items():
                w, t, st = k.split("|", 2)
                if w != wrap:
                    continue
                if th and t != th:
                    continue
                if structure and st != structure:
                    continue
                own += n
            out["region"] = {
                "wrap": wrap,
                "thickness": th,
                "structure": structure,
                "own_glyphs": own,
            }
            # Reload scratch so CLASS_INNER matches the edit, not the repo pass.
            count_inventory(
                base=base,
                layout=cached.get("_scratch_layout") or scratch_layout,
                rules=cached.get("_scratch_rules") or scratch_rules,
            )
            sl = _inventory()
            wrap_list = wraps or list(sl.get("wrap_classes") or [])
            out["nearby"] = nearby_regions(wrap, th, structure, wraps=wrap_list)
    return out
