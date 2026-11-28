/**
 * Lab v3 stage: direct-manipulation composer.
 * Depends on JCZPlace (place.js).
 */
(function (global) {
  "use strict";
  const P = global.JCZPlace;
  const STAGE = 1000;
  const HERO_PX = 420;
  // ViewBox units: ~30 CSS px at HERO_PX (was 10/2 → ~4 px — nearly ungrabbable).
  const HANDLE_R = 36;

  function el(tag, attrs, kids) {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) for (const [k, v] of Object.entries(attrs)) {
      if (v == null) continue;
      n.setAttribute(k, String(v));
    }
    if (kids) for (const c of kids) n.appendChild(c);
    return n;
  }

  function boxToRect(b) {
    return { x: b[0] * STAGE, y: b[1] * STAGE, w: b[2] * STAGE, h: b[3] * STAGE };
  }

  function cloneBox(b) {
    return b.slice();
  }

  function Stage(root, opts) {
    this.root = root;
    this.opts = opts || {};
    this.scene = null;
    this.rules = null;
    this.layout = null;
    this.baseline = null;
    this.selection = new Set();
    this.undoStack = [];
    this.redoStack = [];
    this.nudgeStep = 0.01;
    this.compiledOpacity = 0.35;
    this.showCompiled = false;
    this.snapEnabled = true;
    this.fitById = {};
    this._drag = null;
    this._marquee = null;
    this._raf = 0;
    this._frameTimes = [];
    this.svg = el("svg", {
      viewBox: `0 0 ${STAGE} ${STAGE}`,
      width: String(HERO_PX),
      height: String(HERO_PX),
      class: "stage-svg",
      overflow: "visible",
    });
    this.layerInk = el("g", { class: "layer-ink" });
    this.layerSlots = el("g", { class: "layer-slots" });
    this.layerFrames = el("g", { class: "layer-frames" });
    this.layerGuides = el("g", { class: "layer-guides" });
    this.layerHandles = el("g", { class: "layer-handles" });
    this.layerMarquee = el("g", { class: "layer-marquee" });
    // cell border
    this.svg.appendChild(el("rect", {
      x: 0, y: 0, width: STAGE, height: STAGE,
      class: "cell-border", fill: "none",
    }));
    this.svg.appendChild(this.layerSlots);
    this.svg.appendChild(this.layerInk);
    this.svg.appendChild(this.layerFrames);
    this.svg.appendChild(this.layerGuides);
    this.svg.appendChild(this.layerHandles);
    this.svg.appendChild(this.layerMarquee);
    root.appendChild(this.svg);

    this.svg.addEventListener("pointerdown", (e) => this.onPointerDown(e));
    window.addEventListener("pointermove", (e) => this.onPointerMove(e));
    window.addEventListener("pointerup", (e) => this.onPointerUp(e));
    window.addEventListener("keydown", (e) => this.onKey(e));
  }

  Stage.prototype.setScene = function (scene, rules, layout, baseline) {
    this.scene = scene;
    this.rules = rules;
    this.layout = layout;
    this.baseline = baseline;
    this.fitById = {};
    this.selection.clear();
    // Recompute cells from locals so place.js is authoritative (wrap-then-FIT).
    for (const c of scene.components || []) {
      if (c.local) this.applyLocal(c, c.local);
    }
    this.render();
  };

  Stage.prototype.compById = function (id) {
    return (this.scene.components || []).find((c) => c.id === id);
  };

  Stage.prototype.wrapOpts = function (comp) {
    const kind = comp.kind === "radical" ? "sem" : comp.kind;
    return {
      wrapInner: kind === "slot" ? this.scene.wrap_inner : null,
      fit: this.scene.fit,
      toned: !!this.scene.toned && (kind === "slot" || kind === "sem" || kind === "inner"),
      kind: kind,
    };
  };

  /**
   * Shared edge of the phonetic region that faces the sem (side partition wraps).
   * Cap/cup return null so the phonetic square gets full handles and can shrink.
   */
  Stage.prototype.innerSharedEdge = function () {
    const w = (this.scene && this.scene.wrap) || "";
    return ({
      "s-left": "w",
      "s-right": "e",
      "s-top": "n",
      "s-bottom": "s",
    })[w] || null;
  };

  Stage.prototype.recomputeInk = function (comp) {
    const cell = comp.cell;
    const ol = this.scene.outlines[comp.atom];
    if (comp.mode === "frame" || comp.kind === "fit" || comp.kind === "inner") {
      comp.ink = cell.slice();
      return;
    }
    if (comp.mode === "tone") {
      const src = (ol && (ol.src_box || ol.ink)) || [550, 680, 950, 880];
      comp.ink = P.toneInk(cell, src);
      return;
    }
    if (!ol) return;
    const preview = this.fitById && this.fitById[comp.id];
    if (preview && preview.transform && preview.image && this.scene.ideo) {
      comp.ink = P.fontRectToUnit(preview.image, this.scene.ideo);
      return;
    }
    const src = comp.design_box || this.scene.ideo;
    comp.ink = P.stretchInk(cell, src, ol.ink, comp.tuck !== false);
  };

  Stage.prototype.setFitOverlay = function (byId) {
    this.fitById = byId || {};
    if (this.scene && this.scene.components) {
      for (const c of this.scene.components) this.recomputeInk(c);
    }
    this.render();
  };

  Stage.prototype.applyLocal = function (comp, local) {
    local = P.clampBox(local);
    comp.local = local;
    const opts = this.wrapOpts(comp);
    // tone/fit stay cell-level; slots/sem wrap then optional FIT
    let kind = opts.kind;
    if (kind === "tone" || kind === "fit") {
      comp.cell = local.slice();
    } else if (kind === "sem" || kind === "inner") {
      comp.cell = P.localToCell(local, {
        fit: this.scene.fit,
        toned: !!this.scene.toned,
        kind: kind,
      });
    } else {
      comp.cell = P.localToCell(local, {
        wrapInner: this.scene.wrap !== "full" ? this.scene.wrap_inner : null,
        fit: this.scene.fit,
        toned: !!this.scene.toned,
        kind: "slot",
      });
    }
    this.recomputeInk(comp);
    // Phonetic region drives nesting for letter slots.
    if (kind === "inner" && this.scene) {
      this.scene.wrap_inner = comp.local.slice();
      for (const c of this.scene.components) {
        if (c.kind !== "slot" || c.id === comp.id) continue;
        c.cell = P.localToCell(c.local, {
          wrapInner: this.scene.wrap_inner,
          fit: this.scene.fit,
          toned: !!this.scene.toned,
          kind: "slot",
        });
        this.recomputeInk(c);
      }
    }
  };

  Stage.prototype.phoneticLocked = function () {
    const f = this.opts.phoneticLock;
    if (typeof f === "function") return !!f();
    return !!this.opts.phoneticLock;
  };

  Stage.prototype.render = function () {
    const t0 = performance.now();
    while (this.layerInk.firstChild) this.layerInk.removeChild(this.layerInk.firstChild);
    while (this.layerSlots.firstChild) this.layerSlots.removeChild(this.layerSlots.firstChild);
    while (this.layerFrames.firstChild) this.layerFrames.removeChild(this.layerFrames.firstChild);
    while (this.layerHandles.firstChild) this.layerHandles.removeChild(this.layerHandles.firstChild);
    while (this.layerGuides.firstChild) this.layerGuides.removeChild(this.layerGuides.firstChild);

    if (!this.scene) return;
    const glyphModeEarly = this.currentMode() === "glyph";
    this.svg.classList.toggle(
      "phonetic-lock",
      this.phoneticLocked() && !glyphModeEarly,
    );
    const comps = this.scene.components || [];
    const outlines = this.scene.outlines || {};

    for (const c of comps) {
      const cellR = boxToRect(c.cell);
      const slotRect = el("rect", {
        x: cellR.x, y: cellR.y, width: cellR.w, height: cellR.h,
        class: "slot-box" + (this.selection.has(c.id) ? " selected" : ""),
        "data-id": c.id,
        fill: "none",
      });
      if (c.kind === "fit" || c.kind === "tone" || c.kind === "inner") {
        slotRect.setAttribute("class", slotRect.getAttribute("class") + " frame-" + c.kind);
        if (c.kind === "tone" && this.toneOverlaps(c)) {
          slotRect.classList.add("overlap-warn");
        }
        this.layerFrames.appendChild(slotRect);
      } else {
        this.layerSlots.appendChild(slotRect);
      }

      if (c.mode === "frame" || c.kind === "inner" || !c.atom) continue;
      const ol = outlines[c.atom];
      if (!ol || !ol.d) continue;

      let m;
      const preview = this.fitById && this.fitById[c.id];
      if (c.mode === "tone") {
        m = P.svgTransformForTone(c.cell, ol.src_box || ol.ink, { stageSize: STAGE });
      } else if (preview && preview.transform && this.scene.ideo) {
        m = P.svgTransformFromFontAffine(preview.transform, this.scene.ideo, STAGE);
      } else {
        const src = c.design_box || this.scene.ideo;
        m = P.svgTransformForStretch(c.cell, src, {
          tuck: c.tuck !== false,
          stageSize: STAGE,
        });
      }
      const g = el("g", {
        transform: P.matrixAttr(m),
        class: "ink-g"
          + (c.kind === "slot" ? " slot-ink" : "")
          + (this.selection.has(c.id) ? " selected" : "")
          + (c.detached ? " detached" : ""),
        "data-id": c.id,
      });
      g.appendChild(el("path", { d: ol.d, class: "ink-path" }));
      this.layerInk.appendChild(g);

    }

    for (const c of comps) {
      if (!c.detached) continue;
      const cellR = boxToRect(c.cell);
      const t = el("text", {
        x: cellR.x + 6, y: cellR.y + 20, class: "detach-badge",
      });
      t.textContent = "D";
      this.layerHandles.appendChild(t);
    }

    // Thin read-only ink guide (layout mode). Handles sit on the class region.
    for (const c of comps) {
      if (c.mode === "frame" || c.kind === "fit" || c.kind === "inner" || !c.ink) continue;
      const inkR = boxToRect(c.ink);
      this.layerGuides.appendChild(el("rect", {
        x: inkR.x, y: inkR.y, width: inkR.w, height: inkR.h,
        class: "ink-guide", fill: "none",
      }));
    }

    const glyphMode = this.currentMode() === "glyph";
    for (const id of this.selection) {
      const c = this.compById(id);
      if (!c) continue;
      // Glyph mode does not edit the phonetic region (layout data).
      if (glyphMode && (c.kind === "inner" || c.kind === "fit" || c.kind === "sem")) {
        const cellR = boxToRect(c.cell);
        this.layerGuides.appendChild(el("rect", {
          x: cellR.x, y: cellR.y, width: cellR.w, height: cellR.h,
          class: "slot-preview",
        }));
        continue;
      }
      if (glyphMode) {
        // Glyph mode: handles sit on the painted letter. Dragging a corner
        // resizes that ink; the inverse writes design_box. Slot is dashed.
        const r = boxToRect(c.ink || c.cell);
        this.layerHandles.appendChild(el("rect", {
          x: r.x, y: r.y, width: r.w, height: r.h,
          class: "region-bounds", fill: "none",
        }));
        for (const [name, x, y] of [
          ["nw", r.x, r.y], ["n", r.x + r.w / 2, r.y], ["ne", r.x + r.w, r.y],
          ["w", r.x, r.y + r.h / 2], ["e", r.x + r.w, r.y + r.h / 2],
          ["sw", r.x, r.y + r.h], ["s", r.x + r.w / 2, r.y + r.h],
          ["se", r.x + r.w, r.y + r.h],
        ]) {
          this.layerHandles.appendChild(el("circle", {
            cx: x, cy: y, r: HANDLE_R,
            class: "handle", "data-handle": name, "data-id": id, "data-glyph": "1",
          }));
        }
        const cellR = boxToRect(c.cell);
        this.layerGuides.appendChild(el("rect", {
          x: cellR.x, y: cellR.y, width: cellR.w, height: cellR.h,
          class: "slot-preview",
        }));
      } else {
        const r = boxToRect(c.cell);
        this.layerHandles.appendChild(el("rect", {
          x: r.x, y: r.y, width: r.w, height: r.h,
          class: "region-bounds", fill: "none",
        }));
        // Side partition wraps: only the shared edge that faces the sem.
        // Cap/cup/surround (no shared edge): all eight handles so the square can shrink.
        const sharedEdge = c.kind === "inner" ? this.innerSharedEdge() : null;
        if (c.kind === "inner" && sharedEdge) {
          const pts = {
            n: [r.x + r.w / 2, r.y],
            s: [r.x + r.w / 2, r.y + r.h],
            w: [r.x, r.y + r.h / 2],
            e: [r.x + r.w, r.y + r.h / 2],
          };
          if (pts[sharedEdge]) {
            this.layerHandles.appendChild(el("circle", {
              cx: pts[sharedEdge][0], cy: pts[sharedEdge][1], r: HANDLE_R,
              class: "handle", "data-handle": sharedEdge, "data-id": id,
            }));
          }
        } else {
          const handles = [
            ["nw", r.x, r.y], ["n", r.x + r.w / 2, r.y], ["ne", r.x + r.w, r.y],
            ["w", r.x, r.y + r.h / 2], ["e", r.x + r.w, r.y + r.h / 2],
            ["sw", r.x, r.y + r.h], ["s", r.x + r.w / 2, r.y + r.h], ["se", r.x + r.w, r.y + r.h],
          ];
          for (const [name, x, y] of handles) {
            this.layerHandles.appendChild(el("circle", {
              cx: x, cy: y, r: HANDLE_R,
              class: "handle", "data-handle": name, "data-id": id,
            }));
          }
        }
      }
    }

    const dt = performance.now() - t0;
    this._frameTimes.push(dt);
    if (this._frameTimes.length > 120) this._frameTimes.shift();
    if (this.opts.onRender) this.opts.onRender(this);
  };

  Stage.prototype.toneOverlaps = function (toneComp) {
    const toneCell = toneComp.cell;
    for (const c of this.scene.components) {
      if (c.id === toneComp.id) continue;
      if (c.kind === "tone") continue;
      const other = c.kind === "fit" ? c.cell : c.cell;
      if (P.boxesOverlapStrict(toneCell, other)) return true;
    }
    return false;
  };

  Stage.prototype.clientToUnit = function (e) {
    const pt = this.svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const ctm = this.svg.getScreenCTM().inverse();
    const sp = pt.matrixTransform(ctm);
    return [sp.x / STAGE, sp.y / STAGE];
  };

  Stage.prototype.hit = function (e) {
    const t = e.target;
    if (t && t.dataset && t.dataset.handle) {
      return { type: "handle", handle: t.dataset.handle, id: t.dataset.id };
    }
    // Walk up for data-id
    let n = t;
    while (n && n !== this.svg) {
      if (n.dataset && n.dataset.id) return { type: "body", id: n.dataset.id };
      n = n.parentNode;
    }
    return { type: "empty" };
  };

  Stage.prototype.onPointerDown = function (e) {
    if (!this.scene) return;
    const hit = this.hit(e);
    const unit = this.clientToUnit(e);

    if (hit.type === "empty") {
      if (!e.shiftKey) this.selection.clear();
      this._marquee = { x0: unit[0], y0: unit[1], x1: unit[0], y1: unit[1] };
      this.render();
      return;
    }

    if (hit.type === "body") {
      if (e.shiftKey) {
        if (this.selection.has(hit.id)) this.selection.delete(hit.id);
        else this.selection.add(hit.id);
      } else if (!this.selection.has(hit.id)) {
        this.selection.clear();
        this.selection.add(hit.id);
      }
    } else if (hit.type === "handle") {
      if (!this.selection.has(hit.id)) {
        this.selection.clear();
        this.selection.add(hit.id);
      }
    }

    const ids = [...this.selection];
    const snapshot = ids.map((id) => {
      const c = this.compById(id);
      return {
        id,
        local: cloneBox(c.local),
        cell: cloneBox(c.cell),
        ink: cloneBox(c.ink),
        design_box: c.design_box ? cloneBox(c.design_box) : null,
      };
    });

    // Glyph mode: only scale handles edit design_box; body drag is selection-only.
    // Inner (phonetic region): body drag is selection-only; only the shared-edge handle moves.
    let kind = hit.type === "handle" ? "resize" : "move";
    if (this.currentMode() === "glyph") {
      if (hit.type !== "handle") {
        this.render();
        if (this.opts.onSelect) this.opts.onSelect(this);
        e.preventDefault();
        return;
      }
      kind = "glyph-scale";
    } else if (hit.type === "body") {
      const bodyComp = this.compById(hit.id);
      if (bodyComp && bodyComp.kind === "inner") {
        this.render();
        if (this.opts.onSelect) this.opts.onSelect(this);
        e.preventDefault();
        return;
      }
    } else if (hit.type === "handle") {
      const hComp = this.compById(hit.id);
      if (hComp && hComp.kind === "inner") {
        const edge = this.innerSharedEdge();
        if (edge && hit.handle !== edge) {
          this.render();
          if (this.opts.onSelect) this.opts.onSelect(this);
          e.preventDefault();
          return;
        }
      }
    }

    this._drag = {
      kind,
      handle: hit.handle || null,
      start: unit,
      snapshot,
      alt: e.altKey,
      shift: e.shiftKey,
      meta: e.metaKey || e.ctrlKey,
    };
    this.render();
    if (this.opts.onSelect) this.opts.onSelect(this);
    e.preventDefault();
  };

  Stage.prototype.snapValue = function (v, guides, thresh) {
    if (!this.snapEnabled || (this._drag && this._drag.meta)) return v;
    let best = v, bestD = thresh;
    for (const g of guides) {
      const d = Math.abs(v - g);
      if (d < bestD) { bestD = d; best = g; }
    }
    return best;
  };

  Stage.prototype.collectGuides = function (excludeIds) {
    const g = [0, 0.5, 1];
    for (const c of this.scene.components) {
      if (excludeIds.has(c.id)) continue;
      const boxes = [c.cell, c.ink];
      for (const b of boxes) {
        g.push(b[0], b[0] + b[2], b[0] + b[2] / 2);
        g.push(b[1], b[1] + b[3], b[1] + b[3] / 2);
      }
    }
    return g;
  };

  Stage.prototype.onPointerMove = function (e) {
    if (this._marquee) {
      const u = this.clientToUnit(e);
      this._marquee.x1 = u[0];
      this._marquee.y1 = u[1];
      this.drawMarquee();
      return;
    }
    if (!this._drag) return;
    const u = this.clientToUnit(e);
    const dx = u[0] - this._drag.start[0];
    const dy = u[1] - this._drag.start[1];
    const guides = this.collectGuides(new Set(this._drag.snapshot.map((s) => s.id)));

    for (const snap of this._drag.snapshot) {
      const c = this.compById(snap.id);
      if (!c) continue;

      if (this._drag.kind === "glyph-scale") {
        this.scaleDesignBox(c, snap, this._drag.handle, u, e);
      } else if (this._drag.kind === "move") {
        // Layout mode edits the class region (cell) directly — no ink inverse.
        let cell = [
          snap.cell[0] + dx,
          snap.cell[1] + dy,
          snap.cell[2],
          snap.cell[3],
        ];
        cell[0] = this.snapValue(cell[0], guides, 0.01);
        cell[1] = this.snapValue(cell[1], guides, 0.01);
        cell = P.clampBox(cell);
        this.applyCell(c, cell);
      } else {
        // resize from handle
        this.resizeFromHandle(c, snap, this._drag.handle, u, e);
      }
    }
    this.render();
    if (this.opts.onDrag) this.opts.onDrag(this);
  };

  Stage.prototype.kindForLocal = function (c) {
    if (c.kind === "fit") return "fit";
    if (c.kind === "tone") return "tone";
    if (c.kind === "sem") return "sem";
    if (c.kind === "inner") return "inner";
    return "slot";
  };

  Stage.prototype.scaleDesignBox = function (c, snap, handle, u, e) {
    const base = (snap.ink || c.ink || c.cell).slice();
    let [x, y, w, h] = base;
    const x1 = x + w, y1 = y + h;
    const cx = x + w / 2, cy = y + h / 2;
    let nx = x, ny = y, nx1 = x1, ny1 = y1;
    if (handle.includes("w")) nx = u[0];
    if (handle.includes("e")) nx1 = u[0];
    if (handle.includes("n")) ny = u[1];
    if (handle.includes("s")) ny1 = u[1];
    let nw = nx1 - nx, nh = ny1 - ny;
    if (nw < 0) { nx += nw; nw = -nw; }
    if (nh < 0) { ny += nh; nh = -nh; }
    const lock = typeof this.opts.aspectLocked === "function"
      ? this.opts.aspectLocked()
      : this.opts.aspectLocked !== false;
    const edge = handle.length === 1;
    const MIN = 0.02;
    if (lock && !edge && w > 0 && h > 0) {
      const ar = w / h;
      if (nw / nh > ar) nh = nw / ar;
      else nw = nh * ar;
      if (nw < MIN) { nw = MIN; nh = MIN / ar; }
      if (nh < MIN) { nh = MIN; nw = MIN * ar; }
      nx = cx - nw / 2;
      ny = cy - nh / 2;
    } else {
      nw = Math.max(nw, MIN);
      nh = Math.max(nh, MIN);
    }
    const visual = [nx, ny, nw, nh];
    const ol = this.scene.outlines && this.scene.outlines[c.atom];
    const raw = (ol && ol.ink) || c.design_box;
    if (!raw) return;
    c.design_box = P.designBoxForInk(visual, c.cell, raw, c.tuck !== false);
    c._designBoxDirty = true;
    this.recomputeInk(c);
    for (const other of this.scene.components || []) {
      if (other === c || other.atom !== c.atom) continue;
      if ((other.family || null) !== (c.family || null)) continue;
      other.design_box = c.design_box.slice();
      other._designBoxDirty = true;
      this.recomputeInk(other);
    }
  };

  Stage.prototype.applyCell = function (c, cell) {
    const kind = this.kindForLocal(c);
    const local = P.cellToLocal(cell, {
      wrapInner:
        kind === "slot" && this.scene.wrap !== "full" ? this.scene.wrap_inner : null,
      fit: this.scene.fit,
      toned: !!this.scene.toned && (kind === "slot" || kind === "sem" || kind === "inner"),
      kind: kind,
    });
    this.applyLocal(c, local);
  };

  Stage.prototype.resizeFromHandle = function (c, snap, handle, u, e) {
    const shift = e.shiftKey;
    // Side-wrap phonetic region: single shared-edge handle keeps other edges fixed.
    // Cap/cup/surround have full handles; alt still ignored on inners (no center unpin).
    const alt = c.kind === "inner" ? false : e.altKey;
    // Always resize the class region (cell). Ink is a read-only guide.
    const base = snap.cell.slice();
    let [x, y, w, h] = base;
    const x1 = x + w, y1 = y + h;
    const cx = x + w / 2, cy = y + h / 2;
    let nx = x, ny = y, nx1 = x1, ny1 = y1;

    if (handle.includes("w")) nx = u[0];
    if (handle.includes("e")) nx1 = u[0];
    if (handle.includes("n")) ny = u[1];
    if (handle.includes("s")) ny1 = u[1];

    if (alt) {
      if (handle.includes("w") || handle.includes("e")) {
        const dw = (handle.includes("e") ? u[0] - x1 : x - u[0]);
        nx = cx - (w / 2 + dw);
        nx1 = cx + (w / 2 + dw);
      }
      if (handle.includes("n") || handle.includes("s")) {
        const dh = (handle.includes("s") ? u[1] - y1 : y - u[1]);
        ny = cy - (h / 2 + dh);
        ny1 = cy + (h / 2 + dh);
      }
    }

    let nw = nx1 - nx, nh = ny1 - ny;
    if (nw < 0) { nx += nw; nw = -nw; }
    if (nh < 0) { ny += nh; nh = -nh; }

    if (shift && w > 0 && h > 0) {
      const ar = w / h;
      if (handle === "n" || handle === "s") {
        nw = nh * ar;
        nx = alt ? cx - nw / 2 : x;
      } else if (handle === "e" || handle === "w") {
        nh = nw / ar;
        ny = alt ? cy - nh / 2 : y;
      } else {
        if (nw / nh > ar) nh = nw / ar;
        else nw = nh * ar;
        if (alt) { nx = cx - nw / 2; ny = cy - nh / 2; }
      }
    }

    this.applyCell(c, P.clampBox([nx, ny, nw, nh]));
  };

  Stage.prototype.currentMode = function () {
    if (typeof this.opts.getMode === "function") return this.opts.getMode();
    return this.opts.mode || "layout";
  };

  Stage.prototype.pushUndo = function (before, after) {
    this.undoStack.push({ before, after, mode: this.currentMode() });
    this.redoStack = [];
  };

  Stage.prototype.drawMarquee = function () {
    while (this.layerMarquee.firstChild) this.layerMarquee.removeChild(this.layerMarquee.firstChild);
    if (!this._marquee) return;
    const m = this._marquee;
    const x = Math.min(m.x0, m.x1) * STAGE;
    const y = Math.min(m.y0, m.y1) * STAGE;
    const w = Math.abs(m.x1 - m.x0) * STAGE;
    const h = Math.abs(m.y1 - m.y0) * STAGE;
    this.layerMarquee.appendChild(el("rect", {
      x, y, width: w, height: h, class: "marquee", fill: "none",
    }));
  };

  Stage.prototype.onPointerUp = function (e) {
    if (this._marquee) {
      const m = this._marquee;
      this._marquee = null;
      while (this.layerMarquee.firstChild) this.layerMarquee.removeChild(this.layerMarquee.firstChild);
      const x0 = Math.min(m.x0, m.x1), x1 = Math.max(m.x0, m.x1);
      const y0 = Math.min(m.y0, m.y1), y1 = Math.max(m.y0, m.y1);
      if (!e.shiftKey) this.selection.clear();
      for (const c of this.scene.components) {
        const b = c.ink || c.cell;
        const cx = b[0] + b[2] / 2, cy = b[1] + b[3] / 2;
        if (cx >= x0 && cx <= x1 && cy >= y0 && cy <= y1) this.selection.add(c.id);
      }
      this.render();
      if (this.opts.onSelect) this.opts.onSelect(this);
      return;
    }
    if (!this._drag) return;
    // Ignore click / sub-pixel jitter — do not commit or autosave.
    const end = this.clientToUnit(e);
    const dragDist = Math.hypot(
      end[0] - this._drag.start[0],
      end[1] - this._drag.start[1],
    );
    const before = this._drag.snapshot;
    if (dragDist < 0.004) {
      for (const s of before) {
        const c = this.compById(s.id);
        if (!c) continue;
        c.local = cloneBox(s.local);
        c.cell = cloneBox(s.cell);
        c.ink = cloneBox(s.ink);
      }
      this._drag = null;
      this.render();
      return;
    }
    // commit undo
    const after = before.map((s) => {
      const c = this.compById(s.id);
      return { id: s.id, local: cloneBox(c.local), cell: cloneBox(c.cell), ink: cloneBox(c.ink) };
    });
    if (this._drag.kind === "glyph-scale") {
      for (const s of before) {
        const c = this.compById(s.id);
        if (c && c._designBoxDirty && this.opts.onDesignBoxEdit) {
          this.opts.onDesignBoxEdit(c);
          c._designBoxDirty = false;
        }
      }
      this.pushUndo(before, after);
      this._drag = null;
      return;
    }
    const changed = before.some((s, i) => s.local.some((v, j) => Math.abs(v - after[i].local[j]) > 1e-9));
    if (changed) {
      this.pushUndo(before, after);
      this.writeSelectionToRules();
      if (this.opts.onEdit) this.opts.onEdit(this);
    }
    this._drag = null;
  };

  Stage.prototype.writeSelectionToRules = function () {
    // Sync component locals into rules/layout via keys
    for (const id of this.selection.size ? this.selection : []) {
      /* written in onEdit by app using all dirty comps */
    }
    for (const c of this.scene.components) {
      if (c.kind === "fit") {
        this.rules.tone = this.rules.tone || {};
        this.rules.tone.fit = c.local.slice();
      } else if (c.kind === "tone") {
        this.rules.tone = this.rules.tone || {};
        this.rules.tone.box = c.local.slice();
      } else if (c.kind === "inner") {
        const wrap = this.scene.wrap;
        const th = c.thickness || this.scene.thickness;
        if (wrap && wrap !== "full") {
          this.layout = this.layout || {};
          this.layout.slots = this.layout.slots || {};
          this.layout.slots[wrap] = this.layout.slots[wrap] || {};
          if (th) {
            this.layout.slots[wrap].inners = this.layout.slots[wrap].inners || {};
            // Prefer structure-scoped key from the component when present.
            const key = c.key || "";
            const m = key.match(/\.inners\.[^.]+\.(.+)$/);
            if (m) {
              const byTh = this.layout.slots[wrap].inners[th];
              if (!byTh || Array.isArray(byTh)) {
                this.layout.slots[wrap].inners[th] = {};
              }
              this.layout.slots[wrap].inners[th][m[1]] = c.local.slice();
            } else {
              this.layout.slots[wrap].inners[th] = c.local.slice();
            }
            if (this.layout.slots[wrap].split) {
              delete this.layout.slots[wrap].split[th];
            }
          } else {
            this.layout.slots[wrap].inner = c.local.slice();
          }
          this.scene.wrap_inner = c.local.slice();
        }
      }
    }
  };

  Stage.prototype.writeComp = function (c) {
    const key = c.detached && c.atom_key ? c.atom_key : c.key;
    if (c.kind === "sem" && c.detached && this.scene.sem) {
      const wrap = this.scene.wrap;
      const radKey = `layout.slots.${wrap}.radicals.${this.scene.sem}`;
      return { key: radKey, box: c.local.slice() };
    }
    return { key, box: c.local.slice() };
  };

  Stage.prototype.onKey = function (e) {
    if (!this.scene) return;
    const mod = e.metaKey || e.ctrlKey;
    if (mod && e.key === "z" && !e.shiftKey) {
      e.preventDefault();
      this.undo();
      return;
    }
    if (mod && (e.key === "Z" || (e.key === "z" && e.shiftKey))) {
      e.preventDefault();
      this.redo();
      return;
    }
    if (!this.selection.size) return;
    // Phonetic region only moves via its shared-edge handle.
    if ([...this.selection].some((id) => {
      const c = this.compById(id);
      return c && c.kind === "inner";
    })) return;
    const step = e.shiftKey ? this.nudgeStep * 5 : this.nudgeStep;
    let dx = 0, dy = 0;
    if (e.key === "ArrowLeft") dx = -step;
    else if (e.key === "ArrowRight") dx = step;
    else if (e.key === "ArrowUp") dy = -step;
    else if (e.key === "ArrowDown") dy = step;
    else return;
    e.preventDefault();
    const before = [...this.selection].map((id) => {
      const c = this.compById(id);
      return { id, local: cloneBox(c.local), cell: cloneBox(c.cell), ink: cloneBox(c.ink) };
    });
    for (const id of this.selection) {
      const c = this.compById(id);
      const local = P.clampBox([c.local[0] + dx, c.local[1] + dy, c.local[2], c.local[3]]);
      this.applyLocal(c, local);
    }
    const after = [...this.selection].map((id) => {
      const c = this.compById(id);
      return { id, local: cloneBox(c.local), cell: cloneBox(c.cell), ink: cloneBox(c.ink) };
    });
    this.pushUndo(before, after);
    this.render();
    if (this.opts.onEdit) this.opts.onEdit(this);
  };

  Stage.prototype.applySnapshot = function (snap) {
    for (const s of snap) {
      const c = this.compById(s.id);
      if (!c) continue;
      this.applyLocal(c, s.local);
    }
    this.render();
  };

  Stage.prototype.undo = function () {
    const entry = this.undoStack[this.undoStack.length - 1];
    if (!entry) return;
    if (entry.mode && entry.mode !== this.currentMode()) {
      if (this.opts.onStatus) {
        this.opts.onStatus(
          `Undo is tagged ${entry.mode}; switch mode to replay`,
          "err",
        );
      }
      return;
    }
    this.undoStack.pop();
    this.applySnapshot(entry.before);
    this.redoStack.push(entry);
    if (this.opts.onEdit) this.opts.onEdit(this);
  };

  Stage.prototype.redo = function () {
    const entry = this.redoStack[this.redoStack.length - 1];
    if (!entry) return;
    if (entry.mode && entry.mode !== this.currentMode()) {
      if (this.opts.onStatus) {
        this.opts.onStatus(
          `Redo is tagged ${entry.mode}; switch mode to replay`,
          "err",
        );
      }
      return;
    }
    this.redoStack.pop();
    this.applySnapshot(entry.after);
    this.undoStack.push(entry);
    if (this.opts.onEdit) this.opts.onEdit(this);
  };

  Stage.prototype.resetSelection = function (toDefault) {
    if (!this.baseline && !toDefault) return;
    const before = [...this.selection].map((id) => {
      const c = this.compById(id);
      return { id, local: cloneBox(c.local), cell: cloneBox(c.cell), ink: cloneBox(c.ink) };
    });
    for (const id of this.selection) {
      const c = this.compById(id);
      let local;
      if (toDefault) {
        local = (c._equal || c.equal_split || c.local).slice();
      } else {
        local = (c._baseline || c.local).slice();
      }
      this.applyLocal(c, local);
    }
    const after = [...this.selection].map((id) => {
      const c = this.compById(id);
      return { id, local: cloneBox(c.local), cell: cloneBox(c.cell), ink: cloneBox(c.ink) };
    });
    this.pushUndo(before, after);
    this.render();
    if (this.opts.onEdit) this.opts.onEdit(this, { resetDefault: !!toDefault });
  };

  Stage.prototype.p95FrameMs = function () {
    if (!this._frameTimes.length) return 0;
    const s = this._frameTimes.slice().sort((a, b) => a - b);
    return s[Math.floor(s.length * 0.95)];
  };

  Stage.prototype.clearUndo = function () {
    this.undoStack = [];
    this.redoStack = [];
  };

  global.JCZStage = Stage;
})(typeof globalThis !== "undefined" ? globalThis : window);
