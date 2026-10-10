#!/usr/bin/env python3
"""Import GlyphWiki dump subset → kage/buhin/{letters,radicals}.json.

Downloads dump.tar.gz once into vendor/glyphwiki/ if missing.
Seeds every JCZ letter atom as jcz-L-* (alias-resolved) plus dependency closure
under GlyphWiki names. Imports combining radicals for classified semanophores.
"""

from __future__ import annotations

import json
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from kage.db import (  # noqa: E402
    BUHIN_DIR,
    LETTERS_PATH,
    RADICALS_PATH,
    letter_name,
)
from syllable.inventory import (  # noqa: E402
    CONS_LETTERS,
    FINALS,
    SYLLABIC_M,
    SYLLABIC_NG,
    UNARY_MARK,
)

DUMP_URL = "https://glyphwiki.org/dump.tar.gz"
DUMP_DIR = PKG / "vendor" / "glyphwiki"
DUMP_TXT = DUMP_DIR / "dump_newest_only.txt"

# Prefer combining / head forms when seeding letters or radicals.
LETTER_OVERRIDE: dict[str, str] = {
    "⺍": "u2d544-03",  # three-dots head (𭕄 / ⺍)
    "𭕄": "u2d544-03",
}

# Common Kangxi / IDS combining radical GlyphWiki ids.
RADICAL_OVERRIDE: dict[str, str] = {
    "亻": "u4ebb-01",
    "氵": "u6c35-07",
    "扌": "u624c-01",
    "忄": "u5fc4-01",
    "礻": "u793b-01",
    "衤": "u8864-01",
    "辶": "u8fb6-02",
    "辵": "u8fb6-02",
    "釒": "u91d2-01",
    "飠": "u98e0-01",
    "糹": "u7cf9-01",
    "糸": "u7cf9-01",
    "犭": "u72ad-01",
    "貟": "u8c9c-01",
    "王": "u738b-01",  # often ⺩
    "⺩": "u738b-01",
    "艹": "u8279-03",
    "灬": "u706c-07",
    "爫": "u722b-07",
    "罒": "u7f52-07",
    "⻌": "u8fb6-02",
    "阝": "u961d-01",  # left 阜; right 邑 is u9093-ish — keep simple
    "刂": "u5202-01",
    "冫": "u51ab-01",
    "讠": "u8ba0-01",
    "钅": "u9485-01",
    "饣": "u9963-01",
}

# Minimal placeholder when GlyphWiki has no entry (rare Ext.).
PLACEHOLDER = "1:0:0:40:100:160:100$1:0:0:100:40:100:160"

_REF_RE = re.compile(
    r"(?:^|\$)99:[^:]+:[^:]+:[^:]+:[^:]+:[^:]+:[^:]+:([^:$]+)"
)


def ensure_dump() -> Path:
    if DUMP_TXT.exists() and DUMP_TXT.stat().st_size > 1_000_000:
        return DUMP_TXT
    DUMP_DIR.mkdir(parents=True, exist_ok=True)
    tgz = DUMP_DIR / "dump.tar.gz"
    print(f"downloading {DUMP_URL} …")
    urllib.request.urlretrieve(DUMP_URL, tgz)
    with tarfile.open(tgz, "r:gz") as tf:
        member = tf.getmember("dump_newest_only.txt")
        tf.extract(member, DUMP_DIR)
    print(f"extracted {DUMP_TXT}")
    return DUMP_TXT


