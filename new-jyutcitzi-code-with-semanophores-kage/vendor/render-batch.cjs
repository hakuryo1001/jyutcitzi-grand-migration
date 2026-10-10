#!/usr/bin/env node
/**
 * Batch-render KAGE glyphs.
 * Usage: node render-batch.cjs <buhin.json> <jobs.json>
 * jobs.json: [ { "name": "jcz-P-…", "out": "/abs/path.svg" }, … ]
 * Prints JSON summary to stdout.
 */
const fs = require("fs");
const path = require("path");
const { Kage, Polygons } = require("./kage-engine/lib/cjs/index.js");

function main() {
  const [, , buhinPath, jobsPath] = process.argv;
  if (!buhinPath || !jobsPath) {
    console.error("usage: render-batch.cjs <buhin.json> <jobs.json>");
    process.exit(1);
  }
  const buhin = JSON.parse(fs.readFileSync(buhinPath, "utf8"));
  const jobs = JSON.parse(fs.readFileSync(jobsPath, "utf8"));
  const kage = new Kage();
  for (const [name, data] of Object.entries(buhin)) {
    if (typeof data === "string" && data.length) kage.kBuhin.push(name, data);
  }
  let ok = 0;
  const errors = [];
  for (const job of jobs) {
    try {
      if (!buhin[job.name]) throw new Error(`missing buhin ${job.name}`);
      const polygons = new Polygons();
      kage.makeGlyph(polygons, job.name);
      let svg = polygons.generateSVG();
      svg = svg.replace(
        'viewBox="0 0 200 200" width="200" height="200"',
        'viewBox="0 0 200 200" width="1000" height="1000"'
      );
      fs.mkdirSync(path.dirname(job.out), { recursive: true });
      fs.writeFileSync(job.out, svg + "\n", "utf8");
      ok++;
    } catch (e) {
      errors.push({ name: job.name, error: String(e && e.message ? e.message : e) });
    }
  }
  process.stdout.write(JSON.stringify({ ok, errors: errors.length, sample: errors.slice(0, 5) }) + "\n");
  if (errors.length) process.exitCode = 3;
}

main();
