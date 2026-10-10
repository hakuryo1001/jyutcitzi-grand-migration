#!/usr/bin/env python3
"""Build KAGE semanophore gallery: matrix phonetics × classified wraps (live KAGE).

Writes:
  glyphs/semanophore-gallery.json
  glyphs/semanophore-gallery.html
  glyphs/kage-gallery-buhin.json   # slim letters+radicals+phonetics for browser
  glyphs/kage-boxes.json           # wrap/phonetic box templates

Serve from package root: python3 -m http.server
then open glyphs/semanophore-gallery.html
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))

from kage.db import BuhinDB, letter_name, phonetic_name  # noqa: E402
from kage.recipe import recipe_phonetic, recipe_wrap_char  # noqa: E402
from syllable.encode import to_ids  # noqa: E402
from tools.generate_matrix_samples import (  # noqa: E402
    pick_parse,
    read_all_txt,
    safe_filename,
    seat_id,
)

ALL_JSON = REPO / "semanophores" / "all.json"
OUT_JSON = PKG / "glyphs" / "semanophore-gallery.json"
OUT_HTML = PKG / "glyphs" / "semanophore-gallery.html"
OUT_BUHIN = PKG / "glyphs" / "kage-gallery-buhin.json"
OUT_BOXES = PKG / "glyphs" / "kage-boxes.json"
KAGE_JS_SRC = PKG / "vendor" / "kage-engine" / "dist" / "kage.min.js"
KAGE_JS_DST = PKG / "glyphs" / "kage.min.js"
BOXES_SRC = PKG / "kage" / "boxes.json"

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


def radical_key(char: str, db: BuhinDB) -> str | None:
    rk = f"jcz-R-{char}"
    if rk in db:
        return rk
    # fall back to any uXXXX present for the codepoint
    bare = f"u{ord(char):x}"
    if bare in db:
        return bare
    return None


def build_payload(db: BuhinDB) -> dict:
    wraps_raw = load_classified_wraps()
    wraps: list[dict] = []
    missing: list[str] = []
    for w in wraps_raw:
        rk = radical_key(w["char"], db)
        entry = {**w, "buhin": rk, "has_atom": rk is not None}
        if rk is None:
            missing.append(w["char"])
        wraps.append(entry)

    phonetics: list[dict] = []
    for row in read_all_txt():
        parse = pick_parse(row["roman"], row["letters"])
        ids = to_ids(parse)
        seat = seat_id(row["letters"], row["family"])
        try:
            pname = recipe_phonetic(parse, db)
        except (KeyError, ValueError) as e:
            print(f"WARN phonetic {row['roman']}: {e}")
            pname = None
        phonetics.append(
            {
                "roman": row["roman"],
                "letters": row["letters"],
                "shape": row["shape"],
                "family": row["family"],
                "ids": ids,
                "seat": seat,
                "buhin": pname,
                "svg": f"kage/{safe_filename(seat)}.svg" if pname else None,
            }
        )

    return {
        "wraps": wraps,
        "phonetics": phonetics,
        "missing_atoms": sorted(set(missing)),
        "meta": {
            "wrap_count": len(wraps),
            "wraps_with_atom": sum(1 for w in wraps if w["has_atom"]),
            "phonetic_count": len(phonetics),
            "phonetics_with_svg": sum(1 for p in phonetics if p["buhin"]),
            "engine": "kage",
        },
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8"/>
<title>Semanophore gallery (KAGE)</title>
<script src="kage.min.js"></script>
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
  <h1>Semanophore gallery (KAGE)</h1>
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
/** @type {{wraps:any[], phonetics:any[], meta:any}} */
let DATA = null;
let BOXES = null;
/** @type {Record<string,string>} */
let BUHIN = null;
let wrapIndex = 0;
let cardWraps = null;
const KageCtor = (typeof Kage !== "undefined") ? Kage : null;

function ref(name, box) {
  const [x1,y1,x2,y2] = box;
  return `99:0:0:${x1}:${y1}:${x2}:${y2}:${name}:0:0:0`;
}

function wrapRecipe(slot, radical, phonetic) {
  const tmpl = BOXES.wrap[slot];
  if (!tmpl) throw new Error(`no wrap template ${slot}`);
  const order = (slot === "s-bottom" || slot === "s-right" || slot === "s-cup")
    ? ["phonetic", "radical"] : ["radical", "phonetic"];
  const map = { radical, phonetic };
  return order.map(k => ref(map[k], tmpl[k])).join("$");
}

function makeSvg(name, dataOverride) {
  const kage = new KageCtor();
  for (const [n, d] of Object.entries(BUHIN)) {
    if (typeof d === "string" && d.length) kage.kBuhin.push(n, d);
  }
  if (dataOverride) kage.kBuhin.push(name, dataOverride);
  const polygons = new KageCtor.Polygons();
  kage.makeGlyph(polygons, name);
  let svg = polygons.generateSVG();
  svg = svg.replace('width="200" height="200"', 'width="110" height="110"');
  return new DOMParser().parseFromString(svg, "image/svg+xml").documentElement;
}

function wrapIds(idc, radical, phoneticIds) {
  return `${idc}${radical}${phoneticIds}`;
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
  if (cardWraps && cardWraps[i] != null) return pool[cardWraps[i] % pool.length];
  return pool[wrapIndex % pool.length];
}

function updateWrapLabel(pool) {
  const el = document.getElementById("wrap-now");
  if (!pool.length) { el.textContent = "(no wraps)"; return; }
  if (cardWraps) { el.textContent = "randomized per card"; return; }
  const w = pool[wrapIndex % pool.length];
  el.textContent = `${w.idc} ${w.slot} ${w.char}  (${(wrapIndex % pool.length) + 1}/${pool.length})`;
}

function paintCard(fig, phonetic, wrap) {
  const glyph = fig.querySelector(".glyph");
  const capIds = fig.querySelector(".ids");
  glyph.replaceChildren();
  if (!phonetic.buhin || !BUHIN[phonetic.buhin]) {
    glyph.innerHTML = `<div class="miss">no phonetic buhin</div>`;
    capIds.textContent = phonetic.ids;
    return;
  }
  if (!wrap) {
    glyph.innerHTML = `<div class="miss">no wrap in filter</div>`;
    capIds.textContent = phonetic.ids;
    return;
  }
  if (!wrap.has_atom || !wrap.buhin || !BUHIN[wrap.buhin]) {
    glyph.innerHTML = `<div class="miss">no radical<br>${wrap.char}</div>`;
    capIds.textContent = wrapIds(wrap.idc, wrap.char, phonetic.ids);
    return;
  }
  try {
    const wname = `tmp-W-${wrap.idc}-${wrap.char}-${phonetic.letters}`;
    const data = wrapRecipe(wrap.slot, wrap.buhin, phonetic.buhin);
    glyph.appendChild(makeSvg(wname, data));
    capIds.textContent = wrapIds(wrap.idc, wrap.char, phonetic.ids);
  } catch (e) {
    glyph.innerHTML = `<div class="miss">${e.message}</div>`;
    capIds.textContent = wrapIds(wrap.idc, wrap.char, phonetic.ids);
  }
}

function renderAll() {
  const pool = filteredWraps();
  updateWrapLabel(pool);
  document.querySelectorAll("#grid figure.card").forEach((fig, i) => {
    paintCard(fig, DATA.phonetics[i], wrapForCard(i, pool));
  });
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
  for (const idc of idcs) {
    const o = document.createElement("option");
    o.value = idc; o.textContent = idc;
    document.getElementById("flt-idc").appendChild(o);
  }
  for (const slot of slots) {
    const o = document.createElement("option");
    o.value = slot; o.textContent = slot;
    document.getElementById("flt-slot").appendChild(o);
  }
}

async function main() {
  if (!KageCtor) {
    document.querySelector("main").innerHTML = `<p class="err">kage.min.js failed to load</p>`;
    return;
  }
  const [res, buhinRes, boxesRes] = await Promise.all([
    fetch("semanophore-gallery.json"),
    fetch("kage-gallery-buhin.json"),
    fetch("kage-boxes.json"),
  ]);
  if (!res.ok || !buhinRes.ok || !boxesRes.ok) {
    document.querySelector("main").innerHTML =
      `<p class="err">Failed to load gallery assets. Serve from package root:
       <code>python3 -m http.server</code></p>`;
    return;
  }
  DATA = await res.json();
  BUHIN = await buhinRes.json();
  BOXES = await boxesRes.json();
  document.getElementById("meta").textContent =
    `${DATA.meta.phonetic_count} phonetics · ${DATA.meta.wraps_with_atom}/${DATA.meta.wrap_count} wraps · KAGE`;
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
  document.getElementById("flt-idc").onchange = () => { wrapIndex = 0; cardWraps = null; renderAll(); };
  document.getElementById("flt-slot").onchange = () => { wrapIndex = 0; cardWraps = null; renderAll(); };
  renderAll();
}

main();
</script>
</body>
</html>
"""


