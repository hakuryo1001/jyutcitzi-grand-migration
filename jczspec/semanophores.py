"""Validate and normalize data/semanophores/all.json."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Kangxi Radicals block U+2F00..U+2FDF — host fonts often lack cmap.
KANGXI_LO, KANGXI_HI = 0x2F00, 0x2FDF


def _suggest_nfkc(ch: str) -> str | None:
    n = unicodedata.normalize("NFKC", ch)
    return n if n != ch else None


def check_semanophores(
    path: Path | None = None,
    *,
    host_fonts: list[Path] | None = None,
) -> list[str]:
    """Return a list of problem strings (empty = ok). Does not rewrite the file."""
    path = path or (REPO / "data" / "semanophores" / "all.json")
    problems: list[str] = []
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        problems.append(f"JSON parse error at line {e.lineno} col {e.colno}: {e.msg}")
        return problems

    if "classified" not in data:
        problems.append("missing top-level 'classified'")
        return problems

    host_cmaps: list[set[int]] = []
    if host_fonts:
        try:
            from fontTools.ttLib import TTFont
        except ImportError:
            host_fonts = None
        if host_fonts:
            for fp in host_fonts:
                if fp.exists():
                    cmap = TTFont(str(fp)).getBestCmap() or {}
                    host_cmaps.append(set(cmap.keys()))

    for idc, groups in data["classified"].items():
        if not isinstance(groups, dict):
            problems.append(f"{idc}: expected object of slots")
            continue
        for slot, radicals in groups.items():
            if not isinstance(radicals, list):
                problems.append(f"{idc}/{slot}: expected array")
                continue
            seen: set[str] = set()
            for i, r in enumerate(radicals):
                if not isinstance(r, str) or not r.strip():
                    problems.append(f"{idc}/{slot}[{i}]: empty or non-string")
                    continue
                ch = r.strip()
                if len(ch) != 1:
                    problems.append(f"{idc}/{slot}[{i}]: not a single codepoint {ch!r}")
                    continue
                if ch in seen:
                    problems.append(f"{idc}/{slot}: in-slot duplicate {ch!r}")
                seen.add(ch)
                cp = ord(ch)
                if KANGXI_LO <= cp <= KANGXI_HI:
                    alt = _suggest_nfkc(ch)
                    problems.append(
                        f"{idc}/{slot}: Kangxi-block U+{cp:04X} {ch!r}"
                        + (f" → suggest {alt!r}" if alt else "")
                    )
                for ci, cmap in enumerate(host_cmaps or []):
                    if cp not in cmap:
                        problems.append(
                            f"{idc}/{slot}: U+{cp:04X} {ch!r} missing from host[{ci}]"
                        )

    unc = data.get("unclassified", [])
    if not isinstance(unc, list):
        problems.append("unclassified: expected array")
    return problems


def normalize_semanophores(path: Path | None = None) -> dict:
    """Parse (must succeed) and return a cleaned structure (dedupe in-slot, strip)."""
    path = path or (REPO / "data" / "semanophores" / "all.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict = {"classified": {}, "unclassified": []}
    for idc, groups in data.get("classified", {}).items():
        out["classified"][idc] = {}
        for slot, radicals in groups.items():
            seen: list[str] = []
            for r in radicals:
                if not isinstance(r, str):
                    continue
                ch = r.strip()
                if len(ch) == 1 and ch not in seen:
                    seen.append(ch)
            out["classified"][idc][slot] = seen
    for r in data.get("unclassified", []):
        if isinstance(r, str) and r.strip() and len(r.strip()) == 1:
            ch = r.strip()
            if ch not in out["unclassified"]:
                out["unclassified"].append(ch)
    return out
