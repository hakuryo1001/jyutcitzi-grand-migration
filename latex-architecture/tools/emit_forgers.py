#!/usr/bin/env python3
"""Emit the forger chapters' live facts from the current stack.

Writes latex-architecture/generated/forgers.tex and replaces the marked block
in wiki/forgers.md. Run from the repo root:

    python latex-architecture/tools/emit_forgers.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GEN = REPO / "latex-architecture" / "generated"
WIKI = REPO / "wiki" / "forgers.md"
ALL = REPO / "data" / "semanophores" / "all.json"
EXP = REPO / "data" / "semanophores" / "experimental.json"
RULES = REPO / "font" / "rules"
CONTRAST = REPO / "font" / "samples" / "contrast.json"

# The book's worked radical. Slot, thickness, mirror, and boxes are read
# from the stack so a move updates the chapters. The character stays.
WORKED = "言"
SYLLABLE = "baa"

FACES = (
    ("Sans", "source-han-sans-regular", "Sans"),
    ("Serif", "source-han-serif-regular", "Serif"),
    ("Ming", "pmingliu", "PMingLiU"),
    ("Babel", "babelstone-han", "BabelStone"),
)
THICKNESS = ("thin", "medium", "thick")

START = "<!-- generated:forgers:start -->"
END = "<!-- generated:forgers:end -->"


def num(value: float) -> str:
    text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def box4(value) -> tuple[float, float, float, float] | None:
    if (
        isinstance(value, (list, tuple))
        and len(value) == 4
        and all(isinstance(x, (int, float)) for x in value)
    ):
        return tuple(float(x) for x in value)
    return None


def corners(value) -> tuple[float, float, float, float] | None:
    """x0, y0, x1, y1 in font space, y up. Same encoding as design_grid.font."""
    return box4(value)


def cmd(name: str, body: str) -> str:
    return f"\\newcommand{{\\{name}}}{{{body}}}"


def tex_chars(text: str) -> str:
    return "".join(f"\\symbol{{\"{ord(c):X}}}" for c in text)


def tex_plain(text: str) -> str:
    return (
        text.replace("\\", "\\textbackslash{}")
        .replace("&", "\\&")
        .replace("%", "\\%")
        .replace("#", "\\#")
        .replace("_", "\\_")
    )


def edition_lines() -> list[str]:
    """Four commits, old specimen then shipping Sans. Captions come from contrast.json."""
    if not CONTRAST.exists():
        raise SystemExit(
            f"{CONTRAST.relative_to(REPO)} is missing. Run: python font/contrast/build.py"
        )
    data = json.loads(CONTRAST.read_text(encoding="utf-8"))
    rows = data.get("rows") or []
    if len(rows) != 4:
        raise SystemExit(f"{CONTRAST.name} should list four commits, found {len(rows)}")
    lines = [
        "% Old-edition specimen. Commits and placements come from font/samples/contrast.json.",
        "\\newcommand{\\ForgersEdition}{%",
        "\\small",
        "\\begin{tabular}{@{}lcc@{}}",
        "\\toprule",
        " & Old edition & Later edition \\\\",
        "\\midrule",
    ]
    for row in rows:
        cps = [int(c) for c in (row.get("commit_cps") or [])]
        if not cps:
            raise SystemExit(f"{row.get('char')} has no commit")
        drawn = tex_chars("".join(chr(c) for c in cps))
        if row.get("supported", True):
            cap_old = tex_plain(str(row.get("old_placement") or ""))
            cap_live = tex_plain(str(row.get("live_placement") or ""))
        else:
            cap_old = tex_plain(
                str(row.get("note") or "The old edition has no glyph for this radical.")
            )
            cap_live = tex_plain(str(row.get("live_placement") or ""))
        lines.append(
            f"{row['char']} & "
            "\\begin{tabular}[t]{@{}c@{}}"
            f"\\sq[Old]{{{drawn}}}\\\\[0.2em]"
            "\\footnotesize\\begin{minipage}{3.6cm}\\centering "
            f"{cap_old}\\end{{minipage}}"
            "\\end{tabular} & "
            "\\begin{tabular}[t]{@{}c@{}}"
            f"\\sq[Sans]{{{drawn}}}\\\\[0.2em]"
            "\\footnotesize\\begin{minipage}{3.6cm}\\centering "
            f"{cap_live}\\end{{minipage}}"
            "\\end{tabular} \\\\[0.75em]"
        )
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}%")
    lines.append("}")
    return lines


def count_experimental() -> int:
    if not EXP.exists():
        return 0
    data = json.loads(EXP.read_text(encoding="utf-8"))
    n = 0
    classified = data.get("classified") or {}
    for groups in classified.values():
        if not isinstance(groups, dict):
            continue
        for slot in groups.values():
            if isinstance(slot, dict):
                for lst in slot.values():
                    if isinstance(lst, list):
                        n += sum(1 for r in lst if isinstance(r, str) and len(r) == 1)
            elif isinstance(slot, list):
                n += sum(1 for r in slot if isinstance(r, str) and len(r) == 1)
    unc = data.get("unclassified") or []
    if isinstance(unc, list):
        n += sum(1 for r in unc if isinstance(r, str) and len(r) == 1)
    return n


def family_atoms(glyphs: dict) -> list[str]:
    found: list[str] = []
    for atom, entry in (glyphs.get("atoms") or {}).items():
        families = entry.get("families") if isinstance(entry, dict) else None
        if not isinstance(families, dict):
            continue
        if any(isinstance(v, dict) and "design_box" in v for v in families.values()):
            found.append(atom)
    return found


def source_of(glyphs: dict, atom: str) -> tuple[tuple[float, float, float, float], str]:
    grid = corners(glyphs["design_grid"]["font"])
    if grid is None:
        raise SystemExit("design_grid.font is not a rectangle")
    entry = (glyphs.get("atoms") or {}).get(atom) or {}
    box = corners(entry.get("design_box")) if isinstance(entry, dict) else None
    if box is None:
        return grid, "design grid"
    return box, "design box"


def unit_regions(layout: dict, wrap: str, thickness: str | None):
    """Return (sem, inner, ratio) in the unit square. ratio is None off the side wraps."""
    from build.splits import SPLIT_WRAPS, effective_ratio, inner_box_for, sem_box_for

    slot = (layout.get("slots") or {}).get(wrap) or {}
    classes = slot.get("classes") if isinstance(slot.get("classes"), dict) else {}
    inners = slot.get("inners") if isinstance(slot.get("inners"), dict) else {}
    if wrap in SPLIT_WRAPS and thickness in THICKNESS:
        sem = box4(classes.get(thickness)) or sem_box_for(layout, wrap, thickness)
        inner = box4(inners.get(thickness)) or inner_box_for(layout, wrap, thickness)
        return sem, inner, effective_ratio(layout, wrap, thickness)
    sem = None
    if thickness is not None:
        sem = box4(classes.get(thickness))
    if sem is None:
        sem = box4(slot.get("sem"))
    inner = None
    if thickness is not None:
        inner = box4(inners.get(thickness))
    if inner is None:
        inner = box4(slot.get("inner"))
    return sem, inner, None


def font_box(
    grid: tuple[float, float, float, float],
    unit: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    """Unit square (origin top, y down) → font space (x, y, w, h), y up."""
    x0, y0, x1, y1 = grid
    x, y, w, h = unit
    gw = x1 - x0
    gh = y1 - y0
    fx = x0 + x * gw
    fw = w * gw
    top = y1 - y * gh
    fh = h * gh
    return fx, top - fh, fw, fh


def wh(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """x0,y0,x1,y1 → x,y,w,h with y the bottom edge."""
    x0, y0, x1, y1 = box
    return x0, y0, x1 - x0, y1 - y0


def emit_xywh(lines: list[str], name: str, box: tuple[float, float, float, float]) -> None:
    x, y, w, h = box
    lines.append(cmd(f"{name}X", num(x)))
    lines.append(cmd(f"{name}Y", num(y)))
    lines.append(cmd(f"{name}W", num(w)))
    lines.append(cmd(f"{name}H", num(h)))


def rect(style: str, prefix: str) -> str:
    return (
        "\\draw[" + style + "] (\\" + prefix + "X,\\" + prefix + "Y) rectangle "
        "({\\" + prefix + "X+\\" + prefix + "W},{\\" + prefix + "Y+\\" + prefix + "H});"
    )


def cell(scale: str, body: list[str]) -> list[str]:
    # One command per line. A percent sign here would comment out the
    # rest of a generated line, and the picture would never close.
    return ["\\begin{cellpic}[" + scale + "]"] + body + ["\\end{cellpic}"]


def grid_text(box: tuple[float, float, float, float]) -> str:
    return "[" + ", ".join(num(v) for v in box) + "]"


def unit_text(box: tuple[float, float, float, float]) -> str:
    return ", ".join(num(v) for v in box)


def override_phrase(label: str, atoms: list[str]) -> str:
    if not atoms:
        return f"{label}: none"
    return f"{label}: {', '.join(atoms)}"


def markdown_escape(text: str) -> str:
    return text.replace("|", "\\|")


def main() -> None:
    sys.path.insert(0, str(REPO))
    sys.path.insert(0, str(REPO / "font"))
    from build.splits import starting_ratio
    from jczspec.ids import import_ids, to_ids
    from jczspec.johab import to_johab
    from jczspec.parse import parse_syllable
    from jczspec.selectors import pair_for
    from jczspec.semanophores import load_classified_inventory
    from jczspec.syllable_seat import to_johab_commit
    from jczspec.wrap_encode import encode_semanophore

    inv = load_classified_inventory(ALL)
    slots_of = inv["char_to_slots"].get(WORKED) or []
    if not slots_of:
        raise SystemExit(f"{WORKED} is not in {ALL}")
    wrap = slots_of[0]
    thickness = inv["thickness_of"].get((WORKED, wrap))
    idc = next(s["idc"] for s in inv["slots"] if s["slot"] == wrap)
    if thickness:
        placement = f"{wrap}, {thickness}, under {idc}"
    else:
        placement = f"{wrap} (one list), under {idc}"

    mirror = encode_semanophore(WORKED)
    mirror_hex = f"U+{ord(mirror):04X}"
    parse = parse_syllable(SYLLABLE)[0]
    pair = pair_for(WORKED)
    if not pair:
        raise SystemExit(f"{WORKED} has no selector pair")
    ime = to_johab_commit(parse) + pair
    ime_hex = " ".join(f"U+{ord(c):04X}" for c in ime)
    # The reader draws the joiner plus the display mirror. XeTeX consumes
    # U+E0100–U+E01EF before the pair rule can run, and the leftover
    # selector is then drawn as the letter that shares it.
    commit = to_johab(parse, wrapped_semanophore=WORKED)
    commit_hex = " ".join(f"U+{ord(c):04X}" for c in commit)
    ids = to_ids(parse, wrapped_semanophore=WORKED)
    bare = import_ids(ids)

    keys = list(THICKNESS) if thickness in THICKNESS else ["one"]
    live_key = thickness if thickness in THICKNESS else "one"

    faces: list[dict] = []
    for key, directory, label in FACES:
        glyphs = json.loads((RULES / directory / "glyphs.json").read_text(encoding="utf-8"))
        designed = json.loads((RULES / directory / "designed.json").read_text(encoding="utf-8"))
        grid = corners(glyphs["design_grid"]["font"])
        fb = corners((glyphs.get("design_grid") or {}).get("font_fb"))
        if grid is None:
            raise SystemExit(f"{label} has no design grid")
        src, kind = source_of(glyphs, WORKED)
        layout = designed.get("layout") or {}
        regions = []
        for th in keys:
            ask = None if th == "one" else th
            sem, inner, ratio = unit_regions(layout, wrap, ask)
            if sem is None:
                raise SystemExit(f"{label} {wrap} {th} has no radical region")
            regions.append(
                {
                    "key": th,
                    "sem": sem,
                    "inner": inner,
                    "ratio": ratio,
                    "sem_font": font_box(grid, sem),
                    "inner_font": font_box(grid, inner) if inner else None,
                }
            )
        faces.append(
            {
                "key": key,
                "label": label,
                "grid": grid,
                "fb": fb,
                "src": src,
                "kind": kind,
                "own": kind == "design box",
                "atoms": family_atoms(glyphs),
                "regions": regions,
            }
        )

    unique = len({r["char"] for s in inv["slots"] for r in s["records"]})
    placements = sum(len(s["records"]) for s in inv["slots"])
    experimental = count_experimental()
    starts = {th: starting_ratio(th) for th in THICKNESS}

    lines = [
        "% Generated by latex-architecture/tools/emit_forgers.py.",
        "% Inventory, the worked radical, and the design grids. Do not edit by hand.",
        "",
        cmd("ForgersRadical", WORKED),
        cmd("ForgersPlacement", placement),
        cmd("ForgersSlot", wrap),
        cmd("ForgersThickness", thickness or "one list"),
        cmd("ForgersIdc", idc),
        cmd("ForgersMirror", mirror_hex),
        cmd("ForgersIds", ids),
        cmd("ForgersIdsBare", bare),
        cmd("ForgersUnique", str(unique)),
        cmd("ForgersPlacements", str(placements)),
        cmd("ForgersSlots", str(len(inv["slots"]))),
        cmd("ForgersExperimental", str(experimental)),
        cmd("ForgersStartThin", starts["thin"]),
        cmd("ForgersStartMedium", starts["medium"]),
        cmd("ForgersStartThick", starts["thick"]),
        "\\expandafter\\newcommand\\csname ForgersCommit\\endcsname{" + tex_chars(commit) + "}",
        "",
    ]

    census = [
        "\\newcommand{\\ForgersCensus}{%",
        "\\small",
        "\\begin{tabular}{@{}llrrr@{}}",
        "\\toprule",
        "Slot & Operator & thin & medium & thick \\\\",
        "\\midrule",
    ]
    for slot in inv["slots"]:
        by = slot["by_class"]
        if by is None:
            n = len(slot["records"])
            census.append(
                f"{slot['slot']} & {slot['idc']} & \\multicolumn{{3}}{{c}}{{{n} (one list)}} \\\\"
            )
            continue
        cells = [str(len(by.get(th) or [])) for th in THICKNESS]
        census.append(f"{slot['slot']} & {slot['idc']} & " + " & ".join(cells) + " \\\\")
    census.append("\\bottomrule")
    census.append("\\end{tabular}%")
    census.append("}")
    lines.extend(census)
    lines.append("")

    share_bits = []
    for face in faces:
        ratios = [r["ratio"] for r in face["regions"]]
        if all(r is None for r in ratios):
            share_bits.append(f"{face['label']}: one radical region")
        else:
            parts = []
            for region in face["regions"]:
                if region["ratio"]:
                    parts.append(f"{region['key']} {region['ratio']}")
                else:
                    parts.append(region["key"])
            share_bits.append(face["label"] + ": " + ", ".join(parts))
    lines.append(cmd("ForgersShares", "; ".join(share_bits)))
    lines.append(
        cmd(
            "ForgersOverrideLine",
            " ".join(override_phrase(f["label"], f["atoms"]) + "." for f in faces),
        )
    )
    lines.append("")

    for face in faces:
        key = face["key"]
        lines.append(f"\\newif\\ifForgers{key}SrcOwn")
        lines.append(f"\\Forgers{key}SrcOwn" + ("true" if face["own"] else "false"))
        lines.append(cmd(f"Forgers{key}SrcKind", face["kind"]))
        lines.append(cmd(f"Forgers{key}GridText", grid_text(face["grid"])))
        emit_xywh(lines, f"Forgers{key}Grid", wh(face["grid"]))
        emit_xywh(lines, f"Forgers{key}Src", wh(face["src"]))
        live = next(r for r in face["regions"] if r["key"] == live_key)
        lines.append(cmd(f"Forgers{key}LiveRatio", live["ratio"] or "one region"))
        lines.append(cmd(f"Forgers{key}LiveSemText", unit_text(live["sem"])))
        for region in face["regions"]:
            title = region["key"].title()
            emit_xywh(lines, f"Forgers{key}{title}Sem", region["sem_font"])
            lines.append(cmd(f"Forgers{key}{title}SemText", unit_text(region["sem"])))
            lines.append(cmd(f"Forgers{key}{title}Ratio", region["ratio"] or "one region"))
            if region["inner_font"] is not None:
                emit_xywh(lines, f"Forgers{key}{title}Inner", region["inner_font"])
        lines.append("")

    worksheet = ["\\newcommand{\\ForgersWorksheets}{%"]
    for face in faces:
        key = face["key"]
        left = [
            rect("celledge", f"Forgers{key}Grid"),
            f"\\ifForgers{key}SrcOwn",
            rect("phonbox", f"Forgers{key}Src"),
            "\\fi",
        ]
        right = [
            f"\\cellglyph[{key}]{{\\ForgersCommit}}",
            rect("celledge", f"Forgers{key}Grid"),
            rect("sembox", f"Forgers{key}{live_key.title()}Sem"),
        ]
        live_inner = f"Forgers{key}{live_key.title()}Inner"
        if any(r["key"] == live_key and r["inner_font"] is not None for r in face["regions"]):
            right.append(rect("phonbox", live_inner))
        worksheet.append("\\noindent\\begin{minipage}{\\textwidth}")
        worksheet.append("\\begin{center}")
        worksheet.extend(cell("3.2", left))
        worksheet.append("\\hfill")
        worksheet.extend(cell("3.2", right))
        worksheet.append("\\end{center}")
        worksheet.append(
            "\\figcap{"
            + face["label"]
            + ". Left, the design grid \\texttt{\\Forgers"
            + key
            + "GridText}. The source rectangle is the \\Forgers"
            + key
            + "SrcKind. Right, \\ForgersRadical\\ fitted into \\ForgersPlacement. "
            + "Dashed is the radical's region. Solid is the phonetic. Share \\Forgers"
            + key
            + "LiveRatio.}"
        )
        worksheet.append("\\end{minipage}\\par\\smallskip")
    worksheet.append("}")
    lines.extend(worksheet)
    lines.append("")

    landing = [
        "\\newcommand{\\ForgersLanding}{%",
        "\\noindent\\begin{minipage}{\\textwidth}",
        "\\begin{center}",
    ]
    for i, region in enumerate(faces[0]["regions"]):
        title = region["key"].title()
        body = [rect("celledge", "ForgersSansGrid"), rect("sembox", f"ForgersSans{title}Sem")]
        if region["inner_font"] is not None:
            body.append(rect("phonbox", f"ForgersSans{title}Inner"))
        if region["key"] == live_key:
            body.insert(0, "\\cellglyph[Sans]{\\ForgersCommit}")
        if i:
            landing.append("\\hfill")
        landing.extend(cell("2.7", body))
    landing.append("\\end{center}")
    if live_key == "one":
        cap = (
            "Sans. This slot is one list. Dashed is the radical. Solid is the phonetic."
        )
    else:
        order = ", ".join(
            f"{r['key']} \\ForgersSans{r['key'].title()}Ratio" for r in faces[0]["regions"]
        )
        cap = (
            "Sans, the other thicknesses of this slot beside the live one. Left to right: "
            + order
            + ". The square is drawn at \\ForgersThickness, where \\ForgersRadical\\ sits. "
            + "Dashed is the radical. Solid is the phonetic. A foundry draws one outline; "
            + "these boxes are where the compiler puts it."
        )
    landing.append("\\figcap{" + cap + "}")
    landing.append("\\end{minipage}")
    landing.append("}")
    lines.extend(landing)
    lines.append("")
    lines.extend(edition_lines())
    lines.append("")

    GEN.mkdir(parents=True, exist_ok=True)
    tex_path = GEN / "forgers.tex"
    tex_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {tex_path}")

    md = _markdown(
        inv=inv,
        unique=unique,
        placements=placements,
        experimental=experimental,
        starts=starts,
        placement=placement,
        mirror_hex=mirror_hex,
        commit_hex=ime_hex,
        drawn_hex=commit_hex,
        ids=ids,
        bare=bare,
        faces=faces,
        share_line="; ".join(share_bits),
        keys=keys,
    )
    _replace_wiki(md)
    print(f"updated {WIKI}")
    print(f"worked {WORKED} {placement} {mirror_hex}")


def _markdown(
    *,
    inv: dict,
    unique: int,
    placements: int,
    experimental: int,
    starts: dict[str, str],
    placement: str,
    mirror_hex: str,
    commit_hex: str,
    drawn_hex: str,
    ids: str,
    bare: str,
    faces: list[dict],
    share_line: str,
    keys: list[str],
) -> str:
    rows = ["| Slot | Operator | thin | medium | thick |", "| --- | --- | ---: | ---: | ---: |"]
    for slot in inv["slots"]:
        by = slot["by_class"]
        if by is None:
            n = len(slot["records"])
            rows.append(f"| {slot['slot']} | {slot['idc']} | {n} (one list) |  |  |")
            continue
        cells = " | ".join(str(len(by.get(th) or [])) for th in THICKNESS)
        rows.append(f"| {slot['slot']} | {slot['idc']} | {cells} |")

    grid_rows = [
        "| Face | `design_grid.font` | Source rectangle for " + WORKED + " | Family source frames |",
        "| --- | --- | --- | --- |",
    ]
    fb_notes = []
    for face in faces:
        atoms = ", ".join(face["atoms"]) if face["atoms"] else "none"
        grid_rows.append(
            f"| {face['label']} | `{grid_text(face['grid'])}` | {face['kind']} | {atoms} |"
        )
        if face["fb"] is not None and face["fb"] != face["grid"]:
            fb_notes.append(
                f"{face['label']} `design_grid.font_fb` is `{grid_text(face['fb'])}`."
            )

    region_header = "| Face | " + " | ".join(keys) + " |"
    region_rule = "| --- | " + " | ".join("---" for _ in keys) + " |"
    region_rows = [region_header, region_rule]
    for face in faces:
        cells = []
        for region in face["regions"]:
            ratio = region["ratio"] or "one region"
            cells.append(f"`{unit_text(region['sem'])}` ({ratio})")
        region_rows.append("| " + face["label"] + " | " + " | ".join(cells) + " |")

    parts = [
        "Refilled from `data/semanophores/all.json`, the encoder, and each face's `glyphs.json` and `designed.json`.",
        "",
        f"**{unique}** radicals, **{placements}** placements, **{len(inv['slots'])}** slots. "
        f"The experimental queue holds **{experimental}** more, and they are not drawn.",
        "",
        "Starting shares, before a face stores its own chip: "
        + ", ".join(f"{th} {starts[th]}" for th in THICKNESS)
        + ".",
        "",
        *rows,
        "",
        f"### {WORKED}",
        "",
        f"{WORKED} is {placement}. Mirror `{mirror_hex}`. "
        f"The commit for `{SYLLABLE}` is `{commit_hex}`. "
        f"The reader draws `{drawn_hex}`, the joiner spelling, because XeTeX "
        f"consumes the variation selectors before the pair rule runs.",
        "",
        f"IDS export: `{ids}`. Import strips the structure characters and leaves `{bare}`.",
        "",
        "### Design grids",
        "",
        "Rectangles are font units, y up: `x0, y0, x1, y1`.",
        "",
        *grid_rows,
        "",
    ]
    if fb_notes:
        parts.extend(fb_notes)
        parts.append("")
    parts.extend(
        [
            f"### Class regions for {WORKED}",
            "",
            "Unit square, origin at the top left, y downward: `x, y, w, h`. "
            f"Live shares: {share_line}.",
            "",
            *region_rows,
            "",
        ]
    )
    return "\n".join(parts)


def _replace_wiki(block: str) -> None:
    if not WIKI.exists():
        raise SystemExit(f"missing {WIKI}")
    text = WIKI.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise SystemExit(f"{WIKI} is missing forger markers")
    pre, rest = text.split(START, 1)
    _, post = rest.split(END, 1)
    if not block.endswith("\n"):
        block += "\n"
    WIKI.write_text(pre + START + "\n\n" + block + "\n" + END + post, encoding="utf-8")


if __name__ == "__main__":
    main()
