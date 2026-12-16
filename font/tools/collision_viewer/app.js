const ROW = 64;
const HEAD = 32;
const OVERSCAN = 8;

const scroller = document.getElementById("scroller");
const spacer = document.getElementById("spacer");
const windowEl = document.getElementById("window");
const headEl = document.getElementById("head");
const statusEl = document.getElementById("status");
const verdictEl = document.getElementById("verdict");
const pillsEl = document.getElementById("pills");
const donorEl = document.getElementById("donor");
const columnsEl = document.getElementById("columns");
const hexInput = document.getElementById("hex");
const pasteEl = document.getElementById("paste");
const previewEl = document.getElementById("preview");

let data = null;
let sources = [];
let filtered = [];
let rangeMode = "band";
let hexQuery = "";

function hexCp(cp) {
  const width = cp <= 0xffff ? 4 : 5;
  return "U+" + cp.toString(16).toUpperCase().padStart(width, "0");
}

function expand(blocks) {
  const set = new Set();
  for (const [start, end] of blocks || []) {
    for (let cp = start; cp <= end; cp += 1) set.add(cp);
  }
  return set;
}

function unionBlocks(items, key) {
  const set = new Set();
  for (const item of items) {
    if (!item.present) continue;
    for (const cp of expand(item[key])) set.add(cp);
  }
  return [...set].sort((a, b) => a - b);
}

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function family(id) {
  return `face-${id}`;
}

function installFaces() {
  const rules = [];
  for (const src of sources) {
    if (!src.present) continue;
    rules.push(
      `@font-face{font-family:"${family(src.id)}";src:url("/font/${src.id}") format("truetype");font-display:swap;}`
    );
  }
  const style = document.createElement("style");
  style.textContent = rules.join("\n");
  document.head.appendChild(style);
}

function selected() {
  return sources.filter((src) => src.checked && src.present);
}

function gridTemplate(count) {
  return `6.4rem repeat(${Math.max(count, 1)}, minmax(3.4rem, 1fr))`;
}

function codepointsForRange() {
  const bandStart = data.band.start;
  const bandEnd = data.band.end;
  const goetsu = sources.find((src) => src.kind === "goetsu");
  if (rangeMode === "band") {
    const all = [];
    for (let cp = bandStart; cp <= bandEnd; cp += 1) all.push(cp);
    return all;
  }
  if (rangeMode === "ink") {
    return [...(goetsu ? goetsu.set : [])].sort((a, b) => a - b);
  }
  if (rangeMode === "holes") {
    const holes = [];
    const ink = goetsu ? goetsu.set : new Set();
    for (let cp = bandStart; cp <= bandEnd; cp += 1) {
      if (!ink.has(cp)) holes.push(cp);
    }
    return holes;
  }
  if (rangeMode === "collisions") {
    const hits = new Set();
    for (const src of sources) {
      if (src.kind !== "johab" || !src.present) continue;
      for (const cp of src.set) {
        if (goetsu && goetsu.set.has(cp)) hits.add(cp);
      }
    }
    return [...hits].sort((a, b) => a - b);
  }
  if (rangeMode === "letters") {
    return unionBlocks(sources.filter((src) => src.kind === "johab"), "letters");
  }
  if (rangeMode === "mirrors") {
    return unionBlocks(sources.filter((src) => src.kind === "johab"), "mirrors");
  }
  if (rangeMode === "seats") {
    return unionBlocks(sources.filter((src) => src.kind === "johab"), "seats");
  }
  return [];
}

function applyFilter() {
  const q = hexQuery.trim().toUpperCase().replace(/^U\+/, "");
  const rows = codepointsForRange();
  filtered = q ? rows.filter((cp) => hexCp(cp).includes(q)) : rows;
  const label = {
    band: "band",
    ink: "goetsu ink",
    holes: "band holes",
    collisions: "collisions",
    letters: "letters",
    mirrors: "mirrors",
    seats: "seats",
  }[rangeMode];
  statusEl.textContent = `${filtered.length.toLocaleString()} ${label}`;
  scroller.scrollTop = 0;
  render();
}

function rowClass(cp) {
  const goetsu = sources.find((src) => src.kind === "goetsu");
  const goetsuHit = !!(goetsu && goetsu.set.has(cp));
  const johabHit = sources.some(
    (src) => src.kind === "johab" && src.checked && src.set.has(cp)
  );
  if (goetsuHit && johabHit) return "collision";
  if (johabHit) return "johab";
  if (goetsuHit) return "goetsu";
  return "hole";
}

function slotHtml(src, cp) {
  const goetsu = sources.find((item) => item.kind === "goetsu");
  const mapped = src.set.has(cp);
  if (!mapped) {
    return `<span class="slot empty" title="${escapeHtml(src.label)} unmapped"></span>`;
  }
  const donorHit = src.kind === "donor" && goetsu && goetsu.set.has(cp);
  const ch = escapeHtml(String.fromCodePoint(cp));
  const cls = donorHit ? "slot donor-hit" : "slot";
  return `<span class="${cls}"><span class="glyph" style="font-family:'${family(src.id)}',serif">${ch}</span></span>`;
}

