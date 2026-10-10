#!/usr/bin/env python3
"""Build semanophore gallery: 350 matrix phonetics × classified wraps (live compose).

Writes:
  glyphs/semanophore-gallery.json
  glyphs/semanophore-gallery.html

Read-only inputs: ../semanophores/all.json, all.txt, syllable SVGs, atom SVGs.
Does not prebake phonetic × radical SVGs. Serve from package root:
  python3 -m http.server
then open glyphs/semanophore-gallery.html
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from syllable.encode import to_ids  # noqa: E402
from tools.generate_matrix_samples import (  # noqa: E402
    atom_path,
    pick_parse,
    read_all_txt,
    safe_filename,
    seat_id,
)

ALL_JSON = REPO / "semanophores" / "all.json"
ATOM_SRC = REPO / "old-code/jyutcitzi-code/font/fonts/SourceHanSerifTC/Regular/chars"
ATOMS_OUT = PKG / "glyphs" / "atoms"
WRAP_ATOMS_OUT = PKG / "glyphs" / "wrap-atoms"
SYL_OUT = PKG / "glyphs" / "syllables"
OUT_JSON = PKG / "glyphs" / "semanophore-gallery.json"
OUT_HTML = PKG / "glyphs" / "semanophore-gallery.html"
# Full CJK coverage for radicals (read-only); SVGs written under WRAP_ATOMS_OUT.
CJK_FONT = (
    REPO
    / "old-code/jyutcitzi-code/font/versions/fonts (Apr 2021)"
    / "SourceHanSerifTC"
    / "JyutcitziWithSourceHanSerifTCRegular.ttf"
)
CJK_FONT_FALLBACK = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
SIZE = 1000

IDC_ORDER = ["⿰", "⿱", "⿴", "⿵", "⿶", "⿷", "⿸", "⿹", "⿺"]
FIELD_ORDER = {
    "⿰": ["s-left", "s-right"],
    "⿱": ["s-top", "s-bottom"],
    "⿴": ["s-surrounding"],
    "⿵": ["s-cap"],
    "⿶": ["s-cup"],
    "⿷": ["s-left-parentheses"],
    "⿸": ["s-top-left-cover"],
    "⿹": ["s-top-right-cover"],
    "⿺": ["s-bottom-left-support"],
}


def _extract_array_after(text: str, key: str, start: int = 0) -> tuple[list[str], int]:
    pat = re.compile(rf'"{re.escape(key)}"\s*:\s*\[')
    mm = pat.search(text, start)
    if not mm:
        raise ValueError(f"missing key {key!r}")
    i = mm.end()
    depth = 1
    j = i
    while j < len(text) and depth:
        if text[j] == "[":
            depth += 1
        elif text[j] == "]":
            depth -= 1
        j += 1
    body = text[i : j - 1]
    items = [x for x in re.findall(r'"([^"]*)"', body) if x.strip()]
    return items, j


def load_classified_wraps(path: Path = ALL_JSON) -> list[dict[str, str]]:
    """Flatten classified slots from all.json (tolerant of trailing junk / bad commas)."""
    text = path.read_text(encoding="utf-8")
    cut = text.find('"unclassified"')
    if cut < 0:
        cut = len(text)
    classified_blob = text[:cut]
    wraps: list[dict[str, str]] = []
    pos = 0
    for idc in IDC_ORDER:
        for field in FIELD_ORDER[idc]:
            items, pos = _extract_array_after(classified_blob, field, pos)
            seen: set[str] = set()
            for ch in items:
                ch = ch.strip()
                if not ch or ch in seen:
                    continue
                seen.add(ch)
                wraps.append({"idc": idc, "slot": field, "char": ch})
    return wraps


_font_cache: dict = {}


def _load_font_bundle(path: Path, key: str, font_number: int = 0):
    from fontTools.ttLib import TTFont

    if key in _font_cache:
        return _font_cache[key]
    if not path.exists():
        _font_cache[key] = None
        return None
    kwargs = {"fontNumber": font_number} if path.suffix.lower() == ".ttc" else {}
    font = TTFont(str(path), **kwargs)
    bundle = {
        "font": font,
        "cmap": font.getBestCmap() or {},
        "glyph_set": font.getGlyphSet(),
        "upem": font["head"].unitsPerEm,
    }
    _font_cache[key] = bundle
    return bundle


def _font_bundles() -> list[dict]:
    primary = _load_font_bundle(CJK_FONT, "primary")
    # Hiragino TTC: try a few faces for coverage.
    fallbacks = []
    for i in range(0, 4):
        b = _load_font_bundle(CJK_FONT_FALLBACK, f"hiragino-{i}", font_number=i)
        if b:
            fallbacks.append(b)
    out = []
    if primary:
        out.append(primary)
    out.extend(fallbacks)
    return out


def extract_wrap_atom_svg(char: str) -> Path | None:
    """Rasterise one radical from CJK fonts into glyphs/wrap-atoms/{char}.svg."""
    from fontTools.pens.svgPathPen import SVGPathPen

    WRAP_ATOMS_OUT.mkdir(parents=True, exist_ok=True)
    dest = WRAP_ATOMS_OUT / f"{char}.svg"
    if dest.exists():
        return dest
    for bundle in _font_bundles():
        gname = bundle["cmap"].get(ord(char))
        if gname is None:
            continue
        glyph_set = bundle["glyph_set"]
        pen = SVGPathPen(glyph_set)
        try:
            glyph_set[gname].draw(pen)
        except Exception:
            continue
        d = pen.getCommands()
        if not d:
            continue
        upem = float(bundle["upem"])
        s = SIZE / upem
        svg = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
            f'viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}">'
            f'<g transform="translate(0,{SIZE}) scale({s:.6f},{-s:.6f})">'
            f'<path fill="#111" d="{d}"/>'
            f"</g></svg>\n"
        )
        dest.write_text(svg, encoding="utf-8")
        return dest
    return None


def atom_rel_url(char: str) -> str | None:
    """URL relative to glyphs/ for an atom SVG, or None if missing."""
    # 1) Package letter atoms
    local = ATOMS_OUT / f"{char}.svg"
    if local.exists():
        return f"atoms/{char}.svg"
    # 2) Legacy letter-atom source (copy into package for http.server)
    try:
        src = atom_path(char)
    except Exception:
        src = None
    if src is not None and src.exists():
        ATOMS_OUT.mkdir(parents=True, exist_ok=True)
        if not local.exists():
            local.write_bytes(src.read_bytes())
        return f"atoms/{char}.svg"
    # 3) Extract radical from Source Han–based CJK font into wrap-atoms/
    extracted = extract_wrap_atom_svg(char)
    if extracted is not None:
        return f"wrap-atoms/{char}.svg"
    return None


def build_payload() -> dict:
    wraps_raw = load_classified_wraps()
    wraps: list[dict] = []
    missing_atoms: list[str] = []
    for w in wraps_raw:
        url = atom_rel_url(w["char"])
        entry = {**w, "atom": url, "has_atom": url is not None}
        if url is None:
            missing_atoms.append(w["char"])
        wraps.append(entry)

    phonetics: list[dict] = []
    rows = read_all_txt()
    for row in rows:
        parse = pick_parse(row["roman"], row["letters"])
        ids = to_ids(parse)
        seat = seat_id(row["letters"], row["family"])
        svg_name = f"{safe_filename(seat)}.svg"
        svg_path = SYL_OUT / svg_name
        phonetics.append(
            {
                "roman": row["roman"],
                "letters": row["letters"],
                "shape": row["shape"],
                "family": row["family"],
                "ids": ids,
                "seat": seat,
                "svg": f"syllables/{svg_name}" if svg_path.exists() else None,
            }
        )

    return {
        "wraps": wraps,
        "phonetics": phonetics,
        "missing_atoms": sorted(set(missing_atoms)),
        "meta": {
            "wrap_count": len(wraps),
            "wraps_with_atom": sum(1 for w in wraps if w["has_atom"]),
            "phonetic_count": len(phonetics),
            "phonetics_with_svg": sum(1 for p in phonetics if p["svg"]),
        },
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8"/>
<title>Semanophore gallery</title>
<style>
:root { --bg:#f6f3ee; --card:#fff; --line:#ddd; --muted:#666; --accent:#2a4a6b; }
*{box-sizing:border-box}
body{margin:0;padding:0;font-family:ui-sans-serif,system-ui,sans-serif;background:var(--bg);color:#222}
header{position:sticky;top:0;z-index:10;background:#efeae2ee;backdrop-filter:blur(6px);
  border-bottom:1px solid var(--line);padding:.75rem 1rem;display:flex;flex-wrap:wrap;gap:.6rem;align-items:center}
h1{font-size:1.1rem;margin:0 1rem 0 0;font-weight:650}
.controls{display:flex;flex-wrap:wrap;gap:.4rem;align-items:center}
button,select{font:inherit;padding:.35rem .7rem;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
button:hover{background:#f0f0f0}
button.primary{background:var(--accent);color:#fff;border-color:var(--accent)}
button.primary:hover{filter:brightness(1.08)}
.meta{font-size:.8rem;color:var(--muted);margin-left:auto}
.wrap-label{font-size:.85rem;color:var(--accent);min-width:8rem}
main{padding:1rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:.65rem}
.card{margin:0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.45rem;display:flex;flex-direction:column}
.glyph{aspect-ratio:1;display:flex;align-items:center;justify-content:center;background:#faf8f5;border-radius:4px;overflow:hidden}
.glyph svg{width:110px;height:110px;display:block}
.glyph .miss{font-size:.75rem;color:#a33;text-align:center;padding:.5rem}
figcaption{font-size:.65rem;margin-top:.3rem;line-height:1.35}
figcaption b{display:block;font-size:.75rem}
.ids{word-break:break-all;color:var(--muted)}
.err{color:#a33;padding:2rem}
</style>
</head>
<body>
<header>
  <h1>Semanophore gallery</h1>
  <div class="controls">
    <button type="button" class="primary" id="btn-juggle">Juggle</button>
    <button type="button" id="btn-random">Randomize</button>
    <label>IDC <select id="flt-idc"><option value="">all</option></select></label>
    <label>slot <select id="flt-slot"><option value="">all</option></select></label>
    <span class="wrap-label" id="wrap-now"></span>
  </div>
  <div class="meta" id="meta"></div>
</header>
<main>
  <div class="grid" id="grid"></div>
</main>
<script>
const SIZE = 1000;
const SURROUND_INNER = 0.62;
const CAP_CUP_BAND = 0.38;
const LEFT_BAND = 0.32;
const CORNER_INNER = 0.68;

/** @type {{wraps:any[], phonetics:any[], meta:any}} */
let DATA = null;
let wrapIndex = 0;
/** per-card wrap index when randomized; null means use shared wrapIndex */
let cardWraps = null;

function svgNS() { return "http://www.w3.org/2000/svg"; }

function cloneKids(svgEl) {
  return Array.from(svgEl.children).map(c => c.cloneNode(true));
}

function group(children, transform) {
  const g = document.createElementNS(svgNS(), "g");
  g.setAttribute("transform", transform);
  for (const ch of children) g.appendChild(ch);
  return g;
}

function mergeTwo(left, right, mode) {
  const offset = 5;
  const half = SIZE / 2;
  if (mode === "lr") {
    const sx = (half - offset) / SIZE;
    return [
      group(left, `translate(${offset},0) scale(${sx},1)`),
      group(right, `translate(${half},0) scale(${sx},1)`),
    ];
  }
  const sy = (half - offset) / SIZE;
  return [
    group(left, `translate(0,${offset}) scale(1,${sy})`),
    group(right, `translate(0,${half}) scale(1,${sy})`),
  ];
}

function scaleCenter(kids, scale) {
  const offset = SIZE * (1 - scale) / 2;
  return group(kids, `translate(${offset},${offset}) scale(${scale})`);
}

function wrapOne(idc, slot, radicalKids, phoneticKids) {
  const r = radicalKids, p = phoneticKids;
  let groups;
  if (idc === "⿰" && slot === "s-left") groups = mergeTwo(r, p, "lr");
  else if (idc === "⿰" && slot === "s-right") groups = mergeTwo(p, r, "lr");
  else if (idc === "⿱" && slot === "s-top") groups = mergeTwo(r, p, "tb");
  else if (idc === "⿱" && slot === "s-bottom") groups = mergeTwo(p, r, "tb");
  else if (idc === "⿴" && slot === "s-surrounding") {
    groups = [group(r, "translate(0,0)"), scaleCenter(p, SURROUND_INNER)];
  } else if (idc === "⿵" && slot === "s-cap") {
    const bandH = SIZE * CAP_CUP_BAND, bodyH = SIZE - bandH;
    groups = [
      group(r, `translate(0,0) scale(1,${bandH / SIZE})`),
      group(p, `translate(0,${bandH}) scale(1,${bodyH / SIZE})`),
    ];
  } else if (idc === "⿶" && slot === "s-cup") {
    const bandH = SIZE * CAP_CUP_BAND, bodyH = SIZE - bandH;
    groups = [
      group(p, `translate(0,0) scale(1,${bodyH / SIZE})`),
      group(r, `translate(0,${bodyH}) scale(1,${bandH / SIZE})`),
    ];
  } else if (idc === "⿷" && slot === "s-left-parentheses") {
    const bandW = SIZE * LEFT_BAND, bodyW = SIZE - bandW;
    groups = [
      group(r, `translate(0,0) scale(${bandW / SIZE},1)`),
      group(p, `translate(${bandW},0) scale(${bodyW / SIZE},1)`),
    ];
  } else if (idc === "⿸" && slot === "s-top-left-cover") {
    const s = CORNER_INNER, m = SIZE * (1 - s);
    groups = [group(r, "translate(0,0)"), group(p, `translate(${m},${m}) scale(${s})`)];
  } else if (idc === "⿹" && slot === "s-top-right-cover") {
    const s = CORNER_INNER, m = SIZE * (1 - s);
    groups = [group(r, "translate(0,0)"), group(p, `translate(0,${m}) scale(${s})`)];
  } else if (idc === "⿺" && slot === "s-bottom-left-support") {
    const s = CORNER_INNER, m = SIZE * (1 - s);
    groups = [group(r, "translate(0,0)"), group(p, `translate(${m},0) scale(${s})`)];
  } else {
    throw new Error(`unknown wrap ${idc} ${slot}`);
  }
  const svg = document.createElementNS(svgNS(), "svg");
  svg.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  svg.setAttribute("viewBox", `0 0 ${SIZE} ${SIZE}`);
  svg.setAttribute("width", "110");
  svg.setAttribute("height", "110");
  for (const g of groups) svg.appendChild(g);
  return svg;
}

function wrapIds(idc, radical, phoneticIds) {
  return `${idc}${radical}${phoneticIds}`;
}

const atomCache = new Map();
const phoneticCache = new Map();

async function fetchSvg(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`fetch ${url}: ${res.status}`);
  const text = await res.text();
  const doc = new DOMParser().parseFromString(text, "image/svg+xml");
  const svg = doc.querySelector("svg");
  if (!svg) throw new Error(`no svg in ${url}`);
  return svg;
}

async function loadAtom(url) {
  const enc = url.split("/").map(encodeURIComponent).join("/");
  if (!atomCache.has(enc)) atomCache.set(enc, fetchSvg(enc));
  return atomCache.get(enc);
}

async function loadPhonetic(url) {
  const enc = url.split("/").map(encodeURIComponent).join("/");
  if (!phoneticCache.has(enc)) phoneticCache.set(enc, fetchSvg(enc));
  return phoneticCache.get(enc);
}

function filteredWraps() {
  const idc = document.getElementById("flt-idc").value;
  const slot = document.getElementById("flt-slot").value;
  return DATA.wraps.filter(w =>
    (!idc || w.idc === idc) && (!slot || w.slot === slot)
  );
}

function wrapForCard(i, pool) {
  if (!pool.length) return null;
  if (cardWraps && cardWraps[i] != null) {
    return pool[cardWraps[i] % pool.length];
  }
  return pool[wrapIndex % pool.length];
}

function updateWrapLabel(pool) {
  const el = document.getElementById("wrap-now");
  if (!pool.length) { el.textContent = "(no wraps)"; return; }
  if (cardWraps) {
    el.textContent = "randomized per card";
    return;
  }
  const w = pool[wrapIndex % pool.length];
  el.textContent = `${w.idc} ${w.slot} ${w.char}  (${(wrapIndex % pool.length) + 1}/${pool.length})`;
}

async function paintCard(fig, phonetic, wrap) {
  const glyph = fig.querySelector(".glyph");
  const capIds = fig.querySelector(".ids");
  glyph.replaceChildren();
  if (!phonetic.svg) {
    glyph.innerHTML = `<div class="miss">no phonetic SVG</div>`;
    capIds.textContent = phonetic.ids;
    return;
  }
  if (!wrap) {
    glyph.innerHTML = `<div class="miss">no wrap in filter</div>`;
    capIds.textContent = phonetic.ids;
    return;
  }
  if (!wrap.has_atom || !wrap.atom) {
    glyph.innerHTML = `<div class="miss">no outline<br>${wrap.char}</div>`;
    capIds.textContent = wrapIds(wrap.idc, wrap.char, phonetic.ids);
    return;
  }
  try {
    const [phSvg, radSvg] = await Promise.all([
      loadPhonetic(phonetic.svg),
      loadAtom(wrap.atom),
    ]);
    const composed = wrapOne(
      wrap.idc, wrap.slot,
      cloneKids(radSvg),
      cloneKids(phSvg),
    );
    glyph.appendChild(composed);
    capIds.textContent = wrapIds(wrap.idc, wrap.char, phonetic.ids);
  } catch (e) {
    glyph.innerHTML = `<div class="miss">${e.message}</div>`;
    capIds.textContent = wrapIds(wrap.idc, wrap.char, phonetic.ids);
  }
}

async function renderAll() {
  const pool = filteredWraps();
  updateWrapLabel(pool);
  const figs = document.querySelectorAll("#grid figure.card");
  const jobs = [];
  figs.forEach((fig, i) => {
    const phonetic = DATA.phonetics[i];
    const wrap = wrapForCard(i, pool);
    jobs.push(paintCard(fig, phonetic, wrap));
  });
  await Promise.all(jobs);
}

function buildGrid() {
  const grid = document.getElementById("grid");
  grid.replaceChildren();
  for (const p of DATA.phonetics) {
    const fig = document.createElement("figure");
    fig.className = "card";
    fig.innerHTML = `<div class="glyph"></div>
      <figcaption><b>${p.roman}</b><span class="shape">${p.shape}</span>
      <div class="ids"></div></figcaption>`;
    grid.appendChild(fig);
  }
}

function fillFilters() {
  const idcs = [...new Set(DATA.wraps.map(w => w.idc))];
  const slots = [...new Set(DATA.wraps.map(w => w.slot))];
  const idcSel = document.getElementById("flt-idc");
  const slotSel = document.getElementById("flt-slot");
  for (const idc of idcs) {
    const o = document.createElement("option");
    o.value = idc; o.textContent = idc;
    idcSel.appendChild(o);
  }
  for (const slot of slots) {
    const o = document.createElement("option");
    o.value = slot; o.textContent = slot;
    slotSel.appendChild(o);
  }
}

function onFilterChange() {
  wrapIndex = 0;
  cardWraps = null;
  renderAll();
}

async function main() {
  const res = await fetch("semanophore-gallery.json");
  if (!res.ok) {
    document.querySelector("main").innerHTML =
      `<p class="err">Failed to load semanophore-gallery.json (${res.status}).
       Serve from package root: <code>python3 -m http.server</code>
       then open <code>glyphs/semanophore-gallery.html</code>.</p>`;
    return;
  }
  DATA = await res.json();
  document.getElementById("meta").textContent =
    `${DATA.meta.phonetic_count} phonetics · ${DATA.meta.wraps_with_atom}/${DATA.meta.wrap_count} wraps with atoms`;
  fillFilters();
  buildGrid();
  document.getElementById("btn-juggle").onclick = () => {
    const pool = filteredWraps();
    cardWraps = null;
    wrapIndex = pool.length ? (wrapIndex + 1) % pool.length : 0;
    renderAll();
  };
  document.getElementById("btn-random").onclick = () => {
    const pool = filteredWraps();
    cardWraps = DATA.phonetics.map(() =>
      pool.length ? Math.floor(Math.random() * pool.length) : 0
    );
    renderAll();
  };
  document.getElementById("flt-idc").onchange = onFilterChange;
  document.getElementById("flt-slot").onchange = onFilterChange;
  await renderAll();
}

main();
</script>
</body>
</html>
"""


def main() -> None:
    payload = build_payload()
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    OUT_HTML.write_text(HTML_TEMPLATE, encoding="utf-8")
    m = payload["meta"]
    print(
        f"wrote {OUT_JSON.name}: {m['phonetic_count']} phonetics, "
        f"{m['wraps_with_atom']}/{m['wrap_count']} wraps with atoms"
    )
    if payload["missing_atoms"]:
        print(f"missing atom outlines ({len(payload['missing_atoms'])}): "
              f"{''.join(payload['missing_atoms'][:40])}"
              f"{'…' if len(payload['missing_atoms']) > 40 else ''}")
    print(f"wrote {OUT_HTML}")
    print("Serve: cd new-jyutcitzi-code-with-semanophores && python3 -m http.server")
    print("Open:  http://localhost:8000/glyphs/semanophore-gallery.html")


if __name__ == "__main__":
    main()