def load_dump_index(path: Path) -> dict[str, str]:
    """name → kage data (stripped)."""
    idx: dict[str, str] = {}
    with path.open(encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if i < 2:
                continue
            if "|" not in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 3 or not parts[0]:
                continue
            idx[parts[0]] = parts[2]
    print(f"dump entries: {len(idx)}")
    return idx


def gw_name(char: str) -> str:
    if char in LETTER_OVERRIDE:
        return LETTER_OVERRIDE[char]
    return f"u{ord(char):x}"


def radical_gw_name(char: str) -> str:
    if char in RADICAL_OVERRIDE:
        return RADICAL_OVERRIDE[char]
    if char in LETTER_OVERRIDE:
        return LETTER_OVERRIDE[char]
    return f"u{ord(char):x}"


def referenced_names(data: str) -> list[str]:
    return _REF_RE.findall(data)


def is_alias(data: str) -> bool | str:
    """If data is a sole full-canvas 99: alias, return target name."""
    refs = referenced_names(data)
    if len(refs) == 1 and data.startswith("99:") and "$" not in data:
        # full-box alias typically 0:0:200:200
        parts = data.split(":")
        if len(parts) >= 8 and parts[3:7] == ["0", "0", "200", "200"]:
            return refs[0]
    return False


def resolve_alias(name: str, dump: dict[str, str], depth: int = 0) -> str:
    if name not in dump or depth > 20:
        return name
    alias = is_alias(dump[name])
    if alias:
        return resolve_alias(alias, dump, depth + 1)
    return name


def collect_closure(root: str, dump: dict[str, str]) -> dict[str, str]:
    """Transitive GlyphWiki names needed to render root (after alias resolve)."""
    out: dict[str, str] = {}
    stack = [resolve_alias(root, dump)]
    seen: set[str] = set()
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        if n not in dump:
            continue
        data = dump[n]
        alias = is_alias(data)
        if alias:
            stack.append(alias)
            continue
        out[n] = data
        for ref in referenced_names(data):
            # strip @version suffixes used in some dumps
            base = ref.split("@")[0]
            stack.append(resolve_alias(base, dump))
    return out


def inventory_letters() -> list[str]:
    glyphs: set[str] = set()
    glyphs.update(CONS_LETTERS.values())
    glyphs.update(FINALS.values())
    glyphs.add(SYLLABIC_M)
    glyphs.add(SYLLABIC_NG)
    glyphs.add(UNARY_MARK)
    glyphs.add("五")
    return sorted(glyphs, key=lambda c: (ord(c), c))


def load_classified_chars() -> list[str]:
    """Reuse gallery parser for classified radical chars."""
    sys.path.insert(0, str(PKG / "tools"))
    from generate_semanophore_gallery import load_classified_wraps  # noqa: WPS433

    wraps = load_classified_wraps(REPO / "semanophores" / "all.json")
    return sorted({w["char"] for w in wraps}, key=lambda c: (ord(c), c))


def seed_letters(dump: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    letters: dict[str, str] = {}
    missing: list[str] = []
    for ch in inventory_letters():
        root = gw_name(ch)
        resolved = resolve_alias(root, dump) if root in dump else None
        if resolved is None or resolved not in dump:
            # try bare codepoint if override failed
            alt = f"u{ord(ch):x}"
            if alt in dump:
                resolved = resolve_alias(alt, dump)
            else:
                missing.append(ch)
                letters[letter_name(ch)] = PLACEHOLDER
                continue
        closure = collect_closure(resolved, dump)
        # Point jcz-L-* at resolved leaf as full-canvas ref, keep deps under gw names
        letters[letter_name(ch)] = f"99:0:0:0:0:200:200:{resolved}:0:0:0"
        letters.update(closure)
    return letters, missing


def seed_radicals(dump: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    rads: dict[str, str] = {}
    missing: list[str] = []
    for ch in load_classified_chars():
        root = radical_gw_name(ch)
        if root not in dump:
            alt = f"u{ord(ch):x}"
            if alt not in dump:
                missing.append(ch)
                continue
            root = alt
        resolved = resolve_alias(root, dump)
        closure = collect_closure(resolved, dump)
        # Store under GlyphWiki id (and alias key) for recipe lookups
        rads[root] = f"99:0:0:0:0:200:200:{resolved}:0:0:0" if root != resolved else dump[resolved]
        if root != resolved and resolved in dump and not is_alias(dump.get(root, "")):
            pass
        rads.update(closure)
        # Also index by character for convenience
        rads[f"jcz-R-{ch}"] = f"99:0:0:0:0:200:200:{resolved}:0:0:0"
    return rads, missing


def main() -> None:
    ensure_dump()
    dump = load_dump_index(DUMP_TXT)
    BUHIN_DIR.mkdir(parents=True, exist_ok=True)

    letters, miss_L = seed_letters(dump)
    LETTERS_PATH.write_text(
        json.dumps(letters, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {LETTERS_PATH} ({len(letters)} keys, {len(inventory_letters())} letters)")
    if miss_L:
        print(f"letter placeholders ({len(miss_L)}): {''.join(miss_L)}")

    radicals, miss_R = seed_radicals(dump)
    RADICALS_PATH.write_text(
        json.dumps(radicals, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {RADICALS_PATH} ({len(radicals)} keys)")
    if miss_R:
        print(
            f"missing radicals ({len(miss_R)}): "
            f"{''.join(miss_R[:60])}{'…' if len(miss_R) > 60 else ''}"
        )


if __name__ == "__main__":
    main()
