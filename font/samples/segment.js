/**
 * Segment johab text into atomic squares.
 *
 * One square is a closed seat, a packed spelling (first letter plus
 * continuation selectors), an older letter+joiner cluster, or any of
 * those plus a radical pair or a joiner wrap tail.
 * A Unicode variation selector (U+FE00–U+FE0F) is not part of the square.
 * Ideographic variation selectors (U+E0100–U+E01EF) are: letter
 * continuations and the radical pair.
 * The live joiner is U+10F056. U+200D remains an alias.
 * Twin of font/samples/test_segment.py — keep the rules in lockstep.
 */
(function (root) {
  const ZWJ = "\u200D";
  const JOINER = "\u{10F056}"; // 0x10f056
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

  // spec/encoding.json edition 1. test_segment.py checks these literals.
  const SEAT_LO = 0x10b000;
  const SEAT_HI = 0x10dfff;
  const LETTER_LO = 0x10f000;
  const LETTER_HI = 0x10f0ff;
  // Mirror images and the spill pool, from spec/encoding.json.
  const MIRRORS = [
    [0xf732b, 0xfc52a],
    [0xfc52b, 0xfdeea],
    [0xfdeeb, 0xfdf6a],
    [0xfdf6b, 0xfe04a],
    [0xfe04b, 0xfe24a],
    [0xfe24b, 0xfe28a],
    [0x100000, 0x10a6df],
    [0x10e000, 0x10efff],
  ];

  function isJoiner(ch) {
    return ch === ZWJ || ch === JOINER;
  }

  function isSeat(ch) {
    if (!ch) return false;
    const cp = ch.codePointAt(0);
    return cp >= SEAT_LO && cp <= SEAT_HI;
  }

  function isLetterOrRadical(ch) {
    if (!ch) return false;
    if (isJoiner(ch) || MN.has(ch) || isWhitespace(ch) || isVS(ch) || isSeat(ch)) {
      return false;
    }
    const cp = ch.codePointAt(0);
    if (cp >= LETTER_LO && cp <= LETTER_HI) return true;
    for (const pair of MIRRORS) {
      if (cp >= pair[0] && cp <= pair[1]) return true;
    }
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

  function isIvs(ch) {
    if (!ch) return false;
    const cp = ch.codePointAt(0);
    return cp >= 0xe0100 && cp <= 0xe01ef;
  }

  function consumeIvs(chars, i, buf) {
    while (i < chars.length && isIvs(chars[i])) {
      buf += chars[i];
      i += 1;
    }
    return { i, buf };
  }

  function consumeWrapTail(chars, i, buf) {
    if (
      i < chars.length &&
      isJoiner(chars[i]) &&
      i + 1 < chars.length &&
      isLetterOrRadical(chars[i + 1])
    ) {
      buf += chars[i] + chars[i + 1];
      i += 2;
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
            isJoiner(chars[i]) &&
            i + 1 < chars.length &&
            isLetterOrRadical(chars[i + 1])
          ) {
            buf += chars[i] + chars[i + 1];
            i += 2;
            continue;
          }
          if (isIvs(chars[i]) || MN.has(chars[i])) {
            buf += chars[i];
            i += 1;
            continue;
          }
          break;
        }
        ({ i, buf } = consumeIvs(chars, i, buf));
        ({ i, buf } = consumeWrapTail(chars, i, buf));
        units.push({ type: "square", text: buf });
        continue;
      }
      if (isSeat(ch)) {
        let buf = ch;
        i += 1;
        ({ i, buf } = consumeMn(chars, i, buf));
        ({ i, buf } = consumeIvs(chars, i, buf));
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
