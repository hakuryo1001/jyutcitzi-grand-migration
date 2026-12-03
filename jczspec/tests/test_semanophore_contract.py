"""Slot-free semanophore contract.

Committed text names the radical. Moving it in all.json does not change
those bytes. The ledger only grows.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from jczspec import parse_syllable, to_ids, to_johab, to_johab_linear
from jczspec.ids import import_ids
from jczspec.semanophore_ledger import (
    assert_superset,
    load_ledger,
    sync_ledger,
)
from jczspec.semanophores import check_semanophores, load_classified_inventory
from jczspec.wrap_encode import (
    MissingMirror,
    PUBLISHED_LADDER,
    decode_mirror,
    encode_semanophore,
    to_canonical,
)

REPO = Path(__file__).resolve().parents[2]


def _pua(ch: str) -> bool:
    cp = ord(ch)
    return (
        0xE000 <= cp <= 0xF8FF
        or 0xF0000 <= cp <= 0xFFFFD
        or 0x100000 <= cp <= 0x10FFFD
    )


def test_ladder_matches_inventory() -> None:
    slots = tuple(s["slot"] for s in load_classified_inventory()["slots"])
    assert slots == PUBLISHED_LADDER


def test_encode_ignores_slot() -> None:
    left = encode_semanophore("亻", "s-left")
    bottom = encode_semanophore("亻", "s-bottom")
    assert left == bottom == "\U000F73E6"
    # Ext-B formula row. The old seat block no longer covers this address.
    assert encode_semanophore("𩠐") == "\U00109810"
    assert to_canonical(left + "\ufe00") == "亻"
    assert decode_mirror("\U0010B000") is None  # seat, not a mirror


def test_moving_slots_keeps_corpus() -> None:
    inv = load_classified_inventory()
    radicals = [ch for s in inv["slots"] for ch in s["radicals"][:3]]
    romans = ["baa", "kis", "baams"]

    def corpus(path: Path | None) -> list[str]:
        from jczspec.semanophores import default_slot_for

        out = []
        for rom in romans:
            parse = parse_syllable(rom, dual=True)[0]
            for ch in radicals:
                wrap = default_slot_for(ch, path) or "s-left"
                out.append(to_johab(parse, wrapped_semanophore=(ch, wrap)))
        return out

    before = corpus(None)
    data = json.loads((REPO / "data/semanophores/all.json").read_text(encoding="utf-8"))
    # Move the first left radical to the bottom list.
    left = data["classified"]["⿰"]["s-left"]["thin"]
    moved = left.pop(0)
    data["classified"]["⿱"]["s-bottom"]["thick"].append(moved)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "all.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        after = corpus(path)
    assert before == after
    assert moved


def test_ids_import_strips_structure() -> None:
    parse = parse_syllable("baa", dual=True)[0]
    ids = to_ids(parse, wrapped_semanophore=("亻", "s-left"))
    assert ids.startswith("⿰")
    imported = import_ids(ids)
    assert "⿰" not in imported
    assert "亻" in imported
    assert not any(_pua(ch) for ch in imported)
    linear = to_johab_linear(parse, wrapped_semanophore=("亻", "s-top"))
    assert "亻" in linear
    assert not any(_pua(ch) for ch in linear)
    # Copy-out of committed text recovers the hanzi and drops a stray pin.
    committed = to_johab(parse, wrapped_semanophore="亻")
    plain = to_canonical(committed + "\ufe00")
    assert "亻" in plain
    assert "\U000F73E6" not in plain


def test_missing_mirror_refused() -> None:
    try:
        encode_semanophore("𮥶")
    except MissingMirror:
        return
    raise AssertionError("Extension F radical was committed as raw hanzi")


def test_cross_slot_is_an_error() -> None:
    payload = {
        "classified": {
            "⿰": {"s-left": ["亻"]},
            "⿱": {"s-bottom": ["亻"]},
        }
    }
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "all.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        problems = check_semanophores(path)
    assert any(p.startswith("cross-slot duplicate") for p in problems)


def test_retired_use_a_live_slot() -> None:
    sized = {
        s["slot"]
        for s in load_classified_inventory()["slots"]
        if any(isinstance(r.get("thickness"), str) for r in s.get("records") or [])
    }
    for ch, row in load_ledger()["radicals"].items():
        assert row.get("slot") in PUBLISHED_LADDER, ch
        if row.get("slot") in sized:
            assert isinstance(row.get("thickness"), str), (ch, row.get("slot"))


def test_ledger_only_grows() -> None:
    current = load_ledger()
    rebuilt = sync_ledger(current)
    assert_superset(current, rebuilt)
    assert set(rebuilt["radicals"]) == set(current["radicals"])
    assert rebuilt.get("edition") == current.get("edition")
    try:
        raw = subprocess.check_output(
            ["git", "show", "origin/main:spec/semanophore_ledger.json"],
            cwd=REPO,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        return
    origin = json.loads(raw)
    # Edition 1 is a new allocation. Compare with origin only once both
    # sides are that same edition; earlier ledgers are not a superset.
    if origin.get("edition") == current.get("edition"):
        assert_superset(origin, current)


def main() -> int:
    fails = 0
    tests = [
        test_ladder_matches_inventory,
        test_encode_ignores_slot,
        test_moving_slots_keeps_corpus,
        test_ids_import_strips_structure,
        test_missing_mirror_refused,
        test_cross_slot_is_an_error,
        test_retired_use_a_live_slot,
        test_ledger_only_grows,
    ]
    for fn in tests:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:
            print("FAIL", fn.__name__, e)
            fails += 1
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
