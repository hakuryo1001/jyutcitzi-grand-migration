"""Classify text as Goetsuese vs Jyutcitzi from PUA occupancy.

Jyutcitzi-sure codepoints are:
- those inked in the old Jyutcitzi font and empty in Goetsusioji
  (band holes, U+E000–EFFF, U+F000–F020, U+F546–F8FF, SPUA-A)
- SPUA-B seats inked in the new JyutcitziSPUAB font (jcz_new)

Rules:
1. Any Jyutcitzi-sure PUA (old exclusive or SPUA-B) → jyutcitzi.
2. Goetsuese-only exclusive + Jyutcitzi-sure → mixed.
3. Overlap-only PUA (no Jyutcitzi-sure hits):
   - 1 PUA character → ambiguous (too short)
   - 2+ PUA characters → goetsuese, confidence 1 - 0.5^(n-1)
4. No PUA → none
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Iterable, Literal

from .ranges import hex_cp, is_pua, range_bucket

Label = Literal["goetsuese", "jyutcitzi", "mixed", "ambiguous", "none"]

# Overlap-only strings shorter than this stay ambiguous.
MIN_OVERLAP_PUA_FOR_GOETSU = 2


def overlap_goetsuese_confidence(pua_count: int) -> float:
    """Prior that overlap-only text is Goetsuese, rising with PUA length."""
    if pua_count < MIN_OVERLAP_PUA_FOR_GOETSU:
        return 0.0
    return round(1.0 - 0.5 ** (pua_count - 1), 4)


@dataclass(frozen=True)
class Detection:
    label: Label
    confidence: float
    pua_count: int
    goetsu_exclusive: tuple[str, ...] = ()
    jcz_exclusive: tuple[str, ...] = ()
    jcz_new: tuple[str, ...] = ()
    shared: tuple[str, ...] = ()
    unknown_pua: tuple[str, ...] = ()
    buckets: dict[str, int] = field(default_factory=dict)
    hint: str = ""

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "confidence": self.confidence,
            "pua_count": self.pua_count,
            "goetsu_exclusive": list(self.goetsu_exclusive),
            "jcz_exclusive": list(self.jcz_exclusive),
            "jcz_new": list(self.jcz_new),
            "shared": list(self.shared),
            "unknown_pua": list(self.unknown_pua),
            "buckets": self.buckets,
            "hint": self.hint,
        }


def extract_pua(text: str) -> list[int]:
    return [ord(ch) for ch in text if is_pua(ord(ch))]


def _sets_from_payload(
    payload: dict,
) -> tuple[frozenset[int], frozenset[int], frozenset[int], frozenset[int]]:
    return (
        frozenset(int(x) for x in payload.get("goetsu_only", [])),
        frozenset(int(x) for x in payload.get("jcz_only", [])),
        frozenset(int(x) for x in payload.get("both_ink", [])),
        frozenset(int(x) for x in payload.get("jcz_new", [])),
    )


@lru_cache(maxsize=4)
def load_occupancy_sets(
    path: str | Path | None = None,
) -> tuple[frozenset[int], frozenset[int], frozenset[int], frozenset[int]]:
    if path is not None:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        return _sets_from_payload(payload)
    packaged = resources.files("goetsu_jcz_detect").joinpath("data/occupancy_sets.json")
    if packaged.is_file():
        payload = json.loads(packaged.read_text(encoding="utf-8"))
        return _sets_from_payload(payload)
    fallback = Path(__file__).resolve().parents[2] / "data" / "occupancy_sets.json"
    if fallback.is_file():
        payload = json.loads(fallback.read_text(encoding="utf-8"))
        return _sets_from_payload(payload)
    raise FileNotFoundError(
        "occupancy_sets.json not found; run scripts/compare_occupancy.py first"
    )


def detect(
    text: str,
    *,
    occupancy_path: str | Path | None = None,
    max_evidence: int = 32,
) -> Detection:
    goetsu_only, jcz_only, both_ink, jcz_new = load_occupancy_sets(occupancy_path)
    pua = extract_pua(text)
    if not pua:
        return Detection(
            label="none",
            confidence=1.0,
            pua_count=0,
            hint="no PUA codepoints",
        )

    goetsu_hits = [cp for cp in pua if cp in goetsu_only]
    jcz_hits = [cp for cp in pua if cp in jcz_only]
    shared_hits = [cp for cp in pua if cp in both_ink]
    jcz_new_hits = [cp for cp in pua if cp in jcz_new]
    known = goetsu_only | jcz_only | both_ink | jcz_new
    unknown = [cp for cp in pua if cp not in known]

    n = len(pua)
    has_g = bool(goetsu_hits)
    has_j_old = bool(jcz_hits)
    has_j_new = bool(jcz_new_hits)
    has_j = has_j_old or has_j_new

    if has_j and has_g:
        label: Label = "mixed"
        confidence = 1.0
        hint = "Jyutcitzi-sure PUA and Goetsuese-only PUA in the same string"
    elif has_j_new and shared_hits and not has_j_old and not has_g:
        label = "mixed"
        confidence = 1.0
        hint = "Goetsuese overlap-band PUA and new Jyutcitzi SPUA-B in the same string"
    elif has_j:
        label = "jyutcitzi"
        confidence = 1.0
        if has_j_new and not has_j_old:
            hint = "new Jyutcitzi SPUA-B PUA (U+100000+)"
        elif has_j_new and has_j_old:
            hint = "old Jyutcitzi-sure PUA and new SPUA-B PUA"
        else:
            hint = (
                "old Jyutcitzi-sure PUA (band holes, U+E000–EFFF, U+F000–F020, "
                "U+F546–F8FF, or SPUA-A)"
            )
    elif has_g:
        label = "goetsuese"
        confidence = 1.0
        hint = "Goetsuese-only PUA"
    elif shared_hits:
        # Overlap-only: length heuristic (no SPUA-B / old-sure markers).
        if n < MIN_OVERLAP_PUA_FOR_GOETSU:
            label = "ambiguous"
            confidence = 0.0
            hint = (
                "single overlap-band PUA; too short to call Goetsuese "
                "(old Jyutcitzi can use the same slots)"
            )
        else:
            label = "goetsuese"
            confidence = overlap_goetsuese_confidence(n)
            hint = (
                f"no Jyutcitzi-sure PUA in {n} overlap glyphs; "
                "treated as Goetsuese with length-based confidence"
            )
    else:
        label = "none"
        confidence = 0.0
        hint = "PUA present but not inked in any scanned font"

    buckets: dict[str, int] = {}
    for cp in pua:
        bucket = range_bucket(cp)
        buckets[bucket] = buckets.get(bucket, 0) + 1

    return Detection(
        label=label,
        confidence=round(confidence, 4),
        pua_count=n,
        goetsu_exclusive=_hex_sample(goetsu_hits, max_evidence),
        jcz_exclusive=_hex_sample(jcz_hits, max_evidence),
        jcz_new=_hex_sample(jcz_new_hits, max_evidence),
        shared=_hex_sample(shared_hits, max_evidence),
        unknown_pua=_hex_sample(unknown, max_evidence),
        buckets=dict(sorted(buckets.items())),
        hint=hint,
    )


def _hex_sample(cps: Iterable[int], limit: int) -> tuple[str, ...]:
    seen: list[str] = []
    for cp in cps:
        key = hex_cp(cp)
        if key not in seen:
            seen.append(key)
        if len(seen) >= limit:
            break
    return tuple(seen)
