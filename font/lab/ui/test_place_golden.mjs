#!/usr/bin/env node
/**
 * Compare font/lab/ui/place.js against Python golden vectors.
 * Usage: node test_place_golden.mjs path/to/_place_golden.json
 */
import { readFileSync } from "fs";
import { pathToFileURL } from "url";
import { createRequire } from "module";
import { dirname, join } from "path";
import { fileURLToPath } from "url";
import vm from "vm";

const __dirname = dirname(fileURLToPath(import.meta.url));
const goldPath = process.argv[2];
if (!goldPath) {
  console.error("usage: node test_place_golden.mjs <golden.json>");
  process.exit(2);
}

const placeSrc = readFileSync(join(__dirname, "place.js"), "utf8");
const sandbox = { console, globalThis: {} };
sandbox.globalThis = sandbox;
vm.runInNewContext(placeSrc, sandbox);
const P = sandbox.JCZPlace || sandbox.globalThis.JCZPlace;
if (!P) {
  console.error("JCZPlace not defined");
  process.exit(1);
}

const gold = JSON.parse(readFileSync(goldPath, "utf8"));
const eps = 1e-5;
const fails = [];

function approx(a, b, path) {
  if (typeof a === "number" && typeof b === "number") {
    if (Math.abs(a - b) > eps) fails.push(`${path}: ${a} vs ${b}`);
    return;
  }
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) {
      fails.push(`${path}: len ${a.length} vs ${b.length}`);
      return;
    }
    a.forEach((v, i) => approx(v, b[i], `${path}[${i}]`));
    return;
  }
  if (a && typeof a === "object" && b && typeof b === "object") {
    for (const k of Object.keys(a)) approx(a[k], b[k], `${path}.${k}`);
    return;
  }
  if (a !== b) fails.push(`${path}: ${a} vs ${b}`);
}

gold.forEach((c, i) => {
  const tag = `case[${i}].${c.mode}`;
  if (c.mode === "stretch" || c.mode === "sem") {
    const ink = P.stretchInk(c.cell, c.ideo, c.letter_ink, c.tuck !== false);
    approx(ink, c.ink, `${tag}.ink`);
    const inv = P.inverseCellFromInk(ink, {
      ideo: c.ideo,
      letterInk: c.letter_ink,
      tuck: c.tuck !== false,
    });
    approx(inv, c.inverse || c.cell, `${tag}.inverse`);
    if (c.svg) {
      const svg = P.svgTransformForStretch(c.cell, c.ideo, { tuck: c.tuck !== false });
      approx(svg, c.svg, `${tag}.svg`);
    }
  } else if (c.mode === "nest") {
    const kind = c.kind || "slot";
    const cell = P.localToCell(c.local, {
      wrapInner: c.wrap_inner,
      fit: c.fit,
      toned: c.toned,
      kind,
    });
    approx(cell, c.cell, `${tag}.cell`);
    const back = P.cellToLocal(cell, {
      wrapInner: c.wrap_inner,
      fit: c.fit,
      toned: c.toned,
      kind,
    });
    approx(back, c.back_local, `${tag}.back_local`);
  } else if (c.mode === "design_box_for_ink") {
    const recovered = P.designBoxForInk(c.visual, c.cell, c.raw_ink, c.tuck !== false);
    approx(recovered, c.design_box, `${tag}.design_box`);
    const again = P.stretchInk(c.cell, recovered, c.raw_ink, c.tuck !== false);
    approx(again, c.visual, `${tag}.roundtrip`);
  } else if (c.mode === "tone") {
    const ink = P.toneInk(c.cell, c.src_box);
    approx(ink, c.ink, `${tag}.ink`);
    if (c.svg) {
      const svg = P.svgTransformForTone(c.cell, c.src_box);
      approx(svg, c.svg, `${tag}.svg`);
    }
  }
});

const out = { ok: fails.length === 0, fails, n: gold.length };
process.stdout.write(JSON.stringify(out) + "\n");
process.exit(fails.length ? 1 : 0);
