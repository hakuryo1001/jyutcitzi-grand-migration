from pathlib import Path

import pytest

from goetsu_jcz_detect import detect, extract_pua, load_occupancy_sets
from goetsu_jcz_detect.detect import MIN_OVERLAP_PUA_FOR_GOETSU, overlap_goetsuese_confidence

ROOT = Path(__file__).resolve().parents[1]
SETS = ROOT / "data" / "occupancy_sets.json"
CORPUS = ROOT / "data" / "corpus.json"


pytestmark = pytest.mark.skipif(not SETS.is_file(), reason="run occupancy + compare first")


def test_load_sets() -> None:
    goetsu_only, jcz_only, both = load_occupancy_sets(SETS)
    assert goetsu_only or jcz_only or both
    assert goetsu_only.isdisjoint(jcz_only)
    assert goetsu_only.isdisjoint(both)
    assert jcz_only.isdisjoint(both)


def test_none_for_hanzi_and_latin() -> None:
    assert detect("香港粵語", occupancy_path=SETS).label == "none"
    assert detect("taon nyie", occupancy_path=SETS).label == "none"
    assert extract_pua("香港") == []


def test_exclusive_codepoints() -> None:
    goetsu_only, jcz_only, both = load_occupancy_sets(SETS)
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


def test_overlap_confidence_curve() -> None:
    assert overlap_goetsuese_confidence(1) == 0.0
    assert overlap_goetsuese_confidence(2) == 0.5
    assert overlap_goetsuese_confidence(3) == 0.75
    assert overlap_goetsuese_confidence(4) == 0.875


def test_corpus_if_present() -> None:
    if not CORPUS.is_file():
        pytest.skip("corpus.json not built yet")
    import json

    items = json.loads(CORPUS.read_text(encoding="utf-8"))["items"]
    for item in items:
        got = detect(item["text"], occupancy_path=SETS)
        allowed = item.get("expected_ok") or [item.get("expected") or item.get("hoped")]
        assert got.label in allowed, item["id"]
