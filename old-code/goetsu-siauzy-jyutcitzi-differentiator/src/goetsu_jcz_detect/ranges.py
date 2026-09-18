"""Private Use Area ranges and Goetsuese-band helpers."""

from __future__ import annotations

BMP_PUA = range(0xE000, 0xF8FF + 1)
SPUA_A = range(0xF0000, 0xFFFFD + 1)
SPUA_B = range(0x100000, 0x10FFFD + 1)

GOETSU_BAND = range(0xF021, 0xF545 + 1)
GOETSU_BAND_START = 0xF021
GOETSU_BAND_END = 0xF545


def is_pua(cp: int) -> bool:
    return cp in BMP_PUA or cp in SPUA_A or cp in SPUA_B


def hex_cp(cp: int) -> str:
    return f"U+{cp:04X}" if cp <= 0xFFFF else f"U+{cp:05X}"


def parse_hex_cp(value: str | int) -> int:
    if isinstance(value, int):
        return value
    text = value.strip().upper()
    if text.startswith("U+"):
        text = text[2:]
    return int(text, 16)


def range_bucket(cp: int) -> str:
    if 0xE000 <= cp <= 0xEFFF:
        return "bmp_e000_efff"
    if 0xF000 <= cp <= 0xF020:
        return "bmp_f000_f020"
    if cp in GOETSU_BAND:
        return "goetsuese_band"
    if 0xF546 <= cp <= 0xF8FF:
        return "bmp_f546_f8ff"
    if cp in SPUA_A:
        return "spua_a"
    if cp in SPUA_B:
        return "spua_b"
    if cp in BMP_PUA:
        return "bmp_pua_other"
    return "non_pua"


def is_goetsuese_grid_hole(cp: int) -> bool:
    """True for F021–F545 slots whose low 5 bits are column 26–31 (unused by the Wu grid)."""
    return cp in GOETSU_BAND and (cp & 0x1F) >= 26


def occupied_blocks(codepoints: list[int] | set[int]) -> list[dict[str, str | int]]:
    ordered = sorted(codepoints)
    if not ordered:
        return []
    blocks: list[dict[str, str | int]] = []
    start = prev = ordered[0]
    for cp in ordered[1:]:
        if cp == prev + 1:
            prev = cp
            continue
        blocks.append(_block(start, prev))
        start = prev = cp
    blocks.append(_block(start, prev))
    return blocks


def _block(start: int, end: int) -> dict[str, str | int]:
    return {
        "start": hex_cp(start),
        "end": hex_cp(end),
        "length": end - start + 1,
    }


def bucket_counts(codepoints: list[int] | set[int]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for cp in codepoints:
        bucket = range_bucket(cp)
        counts[bucket] = counts.get(bucket, 0) + 1
    return dict(sorted(counts.items()))
