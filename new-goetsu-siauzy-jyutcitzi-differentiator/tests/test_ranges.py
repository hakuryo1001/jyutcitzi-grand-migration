from goetsu_jcz_detect.ranges import (
    GOETSU_BAND,
    hex_cp,
    is_goetsuese_grid_hole,
    is_pua,
    occupied_blocks,
    range_bucket,
)


def test_is_pua_planes() -> None:
    assert is_pua(0xE000)
    assert is_pua(0xF021)
    assert is_pua(0xF8FF)
    assert is_pua(0xF0000)
    assert is_pua(0x100000)
    assert not is_pua(0x4E00)
    assert not is_pua(0x20)


def test_goetsuese_grid_holes() -> None:
    assert 0xF021 in GOETSU_BAND
    assert 0xF545 in GOETSU_BAND
    assert not is_goetsuese_grid_hole(0xF021)
    assert is_goetsuese_grid_hole(0xF03A)
    assert (0xF03A & 0x1F) >= 26


def test_range_bucket() -> None:
    assert range_bucket(0xE010) == "bmp_e000_efff"
    assert range_bucket(0xF021) == "goetsuese_band"
    assert range_bucket(0xF546) == "bmp_f546_f8ff"
    assert range_bucket(0xF1DA7) == "spua_a"
    assert range_bucket(0x100000) == "spua_b"
    assert range_bucket(0x108B53) == "spua_b"


def test_occupied_blocks_and_hex() -> None:
    assert hex_cp(0xF021) == "U+F021"
    assert hex_cp(0xF0000) == "U+F0000"
    blocks = occupied_blocks([1, 2, 3, 5])
    assert blocks[0]["length"] == 3
    assert blocks[1]["start"] == "U+0005"
