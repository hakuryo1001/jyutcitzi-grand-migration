/** Glyph-cost helpers for the lab review panel and selected region. */
(function (global) {
  function parseInnerKey(key) {
    if (!key || !key.startsWith("layout.slots.")) return null;
    const rest = key.slice("layout.slots.".length);
    const inn = rest.indexOf(".inners.");
    if (inn >= 0) {
      const wrap = rest.slice(0, inn);
      const tail = rest.slice(inn + ".inners.".length);
      const dot = tail.indexOf(".");
      if (dot >= 0) {
        return { wrap, thickness: tail.slice(0, dot), structure: tail.slice(dot + 1) };
      }
      return { wrap, thickness: tail, structure: null };
    }
    if (rest.endsWith(".inner")) {
      return { wrap: rest.slice(0, -".inner".length), thickness: null, structure: null };
    }
    return null;
  }

  function qs(params) {
    return Object.entries(params)
      .filter(([, v]) => v !== undefined && v !== null && v !== "")
      .map(([k, v]) => encodeURIComponent(k) + "=" + encodeURIComponent(v))
      .join("&");
  }

  async function fetchBudget(base, selected) {
    const p = { base };
    if (selected) {
      p.wrap = selected.wrap;
      if (selected.thickness) p.thickness = selected.thickness;
      if (selected.structure) p.structure = selected.structure;
    }
    const r = await fetch("/api/budget?" + qs(p));
    if (!r.ok) throw new Error("budget " + r.status);
    return r.json();
  }

  function glyphLine(b) {
    if (!b || !b.ok) return "";
    const sign = b.delta > 0 ? "+" : "";
    return (
      "Glyphs: " +
      b.repo_glyphs.toLocaleString() +
      " → " +
      b.scratch_glyphs.toLocaleString() +
      " (" +
      sign +
      b.delta.toLocaleString() +
      "), headroom " +
      b.headroom.toLocaleString()
    );
  }

  function overCap(b) {
    return b && b.ok && b.scratch_glyphs + (b.reserve || 1500) > (b.cap || 65535);
  }

  function renderNearby(host, nearby, onShare) {
    if (!host) return;
    host.innerHTML = "";
    if (!nearby || !nearby.length) {
      host.hidden = true;
      return;
    }
    host.hidden = false;
    const title = document.createElement("div");
    title.className = "help";
    title.textContent = "Share a nearby region (exact box copy; nothing snaps):";
    host.appendChild(title);
    nearby.slice(0, 8).forEach((row) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "secondary";
      const th = row.thickness || "flat";
      const st = row.structure || "*";
      btn.textContent =
        row.wrap + " " + th + " " + st + " · " + row.max_units + " units";
      btn.title = "Copy " + row.key + " into this region";
      btn.addEventListener("click", () => onShare(row));
      host.appendChild(btn);
    });
  }

  global.LabBudget = {
    parseInnerKey,
    fetchBudget,
    glyphLine,
    overCap,
    renderNearby,
  };
})(window);
