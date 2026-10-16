/**
 * Lab family browser — port of font/samples/index.html product builder.
 * Tick slots + letters → cartesian product for one structural family.
 */
(function (global) {
  "use strict";

  function cartesian(arrays) {
    if (!arrays.length) return [[]];
    return arrays.reduce((acc, arr) => {
      const next = [];
      for (const a of acc) for (const b of arr) next.push(a.concat([b]));
      return next;
    }, [[]]);
  }

  function LabExplorer(inv, opts) {
    this.inv = inv;
    this.opts = opts || {};
    this.pageSize = inv.page_size || 200;
    // Default: classical dual — onset0 + nucleus (same as explorer)
    this.slots = [true, false, false, true, false, false, false];
    // Light first paint: a few consonants + V finals
    const c0 = (inv.consonants || []).slice(0, 6).map((c) => c.atom);
    const v0 = (inv.finals_v || []).slice(0, 4).map((f) => f.atom);
    this.selectedC = new Set(c0.length ? c0 : (inv.consonants || []).map((c) => c.atom));
    this.selectedV = new Set(v0.length ? v0 : (inv.finals_v || []).map((f) => f.atom));
    this.selectedVC = new Set();
    this.selectedTones = new Set();
    this.wrap = "full";
    /** @type {Set<string>} selected radicals for the active wrap (multi). */
    this.selectedSems = new Set();
    /** Thickness filter: "all" | "thin" | "medium" | "thick". */
    this.thicknessFilter = "all";
    this.page = 0;
    this.product = [];
    this.shape = { ok: false, label: "—" };
  }

  /** Restore first-paint letter/wrap picks (does not touch designed.json). */
  LabExplorer.prototype.resetDefaults = function () {
    this.slots = [true, false, false, true, false, false, false];
    const c0 = (this.inv.consonants || []).slice(0, 6).map((c) => c.atom);
    const v0 = (this.inv.finals_v || []).slice(0, 4).map((f) => f.atom);
    this.selectedC = new Set(
      c0.length ? c0 : (this.inv.consonants || []).map((c) => c.atom),
    );
    this.selectedV = new Set(
      v0.length ? v0 : (this.inv.finals_v || []).map((f) => f.atom),
    );
    this.selectedVC = new Set();
    this.selectedTones = new Set();
    this.wrap = "full";
    this.selectedSems = new Set();
    this.thicknessFilter = "all";
    this.page = 0;
  };

  LabExplorer.prototype.wrapSemSig = function () {
    const sems = [...this.selectedSems].sort().join("");
    return (this.wrap || "full") + "|" + sems + "|" + (this.thicknessFilter || "all");
  };

  LabExplorer.prototype.onsetCount = function () {
    return [0, 1, 2].filter((i) => this.slots[i]).length;
  };
  LabExplorer.prototype.codaCount = function () {
    return [4, 5, 6].filter((i) => this.slots[i]).length;
  };
  LabExplorer.prototype.hasNucleus = function () {
    return !!this.slots[3];
  };

  LabExplorer.prototype.shapeInfo = function () {
    const on = this.onsetCount();
    const co = this.codaCount();
    const nuc = this.hasNucleus();
    if (!nuc && on === 0 && co === 0)
      return { ok: false, label: "empty", warn: "Tick at least one slot." };
    if (!nuc && on === 1 && co === 0)
      return { ok: true, label: "unary (mark + letter)", fam: "unary", tmpl: "U" };
    if (!nuc && on >= 2 && co === 0)
      return { ok: true, label: `CO stack h=${on}`, fam: "co", tmpl: "CO" };
    if (!nuc && on === 0 && co >= 1)
      return { ok: false, label: "coda-only", warn: "Coda without nucleus is not a shaped family." };
    if (!nuc && on >= 1 && co >= 1)
      return {
        ok: false,
        label: "onset+coda, no nucleus",
        warn: "Not in the 35 shapes; font will not compose.",
      };
    if (nuc && on === 0 && co === 0)
      return { ok: true, label: "unary nucleus", fam: "unary", tmpl: "U" };
    if (nuc && on === 1 && co === 0)
      return { ok: true, label: "classical dual", fam: "classical", tmpl: "D-*" };
    if (nuc && on === 1 && co === 1)
      return { ok: true, label: "remaining-axis", fam: "remaining-axis", tmpl: "RA" };
    if (nuc && on === 0 && co >= 1)
      return { ok: true, label: `nucleus-coda c${co}`, fam: "nucleus-coda", tmpl: "NC" };
    if (nuc && on >= 1)
      return { ok: true, label: `cluster o${on}c${co}`, fam: "cluster", tmpl: "CC" };
    return { ok: false, label: "?", warn: "Unsupported mask." };
  };

  LabExplorer.prototype.selectedCons = function () {
    return (this.inv.consonants || []).filter((c) => this.selectedC.has(c.atom));
  };
  LabExplorer.prototype.selectedFinals = function () {
    const out = [];
    for (const f of this.inv.finals_v || []) if (this.selectedV.has(f.atom)) out.push(f);
    for (const f of this.inv.finals_vc || []) if (this.selectedVC.has(f.atom)) out.push(f);
    return out;
  };

  LabExplorer.prototype.buildProduct = function () {
    const info = this.shapeInfo();
    this.shape = info;
    const cons = this.selectedCons();
    const fins = this.selectedFinals();
    const on = this.onsetCount();
    const co = this.codaCount();
    const nuc = this.hasNucleus();
    const tones = this.inv.tones || [];
    const J = this.inv.joiner || "\u200d";
    this.product = [];
    if (!info.ok) return info;

    const toneVariants = () => {
      if (this.selectedTones.size === 0) return [null];
      return tones.filter((t) => this.selectedTones.has(t.atom));
    };

    const modeByAtom = {};
    for (const c of this.inv.consonants || []) {
      modeByAtom[c.atom] = c.mode || "lr";
    }
    // Lone onset keeps its IDC with the nucleus (tb→nested dual, lr→equal columns).
    // Onset clusters (cc+) always columnize — mode is not a shape fork.
    const onsetModeFor = (onsetAtoms) => {
      if (!onsetAtoms || onsetAtoms.length !== 1) return null;
      return modeByAtom[onsetAtoms[0]] || "lr";
    };

    const pushRow = (onset, nucleus, coda, johabParts, label, extra) => {
      const start = this.product.length;
      for (const tone of toneVariants()) {
        const parts = johabParts.slice();
        let labs = label;
        let toneAtom = null;
        let toneDigit = null;
        if (tone) {
          parts.push(tone.char);
          toneAtom = tone.atom;
          toneDigit = tone.digit;
          labs = label + tone.digit;
        }
        const base = {
          onset: onset.slice(),
          nucleus: nucleus || "",
          coda: coda.slice(),
          tone: toneAtom,
          toneDigit,
          onsetMode: onsetModeFor(onset),
          letters: onset.join("") + (nucleus || "") + coda.join("") + (toneAtom || ""),
          johab: parts.join(J),
          label: labs,
          roman: labs, // explorer roman-ish label; may not parse — scene uses atoms
          ...(extra || {}),
        };
        if (this.wrap === "full") {
          this.product.push({ ...base, wrap: "full", sem: null });
        } else {
          // One card per selected radical (insertion order) so they sit side by side.
          const byChar = {};
          for (const s of this.allSemsForWrap()) byChar[s.char] = s;
          for (const sem of this.selectedSems) {
            if (!byChar[sem]) continue;
            this.product.push({
              ...base,
              wrap: this.wrap,
              sem,
              thickness: byChar[sem].thickness || null,
            });
          }
        }
      }
      return this.product.length - start;
    };

    const um = this.inv.unary_mark;

    if (!nuc && on === 1 && co === 0) {
      for (const c of cons) {
        pushRow([c.atom], "", [], [um.char, c.char], c.roman, { unary: true });
      }
      return info;
    }
    if (!nuc && on >= 2 && co === 0) {
      const cols = Array.from({ length: on }, () => cons);
      for (const combo of cartesian(cols)) {
        pushRow(
          combo.map((x) => x.atom),
          "",
          [],
          combo.map((x) => x.char),
          combo.map((x) => x.roman).join(""),
        );
      }
      return info;
    }
    if (nuc && on === 0 && co === 0) {
      for (const f of fins) {
        pushRow([], f.atom, [], [um.char, f.char], f.roman, {
          onset: [],
          nucleus: f.atom,
          coda: [],
          unary: true,
        });
      }
      return info;
    }
    if (nuc && on === 1 && co === 0) {
      for (const c of cons)
        for (const f of fins) {
          pushRow([c.atom], f.atom, [], [c.char, f.char], c.roman + f.roman);
        }
      return info;
    }
    if (nuc && on === 1 && co === 1) {
      for (const c of cons)
        for (const f of fins)
          for (const d of cons) {
            pushRow(
              [c.atom],
              f.atom,
              [d.atom],
              [c.char, f.char, d.char],
              c.roman + f.roman + d.roman,
            );
          }
      return info;
    }
    if (nuc && on === 0 && co >= 1) {
      const codaCols = Array.from({ length: co }, () => cons);
      for (const f of fins) {
        for (const combo of cartesian(codaCols)) {
          pushRow(
            [],
            f.atom,
            combo.map((x) => x.atom),
            [f.char, ...combo.map((x) => x.char)],
            f.roman + combo.map((x) => x.roman).join(""),
          );
        }
      }
      return info;
    }
    if (nuc && on >= 1) {
      const onCols = Array.from({ length: on }, () => cons);
      const coCols = Array.from({ length: co }, () => cons);
      const onsetCombos = cartesian(onCols);
      const codaCombos = co === 0 ? [[]] : cartesian(coCols);
      for (const oc of onsetCombos) {
        for (const f of fins) {
          for (const cd of codaCombos) {
            pushRow(
              oc.map((x) => x.atom),
              f.atom,
              cd.map((x) => x.atom),
              [...oc.map((x) => x.char), f.char, ...cd.map((x) => x.char)],
              oc.map((x) => x.roman).join("") + f.roman + cd.map((x) => x.roman).join(""),
            );
          }
        }
      }
      return info;
    }
    return info;
  };

  LabExplorer.prototype.pageSlice = function () {
    this.buildProduct();
    const total = this.product.length;
    const pages = Math.max(1, Math.ceil(total / this.pageSize));
    if (this.page >= pages) this.page = pages - 1;
    if (this.page < 0) this.page = 0;
    const start = this.page * this.pageSize;
    return {
      total,
      pages,
      page: this.page,
      start,
      slice: this.product.slice(start, start + this.pageSize),
      shape: this.shape,
    };
  };

  LabExplorer.prototype.allSemsForWrap = function () {
    if (this.wrap === "full") return [];
    const by = this.inv.semanophores_by_wrap || {};
    return by[this.wrap] || [];
  };

  LabExplorer.prototype.semsForWrap = function () {
    const all = this.allSemsForWrap();
    if (this.thicknessFilter === "all") return all;
    return all.filter((s) => s.thickness === this.thicknessFilter);
  };

  LabExplorer.prototype.wrapHasClasses = function () {
    if (this.wrap === "full") return false;
    const wrapMeta = (this.inv.wraps || []).find((w) => w.id === this.wrap);
    if (wrapMeta && wrapMeta.by_class) return true;
    return this.allSemsForWrap().some((s) => s.thickness);
  };

  /** Mount pickers into DOM hosts. opts: {onChange} */
  LabExplorer.prototype.mount = function (hosts) {
    const self = this;
    const onChange = () => {
      self.page = 0;
      if (self.opts.onChange) self.opts.onChange(self);
    };

    function fillLetters(host, rows, set) {
      host.innerHTML = "";
      for (const row of rows) {
        const lab = document.createElement("label");
        lab.className = "letter-tog" + (set.has(row.atom) ? " on" : "");
        const inp = document.createElement("input");
        inp.type = "checkbox";
        inp.checked = set.has(row.atom);
        const atom = document.createElement("span");
        atom.className = "atom";
        atom.textContent = row.atom;
        const rom = document.createElement("span");
        rom.className = "rom";
        rom.textContent = row.roman || row.digit || "";
        lab.append(inp, atom, rom);
        inp.onchange = () => {
          if (inp.checked) set.add(row.atom);
          else set.delete(row.atom);
          lab.classList.toggle("on", inp.checked);
          onChange();
        };
        host.appendChild(lab);
      }
    }

    function renderSlots() {
      const slotRow = hosts.slots;
      slotRow.innerHTML = "";
      const labels = ["c", "c", "c", "v/vc", "c", "c", "c"];
      labels.forEach((lab, i) => {
        if (i === 3) {
          const sep = document.createElement("span");
          sep.className = "sep";
          sep.textContent = "·";
          slotRow.appendChild(sep);
        }
        const el = document.createElement("div");
        el.className = "slot" + (self.slots[i] ? " on" : "") + (i === 3 ? " nuc" : "");
        el.innerHTML = `<span class="chk">${self.slots[i] ? "☑" : "☐"}</span><span class="lab">[${lab}]</span>`;
        el.onclick = () => {
          self.slots[i] = !self.slots[i];
          onChange();
          renderSlots();
        };
        slotRow.appendChild(el);
        if (i === 3) {
          const sep2 = document.createElement("span");
          sep2.className = "sep";
          sep2.textContent = "·";
          slotRow.appendChild(sep2);
        }
      });
    }

    function pruneSelectedSems() {
      if (self.wrap === "full") {
        self.selectedSems.clear();
        return;
      }
      const allowed = new Set(self.allSemsForWrap().map((s) => s.char));
      for (const ch of [...self.selectedSems]) {
        if (!allowed.has(ch)) self.selectedSems.delete(ch);
      }
      if (self.selectedSems.size === 0) {
        const first = self.allSemsForWrap()[0];
        if (first) self.selectedSems.add(first.char);
      }
    }

    function renderWrap() {
      const host = hosts.wraps;
      host.innerHTML = "";
      for (const w of self.inv.wraps || [{ id: "full" }]) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip" + (self.wrap === w.id ? " on" : "");
        btn.textContent = w.id;
        btn.onclick = () => {
          self.wrap = w.id;
          self.thicknessFilter = "all";
          pruneSelectedSems();
          renderWrap();
          renderSems();
          onChange();
        };
        host.appendChild(btn);
      }
    }

    function renderSems(opts) {
      opts = opts || {};
      const host = hosts.sems;
      const prevScroll = host.scrollTop;
      const focusChar = opts.focusChar || null;
      host.innerHTML = "";
      if (self.wrap === "full") {
        host.innerHTML = '<p class="help">No radical when wrap is full.</p>';
      } else {
        const n = self.selectedSems.size;
        const hint = document.createElement("p");
        hint.className = "help";
        hint.style.margin = "0 0 0.35rem";
        hint.textContent =
          n
            ? `${n} selected — family grid lists every phonetic × radical. Click to toggle.`
            : "Select radicals to compare (All / None above, or click chips).";
        host.appendChild(hint);

        const head = document.createElement("div");
        head.className = "sem-chips-head";

        if (self.wrapHasClasses()) {
          const filterRow = document.createElement("div");
          filterRow.className = "btn-row sem-filter-row";
          for (const f of ["all", "thin", "medium", "thick"]) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className =
              "chip" + (self.thicknessFilter === f ? " on" : "");
            btn.textContent = f;
            btn.title = "Show " + f + " radicals";
            btn.onclick = () => {
              self.thicknessFilter = f;
              // Filter only changes which chips are listed — keep selection + scroll.
              renderSems({ focusChar: [...self.selectedSems][0] || null });
            };
            filterRow.appendChild(btn);
          }
          const clearBtn = document.createElement("button");
          clearBtn.type = "button";
          clearBtn.className = "chip";
          clearBtn.textContent = "clear";
          clearBtn.title = "Deselect all radicals";
          clearBtn.onclick = () => {
            self.selectedSems.clear();
            renderSems();
            onChange();
          };
          filterRow.appendChild(clearBtn);
          head.appendChild(filterRow);
        }

        if (n) {
          const picked = document.createElement("p");
          picked.className = "help sem-selected-line";
          picked.textContent = "On stage: " + [...self.selectedSems].join(" ");
          head.appendChild(picked);
        }
        host.appendChild(head);

        function addChip(grid, s, thicknessLabel) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className =
            "chip sem" + (self.selectedSems.has(s.char) ? " on" : "");
          btn.textContent = s.char;
          btn.dataset.char = s.char;
          btn.title =
            s.wrap +
            (thicknessLabel ? " · " + thicknessLabel : "") +
            (s.is_default ? "" : " (alt)") +
            " · click to toggle";
          btn.onclick = () => {
            if (self.selectedSems.has(s.char)) self.selectedSems.delete(s.char);
            else self.selectedSems.add(s.char);
            renderSems({ focusChar: s.char });
            onChange();
          };
          grid.appendChild(btn);
        }

        const body = document.createElement("div");
        body.className = "sem-chips-body";
        const rows = self.semsForWrap();
        if (self.wrapHasClasses()) {
          const order = ["thin", "medium", "thick"];
          const groups = {};
          for (const s of rows) {
            const t = s.thickness || "other";
            (groups[t] = groups[t] || []).push(s);
          }
          for (const t of order) {
            const list = groups[t];
            if (!list || !list.length) continue;
            const heading = document.createElement("p");
            heading.className = "help";
            heading.style.margin = "0.35rem 0 0.15rem";
            heading.textContent = t + " (" + list.length + ")";
            body.appendChild(heading);
            const grid = document.createElement("div");
            grid.className = "sem-chip-grid";
            for (const s of list) addChip(grid, s, t);
            body.appendChild(grid);
          }
        } else {
          const grid = document.createElement("div");
          grid.className = "sem-chip-grid";
          for (const s of rows) addChip(grid, s, null);
          body.appendChild(grid);
        }
        host.appendChild(body);
      }
      const unc = self.inv.unclassified || [];
      if (unc.length) {
        const note = document.createElement("p");
        note.className = "help";
        note.textContent =
          "Unclassified (no slot yet — not placeable): " + unc.join(" ");
        host.appendChild(note);
      }

      // Rebuilding the chip list used to jump the sidebar and "lose" the radical.
      host.scrollTop = prevScroll;
      if (focusChar) {
        const el = host.querySelector(
          '.chip.sem[data-char="' +
            focusChar.replace(/\\/g, "\\\\").replace(/"/g, '\\"') +
            '"]',
        );
        if (el && el.scrollIntoView) {
          el.scrollIntoView({ block: "nearest", inline: "nearest" });
        }
      }
    }

    function wireAllNone(btnAll, btnNone, set, atoms) {
      if (btnAll)
        btnAll.onclick = () => {
          set.clear();
          atoms.forEach((a) => set.add(a));
          remountLetters();
          onChange();
        };
      if (btnNone)
        btnNone.onclick = () => {
          set.clear();
          remountLetters();
          onChange();
        };
    }

    function remountLetters() {
      fillLetters(hosts.cons, self.inv.consonants || [], self.selectedC);
      fillLetters(hosts.v, self.inv.finals_v || [], self.selectedV);
      fillLetters(hosts.vc, self.inv.finals_vc || [], self.selectedVC);
      fillLetters(
        hosts.tones,
        (self.inv.tones || []).map((t) => ({ atom: t.atom, roman: t.digit })),
        self.selectedTones,
      );
    }

    renderSlots();
    remountLetters();
    renderWrap();
    renderSems();

    wireAllNone(hosts.cAll, hosts.cNone, self.selectedC, (self.inv.consonants || []).map((c) => c.atom));
    wireAllNone(hosts.vAll, hosts.vNone, self.selectedV, (self.inv.finals_v || []).map((f) => f.atom));
    wireAllNone(hosts.vcAll, hosts.vcNone, self.selectedVC, (self.inv.finals_vc || []).map((f) => f.atom));
    wireAllNone(hosts.tAll, hosts.tNone, self.selectedTones, (self.inv.tones || []).map((t) => t.atom));

    if (hosts.semAll)
      hosts.semAll.onclick = () => {
        if (self.wrap === "full") return;
        self.selectedSems.clear();
        // All visible under the current thickness filter.
        for (const s of self.semsForWrap()) self.selectedSems.add(s.char);
        renderSems();
        onChange();
      };
    if (hosts.semNone)
      hosts.semNone.onclick = () => {
        self.selectedSems.clear();
        renderSems();
        onChange();
      };

    if (hosts.prevPage)
      hosts.prevPage.onclick = () => {
        if (self.page > 0) {
          self.page--;
          if (self.opts.onChange) self.opts.onChange(self);
        }
      };
    if (hosts.nextPage)
      hosts.nextPage.onclick = () => {
        const { pages } = self.pageSlice();
        if (self.page < pages - 1) {
          self.page++;
          if (self.opts.onChange) self.opts.onChange(self);
        }
      };

    this._remountLetters = remountLetters;
    this._renderSlots = renderSlots;
    this._renderWrap = renderWrap;
    this._renderSems = renderSems;
  };

  global.LabExplorer = LabExplorer;
})(typeof globalThis !== "undefined" ? globalThis : window);
