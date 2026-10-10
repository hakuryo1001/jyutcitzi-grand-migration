#!/usr/bin/env python3
"""Strip LaTeX from test-sentence.txt and remap old PUA → SPUA-B."""

from __future__ import annotations

import json
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
TEST = PKG / "test-sentence.txt"
TSV = PKG / "maps/old-to-new.tsv"
GLYPH_JSON = PKG / "maps/glyph-id.json"


def load_old_to_new() -> dict[int, int]:
    m: dict[int, int] = {}
    with TSV.open(encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            old, new, _name = line.rstrip("\n").split("\t")
            m[int(old, 16)] = int(new, 16)
    return m


def load_standalone() -> dict[str, int]:
    """Map bare letter → new_cp for letter` standalone atoms."""
    data = json.loads(GLYPH_JSON.read_text(encoding="utf-8"))["glyphs"]
    out: dict[str, int] = {}
    for gid, info in data.items():
        if info.get("standalone") and info["letters"]:
            out[info["letters"]] = info["new_cp"]
    return out


def remap_chars(s: str, old2new: dict[int, int]) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if o in old2new:
            out.append(chr(old2new[o]))
        else:
            out.append(ch)
    return "".join(out)


def expand_tonemark(letter: str, old2new: dict[int, int], stand: dict[str, int]) -> str:
    letter = remap_chars(letter, old2new)
    # If still a single CJK letter with a known standalone form, use that.
    if len(letter) == 1 and letter in stand:
        return chr(stand[letter])
    # If already a remapped PUA syllable/cluster, keep it (丶 was only visual).
    return letter


def expand_lr(left: str, right: str, old2new: dict[int, int]) -> str:
    left = remap_chars(left, old2new)
    right = remap_chars(right, old2new)
    return f"⿰{left}{right}"


def strip_korean_font(s: str) -> str:
    return re.sub(r"\{\\koreanfont\s+([^}]*)\}", r"\1", s)


def convert_body(body: str, old2new: dict[int, int], stand: dict[str, int]) -> str:
    body = strip_korean_font(body)

    # Expand macros before remapping remaining PUA in plain text.
    def tonemark_sub(m: re.Match[str]) -> str:
        return expand_tonemark(m.group(1), old2new, stand)

    def lr_sub(m: re.Match[str]) -> str:
        return expand_lr(m.group(1), m.group(2), old2new)

    body = re.sub(r"\\tonemark\{([^}]*)\}\{([^}]*)\}", tonemark_sub, body)
    body = re.sub(r"\\lr\{([^}]*)\}\{([^}]*)\}", lr_sub, body)

    # Drop remaining simple latex commands / environments.
    body = re.sub(r"\\begin\{[^}]+\}", "", body)
    body = re.sub(r"\\end\{[^}]+\}", "", body)
    body = re.sub(r"\\section\{([^}]*)\}", r"\n## \1\n", body)
    body = re.sub(r"\\item\s*", "• ", body)
    body = re.sub(r"\\[a-zA-Z]+\*?\s*", "", body)  # leftover commands
    body = body.replace(r"\{", "{").replace(r"\}", "}")

    # Remap any remaining old PUA codepoints.
    body = remap_chars(body, old2new)

    # Tidy whitespace / blank lines.
    lines = []
    for line in body.splitlines():
        line = line.rstrip()
        # collapse runs of spaces but keep intentional single spaces
        line = re.sub(r"[ \t]{2,}", " ", line)
        lines.append(line)
    # collapse 3+ blank lines
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def main() -> None:
    old2new = load_old_to_new()
    stand = load_standalone()
    raw = TEST.read_text(encoding="utf-8")

    # Keep the original prose + sdwenfs header; convert everything from first \section.
    idx = raw.find("\\section")
    if idx < 0:
        converted = convert_body(raw, old2new, stand)
        TEST.write_text(converted, encoding="utf-8")
        print("rewrote entire file")
        return

    preamble = raw[:idx]
    # Remap PUA already in the preamble (first paragraph / sdwenfs already new).
    preamble = remap_chars(preamble, old2new)
    body = convert_body(raw[idx:], old2new, stand)
    TEST.write_text(preamble.rstrip() + "\n\n" + body, encoding="utf-8")
    print(f"wrote {TEST}")
    # show a few sample lines
    for line in body.splitlines():
        if line.startswith("•") and "——" in line:
            print(line[:120])
            break
    # count remapped
    new_cps = sum(1 for ch in TEST.read_text(encoding="utf-8") if 0x100000 <= ord(ch) <= 0x10FFFD)
    old_left = sum(
        1
        for ch in TEST.read_text(encoding="utf-8")
        if 0xE000 <= ord(ch) <= 0xF8FF or 0xF0000 <= ord(ch) <= 0xFFFFD
    )
    print(f"SPUA-B chars in file: {new_cps}; old PUA left: {old_left}")


if __name__ == "__main__":
    main()
