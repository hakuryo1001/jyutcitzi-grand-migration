"""Derive a minimal compile_real manifest from sample roman lines."""

from __future__ import annotations

import json
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent

from jczspec import parse_syllable  # noqa: E402
from jczspec.families import template_for, classify_family  # noqa: E402
from jczspec.inventory import INITIAL_MODE, UNARY_MARK  # noqa: E402
from jczspec.johab import _phonetic_atoms  # noqa: E402
from jczspec.semanophores import default_slot_for  # noqa: E402
from lab.semanophore_compose import pair_allowed_lab  # noqa: E402

FULL = PKG / "engine" / "full.json"
DEFAULT_SAMPLES = [
    "baa",
    "baa1",
    "baa2",
    "zou2",
    "paa1",
    "kis1",
    "ei1",
    "sm4",
    "漢",
]


def parse_sample_token(tok: str) -> tuple[str | None, str | None, str | None]:
    """Return (roman, wrap_slot, radical) from tokens like `maa1+女` or `maa1+s-left:女`.

    Bare ``+radical`` resolves wrap from all.json classified (never invents s-left).
    Explicit wrap:radical that is not a classified pair returns wrap/sem as given;
    callers must check ``pair_allowed_lab`` before compiling.
    """
    tok = tok.strip()
    if not tok or tok in ("漢", "字", "漢字"):
        return None, None, None
    wrap = None
    sem = None
    roman = tok
    if "+" in tok:
        roman, rest = tok.split("+", 1)
        if ":" in rest:
            wrap, sem = rest.split(":", 1)
            wrap = wrap.strip() or None
            sem = sem.strip() or None
        else:
            sem = rest.strip() or None
            wrap = default_slot_for(sem) if sem else None
    return roman.strip() or None, wrap, sem


def build_slice_manifest(
    samples: list[str],
    *,
    base: str = "source-han-sans-regular",
    wrap_classes: list[str] | None = None,
    include_experimental: bool = False,
) -> dict:
    full = json.loads(FULL.read_text(encoding="utf-8"))
    bases = full.get("bases") or {}
    if base not in bases:
        raise ValueError(f"unknown base {base}")

    consonants: list[str] = []
    finals: list[str] = []
    templates: set[str] = {"U", "D-LR", "D-TB"}
    wraps: set[str] = {"full"}
    sems: dict[tuple[str, str], dict] = {}
    # Seed from full semanophore table for known radicals.
    full_sem = {(s["char"], s["wrap"]): s for s in full.get("semanophores") or []}

    for line in samples:
        for tok in re.split(r"\s+", line.strip()):
            roman, wrap, sem = parse_sample_token(tok)
            if not roman:
                continue
            try:
                parses = parse_syllable(roman, dual=True)
            except Exception:
                continue
            if not parses:
                continue
            p = parses[0]
            fam = classify_family(p)
            tmpl = template_for(p)
            if fam == "classical" and p.onset:
                tmpl = "D-TB" if INITIAL_MODE.get(p.onset[0], "lr") == "tb" else "D-LR"
            templates.add(tmpl)
            if fam == "cluster":
                templates.add("CC")
            if fam == "remaining-axis":
                templates.add("RA")
            if fam == "nucleus-coda":
                templates.add("NC")
            if fam == "co":
                templates.add("CO")
            atoms = _phonetic_atoms(p)
            for a in atoms:
                if a == UNARY_MARK:
                    continue
                # Heuristic: onset/coda consonants vs finals
                if a in (full.get("consonants") or []):
                    if a not in consonants:
                        consonants.append(a)
                elif a in (full.get("finals") or []):
                    if a not in finals:
                        finals.append(a)
                else:
                    # unknown — put in both lists sparingly
                    if a not in consonants:
                        consonants.append(a)
            if sem and not wrap:
                wrap = default_slot_for(sem)
            if wrap and sem:
                if not pair_allowed_lab(
                    sem, wrap, include_experimental=include_experimental
                ):
                    continue
                wraps.add(wrap)
                key = (sem, wrap)
                if key in full_sem:
                    sems[key] = full_sem[key]
                else:
                    sems[key] = {"char": sem, "cp": ord(sem), "wrap": wrap}

    if not consonants:
        consonants = ["比", "并"]
    if not finals:
        finals = ["乍", "介"]
    # Ensure at least one dual pair works
    for c in ("比", "并"):
        if c not in consonants:
            consonants.append(c)
    for f in ("乍", "介"):
        if f not in finals:
            finals.append(f)

    wc = wrap_classes or sorted(wraps)
    if "full" not in wc:
        wc = ["full"] + list(wc)

    # Always include a few default sems so wrap FEA has something
    if not sems:
        for s in (full.get("semanophores") or [])[:3]:
            sems[(s["char"], s["wrap"])] = s
            if s["wrap"] not in wc:
                wc.append(s["wrap"])

    return {
        "description": "lab scratch slice",
        "lab_slice": True,
        "skip_seats": True,
        "base": base,
        "consonants": consonants,
        "finals": finals,
        "unary_mark": full.get("unary_mark") or UNARY_MARK,
        "semanophores": list(sems.values()),
        "templates": sorted(templates),
        "wrap_classes": wc,
        "rules_level": "L0",
        "bases": {base: bases[base]},
        "letter_source": bases[base].get("letter_source"),
    }
