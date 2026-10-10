#!/usr/bin/env node
/**
 * Render one KAGE glyph to SVG.
 * Usage: node render-glyph.cjs <buhin.json> <glyphName> [out.svg]
 */
const fs = require("fs");
const path = require("path");
const { Kage, Polygons } = require("./kage-engine/lib/cjs/index.js");

function main() {
  const [, , buhinPath, glyphName, outPath] = process.argv;
  if (!buhinPath || !glyphName) {
    console.error("usage: render-glyph.cjs <buhin.json> <glyphName> [out.svg]");
    process.exit(1);
  }
  const buhin = JSON.parse(fs.readFileSync(buhinPath, "utf8"));
  const kage = new Kage();
  for (const [name, data] of Object.entries(buhin)) {
    if (typeof data === "string" && data.length) kage.kBuhin.push(name, data);
  }
  if (!buhin[glyphName]) {
    console.error(`missing buhin: ${glyphName}`);
    process.exit(2);
  }
  const polygons = new Polygons();
  kage.makeGlyph(polygons, glyphName);
  let svg = polygons.generateSVG();
  svg = svg.replace(
    'viewBox="0 0 200 200" width="200" height="200"',
    'viewBox="0 0 200 200" width="1000" height="1000"'
  );
  if (outPath) {
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, svg + "\n", "utf8");
  } else {
    process.stdout.write(svg + "\n");
  }
}

main();
