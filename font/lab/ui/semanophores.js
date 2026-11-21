/* Combinatorial semanophore preview. Token stream; server is the grammar. */
(() => {
  const STAGE = 360;
  const MAX_ASPECT = 4;
  const CJK =
    '"Source Han Sans SC","Noto Sans CJK SC","PingFang SC","Hiragino Sans GB","Songti SC","BabelStone Han",sans-serif';
  const PROBE = "\uE000";
  const IDC_CODES = new Set(["LR", "LL", "UD", "UU", "OC", "OD", "OL", "OR", "LD"]);
  const IDCS = [
    { code: "LR", title: "left-right ⿰", draw: "cols-2" },
    { code: "LL", title: "left-middle-right ⿲", draw: "cols-3" },
    { code: "UD", title: "top-bottom ⿱", draw: "rows-2" },
    { code: "UU", title: "top-middle-bottom ⿳", draw: "rows-3" },
    { code: "OC", title: "full surround ⿴", draw: "surround" },
    { code: "OD", title: "cap from top ⿵", draw: "cap" },
    { code: "OL", title: "top-left cover ⿸", draw: "cover-tl" },
    { code: "OR", title: "top-right cover ⿹", draw: "cover-tr" },
    { code: "LD", title: "bottom-left support ⿺", draw: "support-bl" },
  ];

  const state = {
    tokens: [],
    caret: 0,
    seq: 0,
    inv: null,
    wrap: "all",
    search: "",
    experimental: false,
    result: null,
    error: "",
    hint: "IDC or letter",
  };

  function clampCaret() {
    const n = state.tokens.length;
    if (state.caret < 0) state.caret = 0;
    if (state.caret > n) state.caret = n;
    return state.caret;
  }

  const $ = (id) => document.getElementById(id);

  function status(msg, kind) {
    const el = $("status");
    el.textContent = msg;
    el.className = kind || "";
  }

  function svgNS(name, attrs, text) {
    const n = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    if (text != null) n.textContent = text;
    return n;
  }

  function idcIcon(kind) {
    const svg = svgNS("svg", {
      viewBox: "0 0 24 24",
      "aria-hidden": "true",
    });
    const dash = { fill: "none", stroke: "currentColor", "stroke-width": "1.4" };
    svg.appendChild(svgNS("rect", { x: "2", y: "2", width: "20", height: "20", ...dash, "stroke-dasharray": "2.2 1.6" }));
    if (kind === "cols-2") {
      svg.appendChild(svgNS("line", { x1: "12", y1: "2", x2: "12", y2: "22", ...dash }));
    } else if (kind === "cols-3") {
      svg.appendChild(svgNS("line", { x1: "8.7", y1: "2", x2: "8.7", y2: "22", ...dash }));
      svg.appendChild(svgNS("line", { x1: "15.3", y1: "2", x2: "15.3", y2: "22", ...dash }));
    } else if (kind === "rows-2") {
      svg.appendChild(svgNS("line", { x1: "2", y1: "12", x2: "22", y2: "12", ...dash }));
    } else if (kind === "rows-3") {
      svg.appendChild(svgNS("line", { x1: "2", y1: "8.7", x2: "22", y2: "8.7", ...dash }));
      svg.appendChild(svgNS("line", { x1: "2", y1: "15.3", x2: "22", y2: "15.3", ...dash }));
    } else if (kind === "surround") {
      svg.appendChild(svgNS("rect", { x: "7", y: "7", width: "10", height: "10", ...dash }));
    } else if (kind === "cap") {
      svg.appendChild(svgNS("path", { d: "M6 20 V7 H18 V20", ...dash }));
    } else if (kind === "cover-tl") {
      svg.appendChild(svgNS("path", { d: "M6 20 V7 H18", ...dash }));
    } else if (kind === "cover-tr") {
      svg.appendChild(svgNS("path", { d: "M6 7 H18 V20", ...dash }));
    } else if (kind === "support-bl") {
      svg.appendChild(svgNS("path", { d: "M6 6 V18 H18", ...dash }));
    }
    return svg;
  }

  function renderIdcs() {
    const host = $("idcs");
    host.innerHTML = "";
    for (const spec of IDCS) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "idc";
      btn.dataset.tok = spec.code;
      btn.title = spec.title;
      btn.appendChild(idcIcon(spec.draw));
      const lab = document.createElement("span");
      lab.className = "code";
      lab.textContent = spec.code;
      btn.appendChild(lab);
      btn.onclick = () => pushToken(spec.code);
      host.appendChild(btn);
    }
  }

  function renderBar() {
    const bar = $("type-bar");
    bar.innerHTML = "";
    clampCaret();
    const addCaret = (at) => {
      if (state.caret !== at) return;
      const c = document.createElement("span");
      c.className = "caret";
      c.setAttribute("aria-hidden", "true");
      bar.appendChild(c);
    };
    if (!state.tokens.length) {
      addCaret(0);
      const ph = document.createElement("span");
      ph.className = "ph";
      ph.textContent = "e.g. LR日月";
      bar.appendChild(ph);
      return;
    }
    state.tokens.forEach((tok, i) => {
      addCaret(i);
      const chip = document.createElement("span");
      chip.className = "tok" + (IDC_CODES.has(tok) ? " tok-idc" : "");
      chip.textContent = tok;
      chip.onclick = (ev) => {
        ev.stopPropagation();
        const rect = chip.getBoundingClientRect();
        state.caret = ev.clientX < rect.left + rect.width / 2 ? i : i + 1;
        renderBar();
      };
      bar.appendChild(chip);
    });
    addCaret(state.tokens.length);
  }

  async function postTokens() {
    const seq = ++state.seq;
    renderBar();
    let data;
    try {
      const body = { seq, tokens: state.tokens };
      if (state.experimental) body.include_experimental = true;
      const res = await fetch("/api/semanophore-compose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      data = await res.json();
    } catch (e) {
      if (seq !== state.seq) return;
      state.error = String(e);
      status("Request failed.", "err");
      renderReadout();
      return;
    }
    if (data.seq !== state.seq) return;
    if (data.ok) {
      state.result = data;
      state.error = "";
      state.hint = data.hint || "IDC or letter";
      status("Ok.", "ok");
    } else {
      state.error = data.error || "rejected";
      state.hint = data.hint || state.hint;
      status(state.error, "err");
    }
    renderReadout();
    renderStage();
  }

  function pushToken(tok) {
    const i = clampCaret();
    state.tokens = state.tokens.slice(0, i).concat([tok], state.tokens.slice(i));
    state.caret = i + 1;
    return postTokens();
  }

  function deleteBeforeCaret() {
    const i = clampCaret();
    if (i <= 0) return;
    state.tokens = state.tokens.slice(0, i - 1).concat(state.tokens.slice(i));
    state.caret = i - 1;
    return postTokens();
  }

  function moveCaret(delta) {
    state.caret = clampCaret() + delta;
    clampCaret();
    renderBar();
  }

  function clearTokens() {
    state.tokens = [];
    state.caret = 0;
    return postTokens();
  }

  function inkSignature(ch) {
    const c = document.createElement("canvas");
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext("2d");
    ctx.clearRect(0, 0, 64, 64);
    ctx.fillStyle = "#000";
    ctx.font = "48px " + CJK;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(ch, 32, 32);
    return ctx.getImageData(0, 0, 64, 64).data;
  }

  function sameInk(a, b) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) {
      if (a[i] !== b[i]) return false;
    }
    return true;
  }

  const missingCache = new Map();
  let probeInk = null;

  function glyphMissing(ch) {
    if (!ch) return false;
    if (missingCache.has(ch)) return missingCache.get(ch);
    if (!probeInk) probeInk = inkSignature(PROBE);
    const miss = sameInk(inkSignature(ch), probeInk);
    missingCache.set(ch, miss);
    return miss;
  }

  function fitCell(box) {
    let x = box[0];
    let y = box[1];
    let w = box[2];
    let h = box[3];
    const mn = Math.min(w, h);
    const mx = Math.max(w, h);
    if (mn > 0 && mx / mn > MAX_ASPECT) {
      if (w > h) {
        const nw = h * MAX_ASPECT;
        x += (w - nw) / 2;
        w = nw;
      } else {
        const nh = w * MAX_ASPECT;
        y += (h - nh) / 2;
        h = nh;
      }
    }
    return { x, y, w, h };
  }

  function renderReadout() {
    const r = state.result;
    $("ids").textContent = r ? r.ids : "?";
    $("count").textContent = r ? `${r.filled}/${r.leaves} of 6` : "0/6";
    const badge = $("complete");
    if (r && r.complete) {
      badge.textContent = "complete";
      badge.className = "badge complete";
    } else {
      badge.textContent = "partial";
      badge.className = "badge partial";
    }
    $("error").textContent = state.error;
    $("hint").textContent = state.hint;
  }

  function renderStage() {
    const svg = $("stage");
    svg.innerHTML = "";
    const nodes = (state.result && state.result.nodes) || [];
    for (const n of nodes) {
      if (n.kind !== "split" && n.kind !== "enclose") continue;
      const [x, y, w, h] = n.box;
      svg.appendChild(
        svgNS("rect", {
          x: x * STAGE,
          y: y * STAGE,
          width: w * STAGE,
          height: h * STAGE,
          class: "group",
        })
      );
    }
    for (const n of nodes) {
      if (n.kind !== "leaf") continue;
      const [x, y, w, h] = n.box;
      svg.appendChild(
        svgNS("rect", {
          x: x * STAGE,
          y: y * STAGE,
          width: w * STAGE,
          height: h * STAGE,
          class: "cell" + (n.char ? "" : " empty"),
        })
      );
      if (!n.char) continue;
      const fit = fitCell(n.box);
      const g = svgNS("g", {
        transform: `translate(${fit.x * STAGE} ${fit.y * STAGE}) scale(${
          fit.w * STAGE
        } ${fit.h * STAGE})`,
      });
      g.appendChild(
        svgNS(
          "text",
          {
            x: "0.5",
            y: "0.5",
            "text-anchor": "middle",
            "dominant-baseline": "central",
            "font-size": "0.82",
            class: "ink",
          },
          n.char
        )
      );
      svg.appendChild(g);
      if (glyphMissing(n.char)) {
        const cp = "U+" + n.char.codePointAt(0).toString(16).toUpperCase();
        svg.appendChild(
          svgNS(
            "text",
            {
              x: (x + 0.04) * STAGE,
              y: (y + 0.08) * STAGE,
              class: "miss-badge",
            },
            cp
          )
        );
      }
    }
  }

  function wrapMaps() {
    if (state.experimental) {
      return [(state.inv && state.inv.experimental_by_wrap) || {}];
    }
    return [(state.inv && state.inv.semanophores_by_wrap) || {}];
  }

  function allWrapKeys() {
    const keys = [];
    const seen = new Set();
    for (const by of wrapMaps()) {
      for (const w of Object.keys(by)) {
        if (seen.has(w)) continue;
        seen.add(w);
        keys.push(w);
      }
    }
    return keys;
  }

  function allRadicals() {
    const out = [];
    const seen = new Set();
    const filter = state.wrap;
    const q = state.search.trim();
    for (const by of wrapMaps()) {
      for (const w of Object.keys(by)) {
        if (filter !== "all" && w !== filter) continue;
        for (const rec of by[w] || []) {
          const ch = rec.char;
          if (!ch || seen.has(ch + "@" + w)) continue;
          if (q && ch.indexOf(q) < 0) continue;
          seen.add(ch + "@" + w);
          out.push({ char: ch, wrap: w, thickness: rec.thickness });
        }
      }
    }
    return out;
  }

  function renderWraps() {
    const host = $("wraps");
    host.innerHTML = "";
    const wraps = ["all"].concat(allWrapKeys());
    for (const w of wraps) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip" + (state.wrap === w ? " on" : "");
      btn.textContent = w;
      btn.onclick = () => {
        state.wrap = w;
        renderWraps();
        renderRads();
      };
      host.appendChild(btn);
    }
  }

  function renderRads() {
    const host = $("rads");
    host.innerHTML = "";
    const rows = allRadicals();
    $("rad-count").textContent =
      rows.length + (state.experimental ? " experimental" : " classified");
    for (const rec of rows) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "rad";
      b.textContent = rec.char;
      b.title = rec.wrap + (rec.thickness ? " · " + rec.thickness : "");
      b.onclick = () => pushToken(rec.char);
      host.appendChild(b);
    }
  }

  function bind() {
    $("btn-clear").onclick = () => clearTokens();
    $("type-bar").onclick = () => {
      state.caret = state.tokens.length;
      renderBar();
    };
    $("search").oninput = () => {
      state.search = $("search").value;
      renderRads();
    };
    const setSource = (experimental) => {
      if (state.experimental === experimental) return;
      state.experimental = experimental;
      $("source-classified").classList.toggle("on", !experimental);
      $("source-classified").setAttribute("aria-pressed", experimental ? "false" : "true");
      $("include-experimental").classList.toggle("on", experimental);
      $("include-experimental").setAttribute("aria-pressed", experimental ? "true" : "false");
      if (state.wrap !== "all" && allWrapKeys().indexOf(state.wrap) < 0) {
        state.wrap = "all";
      }
      renderWraps();
      renderRads();
      postTokens();
    };
    $("source-classified").onclick = () => setSource(false);
    $("include-experimental").onclick = () => setSource(true);
    document.addEventListener("keydown", (ev) => {
      if (document.activeElement === $("search")) return;
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        moveCaret(-1);
        return;
      }
      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        moveCaret(1);
        return;
      }
      if (ev.key === "Backspace") {
        ev.preventDefault();
        deleteBeforeCaret();
      }
    });
  }

  async function boot() {
    renderIdcs();
    bind();
    const rareReady =
      document.fonts && document.fonts.load
        ? document.fonts.load('48px "BabelStone Han"').catch(() => {})
        : Promise.resolve();
    try {
      const res = await fetch("/api/inventory");
      state.inv = await res.json();
    } catch (e) {
      status("Inventory failed.", "err");
      return;
    }
    await rareReady;
    renderWraps();
    renderRads();
    await postTokens();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
