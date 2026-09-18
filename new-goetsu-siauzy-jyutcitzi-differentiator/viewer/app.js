const DATA_URL = "../data/viewer-codepoints.json";
const ROW = 118;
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
let fontMode = "all";
let filterMode = "all";
let hexQuery = "";
/** @type {Map<number, number>} */
let oldToNew = new Map();
/** @type {Map<number, number>} */
let newToOld = new Map();

function hexCp(cp) {
  if (cp == null) return "—";
  const width = cp <= 0xffff ? 4 : 5;
  return "U+" + cp.toString(16).toUpperCase().padStart(width, "0");
}

function parseHexQuery(raw) {
  return raw.trim();
}

function applyFilter() {
  const q = parseHexQuery(hexQuery).toLowerCase();
  filtered = allItems.filter((item) => {
    if (filterMode === "overlap" && item.bucket !== "goetsuese_band") return false;
    if (filterMode === "holes" && !item.hole) return false;
    if (filterMode === "spua_b_extra" && !item.extra) return false;
    if (filterMode === "collisions" && !item.collision) return false;
    if (
      filterMode !== "all" &&
      filterMode !== "overlap" &&
      filterMode !== "holes" &&
      filterMode !== "spua_b_extra" &&
      filterMode !== "collisions" &&
      item.bucket !== filterMode
    ) {
      return false;
    }
    if (q) {
      const hay = [
        hexCp(item.old_cp),
        hexCp(item.new_cp),
        item.glyph_id || "",
      ]
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q.replace(/^u\+/, ""))) return false;
    }
    return true;
  });
  statusEl.textContent = `${filtered.length.toLocaleString()} / ${allItems.length.toLocaleString()} glyphs`;
  scroller.scrollTop = 0;
  render();
}

function columns() {
  const width = scroller.clientWidth || 1;
  const cell = fontMode === "all" ? 120 : 76;
  return Math.max(1, Math.floor(width / cell));
}

function charOrBlank(cp) {
  if (cp == null) return '<span class="blank">·</span>';
  return String.fromCodePoint(cp);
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
    const cls = ["cell", item.status];
    if (item.hole) cls.push("hole");
    if (item.collision) cls.push("collision");
    if (item.extra) cls.push("extra");
    const title = [
      item.glyph_id,
      hexCp(item.old_cp),
      "→",
      hexCp(item.new_cp),
      item.status,
      item.hole ? "hole" : "",
      item.collision ? "collision" : "",
    ]
      .filter(Boolean)
      .join(" ");
    const trio = `<span class="trio"><span class="glyph-goetsu">${charOrBlank(
      item.old_cp
    )}</span><span class="glyph-jcz">${charOrBlank(
      item.old_cp
    )}</span><span class="glyph-new">${charOrBlank(item.new_cp)}</span></span>`;
    const caption = `<span class="hex">${hexCp(item.old_cp)} → ${hexCp(
      item.new_cp
    )}</span><span class="gid">${escapeHtml(item.glyph_id || "")}</span>`;
    bits.push(
      `<div class="${cls.join(" ")}" title="${escapeAttr(title)}">${trio}${caption}</div>`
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

function remapChar(cp, direction) {
  if (direction === "to_new") {
    if (oldToNew.has(cp)) return oldToNew.get(cp);
    return cp;
  }
  if (direction === "to_old") {
    if (newToOld.has(cp)) return newToOld.get(cp);
    return cp;
  }
  return cp;
}

function remapText(text, direction) {
  let out = "";
  for (const ch of text) {
    out += String.fromCodePoint(remapChar(ch.codePointAt(0), direction));
  }
  return out;
}

function renderPreview() {
  const text = pasteEl.value;
  if (!text) {
    previewEl.textContent = "";
    return;
  }
  if (fontMode === "all") {
    const goetsu = escapeHtml(remapText(text, "to_old"));
    const oldJcz = escapeHtml(remapText(text, "to_old"));
    const newJcz = escapeHtml(remapText(text, "to_new"));
    previewEl.innerHTML = `<div class="trio">
      <div class="pane"><span class="pane-label">Goetsuese</span><span class="glyph-goetsu">${goetsu}</span></div>
      <div class="pane"><span class="pane-label">Old JCZ</span><span class="glyph-jcz">${oldJcz}</span></div>
      <div class="pane"><span class="pane-label">New JCZ</span><span class="glyph-new">${newJcz}</span></div>
    </div>`;
    previewEl.className = "all";
    return;
  }
  if (fontMode === "jcz_new") {
    previewEl.textContent = remapText(text, "to_new");
  } else {
    previewEl.textContent = remapText(text, "to_old");
  }
  previewEl.className = fontMode;
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function escapeAttr(text) {
  return escapeHtml(text).replaceAll('"', "&quot;");
}

function indexMaps(items) {
  oldToNew = new Map();
  newToOld = new Map();
  for (const item of items) {
    if (item.old_cp != null && item.new_cp != null) {
      if (!oldToNew.has(item.old_cp)) oldToNew.set(item.old_cp, item.new_cp);
      if (!newToOld.has(item.new_cp)) newToOld.set(item.new_cp, item.old_cp);
    }
  }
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
    allItems = data.items || [];
    indexMaps(allItems);
    applyFilter();
  })
  .catch((err) => {
    statusEl.textContent =
      "Could not load data. Serve this folder: python3 -m http.server 8000 then open /viewer/";
    scroller.innerHTML = `<p class="empty">${err}</p>`;
  });
