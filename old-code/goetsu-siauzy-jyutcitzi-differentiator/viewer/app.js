const DATA_URL = "../data/viewer-codepoints.json";
const ROW = 92;
const OVERSCAN = 4;

const scroller = document.getElementById("scroller");
const spacer = document.getElementById("spacer");
const windowEl = document.getElementById("window");
const statusEl = document.getElementById("status");
const hexInput = document.getElementById("hex");
const pasteEl = document.getElementById("paste");
const previewEl = document.getElementById("preview");

let allItems = [];
let filtered = [];
let fontMode = "jcz";
let filterMode = "all";
let hexQuery = "";

function hexCp(cp) {
  const width = cp <= 0xffff ? 4 : 5;
  return "U+" + cp.toString(16).toUpperCase().padStart(width, "0");
}

function bucket(cp) {
  if (cp >= 0xe000 && cp <= 0xefff) return "bmp_e000_efff";
  if (cp >= 0xf000 && cp <= 0xf020) return "bmp_f000_f020";
  if (cp >= 0xf021 && cp <= 0xf545) return "goetsuese_band";
  if (cp >= 0xf546 && cp <= 0xf8ff) return "bmp_f546_f8ff";
  if (cp >= 0xf0000 && cp <= 0xffffd) return "spua_a";
  if (cp >= 0x100000 && cp <= 0x10fffd) return "spua_b";
  return "other";
}

function expand(data) {
  const holeSet = new Set(data.holes);
  const items = [];
  for (const cp of data.both) {
    items.push({ cp, status: "both", bucket: bucket(cp), hole: holeSet.has(cp) });
  }
  for (const cp of data.jcz) {
    items.push({ cp, status: "jcz", bucket: bucket(cp), hole: holeSet.has(cp) });
  }
  items.sort((a, b) => a.cp - b.cp);
  return items;
}

function parseHexQuery(raw) {
  const text = raw.trim().toUpperCase().replace(/^U\+/, "");
  if (!text) return "";
  if (!/^[0-9A-F]{1,6}$/.test(text)) return text;
  return text;
}

function applyFilter() {
  const q = parseHexQuery(hexQuery);
  filtered = allItems.filter((item) => {
    if (filterMode === "overlap" && item.bucket !== "goetsuese_band") return false;
    if (filterMode === "holes" && !item.hole) return false;
    if (
      filterMode !== "all" &&
      filterMode !== "overlap" &&
      filterMode !== "holes" &&
      item.bucket !== filterMode
    ) {
      return false;
    }
    if (q && !hexCp(item.cp).includes(q)) return false;
    return true;
  });
  statusEl.textContent = `${filtered.length.toLocaleString()} / ${allItems.length.toLocaleString()} glyphs`;
  scroller.scrollTop = 0;
  render();
}

function columns() {
  const width = scroller.clientWidth || 1;
  return Math.max(1, Math.floor(width / 76));
}

function render() {
  const cols = columns();
  const rows = Math.max(1, Math.ceil(filtered.length / cols));
  spacer.style.height = `${rows * ROW}px`;
  windowEl.style.gridTemplateColumns = `repeat(${cols}, minmax(0, 1fr))`;
  windowEl.className = `grid ${fontMode}`;

  const top = scroller.scrollTop;
  const viewRows = Math.ceil(scroller.clientHeight / ROW) + OVERSCAN * 2;
  let startRow = Math.floor(top / ROW) - OVERSCAN;
  if (startRow < 0) startRow = 0;
  const endRow = Math.min(rows, startRow + viewRows);
  const start = startRow * cols;
  const end = Math.min(filtered.length, endRow * cols);

  windowEl.style.top = `${startRow * ROW}px`;
  const bits = [];
  for (let i = start; i < end; i += 1) {
    const item = filtered[i];
    const ch = String.fromCodePoint(item.cp);
    const cls = ["cell", item.status];
    if (item.hole) cls.push("hole");
    const title = `${hexCp(item.cp)} ${item.status}${item.hole ? " hole" : ""}`;
    let inner;
    if (fontMode === "both") {
      inner = `<span class="pair"><span class="glyph-a">${ch}</span><span class="glyph-b">${ch}</span></span>`;
    } else {
      inner = `<span class="glyph">${ch}</span>`;
    }
    bits.push(
      `<div class="${cls.join(" ")}" title="${title}">${inner}<span class="hex">${hexCp(item.cp)}</span></div>`
    );
  }
  windowEl.innerHTML = bits.join("");
}

function setFontMode(mode) {
  fontMode = mode;
  previewEl.className = mode;
  renderPreview();
  render();
}

function renderPreview() {
  const text = pasteEl.value;
  if (!text) {
    previewEl.textContent = "";
    return;
  }
  if (fontMode === "both") {
    previewEl.innerHTML = `<div class="pair"><div class="glyph-a">${escapeHtml(text)}</div><div class="glyph-b">${escapeHtml(text)}</div></div>`;
    previewEl.className = "both";
    return;
  }
  previewEl.textContent = text;
  previewEl.className = fontMode;
}

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

document.querySelectorAll('input[name="font"]').forEach((el) => {
  el.addEventListener("change", () => {
    if (el.checked) setFontMode(el.value);
  });
});

document.querySelectorAll('input[name="filter"]').forEach((el) => {
  el.addEventListener("change", () => {
    if (el.checked) {
      filterMode = el.value;
      applyFilter();
    }
  });
});

hexInput.addEventListener("input", () => {
  hexQuery = hexInput.value;
  applyFilter();
});

pasteEl.addEventListener("input", renderPreview);
scroller.addEventListener("scroll", render, { passive: true });
window.addEventListener("resize", render);

fetch(DATA_URL)
  .then((res) => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  })
  .then((data) => {
    allItems = expand(data);
    applyFilter();
  })
  .catch((err) => {
    statusEl.textContent =
      "Could not load data. Serve the repo root: python -m http.server 8000 then open /viewer/";
    scroller.innerHTML = `<p class="empty">${err}</p>`;
  });
