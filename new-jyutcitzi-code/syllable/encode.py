"""Encode SyllableParse → glyph_id, IDS, and optional SPUA-B.

Composed-mode IDS follows thoughts-and-decisions/jyutcitzi-ruleset.md.
No middle-dot (·) delimiters — interchange is IDS; display cache is SPUA-B.
No semanophore wraps in this layer.
"""

from __future__ import annotations

from dataclasses import dataclass

from .inventory import (
    IDC_LR,
    IDC_TB,
    IDC_THREE_LR,
    IDC_THREE_TB,
    INITIAL_MODE,
    SYLLABIC_NG_M,
    UNARY_MARK,
)
from .lookup import GlyphMaps, load_maps
from .parse import SyllableParse, parse_syllable


@dataclass(frozen=True)
class EncodeResult:
    parse: SyllableParse
    glyph_id: str
    ids: str
    """Ideographic Description Sequence (composed mode)."""
    font: str | None
    """SPUA-B char if in font cache; else None (caller should use ids)."""
    letters: str


def _stack_ids(parts: list[str]) -> str:
    """Vertical stack of 1–3 letters as IDS."""
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{IDC_TB}{parts[0]}{parts[1]}"
    if len(parts) == 3:
        return f"{IDC_THREE_TB}{parts[0]}{parts[1]}{parts[2]}"
    acc = parts[0]
    for p in parts[1:]:
        acc = f"{IDC_TB}{acc}{p}"
    return acc


def _unary_ids(letter: str) -> str:
    """Length-1 composed phonetic: always ⿱⺍X."""
    return f"{IDC_TB}{UNARY_MARK}{letter}"


def _classical_ids(initial: str, final: str) -> str:
    mode = INITIAL_MODE.get(initial, "lr")
    idc = IDC_TB if mode == "tb" else IDC_LR
    return f"{idc}{initial}{final}"


def _cc_ids(parts: list[str]) -> str:
    """cc / ccc without nucleus: leading consonant IDC for 2; ⿳ for 3."""
    if len(parts) == 1:
        return _unary_ids(parts[0])
    if len(parts) == 2:
        mode = INITIAL_MODE.get(parts[0], "lr")
        idc = IDC_TB if mode == "tb" else IDC_LR
        return f"{idc}{parts[0]}{parts[1]}"
    return _stack_ids(parts)


def to_ids(parse: SyllableParse) -> str:
    """Build composed-mode IDS for a parse. Tone marks append after the structure."""
    if parse.is_syllabic:
        return SYLLABIC_NG_M + parse.tone

    onset = list(parse.onset)
    nuc = parse.nucleus
    coda = list(parse.coda)
    tone = parse.tone

    # Unary [v] / [vc]
    if not onset and nuc and not coda:
        return _unary_ids(nuc) + tone

    # Onset-only (no nucleus)
    if onset and not nuc and not coda:
        return _cc_ids(onset) + tone

    # Classical cv / c[vc]
    if len(onset) == 1 and nuc and not coda:
        return _classical_ids(onset[0], nuc) + tone

    # c[v]c remaining-axis (single onset + nucleus + coda)
    if len(onset) == 1 and nuc and coda:
        inner = _classical_ids(onset[0], nuc)
        right = _stack_ids(coda)
        mode = INITIAL_MODE.get(onset[0], "lr")
        # remaining axis: tb initial → coda as last column (⿰); lr → coda underneath (⿱)
        if mode == "tb":
            return f"{IDC_LR}{inner}{right}{tone}"
        return f"{IDC_TB}{inner}{right}{tone}"

    # [v]c / [vc]c — always horizontal; no ⺍
    if not onset and nuc and coda:
        return f"{IDC_LR}{nuc}{_stack_ids(coda)}{tone}"

    # Cluster onset + nucleus (+ optional coda): columns
    if len(onset) >= 2 and nuc:
        left = _stack_ids(onset)
        if coda:
            return f"{IDC_THREE_LR}{left}{nuc}{_stack_ids(coda)}{tone}"
        return f"{IDC_LR}{left}{nuc}{tone}"

    # Onset cluster + coda, no nucleus
    if onset and not nuc and coda:
        return f"{IDC_LR}{_stack_ids(onset)}{_stack_ids(coda)}{tone}"

    return ("".join(onset) + nuc + "".join(coda)) + tone


def _font_lookup_ids(parse: SyllableParse, maps: GlyphMaps) -> list[str]:
    """Candidate glyph_ids for font lookup (most specific first)."""
    gid = parse.glyph_id
    cands = [gid]
    letters = parse.letters
    tone = parse.tone

    if parse.is_syllabic:
        if not tone:
            cands = ["𠄡", "ng_m", "ng`"]
        else:
            cands = [f"ng`{tone}", f"m`{tone}", gid]
        return cands

    # Bare nucleus / unary
    if not parse.onset and parse.nucleus and not parse.coda:
        cands = [f"{parse.nucleus}`{tone}" if tone else f"{parse.nucleus}`", gid]
        return cands

    if tone:
        cands = [f"{letters}{tone}", letters, gid]
    else:
        cands = [letters, gid]
        if len(letters) == 1:
            cands.append(f"{letters}`")

    return cands


def encode_parse(
    parse: SyllableParse,
    maps: GlyphMaps | None = None,
) -> EncodeResult:
    maps = maps or load_maps()
    ids = to_ids(parse)
    glyph_id = parse.glyph_id
    font_ch: str | None = None
    for cand in _font_lookup_ids(parse, maps):
        ch = maps.chr(cand)
        if ch is not None:
            font_ch = ch
            if not (parse.is_syllabic and not parse.tone):
                glyph_id = cand
            break
    if parse.is_syllabic and not parse.tone:
        font_ch = SYLLABIC_NG_M
        glyph_id = "𠄡"

    return EncodeResult(
        parse=parse,
        glyph_id=glyph_id,
        ids=ids,
        font=font_ch,
        letters=parse.letters,
    )


def encode_syllable(
    syllable: str,
    *,
    mode: str = "ids",
    maps: GlyphMaps | None = None,
    dual: bool = True,
    prefer_first: bool = True,
    **parse_kwargs,
) -> list[str]:
    """
    Encode a syllable to one or more output strings.

    mode:
      - "ids": composed IDS sequences (default interchange)
      - "font": SPUA-B when cached, else fall back to IDS
      - "letters": linear bare letter concatenation (no IDC, no ⺍, no ·)

    Returns a list (dual parses → multiple candidates).
    """
    assert mode in {"ids", "font", "letters"}
    maps = maps or load_maps()
    parses = parse_syllable(syllable, dual=dual, **parse_kwargs)
    results: list[str] = []
    for p in parses:
        enc = encode_parse(p, maps)
        if mode == "ids":
            results.append(enc.ids)
        elif mode == "letters":
            results.append(enc.letters + p.tone)
        else:  # font
            results.append(enc.font if enc.font is not None else enc.ids)
    return results
