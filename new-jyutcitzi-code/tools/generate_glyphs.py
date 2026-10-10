#!/usr/bin/env python3
"""Generate atom + classical + extended jyutcitzi SVG glyphs (composed mode, no wraps)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]  # new-jyutcitzi-code/
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from layout.compose import (  # noqa: E402
    INITIAL_MODE,
    compose_classical,
    compose_extended_v2,
    compose_remaining_axis,
    compose_stack,
    compose_unary,
    load_inner,
    write_svg,
)

ATOM_SRC = REPO / "old-code/jyutcitzi-code/font/fonts/SourceHanSerifTC/Regular/chars"
ATOMS_OUT = PKG / "glyphs/atoms"
SYL_OUT = PKG / "glyphs/syllables"

INITIALS = [
    ("b", "比"),
    ("p", "并"),
    ("m", "文"),
    ("f", "夫"),
    ("d", "大"),
    ("t", "天"),
    ("n", "乃"),
    ("l", "力"),
    ("z", "止"),
    ("c", "此"),
    ("s", "厶"),
    ("j", "央"),
    ("g", "丩"),
    ("k", "臼"),
    ("h", "亾"),
    ("ng", "乂"),
    ("gw", "古"),
    ("kw", "夸"),
    ("w", "禾"),
]

FINALS = [
    ("aa", "乍"),
    ("aai", "介"),
    ("aau", "丂"),
    ("aam", "彡"),
    ("aan", "万"),
    ("aang", "生"),
    ("aap", "甲"),
    ("aat", "压"),
    ("aak", "百"),
    ("a", "下"),
    ("ai", "兮"),
    ("au", "久"),
    ("am", "今"),
    ("an", "云"),
    ("ang", "亙"),
    ("ap", "十"),
    ("at", "乜"),
    ("ak", "仄"),
    ("e", "旡"),
    ("ei", "丌"),
    ("eu", "了"),
    ("em", "壬"),
    ("en", "円"),
    ("eng", "正"),
    ("ep", "夾"),
    ("et", "叐"),
    ("ek", "尺"),
    ("i", "子"),
    ("iu", "么"),
    ("im", "欠"),
    ("in", "千"),
    ("ing", "丁"),
    ("ip", "頁"),
    ("it", "必"),
    ("ik", "夕"),
    ("o", "个"),
    ("oi", "丐"),
    ("ou", "冇"),
    ("on", "干"),
    ("ong", "王"),
    ("ot", "匃"),
    ("ok", "乇"),
    ("u", "乎"),
    ("ui", "会"),
    ("un", "本"),
    ("ung", "工"),
    ("ut", "末"),
    ("uk", "玉"),
    ("oe", "居"),
    ("oeng", "丈"),
    ("oek", "勺"),
    ("eoi", "句"),
    ("eon", "卂"),
    ("eot", "𥘅"),
    ("yu", "仒"),
    ("yun", "元"),
    ("yut", "乙"),
]

EXTRA_ATOMS = ["五", "乂", "々", "𭕄"]


def atom_path(char: str) -> Path:
    if char == "下":
        local = ATOMS_OUT / "下.svg"
        if local.exists():
            return local
    if char == "居":
        oe = ATOM_SRC / "oe.svg"
        if oe.exists():
            return oe
    if char == "乂":
        local = ATOMS_OUT / "乂.svg"
        if local.exists():
            return local
        # Prefer dedicated 乂; fall back to legacy 爻 outline if needed.
        yi = ATOM_SRC / "乂.svg"
        if yi.exists():
            return yi
        return ATOM_SRC / "爻.svg"
    if char == "五":
        local = ATOMS_OUT / "五.svg"
        if local.exists():
            return local
        return ATOM_SRC / "五.svg"
    if char == "𭕄":
        p = ATOM_SRC / "𭕄.svg"
        if p.exists():
            return p
    # Prefer already-copied atoms
    local = ATOMS_OUT / f"{char}.svg"
    if local.exists():
        return local
    return ATOM_SRC / f"{char}.svg"


def safe_filename(glyph_id: str) -> str:
    return (
        glyph_id.replace("/", "_")
        .replace("\\", "_")
        .replace(" ", "_")
        .replace("`", "_tick")
        .replace("'", "_sq")
        .replace('"', "_dq")
    )


def copy_atoms() -> None:
    ATOMS_OUT.mkdir(parents=True, exist_ok=True)
    # Keep extracted 下.svg
    for extra in ATOM_SRC.glob("*.svg"):
        dest = ATOMS_OUT / extra.name
        if not dest.exists() or extra.name != "下.svg":
            if extra.name == "下.svg":
                continue
            shutil.copy2(extra, dest)
    chars = [g for _, g in INITIALS] + [g for _, g in FINALS] + EXTRA_ATOMS
    for ch in chars:
        src = atom_path(ch)
        if not src.exists():
            print(f"WARN missing atom SVG: {ch} ({src})")
            continue
        dest = ATOMS_OUT / (src.name if src.name.endswith(".svg") else f"{ch}.svg")
        if ch == "下":
            dest = ATOMS_OUT / "下.svg"
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)


def load_atom(char: str):
    src = atom_path(char)
    if not src.exists():
        raise FileNotFoundError(src)
    return load_inner(src)


def load_unary_mark():
    """Picture for IDS ⺍ — prefer 𭕄 outline from Source Han extract."""
    return load_atom("𭕄")


def generate_unaries() -> int:
    """Length-1 composed phonetics: ⿱⺍X (filename keeps legacy ` tick glyph_id)."""
    n = 0
    mark = load_unary_mark()
    for _, g in INITIALS + FINALS:
        try:
            kids = load_atom(g)
        except FileNotFoundError:
            continue
        glyph_id = f"{g}`"
        dest = SYL_OUT / f"{safe_filename(glyph_id)}.svg"
        write_svg(compose_unary(mark, kids), dest)
        n += 1
    for g in ("五", "乂"):
        try:
            kids = load_atom(g)
        except FileNotFoundError:
            continue
        dest = SYL_OUT / f"{safe_filename(g + '`')}.svg"
        write_svg(compose_unary(mark, kids), dest)
        n += 1
    return n


def generate_classical() -> int:
    n = 0
    for _, ini in INITIALS:
        mode = INITIAL_MODE.get(ini, "lr")
        try:
            left = load_atom(ini)
        except FileNotFoundError:
            continue
        if mode == "tb" and ini == "乂":
            tb = ATOMS_OUT / "乂_tb.svg"
            if not tb.exists():
                tb = ATOM_SRC / "爻_tb.svg"
            if tb.exists():
                left = load_inner(tb)
        for _, fin in FINALS:
            try:
                right = load_atom(fin)
            except FileNotFoundError:
                continue
            glyph_id = f"{ini}{fin}"
            dest = SYL_OUT / f"{safe_filename(glyph_id)}.svg"
            write_svg(compose_classical(left, right, mode), dest)
            n += 1
    return n


def generate_vows_cons() -> int:
    """Zero-onset [v]-c / [vc]-c: final + coda consonant, always horizontal ⿰."""
    n = 0
    for _, fin in FINALS:
        try:
            left = load_atom(fin)
        except FileNotFoundError:
            continue
        for _, cons in INITIALS:
            try:
                right = load_atom(cons)
            except FileNotFoundError:
                continue
            glyph_id = f"{fin}{cons}"
            dest = SYL_OUT / f"{safe_filename(glyph_id)}.svg"
            write_svg(compose_classical(left, right, "lr"), dest)
            n += 1
    return n


def generate_extended_examples() -> int:
    """Productive sandwiches, remaining-axis, cc/ccc examples."""
    n = 0

    # Cluster + nucleus (+ coda) → ⿲
    sandwiches = [
        ("厶大禾円夫厶", ["厶", "大", "禾"], "円", ["夫", "厶"]),
        ("厶大禾旡乃夫厶", ["厶", "大", "禾"], "旡", ["乃", "夫", "厶"]),
        ("厶大禾乍臼厶", ["厶", "大", "禾"], "乍", ["臼", "厶"]),
        ("厶大禾仄厶", ["厶", "大", "禾"], "仄", ["厶"]),
        ("厶大禾百厶", ["厶", "大", "禾"], "百", ["厶"]),
        ("厶臼頁", ["厶", "臼"], "頁", []),
        ("厶天乍", ["厶", "天"], "乍", []),
        ("厶亾禾生", ["厶", "亾", "禾"], "生", []),
        ("五禾乍", ["五", "禾"], "乍", []),  # mwaa
        ("止止止乍", ["止", "止", "止"], "乍", []),  # zzzaa
    ]
    for glyph_id, onset, nuc, coda in sandwiches:
        onset_atoms = [load_atom(c) for c in onset]
        nucleus = load_atom(nuc)
        coda_atoms = [load_atom(c) for c in coda] if coda else None
        dest = SYL_OUT / f"{safe_filename(glyph_id)}.svg"
        write_svg(compose_extended_v2(onset_atoms, nucleus, coda_atoms), dest)
        n += 1

    # Remaining-axis c[v]c only (one V coda letter)
    remaining = [
        ("臼子厶", "臼", "子", "厶", "tb"),  # kis
        ("并乍厶", "并", "乍", "厶", "lr"),  # paas
    ]
    for glyph_id, ini, nuc, coda, mode in remaining:
        dest = SYL_OUT / f"{safe_filename(glyph_id)}.svg"
        write_svg(
            compose_remaining_axis(load_atom(ini), load_atom(nuc), load_atom(coda), mode),
            dest,
        )
        n += 1

    # c[vc]c / c[v]cc → cluster columns (not remaining-axis)
    columns = [
        ("比彡厶", ["比"], "彡", ["厶"]),  # baams-like: c[vc]c
        ("臼子厶天", ["臼"], "子", ["厶", "天"]),  # c[v]cc
    ]
    for glyph_id, onset, nuc, coda in columns:
        onset_atoms = [load_atom(c) for c in onset]
        dest = SYL_OUT / f"{safe_filename(glyph_id)}.svg"
        write_svg(
            compose_extended_v2(onset_atoms, load_atom(nuc), [load_atom(c) for c in coda]),
            dest,
        )
        n += 1

    # cc / ccc (incl. m-as-五 cluster)
    write_svg(compose_classical(load_atom("厶"), load_atom("天"), "tb"), SYL_OUT / "厶天.svg")
    write_svg(compose_classical(load_atom("夫"), load_atom("力"), "lr"), SYL_OUT / "夫力.svg")
    write_svg(compose_classical(load_atom("厶"), load_atom("五"), "tb"), SYL_OUT / "厶五.svg")
    write_svg(
        compose_stack([load_atom("厶"), load_atom("大"), load_atom("禾")]),
        SYL_OUT / "厶大禾.svg",
    )
    write_svg(
        compose_stack([load_atom("厶"), load_atom("五"), load_atom("禾")]),
        SYL_OUT / "厶五禾.svg",
    )
    n += 5
    return n


def main() -> None:
    SYL_OUT.mkdir(parents=True, exist_ok=True)
    copy_atoms()
    a = generate_unaries()
    b = generate_classical()
    v = generate_vows_cons()
    c = generate_extended_examples()
    print(f"unaries={a} classical={b} vows_cons={v} extended={c}")
    print(f"atoms → {ATOMS_OUT}")
    print(f"syllables → {SYL_OUT}")


if __name__ == "__main__":
    main()
