from pathlib import Path

import json

import pytest

from goetsu_jcz_detect import detect, extract_pua, load_occupancy_sets
from goetsu_jcz_detect.detect import MIN_OVERLAP_PUA_FOR_GOETSU, overlap_goetsuese_confidence
from goetsu_jcz_detect.ranges import BMP_PUA, SPUA_A, SPUA_B

ROOT = Path(__file__).resolve().parents[1]
SETS = ROOT / "data" / "occupancy_sets.json"
VIEWER = ROOT / "data" / "viewer-codepoints.json"
CORPUS = ROOT / "data" / "corpus.json"


pytestmark = pytest.mark.skipif(not SETS.is_file(), reason="run occupancy + compare first")


def test_load_sets() -> None:
    goetsu_only, jcz_only, both, jcz_new = load_occupancy_sets(SETS)
    assert goetsu_only or jcz_only or both or jcz_new
    assert goetsu_only.isdisjoint(jcz_only)
    assert goetsu_only.isdisjoint(both)
    assert jcz_only.isdisjoint(both)
    assert jcz_new
    # Seat move: new ink lives only in SPUA-B.
    assert all(cp in SPUA_B for cp in jcz_new)
    assert not any(cp in BMP_PUA or cp in SPUA_A for cp in jcz_new)


def test_none_for_hanzi_and_latin() -> None:
    assert detect("香港粵語", occupancy_path=SETS).label == "none"
    assert detect("taon nyie", occupancy_path=SETS).label == "none"
    assert extract_pua("香港") == []


def test_exclusive_codepoints() -> None:
    goetsu_only, jcz_only, both, jcz_new = load_occupancy_sets(SETS)
    if goetsu_only:
        cp = next(iter(goetsu_only))
        got = detect(chr(cp), occupancy_path=SETS)
        assert got.label == "goetsuese"
        assert got.confidence == 1.0
    if jcz_only:
        cp = next(iter(jcz_only))
        got = detect(chr(cp), occupancy_path=SETS)
        assert got.label == "jyutcitzi"
        assert got.confidence == 1.0
        assert got.jcz_exclusive
    if both:
        cp = next(iter(both))
        got = detect(chr(cp), occupancy_path=SETS)
        assert got.label == "ambiguous"
        assert got.confidence == 0.0
        two = chr(cp) * MIN_OVERLAP_PUA_FOR_GOETSU
        longer = detect(two, occupancy_path=SETS)
        assert longer.label == "goetsuese"
        assert longer.confidence == overlap_goetsuese_confidence(MIN_OVERLAP_PUA_FOR_GOETSU)
    if both and jcz_only:
        overlap_plus_jcz = chr(next(iter(both))) + chr(next(iter(jcz_only)))
        got = detect(overlap_plus_jcz, occupancy_path=SETS)
        assert got.label == "jyutcitzi"
        assert got.confidence == 1.0
    if goetsu_only and jcz_only:
        mixed = chr(next(iter(goetsu_only))) + chr(next(iter(jcz_only)))
        assert detect(mixed, occupancy_path=SETS).label == "mixed"


def test_spua_b_is_jyutcitzi_sure() -> None:
    _, _, both, jcz_new = load_occupancy_sets(SETS)
    cp = next(iter(jcz_new))
    got = detect(chr(cp), occupancy_path=SETS)
    assert got.label == "jyutcitzi"
    assert got.confidence == 1.0
    assert got.jcz_new
    assert "SPUA-B" in got.hint or "spua" in got.hint.lower() or "new" in got.hint.lower()


def test_overlap_plus_spua_b_is_mixed() -> None:
    _, _, both, jcz_new = load_occupancy_sets(SETS)
    if not both:
        pytest.skip("no overlap band")
    mixed = chr(next(iter(both))) + chr(next(iter(jcz_new)))
    got = detect(mixed, occupancy_path=SETS)
    assert got.label == "mixed"
    assert got.jcz_new
    assert got.shared


def test_overlap_confidence_curve() -> None:
    assert overlap_goetsuese_confidence(1) == 0.0
    assert overlap_goetsuese_confidence(2) == 0.5
    assert overlap_goetsuese_confidence(3) == 0.75
    assert overlap_goetsuese_confidence(4) == 0.875


def test_viewer_has_extras_and_collisions() -> None:
    if not VIEWER.is_file():
        pytest.skip("run scripts/build_viewer_data.py first")
    payload = json.loads(VIEWER.read_text(encoding="utf-8"))
    items = payload["items"]
    extras = [it for it in items if it.get("extra")]
    collisions = [it for it in items if it.get("collision")]
    assert len(extras) >= 4
    assert all(it["old_cp"] is None and it["new_cp"] for it in extras)
    assert len(collisions) >= 2
    # Same old_cp appears more than once among collision rows.
    old_cps = [it["old_cp"] for it in collisions]
    assert len(old_cps) > len(set(old_cps))
    # Distinct new seats for the e015 pile (乍` / ng_m).
    e015 = [it for it in collisions if it["old_cp"] == 0xE015]
    if e015:
        assert len({it["new_cp"] for it in e015}) == len(e015)


def test_corpus_if_present() -> None:
    if not CORPUS.is_file():
        pytest.skip("corpus.json not built yet")
    items = json.loads(CORPUS.read_text(encoding="utf-8"))["items"]
    for item in items:
        got = detect(item["text"], occupancy_path=SETS)
        allowed = item.get("expected_ok") or [item.get("expected") or item.get("hoped")]
        assert got.label in allowed, item["id"]
