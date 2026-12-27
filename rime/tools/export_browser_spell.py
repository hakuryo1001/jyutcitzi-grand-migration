#!/usr/bin/env python3
"""Snapshot johab spell tables for the browser typer.

Reads the letter inventory, spec/seat_indexes.json, and spec/wrapslots.json.
Does not read data/semanophores/all.json or experimental.json, and does not
rewrite Lua or the font. Wrap order is the wrapslots slot list (the face
that shipped with this spec).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from jczspec.inventory import (  # noqa: E402
    CONS_LETTERS,
    FINALS,
    ONSETS,
    SYLLABIC_M,
    SYLLABIC_NG,
    TONES_DEFAULT,
    UNARY_MARK,
    VC_SPLIT,
    V_FINALS,
    _SKIP_SPLIT_V,
    _WHOLE_SLOT_CONS,
    tone_mark,
    v_letters,
)
from jczspec.encoding import linear_side  # noqa: E402
from jczspec.families import classify_family  # noqa: E402
from jczspec.johab import dedicated_joiner_cp, seats, to_johab_linear  # noqa: E402
from jczspec.parse import parse_syllable  # noqa: E402
from jczspec.selectors import pair_for  # noqa: E402
from jczspec.syllable_seat import load_indexes, to_johab_commit  # noqa: E402
from jczspec.wrap_encode import load_wrapslots  # noqa: E402


def _wrap_families() -> list[dict]:
    data = load_wrapslots()
    families: list[dict] = []
    for slot in data.get("slots") or []:
        wrap = slot["slot"]
        items = []
        for char in slot.get("radicals") or []:
            if len(char) != 1:
                continue
            pair = pair_for(char) or ""
            items.append({"char": char, "display": char, "vs": pair})
        families.append(
            {
                "wrap": wrap,
                "idc": slot.get("idc") or "⿰",
                "side": linear_side(wrap),
                "items": items,
            }
        )
    return families


def spell_payload() -> dict:
    idx = load_indexes()
    letter_cp = {
        atom: cp
        for atom, cp in seats().items()
        if atom != "__DEDICATED_JOINER__"
    }
    cons_keys = sorted(
        (k for k in CONS_LETTERS if k not in _WHOLE_SLOT_CONS),
        key=len,
        reverse=True,
    )
    final_keys = sorted(FINALS.keys(), key=len, reverse=True)
    return {
        "joiner": chr(dedicated_joiner_cp()),
        "unary": UNARY_MARK,
        "syllabicM": SYLLABIC_M,
        "syllabicNg": SYLLABIC_NG,
        "tones": {digit: mark for digit, mark in TONES_DEFAULT.items()},
        "letterCp": letter_cp,
        "finals": dict(FINALS),
        "consLetters": dict(CONS_LETTERS),
        "onsets": {roman: list(glyphs) for roman, glyphs in ONSETS.items()},
        "wholeSlot": sorted(_WHOLE_SLOT_CONS),
        "consKeys": cons_keys,
        "finalKeys": final_keys,
        "vcSplit": {
            roman: {"v": pair[0], "coda": pair[1]} for roman, pair in VC_SPLIT.items()
        },
        "skipSplitV": sorted(_SKIP_SPLIT_V),
        "vGlyphs": sorted(v_letters()),
        "seat": {
            "base": int(idx["base"]),
            "consonants": list(idx["consonants"]),
            "finals": list(idx["finals"]),
            "vowels": list(idx["vowels"]),
            "unaryLetters": list(idx["unary_letters"]),
            "ranges": {
                name: {"start": int(rng["start"]), "count": int(rng["count"])}
                for name, rng in idx["ranges"].items()
            },
        },
        "wrapFamilies": _wrap_families(),
    }


def split_suffix(raw: str) -> tuple[str, int, int]:
    i = len(raw)
    n_v = 0
    n_x = 0
    while i >= 1:
        c = raw[i - 1]
        if c == "v":
            n_v += 1
            i -= 1
        elif c == "x":
            n_x += 1
            i -= 1
        else:
            break
    return raw[:i], n_x, n_v


def _prefer_classical(parses):
    return sorted(parses, key=lambda p: 0 if classify_family(p) == "classical" else 1)


def _append_linear(body: str, family: dict | None, seen: set[str], out: list[str]) -> None:
    if family:
        side = family["side"]
        for item in family["items"]:
            ch = item["char"]
            text = ch + body if side == "front" else body + ch
            if text and text not in seen:
                seen.add(text)
                out.append(text)
    if body and body not in seen:
        seen.add(body)
        out.append(body)


def menu_texts(raw: str, payload: dict) -> list[str]:
    """Candidate commit strings in jcz_spell yield order. No honzi."""
    stem, n_x, n_v = split_suffix(raw)
    if not stem or n_v > 6:
        return []
    if stem[-1] in "78":
        return []
    families = payload["wrapFamilies"]
    family = families[n_x - 1] if 1 <= n_x <= len(families) else None
    if "'" in stem:
        if n_x < 1 or "''" in stem or stem.startswith("'") or stem.endswith("'"):
            return []
        pieces = stem.split("'")
        if len(pieces) < 2:
            return []
        parts: list[str] = []
        for piece in pieces:
            parses = _prefer_classical(parse_syllable(piece, dual=True))
            if not parses:
                return []
            parts.append(to_johab_linear(replace(parses[0], tone="")))
        seen: set[str] = set()
        linear: list[str] = []
        _append_linear("".join(parts), family, seen, linear)
        return linear

    parses = _prefer_classical(parse_syllable(stem, dual=True))
    if not parses:
        return []

    seen: set[str] = set()
    composed: list[str] = []
    bases: list[str] = []

    def emit(parse) -> None:
        text = to_johab_commit(parse)
        if text not in seen:
            seen.add(text)
            composed.append(text)
        key = "__base:" + text
        if key not in seen:
            seen.add(key)
            bases.append(text)

    if n_v == 0:
        for parse in parses:
            emit(parse)
    else:
        for tone in range(n_v, 7):
            mark = tone_mark(str(tone))
            for parse in parses:
                emit(replace(parse, tone=mark))

    wraps: list[str] = []
    if family:
        for base in bases:
            for item in family["items"]:
                pair = item.get("vs") or ""
                if not pair:
                    continue
                text = base + pair
                if text not in seen:
                    seen.add(text)
                    wraps.append(text)

    linear: list[str] = []
    for parse in parses:
        _append_linear(to_johab_linear(replace(parse, tone="")), family, seen, linear)
    return wraps + composed + linear


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--expect",
        type=Path,
        help="Write jczspec menu strings for the browser checker",
    )
    args = parser.parse_args()
    payload = spell_payload()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    n_items = sum(len(f["items"]) for f in payload["wrapFamilies"])
    print(
        f"wrote {args.out} ({len(payload['wrapFamilies'])} families, {n_items} radicals)"
    )
    if args.expect:
        cases = [
            "baa1",
            "sdw",
            "sdwx",
            "sdwxxv",
            "sdwvxx",
            "sdwenfs",
            "maa",
            "maa1",
            "kis",
            "paas",
            "gw",
            "ng",
            "sdwenfs1",
        ]
        expect = {case: menu_texts(case, payload) for case in cases}
        args.expect.write_text(
            json.dumps(expect, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {args.expect}")


if __name__ == "__main__":
    main()
