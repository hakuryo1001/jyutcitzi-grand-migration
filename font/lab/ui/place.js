/**
 * Shared slot→ink placement for Lab v3 (port of font/lab/place.py).
 * Unit square: origin top-left, y down, box = [x, y, w, h].
 * Source font space: y up. Ideograph / letter ink = [x0, y0, x1, y1].
 */
(function (global) {
  "use strict";

  const PAD = 0.005;
  const TUCK = 0.015;
  const MIN_SIDE = 0.05;

  function clampBox(box, minSide) {
    minSide = minSide == null ? MIN_SIDE : minSide;
    let [x, y, w, h] = box;
    // Cap size first — otherwise w>1 makes (1-w) negative and "clamp" keeps x<0.
    w = Math.min(Math.max(w, minSide), 1);
    h = Math.min(Math.max(h, minSide), 1);
    x = Math.min(Math.max(x, 0), 1 - w);
    y = Math.min(Math.max(y, 0), 1 - h);
    w = Math.min(w, 1 - x);
    h = Math.min(h, 1 - y);
    return [x, y, w, h];
  }

  function applyTuck(box) {
    let [x, y, w, h] = box;
    let tx = x, ty = y, tw = w, th = h;
    if (x > 1e-6) { tx += TUCK; tw -= TUCK; }
    if (x + w < 1.0 - 1e-6) tw -= TUCK;
    if (y > 1e-6) { ty += TUCK; th -= TUCK; }
    if (y + h < 1.0 - 1e-6) th -= TUCK;
    tw = Math.max(tw, 0.05);
    th = Math.max(th, 0.05);
    return [tx, ty, tw, th];
  }

  function padBox(box, pad) {
    pad = pad == null ? PAD : pad;
    const [x, y, w, h] = box;
    const dx = w * pad, dy = h * pad;
    return [x + dx, y + dy, Math.max(w - 2 * dx, 1e-9), Math.max(h - 2 * dy, 1e-9)];
  }

  function unpadBox(padded, pad) {
    pad = pad == null ? PAD : pad;
    const [px, py, pw, ph] = padded;
    const denom = 1 - 2 * pad;
    if (denom <= 1e-12) return padded.slice();
    const w = pw / denom, h = ph / denom;
    return [px - w * pad, py - h * pad, w, h];
  }

  function targetBox(cell, tuck) {
    const base = tuck === false ? cell : applyTuck(cell);
    return padBox(base);
  }

  function letterFracs(ideo, letterInk) {
    const [sx0, sy0, sx1, sy1] = ideo;
    const [lx0, ly0, lx1, ly1] = letterInk;
    const sw = Math.max(sx1 - sx0, 1e-9);
    const sh = Math.max(sy1 - sy0, 1e-9);
    const left = (lx0 - sx0) / sw;
    const right = (lx1 - sx0) / sw;
    const top = (sy1 - ly1) / sh;
    const bot = (sy1 - ly0) / sh;
    return [left, top, Math.max(right - left, 1e-9), Math.max(bot - top, 1e-9)];
  }

  function inkFromTarget(target, fracs) {
    const [px, py, pw, ph] = target;
    const [fl, ft, fw, fh] = fracs;
    return [px + fl * pw, py + ft * ph, fw * pw, fh * ph];
  }

  function targetFromInk(ink, fracs) {
    const [ix, iy, iw, ih] = ink;
    const [fl, ft, fw, fh] = fracs;
    const pw = iw / fw, ph = ih / fh;
    return [ix - fl * pw, iy - ft * ph, pw, ph];
  }

  function stretchInk(cell, ideo, letterInk, tuck) {
    return inkFromTarget(targetBox(cell, tuck !== false), letterFracs(ideo, letterInk));
  }

  function designBoxForInk(visual, cell, rawInk, tuck) {
    const [px, py, pw0, ph0] = targetBox(cell, tuck !== false);
    const [ix, iy, iw, ih] = visual;
    const [lx0, ly0, lx1, ly1] = rawInk;
    const pw = Math.max(pw0, 1e-9);
    const ph = Math.max(ph0, 1e-9);
    const fl = (ix - px) / pw;
    const ft = (iy - py) / ph;
    const fw = Math.max(iw, 1e-9) / pw;
    const fh = Math.max(ih, 1e-9) / ph;
    const lw = Math.max(lx1 - lx0, 1e-9);
    const lh = Math.max(ly1 - ly0, 1e-9);
    const sw = lw / fw;
    const sh = lh / fh;
    const sx0 = lx0 - fl * sw;
    const sx1 = sx0 + sw;
    const sy1 = ly1 + ft * sh;
    const sy0 = sy1 - sh;
    return [sx0, sy0, sx1, sy1];
  }

  function toneInk(cell, src) {
    const [tx0, ty0, tw, th] = cell;
    const tx1 = tx0 + tw;
    const [sx0, sy0, sx1, sy1] = src;
    const sw = Math.max(sx1 - sx0, 1e-9);
    const sh = Math.max(sy1 - sy0, 1e-9);
    const s = Math.min(tw / sw, th / sh);
    const inkW = (sx1 - sx0) * s;
    const inkH = (sy1 - sy0) * s;
    return [tx1 - inkW, ty0, inkW, inkH];
  }

  function forwardInk(cell, opts) {
    opts = opts || {};
    if (opts.mode === "tone") {
      return toneInk(cell, opts.srcBox || opts.letterInk || [0, 0, 1000, 1000]);
    }
    return stretchInk(cell, opts.ideo, opts.letterInk, opts.tuck !== false);
  }

  function tuckFlags(box) {
    const [x, y, w, h] = box;
    return [x > 1e-6, x + w < 1 - 1e-6, y > 1e-6, y + h < 1 - 1e-6];
  }

  function untuckBox(tucked, flags) {
    let [tx, ty, tw, th] = tucked;
    const [left, right, top, bot] = flags;
    if (left) { tx -= TUCK; tw += TUCK; }
    if (right) tw += TUCK;
    if (top) { ty -= TUCK; th += TUCK; }
    if (bot) th += TUCK;
    return [tx, ty, tw, th];
  }

  function inverseCellFromInk(ink, opts) {
    opts = opts || {};
    if (opts.mode === "tone") return clampBox(ink);
    const fracs = letterFracs(opts.ideo, opts.letterInk);
    const padded = targetFromInk(ink, fracs);
    const afterTuck = unpadBox(padded);
    if (opts.tuck === false) return clampBox(afterTuck);
    let cell = afterTuck;
    for (let i = 0; i < 8; i++) {
      const flags = tuckFlags(cell);
      let candidate = clampBox(untuckBox(afterTuck, flags));
      const check = applyTuck(candidate);
      if (
        Math.abs(check[0] - afterTuck[0]) < 1e-6 &&
        Math.abs(check[1] - afterTuck[1]) < 1e-6 &&
        Math.abs(check[2] - afterTuck[2]) < 1e-6 &&
        Math.abs(check[3] - afterTuck[3]) < 1e-6
      ) {
        return candidate;
      }
      cell = candidate;
    }
    return clampBox(cell);
  }

  function nest(outer, inner) {
    const [ox, oy, ow, oh] = outer;
    const [ix, iy, iw, ih] = inner;
    return [ox + ix * ow, oy + iy * oh, iw * ow, ih * oh];
  }

  function wrapBox(b, r) {
    return nest(r, b);
  }

  function unnest(outer, nested) {
    const [ox, oy, ow, oh] = outer;
    const [nx, ny, nw, nh] = nested;
    if (ow <= 1e-12 || oh <= 1e-12) return nested.slice();
    return [(nx - ox) / ow, (ny - oy) / oh, nw / ow, nh / oh];
  }

  function localToCell(local, opts) {
    opts = opts || {};
    const kind = opts.kind || "slot";
    // tone/fit stay cell-level (outermost); toned sem nests into FIT.
    if (kind === "tone" || kind === "fit") return local.slice();
    if (kind === "sem" || kind === "inner") {
      if (opts.toned && opts.fit) return nest(opts.fit, local);
      return local.slice();
    }
    let placed = local.slice();
    if (opts.wrapInner) placed = wrapBox(placed, opts.wrapInner);
    if (opts.toned && opts.fit) placed = nest(opts.fit, placed);
    return placed;
  }

  function cellToLocal(cell, opts) {
    opts = opts || {};
    const kind = opts.kind || "slot";
    if (kind === "tone" || kind === "fit") return cell.slice();
    if (kind === "sem" || kind === "inner") {
      if (opts.toned && opts.fit) return unnest(opts.fit, cell);
      return cell.slice();
    }
    let cur = cell.slice();
    if (opts.toned && opts.fit) cur = unnest(opts.fit, cur);
    if (opts.wrapInner) cur = unnest(opts.wrapInner, cur);
    return cur;
  }

  function svgTransformForStretch(cell, ideo, opts) {
    opts = opts || {};
    const stage = opts.stageSize == null ? 1000 : opts.stageSize;
    const tuck = opts.tuck !== false;
    const [px, py, pw, ph] = targetBox(cell, tuck);
    const [sx0, sy0, sx1, sy1] = ideo;
    const sw = Math.max(sx1 - sx0, 1e-9);
    const sh = Math.max(sy1 - sy0, 1e-9);
    const Spx = px * stage, Spy = py * stage;
    const Spw = pw * stage, Sph = ph * stage;
    const a = Spw / sw;
    const d = -Sph / sh;
    const e = Spx - sx0 * a;
    const f = Spy + sy1 * (Sph / sh);
    return { a, b: 0, c: 0, d, e, f };
  }

  function svgTransformForTone(cell, src, opts) {
    opts = opts || {};
    const S = opts.stageSize == null ? 1000 : opts.stageSize;
    const [tx0, ty0, tw, th] = cell;
    const tx1 = tx0 + tw;
    const [sx0, sy0, sx1, sy1] = src;
    const sw = Math.max(sx1 - sx0, 1e-9);
    const sh = Math.max(sy1 - sy0, 1e-9);
    const s = Math.min((tw * S) / sw, (th * S) / sh);
    return {
      a: s,
      b: 0,
      c: 0,
      d: -s,
      e: tx1 * S - sx1 * s,
      f: ty0 * S + sy1 * s,
    };
  }

  function matrixAttr(m) {
    return `matrix(${m.a} ${m.b} ${m.c} ${m.d} ${m.e} ${m.f})`;
  }

  function composeAffine(first, second) {
    // Apply first, then second. Axis-aligned (b = c = 0).
    return {
      a: second.a * first.a,
      b: 0,
      c: 0,
      d: second.d * first.d,
      e: second.a * first.e + second.e,
      f: second.d * first.f + second.f,
    };
  }

  function fontToStage(frame, stageSize) {
    const fx0 = frame[0], fy0 = frame[1], fx1 = frame[2], fy1 = frame[3];
    const fw = fx1 - fx0, fh = fy1 - fy0;
    const S = stageSize == null ? 1000 : stageSize;
    return {
      a: S / fw,
      b: 0,
      c: 0,
      d: -S / fh,
      e: -fx0 * S / fw,
      f: fy1 * S / fh,
    };
  }

  function svgTransformFromFontAffine(tf, frame, stageSize) {
    const first = Array.isArray(tf)
      ? { a: tf[0], b: tf[1], c: tf[2], d: tf[3], e: tf[4], f: tf[5] }
      : tf;
    return composeAffine(first, fontToStage(frame, stageSize));
  }

  function fontRectToUnit(rect, frame) {
    const fx0 = frame[0], fy0 = frame[1], fx1 = frame[2], fy1 = frame[3];
    const fw = fx1 - fx0, fh = fy1 - fy0;
    const left = (rect[0] - fx0) / fw;
    const right = (rect[2] - fx0) / fw;
    const top = (fy1 - rect[3]) / fh;
    const bot = (fy1 - rect[1]) / fh;
    return [left, top, right - left, bot - top];
  }

  function applyAffine(tf, x, y) {
    const a = Array.isArray(tf) ? tf[0] : tf.a;
    const b = Array.isArray(tf) ? tf[1] : tf.b;
    const c = Array.isArray(tf) ? tf[2] : tf.c;
    const d = Array.isArray(tf) ? tf[3] : tf.d;
    const e = Array.isArray(tf) ? tf[4] : tf.e;
    const f = Array.isArray(tf) ? tf[5] : tf.f;
    return [a * x + b * y + e, c * x + d * y + f];
  }

  function boxesOverlapStrict(a, b, eps) {
    eps = eps == null ? 1e-6 : eps;
    const ax = a[0], ay = a[1], aw = a[2], ah = a[3];
    const bx = b[0], by = b[1], bw = b[2], bh = b[3];
    const x0 = Math.max(ax, bx), y0 = Math.max(ay, by);
    const x1 = Math.min(ax + aw, bx + bw), y1 = Math.min(ay + ah, by + bh);
    const w = x1 - x0, h = y1 - y0;
    if (w <= 0 || h <= 0) return false;
    return w * h > eps;
  }

  global.JCZPlace = {
    PAD,
    TUCK,
    MIN_SIDE,
    clampBox,
    applyTuck,
    padBox,
    unpadBox,
    targetBox,
    letterFracs,
    stretchInk,
    designBoxForInk,
    toneInk,
    forwardInk,
    inverseCellFromInk,
    nest,
    wrapBox,
    localToCell,
    cellToLocal,
    svgTransformForStretch,
    svgTransformForTone,
    svgTransformFromFontAffine,
    composeAffine,
    fontToStage,
    fontRectToUnit,
    applyAffine,
    matrixAttr,
    boxesOverlapStrict,
  };
})(typeof globalThis !== "undefined" ? globalThis : window);
