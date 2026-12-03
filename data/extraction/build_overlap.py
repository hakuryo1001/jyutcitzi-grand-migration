#!/usr/bin/env python3
"""Build a self-contained page comparing component inventories with the semanophore list.

Usage (from the repo root):
    python3 data/extraction/build_overlap.py
    open data/extraction/overlap/index.html

Reads the raw pastes and the transcribed inventories. Writes one HTML file with
the glyph data embedded. Does not modify data/semanophores/all.json.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXTRACTION = Path(__file__).resolve().parent
RAW = EXTRACTION / "raw-urls"
OUT = EXTRACTION / "overlap" / "index.html"

OPERATORS = set("⿰⿱⿲⿳⿴⿵⿶⿷⿸⿹⿺⿻⿼⿽⿾⿿⿯")
SKIP_KEYS = frozenset({"note"})


def unique(glyphs: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for glyph in glyphs:
        if glyph not in seen:
            seen.add(glyph)
            out.append(glyph)
    return out


def keep_component(char: str) -> bool:
    if char == "〇":
        return True
    code = ord(char)
    if 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF:
        return False
    return code >= 0x2E80


def walk_glyphs(obj, out: list[str]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in SKIP_KEYS:
                continue
            walk_glyphs(value, out)
    elif isinstance(obj, list):
        for value in obj:
            walk_glyphs(value, out)
    elif isinstance(obj, str):
        for char in obj:
            if char.isspace() or char in OPERATORS:
                continue
            if keep_component(char):
                out.append(char)


def load_inventory(path: Path) -> list[str]:
    found: list[str] = []
    walk_glyphs(json.loads(path.read_text(encoding="utf-8")), found)
    return unique(found)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def gf0011_glyphs(cell: str) -> list[str]:
    """Pull ideographs, radicals, and strokes out of a radical cell.

    Associated forms sit in parentheses. A comma introduces a placement note
    (邑（⻏，在右）), which is not another radical.
    """
    cell = re.sub(r"[，,][^）)]*", "", cell)
    return [char for char in cell if char not in "（）()＊*、【】" and keep_component(char)]


def load_gf0011(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    roles: dict[str, list[str]] = {}
    glyphs: list[str] = []
    for line in read_text(path).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        columns = line.split("\t")
        if len(columns) < 3 or not columns[1].endswith("画"):
            continue
        role = columns[2].strip().rstrip("*")
        for glyph in gf0011_glyphs(columns[0]):
            glyphs.append(glyph)
            bucket = roles.setdefault(glyph, [])
            if role and role not in bucket:
                bucket.append(role)
    return unique(glyphs), roles


def load_gf0014(path: Path) -> tuple[list[str], list[dict], int]:
    glyphs: list[str] = []
    unencoded: list[dict] = []
    rows = 0
    for line in read_text(path).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        columns = line.split("\t")
        if len(columns) < 4 or not columns[1].isdigit():
            continue
        rows += 1
        glyph = columns[0].strip()
        if glyph.startswith("{") or any(op in glyph for op in OPERATORS):
            unencoded.append(
                {
                    "expr": glyph,
                    "index": int(columns[1]),
                    "group": int(columns[2]) if columns[2].isdigit() else columns[2],
                    "name": columns[3],
                    "examples": columns[4] if len(columns) > 4 else "",
                }
            )
            continue
        if len(glyph) == 1:
            glyphs.append(glyph)
    return unique(glyphs), unencoded, rows


def json_glyphs(path: Path, key: str) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    glyphs: list[str] = []
    for record in data["records"]:
        value = record.get(key)
        if isinstance(value, str) and len(value) == 1 and value.strip():
            glyphs.append(value)
    return unique(glyphs)


def load_kangxi(path: Path) -> tuple[list[str], dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    glyphs: list[str] = []
    unified: dict[str, str] = {}
    for record in data["records"]:
        symbol = record["radical_symbol"]
        form = record.get("standard_character_NFKC") or ""
        if len(symbol) != 1:
            continue
        glyphs.append(symbol)
        if form and form != symbol:
            unified[symbol] = form
    return unique(glyphs), unified


def is_pua(char: str) -> bool:
    code = ord(char)
    return (
        0xE000 <= code <= 0xF8FF
        or 0xF0000 <= code <= 0xFFFFD
        or 0x100000 <= code <= 0x10FFFD
    )


def load_cns(path: Path) -> list[str]:
    """Component reference rows. A later Private Use character is the font glyph.

    The last row's U+3295 is a display substitute, not the component itself.
    """
    glyphs: list[str] = []
    for line in read_text(path).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        columns = line.split("\t")
        if len(columns) < 3:
            continue
        chars = [column for column in columns[3:] if len(column) == 1]
        private = [char for char in chars if is_pua(char)]
        if private:
            glyphs.append(private[0])
        elif chars:
            glyphs.append(chars[0])
        else:
            try:
                glyphs.append(chr(int(columns[2], 16)))
            except ValueError:
                continue
    return unique(glyphs)


def ids_text(path: Path, start_at: str | None = None) -> str:
    text = read_text(path)
    if start_at and start_at in text:
        text = text[text.index(start_at) :]
    return text


def ids_operands(text: str) -> list[str]:
    """Same operand filter as download_and_complete_sources.candidates_from_fields."""
    glyphs: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        fields = re.split(r"\t+", line) if "\t" in line else re.split(r"\s+", stripped, maxsplit=3)
        use = fields[2:] if len(fields) > 2 else fields
        for field in use:
            if not any(char in OPERATORS for char in field):
                continue
            for char in field:
                if char in OPERATORS or char.isspace() or ord(char) < 0x2E80:
                    continue
                glyphs.append(char)
    return unique(glyphs)


def short_name(char: str) -> str | None:
    try:
        name = unicodedata.name(char)
    except ValueError:
        return None
    if name.startswith("CJK UNIFIED IDEOGRAPH") or name.startswith("CJK COMPATIBILITY IDEOGRAPH"):
        return None
    return name


def set_entry(set_id: str, label: str, kind: str, default_on: bool, glyphs: list[str], hint: str) -> dict:
    return {
        "id": set_id,
        "label": label,
        "kind": kind,
        "defaultOn": default_on,
        "hint": hint,
        "glyphs": glyphs,
    }


def build() -> dict:
    semanophores = load_inventory(ROOT / "data" / "semanophores" / "all.json")
    rejected = load_inventory(ROOT / "data" / "semanophores" / "rejected.json")
    gf0011, roles = load_gf0011(RAW / "gf0011_2009_all_radicals.txt")
    gf0014, unencoded, gf0014_rows = load_gf0014(RAW / "gf0014_2009_named_514.txt")
    gf3001 = json_glyphs(EXTRACTION / "GF3001_1997_components_560.json", "glyph")
    hanzifeed = json_glyphs(EXTRACTION / "HanziFeed_semantic_94.json", "glyph")
    kangxi, unified = load_kangxi(EXTRACTION / "Kangxi_radicals_214.json")
    supplement = json_glyphs(EXTRACTION / "Unicode_CJK_Radicals_Supplement_115.json", "radical_symbol")
    shuowen = json_glyphs(EXTRACTION / "Shuowen_Jiezi_radicals_540.json", "character")
    cns = load_cns(RAW / "taiwan_cns11643_component_reference.txt")
    cjkvi = ids_operands(ids_text(RAW / "cjkvi_ids.txt", "# Copyright"))
    babel = ids_operands(ids_text(RAW / "babelstone_ids.txt"))
    analysis = json_glyphs(EXTRACTION / "CJKVI_ids_analysis_component_candidates_2461.json", "glyph")

    if "忄" not in gf0011 or "⺗" not in gf0011 or "⻏" not in gf0011:
        raise SystemExit("GF 0011 parse missed a parenthetical associated form")
    if "在" in gf0011 or "右" in gf0011:
        raise SystemExit("GF 0011 parse kept a placement note")
    if gf0014_rows != 514:
        raise SystemExit(f"GF 0014 parsed {gf0014_rows} rows, expected 514")
    if not cjkvi or "木" not in cjkvi:
        raise SystemExit("CJKVI operand parse produced no 木")

    meta: dict[str, dict] = {}
    for glyph, glyph_roles in roles.items():
        meta.setdefault(glyph, {})["roles"] = glyph_roles
    for glyph, form in unified.items():
        meta.setdefault(glyph, {})["unified"] = form
    named = set(semanophores) | set(rejected) | set(gf0011) | set(gf0014) | set(gf3001)
    named |= set(hanzifeed) | set(kangxi) | set(supplement) | set(shuowen) | set(cns)
    for glyph in named:
        name = short_name(glyph)
        if name:
            meta.setdefault(glyph, {})["name"] = name

    sets = [
        set_entry("semanophores", "Your semanophores", "reference", True, semanophores, "data/semanophores/all.json"),
        set_entry("rejected", "Culled", "culled", False, rejected, "data/semanophores/rejected.json"),
        set_entry("gf0011", "GF 0011-2009 radicals", "source", True, gf0011, "Principals and parenthetical associated forms"),
        set_entry("gf0014", "GF 0014-2009 components", "source", True, gf0014, "Single-character components. Braced IDS rows are listed separately."),
        set_entry("gf3001", "GF 3001-1997 components", "source", True, gf3001, "PDF text layer. Some distinct shapes collapsed to one character."),
        set_entry("hanzifeed", "HanziFeed semantic", "source", True, hanzifeed, "94 components HanziFeed marks as semantic"),
        set_entry("supplement", "CJK Radicals Supplement", "source", True, supplement, "Unicode radical-supplement characters, not their unified twins"),
        set_entry("kangxi", "Kangxi radicals", "source", False, kangxi, "Radical-block characters. The unified form is on the detail line."),
        set_entry("shuowen", "Shuowen Jiezi radicals", "source", False, shuowen, "540 section headings"),
        set_entry("cns", "CNS 11643 components", "source", False, cns, "Mostly Private Use Area. Hide private use to set them aside."),
        set_entry("cjkvi", "CJKVI IDS operands", "source", False, cjkvi, "Terminals inside IDS expressions. Not a semanophore classification."),
        set_entry("babelstone", "BabelStone IDS operands", "source", False, babel, "Terminals inside IDS expressions. Not a semanophore classification."),
        set_entry("cjkvi_analysis", "CJKVI ids-analysis operands", "source", False, analysis, "The smaller ids-analysis.txt candidate list"),
    ]
    return {"sets": sets, "meta": meta, "unencoded": unencoded}


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Glyph set overlap</title>
<style>
  :root {
    --bg: #12161c; --panel: #1b212b; --ink: #e8e6e3; --muted: #9a9690;
    --accent: #c4a35a; --line: #3a3d44; --ok: #6bd49a; --warn: #e8a0a0;
    --miss: #8b93a7; --paper: #0e1218;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "IBM Plex Sans", system-ui, sans-serif;
    background: var(--bg); color: var(--ink);
    min-height: 100vh;
  }
  header {
    padding: 0.85rem 1.1rem 0.75rem;
    border-bottom: 1px solid var(--line);
    background: var(--panel);
  }
  header h1 { margin: 0; font-size: 1.05rem; font-weight: 600; }
  header p { margin: 0.25rem 0 0; color: var(--muted); font-size: 0.85rem; }
  .layout {
    display: grid;
    grid-template-columns: 17.5rem minmax(0, 1fr) 20rem;
    min-height: calc(100vh - 4.2rem);
  }
  aside.sources, aside.detail {
    background: var(--panel);
    padding: 0.85rem 0.9rem 1.4rem;
  }
  aside.sources { border-right: 1px solid var(--line); }
  aside.detail { border-left: 1px solid var(--line); }
  h2 {
    margin: 0.9rem 0 0.4rem;
    font-size: 0.72rem; font-weight: 600; letter-spacing: 0.04em;
    text-transform: uppercase; color: var(--muted);
  }
  .pin { font-size: 0.92rem; margin: 0.15rem 0; }
  .pin b { font-weight: 600; }
  .pin span { color: var(--muted); }
  label.source {
    display: grid;
    grid-template-columns: 1rem 1fr auto;
    gap: 0.4rem;
    align-items: start;
    margin: 0.35rem 0;
    font-size: 0.88rem;
  }
  label.source small { display: block; color: var(--muted); font-size: 0.72rem; }
  label.source .n { color: var(--muted); font-variant-numeric: tabular-nums; }
  main { padding: 0.85rem 1rem 2rem; }
  .stats { display: flex; flex-wrap: wrap; gap: 0.45rem; }
  .stats button {
    appearance: none; border: 1px solid var(--line); background: var(--paper);
    color: var(--ink); border-radius: 6px; padding: 0.4rem 0.65rem;
    font: inherit; text-align: left; cursor: pointer; min-width: 8.5rem;
  }
  .stats button strong { display: block; font-size: 1.15rem; font-variant-numeric: tabular-nums; }
  .stats button span { color: var(--muted); font-size: 0.75rem; }
  .stats button[aria-pressed="true"] { border-color: var(--accent); background: #2a2418; }
  .tools { display: flex; flex-wrap: wrap; gap: 0.6rem; align-items: center; margin: 0.7rem 0; }
  .tools input[type="search"] {
    flex: 1; min-width: 12rem;
    background: var(--paper); color: var(--ink);
    border: 1px solid var(--line); border-radius: 4px;
    padding: 0.4rem 0.55rem; font: inherit;
  }
  .tools label, .diagram-bar label { color: var(--muted); font-size: 0.85rem; }
  #fold-note, .diagram .note { color: var(--muted); font-size: 0.78rem; }
  .diagram { margin: 0.2rem 0 0.9rem; }
  .diagram-bar { display: flex; flex-wrap: wrap; gap: 0.7rem; align-items: center; }
  .diagram-bar h2 { margin: 0; }
  .diagram-bar button, .pick-actions button, .pager button, .expr button.more {
    appearance: none; background: var(--paper); color: var(--ink);
    border: 1px solid var(--line); border-radius: 4px; padding: 0.25rem 0.55rem; font: inherit; cursor: pointer;
  }
  .diagram-bar button:disabled { opacity: 0.45; cursor: default; }
  .venn-svg { width: 100%; max-width: 36rem; height: auto; display: block; }
  .venn-svg text {
    font-family: "IBM Plex Sans", system-ui, sans-serif;
    font-size: 13px; fill: var(--ink); pointer-events: none;
  }
  .hit { cursor: pointer; fill: transparent; pointer-events: all; }
  .hit:hover, .hit.on { fill: rgba(196, 163, 90, 0.38); }
  .hit.on { fill: rgba(196, 163, 90, 0.62); }
  .legend { display: flex; flex-wrap: wrap; gap: 0.75rem; margin: 0.4rem 0 0; color: var(--muted); font-size: 0.8rem; }
  .legend i {
    display: inline-block; width: 0.65rem; height: 0.65rem; border-radius: 50%;
    margin-right: 0.28rem; vertical-align: -1px;
  }
  .upset { display: flex; flex-direction: column; gap: 0.3rem; max-width: 42rem; }
  .upset button {
    appearance: none; display: grid; grid-template-columns: minmax(7.5rem, 16rem) minmax(4rem, 1fr) auto;
    gap: 0.55rem; align-items: center; text-align: left;
    background: var(--paper); color: var(--ink); border: 1px solid var(--line);
    border-radius: 6px; padding: 0.32rem 0.5rem; font: inherit; cursor: pointer;
  }
  .upset button[aria-pressed="true"] { border-color: var(--accent); background: #2a2418; }
  .upset .who { font-size: 0.82rem; }
  .upset .bar { height: 0.5rem; background: #2a2418; border-radius: 99px; overflow: hidden; }
  .upset button[aria-pressed="true"] .bar { background: #3a3326; }
  .upset .bar span { display: block; height: 100%; background: var(--accent); border-radius: 99px; }
  .upset .num { font-variant-numeric: tabular-nums; color: var(--muted); }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(4.6rem, 1fr));
    gap: 0.35rem;
    user-select: none;
  }
  .cell {
    appearance: none; width: 100%;
    background: var(--paper); color: var(--ink);
    border: 1px solid var(--line); border-radius: 6px;
    padding: 0.35rem 0.2rem 0.3rem; cursor: pointer; font: inherit;
  }
  .cell .g {
    font-family: "Songti SC", "Source Han Serif SC", "Noto Serif CJK SC", "PingFang SC", serif;
    font-size: 1.85rem; line-height: 1.15;
  }
  .cell .cp { display: block; color: var(--muted); font-size: 0.62rem; letter-spacing: 0.02em; }
  .cell .mark { display: block; font-size: 0.62rem; margin-top: 0.1rem; }
  .cell.shipped .mark { color: var(--ok); }
  .cell.missing .mark { color: var(--miss); }
  .cell.culled .mark, .cell.both .mark { color: var(--warn); }
  .cell.copied .mark, .expr.copied small { color: var(--accent); }
  .cell[aria-pressed="true"] { border-color: var(--accent); }
  .cell.in-list { box-shadow: inset 0 0 0 2px var(--accent); }
  .cell { touch-action: none; }
  .pager { display: flex; gap: 0.5rem; align-items: center; margin: 0.7rem 0 1.1rem; color: var(--muted); font-size: 0.85rem; }
  .pick { margin-top: 1.2rem; padding-top: 0.8rem; border-top: 1px solid var(--line); }
  .pick h2 span { color: var(--muted); font-weight: 500; letter-spacing: 0; }
  .pick textarea {
    width: 100%; min-height: 6.5rem; resize: vertical;
    background: var(--paper); color: var(--ink);
    border: 1px solid var(--line); border-radius: 6px;
    padding: 0.45rem 0.5rem;
    font: 1.35rem/1.45 "Songti SC", "Source Han Serif SC", "Noto Serif CJK SC", "PingFang SC", serif;
  }
  .pick-actions { display: flex; flex-wrap: wrap; gap: 0.35rem; margin-top: 0.45rem; }
  .empty { color: var(--muted); padding: 1rem 0; }
  .detail .big {
    font-family: "Songti SC", "Source Han Serif SC", "Noto Serif CJK SC", "PingFang SC", serif;
    font-size: 4.5rem; line-height: 1.1; margin: 0.2rem 0;
  }
  .detail p { margin: 0.3rem 0; font-size: 0.88rem; }
  .detail .muted, .expr small { color: var(--muted); }
  .membership { margin: 0.4rem 0 0; padding-left: 1.1rem; }
  .membership li { margin: 0.15rem 0; }
  .unencoded h2 { margin-top: 0.2rem; }
  .exprs { display: flex; flex-wrap: wrap; gap: 0.4rem; }
  .expr {
    appearance: none; text-align: left; color: inherit; font: inherit; cursor: pointer;
    border: 1px solid var(--line); border-radius: 6px; background: var(--paper);
    padding: 0.4rem 0.55rem; max-width: 16rem;
  }
  .expr .g {
    font-family: "Songti SC", "Source Han Serif SC", "Noto Serif CJK SC", "PingFang SC", serif;
    font-size: 1.35rem;
  }
  @media (max-width: 960px) {
    .layout { grid-template-columns: 1fr; }
    aside.sources, aside.detail { border: 0; border-bottom: 1px solid var(--line); }
  }
</style>
</head>
<body>
<header>
  <h1>Glyph set overlap</h1>
  <p>Extracted component inventories against your semanophore list. Click a box to copy its character. Drag across boxes to add them to a list you can copy. A character in the radical block is not the same character as its unified form.</p>
</header>
<div class="layout">
  <aside class="sources">
    <h2>Reference</h2>
    <p class="pin" id="pin-ref"></p>
    <p class="pin" id="pin-culled"></p>
    <h2>Sources</h2>
    <div id="source-list"></div>
  </aside>
  <main>
    <div class="stats" id="stats"></div>
    <div class="tools">
      <input id="search" type="search" placeholder="Glyph, several glyphs, or code point" autocomplete="off"/>
      <label><input id="hide-pua" type="checkbox" checked/> Hide private use</label>
      <label title="Treat Kangxi radicals and CJK compatibility ideographs as their unified characters. Radical-supplement forms such as 氵 and 扌 stay separate."><input id="fold" type="checkbox"/> Fold lookalikes</label>
      <span id="fold-note"></span>
    </div>
    <section class="diagram" id="diagram-panel">
      <div class="diagram-bar">
        <h2>Overlap</h2>
        <label><input id="include-ref" type="checkbox" checked/> Your semanophores</label>
        <button type="button" id="region-clear">Clear</button>
      </div>
      <div id="diagram"></div>
    </section>
    <div class="grid" id="grid"></div>
    <div class="pager" id="pager"></div>
    <section class="unencoded" id="unencoded"></section>
  </main>
  <aside class="detail">
    <div id="detail">
      <h2>Glyph</h2>
      <p class="muted">Select a character.</p>
    </div>
    <div class="pick">
      <h2>Copy list <span id="pick-count">0</span></h2>
      <textarea id="pick-text" rows="4" placeholder='Characters are added as "山", "巾".'></textarea>
      <div class="pick-actions">
        <button type="button" id="pick-copy">Copy</button>
        <button type="button" id="pick-clear">Clear</button>
        <button type="button" id="pick-all">Add all in this filter</button>
      </div>
    </div>
  </aside>
</div>
<script>
const DATA = /*__DATA__*/;

const byId = Object.fromEntries(DATA.sets.map(s => [s.id, s]));
const ref = new Set(byId.semanophores.glyphs);
const culled = new Set(byId.rejected.glyphs);
const membership = new Map();
for (const set of DATA.sets) {
  for (const glyph of set.glyphs) {
    if (!membership.has(glyph)) membership.set(glyph, []);
    membership.get(glyph).push(set.label);
  }
}

const SHORT = {
  semanophores: "Yours",
  rejected: "Culled",
  gf0011: "GF 0011",
  gf0014: "GF 0014",
  gf3001: "GF 3001",
  hanzifeed: "HanziFeed",
  supplement: "Supplement",
  kangxi: "Kangxi",
  shuowen: "Shuowen",
  cns: "CNS",
  cjkvi: "CJKVI",
  babelstone: "BabelStone",
  cjkvi_analysis: "CJKVI analysis",
};
const STROKES = ["#c4a35a", "#6bd49a", "#8eb4ff"];
const SVG_NS = "http://www.w3.org/2000/svg";
const UPSET_CAP = 12;

const sourceList = document.getElementById("source-list");
const statsEl = document.getElementById("stats");
const gridEl = document.getElementById("grid");
const pagerEl = document.getElementById("pager");
const detailEl = document.getElementById("detail");
const searchEl = document.getElementById("search");
const hidePuaEl = document.getElementById("hide-pua");
const foldEl = document.getElementById("fold");
const foldNote = document.getElementById("fold-note");
const includeRefEl = document.getElementById("include-ref");
const regionClear = document.getElementById("region-clear");
const diagramEl = document.getElementById("diagram");
const pickText = document.getElementById("pick-text");
const pickCount = document.getElementById("pick-count");
const pickCopy = document.getElementById("pick-copy");
const pickClear = document.getElementById("pick-clear");
const pickAll = document.getElementById("pick-all");
const PAGE = 180;
let filter = "missing";
let page = 0;
let current = [];
let pageSlice = [];
let picked = null;
let copied = null;
let copiedTimer = 0;
let aliasIndex = new Map();
let regionIds = null;
let diagramKey = null;
let anchor = null;
let drag = null;
let suppressClick = false;
let pickList = [];
let pickSet = new Set();

function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text);
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.left = "-9999px";
  document.body.append(area);
  area.select();
  document.execCommand("copy");
  area.remove();
  return Promise.resolve();
}

function rememberCopy(text) {
  copied = text;
  clearTimeout(copiedTimer);
  copiedTimer = setTimeout(() => { copied = null; render(); }, 800);
}

document.getElementById("pin-ref").innerHTML =
  "<b>Your semanophores</b> <span>" + byId.semanophores.glyphs.length + "</span>";
document.getElementById("pin-culled").innerHTML =
  "<b>Culled</b> <span>" + byId.rejected.glyphs.length + "</span>";

for (const set of DATA.sets) {
  if (set.kind !== "source") continue;
  const label = document.createElement("label");
  label.className = "source";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.checked = set.defaultOn;
  box.dataset.id = set.id;
  box.addEventListener("change", () => { page = 0; render(); });
  const text = document.createElement("span");
  text.innerHTML = set.label + "<small>" + set.hint + "</small>";
  const count = document.createElement("span");
  count.className = "n";
  count.textContent = String(set.glyphs.length);
  label.append(box, text, count);
  sourceList.append(label);
}

const FILTERS = [
  ["included", "In your list"],
  ["missing", "Missing from your list"],
  ["only", "Only in your list"],
  ["culled", "Already culled"],
];

function selectedIds() {
  return [...sourceList.querySelectorAll("input:checked")].map(el => el.dataset.id);
}

function diagramSets() {
  const sets = [];
  if (includeRefEl.checked) sets.push(byId.semanophores);
  for (const id of selectedIds()) sets.push(byId[id]);
  return sets;
}

function isLookalike(glyph) {
  const code = glyph.codePointAt(0);
  return (code >= 0x2F00 && code <= 0x2FD5)
    || (code >= 0xF900 && code <= 0xFAFF)
    || (code >= 0x2F800 && code <= 0x2FA1F);
}

function canonical(glyph) {
  if (!foldEl.checked || !isLookalike(glyph)) return glyph;
  const next = glyph.normalize("NFKC");
  if ([...next].length !== 1 || next === glyph) return glyph;
  return next;
}

function asView(glyphs) {
  if (!foldEl.checked) return glyphs;
  const seen = new Set();
  const out = [];
  for (const glyph of glyphs) {
    const key = canonical(glyph);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(key);
  }
  return out;
}

function rebuildAliases() {
  aliasIndex = new Map();
  if (!foldEl.checked) return;
  for (const set of DATA.sets) {
    for (const glyph of set.glyphs) {
      const key = canonical(glyph);
      let list = aliasIndex.get(key);
      if (!list) {
        list = [];
        aliasIndex.set(key, list);
      }
      if (!list.includes(glyph)) list.push(glyph);
    }
  }
}

function viewHas(rawSet, glyph) {
  if (rawSet.has(glyph)) return true;
  if (!foldEl.checked) return false;
  const forms = aliasIndex.get(glyph);
  if (!forms) return false;
  for (const raw of forms) if (rawSet.has(raw)) return true;
  return false;
}

function labelsFor(glyph) {
  if (!foldEl.checked) return membership.get(glyph) || [];
  const forms = aliasIndex.get(glyph) || [glyph];
  const labels = [];
  for (const raw of forms) {
    for (const label of membership.get(raw) || []) {
      if (!labels.includes(label)) labels.push(label);
    }
  }
  return labels;
}

function universe() {
  const glyphs = new Set();
  for (const id of selectedIds()) {
    for (const glyph of asView(byId[id].glyphs)) glyphs.add(glyph);
  }
  return glyphs;
}

function foldedInView() {
  const seen = new Set();
  let count = 0;
  const lists = [byId.semanophores.glyphs, byId.rejected.glyphs];
  for (const id of selectedIds()) lists.push(byId[id].glyphs);
  for (const glyphs of lists) {
    for (const glyph of glyphs) {
      if (seen.has(glyph)) continue;
      seen.add(glyph);
      if (canonical(glyph) !== glyph) count += 1;
    }
  }
  return count;
}

function isPua(glyph) {
  const code = glyph.codePointAt(0);
  return (code >= 0xE000 && code <= 0xF8FF)
    || (code >= 0xF0000 && code <= 0xFFFFD)
    || (code >= 0x100000 && code <= 0x10FFFD);
}

function codePoint(glyph) {
  return "U+" + glyph.codePointAt(0).toString(16).toUpperCase().padStart(4, "0");
}

function markOf(glyph) {
  const shipped = viewHas(ref, glyph);
  const dropped = viewHas(culled, glyph);
  if (shipped && dropped) return ["both", "culled · also shipped"];
  if (dropped) return ["culled", "culled"];
  if (shipped) return ["shipped", "in your list"];
  return ["missing", "missing"];
}

function matchesRaw(glyph, query) {
  if (!query) return true;
  const hex = query.replace(/^U\+/i, "");
  if (/^[0-9A-Fa-f]{4,6}$/.test(hex) && codePoint(glyph).endsWith(hex.toUpperCase())) return true;
  if ([...query].includes(glyph)) return true;
  const meta = DATA.meta[glyph] || {};
  if (meta.unified && [...query].includes(meta.unified)) return true;
  if ((meta.roles || []).some(role => role.includes(query))) return true;
  if (meta.name && meta.name.toLowerCase().includes(query.toLowerCase())) return true;
  return false;
}

function matches(glyph, query) {
  if (matchesRaw(glyph, query)) return true;
  const forms = aliasIndex.get(glyph);
  if (!forms) return false;
  return forms.some(raw => raw !== glyph && matchesRaw(raw, query));
}

function bucket(glyphs, query) {
  const hide = hidePuaEl.checked;
  const out = [];
  for (const glyph of glyphs) {
    if (hide && isPua(glyph)) continue;
    if (!matches(glyph, query)) continue;
    out.push(glyph);
  }
  out.sort((a, b) => a.codePointAt(0) - b.codePointAt(0));
  return out;
}

function shortName(set) {
  return SHORT[set.id] || set.label;
}

function regionName(sets, bits) {
  const names = bits.map(index => shortName(sets[index]));
  if (names.length === 1) return names[0] + " only";
  if (names.length === sets.length) return names.join(" ∩ ");
  return names.join(" ∩ ") + " only";
}

function bitsOf(mask, width) {
  const bits = [];
  for (let index = 0; index < width; index += 1) {
    if (mask & (1 << index)) bits.push(index);
  }
  return bits;
}

function activeMask(sets) {
  if (!regionIds || !regionIds.length) return null;
  if (regionIds.some(id => !sets.some(set => set.id === id))) return null;
  let mask = 0;
  sets.forEach((set, index) => {
    if (regionIds.includes(set.id)) mask |= 1 << index;
  });
  return mask;
}

function presenceOf(sets) {
  const found = new Map();
  const hide = hidePuaEl.checked;
  sets.forEach((set, index) => {
    const bit = 1 << index;
    for (const glyph of asView(set.glyphs)) {
      if (hide && isPua(glyph)) continue;
      found.set(glyph, (found.get(glyph) || 0) | bit);
    }
  });
  return found;
}

function countMasks(presence) {
  const counts = new Map();
  for (const mask of presence.values()) counts.set(mask, (counts.get(mask) || 0) + 1);
  return counts;
}

function glyphsWithMask(presence, mask) {
  const out = [];
  for (const [glyph, glyphMask] of presence) {
    if (glyphMask === mask) out.push(glyph);
  }
  return out;
}

function toggleRegion(ids) {
  const same = regionIds
    && regionIds.length === ids.length
    && regionIds.every(id => ids.includes(id));
  regionIds = same ? null : ids.slice();
  page = 0;
  render();
}

function svgEl(name, attrs) {
  const node = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, String(value));
  return node;
}

function vennCircles(count) {
  if (count === 1) return [{ x: 110, y: 110, r: 78 }];
  if (count === 2) return [{ x: 112, y: 116, r: 74 }, { x: 206, y: 116, r: 74 }];
  return [
    { x: 118, y: 108, r: 70 },
    { x: 208, y: 108, r: 70 },
    { x: 163, y: 172, r: 70 },
  ];
}

function vennViewBox(circles) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const circle of circles) {
    minX = Math.min(minX, circle.x - circle.r);
    minY = Math.min(minY, circle.y - circle.r);
    maxX = Math.max(maxX, circle.x + circle.r);
    maxY = Math.max(maxY, circle.y + circle.r);
  }
  const pad = 18;
  return (minX - pad) + " " + (minY - pad) + " " + (maxX - minX + pad * 2) + " " + (maxY - minY + pad * 2);
}

function labelPoint(circles, bits) {
  if (bits.length === 1) {
    const circle = circles[bits[0]];
    if (circles.length === 1) return { x: circle.x, y: circle.y };
    let ox = 0;
    let oy = 0;
    let others = 0;
    for (let index = 0; index < circles.length; index += 1) {
      if (index === bits[0]) continue;
      ox += circles[index].x;
      oy += circles[index].y;
      others += 1;
    }
    ox /= others;
    oy /= others;
    const dx = circle.x - ox;
    const dy = circle.y - oy;
    const len = Math.hypot(dx, dy) || 1;
    return { x: circle.x + (dx / len) * circle.r * 0.45, y: circle.y + (dy / len) * circle.r * 0.45 };
  }
  let x = 0;
  let y = 0;
  for (const index of bits) {
    x += circles[index].x;
    y += circles[index].y;
  }
  x /= bits.length;
  y /= bits.length;
  for (let index = 0; index < circles.length; index += 1) {
    if (bits.includes(index)) continue;
    const dx = x - circles[index].x;
    const dy = y - circles[index].y;
    const len = Math.hypot(dx, dy) || 1;
    x += (dx / len) * 26;
    y += (dy / len) * 26;
  }
  return { x, y };
}

function holeClip(id, excluded) {
  let path = "M -200 -200 H 1200 V 1200 H -200 Z";
  for (const circle of excluded) {
    path += " M " + (circle.x - circle.r) + " " + circle.y
      + " a " + circle.r + " " + circle.r + " 0 1 0 " + (circle.r * 2) + " 0"
      + " a " + circle.r + " " + circle.r + " 0 1 0 " + (-circle.r * 2) + " 0";
  }
  const clip = svgEl("clipPath", { id: id, clipPathUnits: "userSpaceOnUse" });
  const shape = svgEl("path", { d: path });
  shape.setAttribute("clip-rule", "evenodd");
  clip.append(shape);
  return clip;
}

function buildHit(defs, circles, bits) {
  const included = bits.map(index => circles[index]);
  const excluded = circles.filter((_, index) => !bits.includes(index));
  const rect = svgEl("rect", { x: -200, y: -200, width: 1400, height: 1400, class: "hit" });
  const clips = [];
  included.forEach((circle, index) => {
    const id = "in-" + bits.join("") + "-" + index;
    const clip = svgEl("clipPath", { id: id, clipPathUnits: "userSpaceOnUse" });
    clip.append(svgEl("circle", { cx: circle.x, cy: circle.y, r: circle.r }));
    clips.push(clip);
  });
  if (excluded.length) clips.push(holeClip("out-" + bits.join(""), excluded));
  let node = rect;
  for (const clip of clips) {
    defs.append(clip);
    const group = svgEl("g");
    group.setAttribute("clip-path", "url(#" + clip.getAttribute("id") + ")");
    group.append(node);
    node = group;
  }
  return { root: node, target: rect };
}

function renderVenn(sets, counts) {
  const circles = vennCircles(sets.length);
  const svg = svgEl("svg", { viewBox: vennViewBox(circles), class: "venn-svg", role: "group" });
  svg.setAttribute("aria-label", "Overlap diagram");
  const defs = svgEl("defs");
  svg.append(defs);
  circles.forEach((circle, index) => {
    svg.append(svgEl("circle", {
      cx: circle.x,
      cy: circle.y,
      r: circle.r,
      fill: STROKES[index],
      "fill-opacity": "0.14",
      stroke: STROKES[index],
      "stroke-width": "1.5",
      "pointer-events": "none",
    }));
  });
  const width = sets.length;
  const total = 1 << width;
  for (let mask = 1; mask < total; mask += 1) {
    const bits = bitsOf(mask, width);
    const ids = bits.map(index => sets[index].id);
    const selected = regionIds
      && regionIds.length === ids.length
      && ids.every(id => regionIds.includes(id));
    const { root, target } = buildHit(defs, circles, bits);
    if (selected) target.setAttribute("class", "hit on");
    const name = regionName(sets, bits);
    const count = counts.get(mask) || 0;
    root.setAttribute("role", "button");
    root.setAttribute("tabindex", "0");
    root.setAttribute("aria-label", name + ", " + count);
    root.setAttribute("aria-pressed", String(!!selected));
    root.setAttribute("data-region", ids.join(","));
    root.addEventListener("click", () => toggleRegion(ids));
    root.addEventListener("keydown", event => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      toggleRegion(ids);
    });
    svg.append(root);
    const at = labelPoint(circles, bits);
    const text = svgEl("text", {
      x: at.x,
      y: at.y,
      "text-anchor": "middle",
      "dominant-baseline": "central",
    });
    text.textContent = String(count);
    svg.append(text);
  }
  diagramEl.append(svg);
  const legend = document.createElement("div");
  legend.className = "legend";
  sets.forEach((set, index) => {
    const item = document.createElement("span");
    const swatch = document.createElement("i");
    swatch.style.background = STROKES[index];
    item.append(swatch, document.createTextNode(shortName(set)));
    legend.append(item);
  });
  diagramEl.append(legend);
  const note = document.createElement("p");
  note.className = "note";
  note.textContent = "Numbers are exact. The circles are a map of the regions, not a scale of their size.";
  diagramEl.append(note);
}

function renderUpset(sets, counts) {
  const rows = [...counts.entries()].filter(([, count]) => count > 0);
  rows.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  const active = activeMask(sets);
  let shown = rows.slice(0, UPSET_CAP);
  if (active && !shown.some(([mask]) => mask === active)) {
    const found = rows.find(([mask]) => mask === active);
    if (found) shown = [found, ...shown.slice(0, UPSET_CAP - 1)];
  }
  const max = shown.reduce((peak, [, count]) => Math.max(peak, count), 1);
  const list = document.createElement("div");
  list.className = "upset";
  for (const [mask, count] of shown) {
    const bits = bitsOf(mask, sets.length);
    const ids = bits.map(index => sets[index].id);
    const selected = regionIds
      && regionIds.length === ids.length
      && ids.every(id => regionIds.includes(id));
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-pressed", String(!!selected));
    button.setAttribute("data-region", ids.join(","));
    button.title = bits.map(index => sets[index].label).join(" ∩ ");
    const who = document.createElement("span");
    who.className = "who";
    who.textContent = regionName(sets, bits);
    const bar = document.createElement("span");
    bar.className = "bar";
    const fill = document.createElement("span");
    fill.style.width = Math.max(1.5, (count / max) * 100) + "%";
    bar.append(fill);
    const num = document.createElement("span");
    num.className = "num";
    num.textContent = String(count);
    button.append(who, bar, num);
    button.addEventListener("click", () => toggleRegion(ids));
    list.append(button);
  }
  diagramEl.append(list);
  const note = document.createElement("p");
  note.className = "note";
  note.textContent = rows.length > UPSET_CAP
    ? "Showing " + shown.length + " of " + rows.length + " exact overlaps. Uncheck sources to draw circles."
    : "Each row is the characters in every named set and in none of the others. Uncheck sources to draw circles.";
  diagramEl.append(note);
}

function renderDiagram(sets, presence) {
  diagramEl.replaceChildren();
  if (!sets.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "Turn on a source, or keep your list in the diagram.";
    diagramEl.append(empty);
    return;
  }
  const counts = countMasks(presence);
  if (sets.length <= 3) renderVenn(sets, counts);
  else renderUpset(sets, counts);
}

function glyphsInPickText(text) {
  const out = [];
  const pattern = /"(?:\\.|[^"\\])*"|[^"\s,]+/g;
  let match;
  while ((match = pattern.exec(text))) {
    const token = match[0];
    if (token.charAt(0) === '"') {
      try {
        const value = JSON.parse(token);
        if (typeof value === "string") out.push(...value);
      } catch (error) {
        continue;
      }
    } else {
      out.push(...token);
    }
  }
  return out;
}

function readPickBox() {
  const next = [];
  const seen = new Set();
  for (const glyph of glyphsInPickText(pickText.value)) {
    if (seen.has(glyph)) continue;
    seen.add(glyph);
    next.push(glyph);
  }
  pickList = next;
  pickSet = new Set(next);
}

function writePickBox() {
  const text = pickList.map(glyph => JSON.stringify(glyph)).join(", ");
  if (pickText.value !== text) pickText.value = text;
  pickCount.textContent = String(pickList.length);
}

function addPicked(glyphs) {
  readPickBox();
  let changed = false;
  for (const glyph of glyphs) {
    if (pickSet.has(glyph)) continue;
    pickSet.add(glyph);
    pickList.push(glyph);
    changed = true;
  }
  writePickBox();
  if (changed) render();
  return changed;
}

function addRange(from, to) {
  const start = pageSlice.indexOf(from);
  const end = pageSlice.indexOf(to);
  if (start < 0 || end < 0) return addPicked([to]);
  const lo = Math.min(start, end);
  const hi = Math.max(start, end);
  return addPicked(pageSlice.slice(lo, hi + 1));
}

function render() {
  rebuildAliases();
  if (picked && canonical(picked) !== picked) picked = canonical(picked);
  const query = searchEl.value.trim();
  const sets = diagramSets();
  const diagramNow = sets.map(set => set.id).join("|");
  if (diagramKey !== null && diagramNow !== diagramKey) regionIds = null;
  diagramKey = diagramNow;
  const presence = presenceOf(sets);
  const have = universe();
  const included = [];
  const missing = [];
  const dropped = [];
  for (const glyph of have) {
    if (viewHas(ref, glyph)) included.push(glyph);
    else missing.push(glyph);
    if (viewHas(culled, glyph)) dropped.push(glyph);
  }
  const only = asView(byId.semanophores.glyphs).filter(glyph => !have.has(glyph));
  const pools = { included, missing, only, culled: dropped };
  const counts = {
    included: bucket(included, "").length,
    missing: bucket(missing, "").length,
    only: bucket(only, "").length,
    culled: bucket(dropped, "").length,
  };
  statsEl.replaceChildren();
  for (const [id, label] of FILTERS) {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-pressed", String(!regionIds && id === filter));
    const strong = document.createElement("strong");
    strong.textContent = String(counts[id]);
    const span = document.createElement("span");
    span.textContent = label;
    button.append(strong, span);
    button.addEventListener("click", () => {
      filter = id;
      regionIds = null;
      page = 0;
      render();
    });
    statsEl.append(button);
  }
  const mask = activeMask(sets);
  const pool = mask === null ? pools[filter] : glyphsWithMask(presence, mask);
  current = bucket(pool, query);
  const pages = Math.max(1, Math.ceil(current.length / PAGE));
  if (page >= pages) page = pages - 1;
  pageSlice = current.slice(page * PAGE, page * PAGE + PAGE);
  gridEl.replaceChildren();
  if (!pageSlice.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = regionIds
      ? "Nothing in this overlap."
      : have.size || filter === "only"
        ? "Nothing in this filter."
        : "Turn on a source to compare it with your list.";
    gridEl.append(empty);
  }
  for (const glyph of pageSlice) {
    const [kind, mark] = markOf(glyph);
    const twins = (aliasIndex.get(glyph) || []).filter(raw => raw !== glyph);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "cell " + kind + (glyph === copied ? " copied" : "");
    if (pickSet.has(glyph)) button.classList.add("in-list");
    button.title = (pickSet.has(glyph) ? "In the copy list · " : "Copy ") + glyph;
    button.setAttribute("aria-pressed", String(glyph === picked));
    button.setAttribute("data-glyph", glyph);
    const face = document.createElement("span");
    face.className = "g";
    face.textContent = glyph;
    const cp = document.createElement("span");
    cp.className = "cp";
    cp.textContent = codePoint(glyph) + (twins.length ? " · " + twins.join("") : "");
    const tag = document.createElement("span");
    tag.className = "mark";
    tag.textContent = glyph === copied ? "copied" : mark;
    button.append(face, cp, tag);
    button.addEventListener("click", event => {
      if (suppressClick) {
        suppressClick = false;
        return;
      }
      if (event.shiftKey) {
        const from = anchor;
        anchor = glyph;
        picked = glyph;
        const changed = from ? addRange(from, glyph) : addPicked([glyph]);
        if (!changed) render();
        return;
      }
      anchor = glyph;
      copyText(glyph);
      picked = glyph;
      rememberCopy(glyph);
      render();
    });
    gridEl.append(button);
  }
  pagerEl.replaceChildren();
  const prev = document.createElement("button");
  prev.type = "button";
  prev.textContent = "Previous";
  prev.disabled = page === 0;
  prev.addEventListener("click", () => { page -= 1; render(); });
  const next = document.createElement("button");
  next.type = "button";
  next.textContent = "Next";
  next.disabled = page >= pages - 1;
  next.addEventListener("click", () => { page += 1; render(); });
  const label = document.createElement("span");
  const start = current.length ? page * PAGE + 1 : 0;
  const end = Math.min(current.length, page * PAGE + PAGE);
  label.textContent = start + "–" + end + " of " + current.length
    + " · page " + (page + 1) + " of " + pages
    + (regionIds ? " · overlap region" : "");
  pagerEl.append(prev, next, label);
  renderDiagram(sets, presence);
  foldNote.textContent = foldEl.checked
    ? (foldedInView() ? "Hides " + foldedInView() + " compatibility twins." : "No compatibility twins in this view.")
    : "";
  regionClear.disabled = !regionIds;
  renderUnencoded(query);
  if (picked) showDetail(picked);
}

function showDetail(glyph) {
  const meta = DATA.meta[glyph] || {};
  const mark = markOf(glyph)[1];
  const forms = foldEl.checked ? (aliasIndex.get(glyph) || [glyph]) : [glyph];
  detailEl.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = "Glyph";
  const big = document.createElement("p");
  big.className = "big";
  big.textContent = glyph;
  const cp = document.createElement("p");
  cp.textContent = codePoint(glyph) + " · " + mark;
  detailEl.append(heading, big, cp);
  if (meta.name) {
    const name = document.createElement("p");
    name.className = "muted";
    name.textContent = meta.name;
    detailEl.append(name);
  }
  if (meta.unified && !foldEl.checked) {
    const line = document.createElement("p");
    const where = viewHas(ref, meta.unified) ? "in your list" : "not in your list";
    line.textContent = "Unified form " + meta.unified + " (" + codePoint(meta.unified) + "), " + where + ".";
    detailEl.append(line);
  }
  for (const raw of forms) {
    if (raw === glyph) continue;
    const rawMeta = DATA.meta[raw] || {};
    const where = (membership.get(raw) || []).join(", ") || "in none of the loaded sets";
    const line = document.createElement("p");
    line.textContent = "Also " + raw + " (" + codePoint(raw)
      + (rawMeta.name ? ", " + rawMeta.name : "")
      + "), " + where + ".";
    detailEl.append(line);
  }
  const roles = [];
  for (const raw of forms) {
    for (const role of ((DATA.meta[raw] || {}).roles) || []) {
      if (!roles.includes(role)) roles.push(role);
    }
  }
  if (roles.length) {
    const line = document.createElement("p");
    line.textContent = "GF 0011: " + roles.join(", ");
    detailEl.append(line);
  }
  const list = document.createElement("ul");
  list.className = "membership";
  for (const label of labelsFor(glyph)) {
    const item = document.createElement("li");
    item.textContent = label;
    list.append(item);
  }
  if (!list.childElementCount) {
    const item = document.createElement("li");
    item.textContent = "In none of the loaded sets.";
    list.append(item);
  }
  detailEl.append(list);
}

function renderUnencoded(query) {
  const host = document.getElementById("unencoded");
  host.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = "GF 0014 unencoded components";
  host.append(heading);
  const rows = DATA.unencoded.filter(row => {
    if (!query) return true;
    return row.expr.includes(query) || row.name.includes(query) || (row.examples || "").includes(query);
  });
  const wrap = document.createElement("div");
  wrap.className = "exprs";
  for (const row of rows) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "expr" + (row.expr === copied ? " copied" : "");
    card.title = "Copy " + row.expr;
    const face = document.createElement("div");
    face.className = "g";
    face.textContent = row.expr;
    const caption = document.createElement("small");
    caption.textContent = row.expr === copied
      ? "copied"
      : "#" + row.index + " " + row.name + (row.examples ? " · " + row.examples : "");
    card.addEventListener("click", () => {
      copyText(row.expr);
      rememberCopy(row.expr);
      render();
    });
    card.append(face, caption);
    wrap.append(card);
  }
  if (!rows.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "No unencoded row matches.";
    host.append(empty);
  } else {
    host.append(wrap);
  }
}

searchEl.addEventListener("input", () => { page = 0; render(); });
hidePuaEl.addEventListener("change", () => { page = 0; render(); });
foldEl.addEventListener("change", () => { page = 0; render(); });
includeRefEl.addEventListener("change", () => { page = 0; render(); });
regionClear.addEventListener("click", () => { regionIds = null; page = 0; render(); });
pickCopy.addEventListener("click", () => {
  copyText(pickText.value);
  pickCopy.textContent = "Copied";
  setTimeout(() => { pickCopy.textContent = "Copy"; }, 800);
});
pickClear.addEventListener("click", () => {
  pickList = [];
  pickSet = new Set();
  pickText.value = "";
  pickCount.textContent = "0";
  render();
});
pickAll.addEventListener("click", () => { addPicked(current); });
pickText.addEventListener("input", () => {
  readPickBox();
  pickCount.textContent = String(pickList.length);
  for (const cell of gridEl.querySelectorAll(".cell")) {
    cell.classList.toggle("in-list", pickSet.has(cell.getAttribute("data-glyph")));
  }
});

gridEl.addEventListener("pointerdown", event => {
  if (event.shiftKey || event.button !== 0) return;
  const cell = event.target.closest(".cell");
  if (!cell) return;
  drag = {
    pointerId: event.pointerId,
    x: event.clientX,
    y: event.clientY,
    glyphs: [cell.getAttribute("data-glyph")],
    moved: false,
  };
});
window.addEventListener("pointermove", event => {
  if (!drag || event.pointerId !== drag.pointerId) return;
  if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) > 5) drag.moved = true;
  const under = document.elementFromPoint(event.clientX, event.clientY);
  const cell = under && under.closest ? under.closest(".cell") : null;
  if (!cell) return;
  const glyph = cell.getAttribute("data-glyph");
  if (!glyph || drag.glyphs.includes(glyph)) return;
  drag.glyphs.push(glyph);
  cell.classList.add("in-list");
});
window.addEventListener("pointerup", event => {
  if (!drag || event.pointerId !== drag.pointerId) return;
  const done = drag;
  drag = null;
  if (!done.moved || done.glyphs.length < 2) return;
  suppressClick = true;
  setTimeout(() => { suppressClick = false; }, 0);
  addPicked(done.glyphs);
});
render();
</script>
</body>
</html>
"""


def main() -> None:
    data = build()
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(TEMPLATE.replace("/*__DATA__*/", payload), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    for entry in data["sets"]:
        print(f"  {entry['id']:16} {len(entry['glyphs']):6}")
    print(f"  {'unencoded':16} {len(data['unencoded']):6}")


if __name__ == "__main__":
    main()