def main() -> None:
    db = BuhinDB()
    if letter_name("比") not in db:
        print("run tools/build_kage_db.py first", file=sys.stderr)
        sys.exit(1)

    # Ensure matrix phonetics are in generated
    for row in read_all_txt():
        try:
            recipe_phonetic(pick_parse(row["roman"], row["letters"]), db)
        except (KeyError, ValueError) as e:
            print(f"WARN {row['roman']}: {e}")
    db.save_generated()

    payload = build_payload(db)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    OUT_HTML.write_text(HTML_TEMPLATE, encoding="utf-8")
    shutil.copy2(BOXES_SRC, OUT_BOXES)
    shutil.copy2(KAGE_JS_SRC, KAGE_JS_DST)

    # Slim buhin: everything currently loaded (letters + radicals + generated)
    OUT_BUHIN.write_text(
        json.dumps(db.as_dict(), ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )

    m = payload["meta"]
    print(
        f"wrote {OUT_JSON.name}: {m['phonetic_count']} phonetics, "
        f"{m['wraps_with_atom']}/{m['wrap_count']} wraps with radicals"
    )
    if payload["missing_atoms"]:
        print(
            f"missing radicals ({len(payload['missing_atoms'])}): "
            f"{''.join(payload['missing_atoms'][:40])}"
            f"{'…' if len(payload['missing_atoms']) > 40 else ''}"
        )
    print(f"wrote {OUT_HTML.name}, {OUT_BUHIN.name}, {OUT_BOXES.name}, kage.min.js")
    print("Serve: cd new-jyutcitzi-code-with-semanophores-kage && python3 -m http.server")
    print("Open:  http://localhost:8000/glyphs/semanophore-gallery.html")


if __name__ == "__main__":
    main()
