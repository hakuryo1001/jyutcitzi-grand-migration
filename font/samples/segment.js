/**
 * Segment johab decomposed text into atomic squares.
 *
 * One square is a closed seat, an open letter+ZWJ cluster, or either of
 * those plus a wrap tail (ZWJ + radical + optional VS + trailing Mn).
 * Twin of font/samples/test_segment.py — keep the rules in lockstep.
 */
(function (root) {
  const ZWJ = "\u200D";
  const MN = new Set([
    "\u0315", "\u0301", "\u0300", "\u0308", "\u030B", "\u3099", "\u0304", "\u030E",
  ]);

  function isWhitespace(ch) {
    return ch === " " || ch === "\n" || ch === "\t";
  }

  function isVS(ch) {
    if (!ch) return false;
    const cp = ch.codePointAt(0);
    return cp >= 0xFE00 && cp <= 0xFE0F;
  }

  function isSeat(ch) {
    if (!ch) return false;
    const cp = ch.codePointAt(0);
    return cp >= 0x109000 && cp < 0x10F000;
  }

  function isLetterOrRadical(ch) {
    if (!ch) return false;
    if (ch === ZWJ || MN.has(ch) || isWhitespace(ch) || isVS(ch) || isSeat(ch)) {
      return false;
    }
    const cp = ch.codePointAt(0);
    if (cp >= 0x10F000 && cp <= 0x10FFFF) return true;
    if (cp === 0x3007) return true;
    if (cp >= 0x2E80 && cp <= 0x2FDF) return true;
    if (cp >= 0x31C0 && cp <= 0x31EF) return true;
    if (cp >= 0x3400 && cp <= 0x4DBF) return true;
    if (cp >= 0x4E00 && cp <= 0x9FFF) return true;
    if (cp >= 0xF900 && cp <= 0xFAFF) return true;
    if (cp >= 0x20000 && cp <= 0x2EE5F) return true;
    if (cp >= 0x30000 && cp <= 0x323AF) return true;
    return false;
  }

  function consumeWrapTail(chars, i, buf) {
    if (
      i < chars.length &&
      chars[i] === ZWJ &&
      i + 1 < chars.length &&
      isLetterOrRadical(chars[i + 1])
    ) {
      buf += chars[i] + chars[i + 1];
      i += 2;
      if (i < chars.length && isVS(chars[i])) {
        buf += chars[i];
        i += 1;
      }
      while (i < chars.length && MN.has(chars[i])) {
        buf += chars[i];
        i += 1;
      }
    }
    return { i, buf };
  }

  function consumeMn(chars, i, buf) {
    while (i < chars.length && MN.has(chars[i])) {
      buf += chars[i];
      i += 1;
    }
    return { i, buf };
  }

  function segmentSquares(text) {
    const units = [];
    let i = 0;
    const chars = [...text];
    while (i < chars.length) {
      const ch = chars[i];
      if (isWhitespace(ch)) {
        units.push({ type: "ws", text: ch });
        i += 1;
        continue;
      }
      if (isLetterOrRadical(ch)) {
        let buf = ch;
        i += 1;
        while (i < chars.length) {
          if (
            chars[i] === ZWJ &&
            i + 1 < chars.length &&
            isLetterOrRadical(chars[i + 1])
          ) {
            buf += chars[i] + chars[i + 1];
            i += 2;
            if (i < chars.length && isVS(chars[i])) {
              buf += chars[i];
              i += 1;
            }
            continue;
          }
          if (MN.has(chars[i])) {
            buf += chars[i];
            i += 1;
            continue;
          }
          break;
        }
        ({ i, buf } = consumeWrapTail(chars, i, buf));
        units.push({ type: "square", text: buf });
        continue;
      }
      if (isSeat(ch)) {
        let buf = ch;
        i += 1;
        ({ i, buf } = consumeMn(chars, i, buf));
        ({ i, buf } = consumeWrapTail(chars, i, buf));
        ({ i, buf } = consumeMn(chars, i, buf));
        units.push({ type: "square", text: buf });
        continue;
      }
      units.push({ type: "other", text: ch });
      i += 1;
    }
    return units;
  }

  root.ZWJ = ZWJ;
  root.MN = MN;
  root.isWhitespace = isWhitespace;
  root.isVS = isVS;
  root.isSeat = isSeat;
  root.isLetterOrRadical = isLetterOrRadical;
  root.segmentSquares = segmentSquares;
})(typeof window !== "undefined" ? window : globalThis);
