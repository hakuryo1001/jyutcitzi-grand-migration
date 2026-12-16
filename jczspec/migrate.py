"""Rewrite legacy Jyutcitzi private-use text into the live commit.

Lookup is ``old_cp`` → ``glyph_id`` in ``data/legacy-pua/old-to-new.tsv``.
The ``new_cp`` column is the retired precomposed seat and is never emitted.
Code points outside the legacy ranges pass through, including modern johab.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .ids import to_ids
from .inventory import (
    CONSONANT_ATOMS,
    FINAL_ATOMS,
    LEGACY_TONE_ATOMS,
    SYLLABIC_M,
    SYLLABIC_NG,
    TONE_ATOMS,
    TONE_MN_FROM_LEGACY,
)
from .parse import SyllableParse
from .syllable_seat import to_johab_commit

_REPO = Path(__file__).resolve().parents[1]
_TSV = _REPO / "data" / "legacy-pua" / "old-to-new.tsv"
_CONFLICTS = _REPO / "data" / "legacy-pua" / "conflicts.json"

# BMP private use, and the SPUA-A span reserved for old documents.
# U+100000+ is Ext-B mirrors and seats now, and is not rewritten.
_LEGACY_SPANS = ((0xE000, 0xF8FF), (0xF0000, 0xF732A))

# Inventory aliases. Abandoned atoms (ㄖ, 圭, 亇, ㄦ, …) have no entry.
_ALIASES = {"爻": "乂", "𠄡": "五"}

_ATOMS = set(CONSONANT_ATOMS) | set(FINAL_ATOMS)
_FINALS = set(FINAL_ATOMS)
_CONS = set(CONSONANT_ATOMS)
_NON_BT_TONES = (set(LEGACY_TONE_ATOMS) - {"`"}) | set(TONE_ATOMS)


@dataclass(frozen=True)
class Unconverted:
    cp: int
    glyph_id: str | None
    reason: str


def _in_legacy(cp: int) -> bool:
    return any(lo <= cp <= hi for lo, hi in _LEGACY_SPANS)


def _tone_mn(ch: str) -> str:
    if ch in TONE_ATOMS:
        return ch
    return TONE_MN_FROM_LEGACY[ch]


def _is_unary_stem(stem: str) -> bool:
    if stem in ("m", "ng"):
        return True
    if len(stem) != 1:
        return False
    return _ALIASES.get(stem, stem) in _ATOMS


def _split(glyph_id: str) -> tuple[str, str, bool] | None:
    """Return (body, tone mark, unary).

    A backtick after a one-letter or syllabic stem is the unary marker from
    the glyph_id formula. A trailing backtick on a longer string is tone 3.
    """
    tone = ""
    body = glyph_id
    if body and body[-1] in _NON_BT_TONES:
        tone = body[-1]
        body = body[:-1]
    if body.endswith("`"):
        stem = body[:-1]
        if _is_unary_stem(stem):
            return stem, tone, True
        if tone:
            return None
        tone = "`"
        body = stem
        if body.endswith("`"):
            stem2 = body[:-1]
            if _is_unary_stem(stem2):
                return stem2, tone, True
            return None
    if "`" in body:
        return None
    return body, tone, False


def _tokenize(body: str) -> list[str] | None:
    out: list[str] = []
    for ch in body:
        atom = _ALIASES.get(ch, ch)
        if atom not in _ATOMS:
            return None
        out.append(atom)
    return out


def _parse_atoms(
    atoms: list[str], tone: str, *, syllabic: bool
) -> SyllableParse | None:
    if syllabic:
        if len(atoms) != 1 or atoms[0] not in (SYLLABIC_M, SYLLABIC_NG):
            return None
        return SyllableParse(
            onset=(),
            nucleus=atoms[0],
            coda=(),
            tone=tone,
            is_syllabic=True,
            kind="syllabic",
        )
    finals = [i for i, atom in enumerate(atoms) if atom in _FINALS]
    if len(finals) > 1:
        return None
    if len(finals) == 1:
        i = finals[0]
        onset = atoms[:i]
        nucleus = atoms[i]
        coda = atoms[i + 1 :]
    else:
        onset = list(atoms)
        nucleus = ""
        coda = []
    if any(atom not in _CONS for atom in onset) or any(atom not in _CONS for atom in coda):
        return None
    if len(onset) > 3 or len(coda) > 3:
        return None
    if not onset and not nucleus and not coda:
        return None
    if (
        len(onset) == 1
        and not nucleus
        and not coda
        and onset[0] in (SYLLABIC_M, SYLLABIC_NG)
    ):
        return SyllableParse(
            onset=(),
            nucleus=onset[0],
            coda=(),
            tone=tone,
            is_syllabic=True,
            kind="syllabic",
        )
    return SyllableParse(
        onset=tuple(onset),
        nucleus=nucleus,
        coda=tuple(coda),
        tone=tone,
        is_syllabic=False,
        kind="extended",
    )


def parse_glyph_id(glyph_id: str) -> SyllableParse | None:
    """Parse one legacy ``glyph_id`` into a modern syllable, or None."""
    split = _split(glyph_id)
    if split is None:
        return None
    body, tone_ch, unary = split
    tone = _tone_mn(tone_ch) if tone_ch else ""
    if unary and body in ("m", "ng"):
        letter = SYLLABIC_M if body == "m" else SYLLABIC_NG
        return _parse_atoms([letter], tone, syllabic=True)
    atoms = _tokenize(body)
    if atoms is None:
        return None
    return _parse_atoms(atoms, tone, syllabic=False)


def _reason_for(glyph_id: str) -> str:
    """Why a non-conflict glyph_id did not become a syllable."""
    split = _split(glyph_id)
    if split is None:
        return "unparsed"
    body, _tone, unary = split
    if unary and body in ("m", "ng"):
        return "unparsed"
    if _tokenize(body) is None:
        return "abandoned"
    return "unparsed"


@dataclass(frozen=True)
class _Row:
    glyph_ids: tuple[str, ...]

    @property
    def conflict(self) -> bool:
        return len(self.glyph_ids) != 1


@lru_cache(maxsize=1)
def load_legacy() -> dict[int, _Row]:
    by_cp: dict[int, list[str]] = {}
    for line in _TSV.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        old_s, _new_s, glyph_id = line.split("\t")
        cp = int(old_s, 16)
        names = by_cp.setdefault(cp, [])
        if glyph_id not in names:
            names.append(glyph_id)
    conflicts = json.loads(_CONFLICTS.read_text(encoding="utf-8"))
    for key, names in (conflicts.get("duplicate_codepoints") or {}).items():
        cp = int(key, 16)
        have = by_cp.setdefault(cp, [])
        for name in names:
            if name not in have:
                have.append(name)
    return {cp: _Row(tuple(names)) for cp, names in by_cp.items()}


def migrate(text: str, *, ids: bool = False) -> tuple[str, list[Unconverted]]:
    """Rewrite legacy code points, then joiner-plus-mirror wraps.

    ``ids`` emits IDS instead of the johab commit and skips the wrap upgrade.
    Unconverted characters stay in the text and are listed, in order, in the
    second return value. Modern text that is not a joiner wrap is unchanged.
    """
    table = load_legacy()
    out: list[str] = []
    report: list[Unconverted] = []
    for ch in text:
        cp = ord(ch)
        if not _in_legacy(cp):
            out.append(ch)
            continue
        row = table.get(cp)
        if row is None:
            out.append(ch)
            report.append(Unconverted(cp, None, "unknown"))
            continue
        if row.conflict:
            out.append(ch)
            report.append(Unconverted(cp, row.glyph_ids[0], "conflict"))
            continue
        glyph_id = row.glyph_ids[0]
        parsed = parse_glyph_id(glyph_id)
        if parsed is None:
            out.append(ch)
            report.append(Unconverted(cp, glyph_id, _reason_for(glyph_id)))
            continue
        out.append(to_ids(parsed) if ids else to_johab_commit(parsed))
    rewritten = "".join(out)
    if ids:
        return rewritten, report
    from .selectors import upgrade_wraps

    upgraded, _stats = upgrade_wraps(rewritten)
    return upgraded, report


def format_report(items: list[Unconverted]) -> str:
    if not items:
        return ""
    lines = [
        f"U+{item.cp:04X}\t{item.glyph_id or ''}\t{item.reason}" for item in items
    ]
    return "\n".join(lines) + "\n"