function render() {
  const cols = selected();
  const template = gridTemplate(cols.length);
  headEl.style.gridTemplateColumns = template;
  headEl.innerHTML = `<span class="hex">code</span>${cols
    .map((src) => `<span class="colhead">${escapeHtml(src.short)}</span>`)
    .join("")}`;

  if (!filtered.length) {
    spacer.style.height = "0px";
    windowEl.style.top = `${HEAD}px`;
    const message = rangeMode === "collisions"
      ? "No shared private-use seats between goetsu-siauzy and the Johab faces."
      : "No codepoints in this filter.";
    windowEl.innerHTML = `<p class="empty">${message}</p>`;
    return;
  }

  const rows = filtered.length;
  spacer.style.height = `${rows * ROW}px`;
  const top = scroller.scrollTop;
  const viewRows = Math.ceil(scroller.clientHeight / ROW) + OVERSCAN * 2;
  let startRow = Math.floor(top / ROW) - OVERSCAN;
  if (startRow < 0) startRow = 0;
  const endRow = Math.min(rows, startRow + viewRows);
  windowEl.style.top = `${HEAD + startRow * ROW}px`;

  const bits = [];
  for (let i = startRow; i < endRow; i += 1) {
    const cp = filtered[i];
    const cells = cols.map((src) => slotHtml(src, cp)).join("");
    bits.push(
      `<div class="row ${rowClass(cp)}" style="grid-template-columns:${template}">${
        `<span class="hex">${hexCp(cp)}</span>`
      }${cells}</div>`
    );
  }
  windowEl.innerHTML = bits.join("");
}

function renderPreview() {
  const text = pasteEl.value;
  const cols = selected();
  if (!text || !cols.length) {
    previewEl.textContent = "";
    return;
  }
  const parts = [];
  for (const src of cols) {
    const shown = [...text].map((ch) => {
      const cp = ch.codePointAt(0);
      if (!src.set.has(cp)) return '<span class="gap"></span>';
      return escapeHtml(ch);
    }).join("");
    parts.push(
      `<div class="line"><span class="tag">${escapeHtml(src.short)}</span><span class="text" style="font-family:'${family(src.id)}',serif">${shown}</span></div>`
    );
  }
  previewEl.innerHTML = parts.join("");
}

function paintSummary() {
  const faces = data.faces;
  const collisions = faces.reduce((sum, face) => sum + (face.present ? face.overlap : 0), 0);
  if (!data.goetsu.present) {
    verdictEl.className = "verdict bad";
    verdictEl.textContent = "Goetsu font was not found";
  } else {
    verdictEl.className = collisions ? "verdict bad" : "verdict ok";
    verdictEl.textContent = collisions
      ? `${collisions.toLocaleString()} shared private-use seats`
      : "No shared private-use seats";
  }

  const pills = faces.map((face) => {
    if (!face.present) {
      return `<span class="pill miss">${escapeHtml(face.short)} missing</span>`;
    }
    const cls = face.overlap ? "bad" : "ok";
    return `<span class="pill ${cls}">${escapeHtml(face.short)} ${face.overlap}</span>`;
  });
  pillsEl.innerHTML = pills.join("");

  const host = data.host;
  if (host && host.present && host.overlap) {
    donorEl.hidden = false;
    donorEl.textContent =
      `${host.label} shares ${host.overlap.toLocaleString()} seats with goetsu `
      + `(${host.band.toLocaleString()} in the band). ${host.note} Turn on “Han donor” to see those glyphs.`;
  }
}

function buildColumns() {
  const bits = [];
  for (const src of sources) {
    const disabled = src.present ? "" : " disabled";
    const checked = src.checked ? " checked" : "";
    bits.push(
      `<label><input type="checkbox" data-id="${src.id}"${checked}${disabled}/> ${escapeHtml(src.short)}</label>`
    );
  }
  columnsEl.insertAdjacentHTML("beforeend", bits.join(""));
  columnsEl.querySelectorAll("input").forEach((el) => {
    el.addEventListener("change", () => {
      const src = sources.find((item) => item.id === el.dataset.id);
      if (src) src.checked = el.checked;
      renderPreview();
      render();
    });
  });
}

document.querySelectorAll('input[name="range"]').forEach((el) => {
  el.addEventListener("change", () => {
    if (!el.checked) return;
    rangeMode = el.value;
    applyFilter();
  });
});

hexInput.addEventListener("input", () => {
  hexQuery = hexInput.value;
  applyFilter();
});

pasteEl.addEventListener("input", renderPreview);
scroller.addEventListener("scroll", render, { passive: true });
window.addEventListener("resize", render);

fetch("/data.json")
  .then((res) => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  })
  .then((payload) => {
    data = payload;
    const goetsu = payload.goetsu;
    const host = payload.host;
    sources = [
      { ...goetsu, set: expand(goetsu.blocks), checked: !!goetsu.present },
      ...payload.faces.map((face) => ({
        ...face,
        set: expand(face.blocks),
        checked: !!face.present,
      })),
      {
        ...host,
        set: expand(host.blocks),
        checked: false,
      },
    ];
    installFaces();
    paintSummary();
    buildColumns();
    applyFilter();
  })
  .catch((err) => {
    verdictEl.textContent = "Could not load the scan.";
    statusEl.textContent = String(err);
  });
