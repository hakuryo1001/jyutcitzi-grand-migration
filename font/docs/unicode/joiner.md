# Joiner evidence

- **Live default:** `U+200D` (ZWJ) — what RIME / transliterate / samples emit between SPUA-B letters
- **Linear (no joiner):** `to_johab_linear` concatenates the same letter seats with no joiner (always-uncomposed commit form)
- **Dedicated seat (compatibility only):** reserved SPUA-B codepoint `jcz.J.dedicated` (see `joiner_dedicated` in `spec/letters.json`); font cmap alias onto `jcz.J`. Not used in new commits.
- Constants: `JCZ_JOINER` / `JCZ_JOINER_ZWJ` (live) in `jczspec.johab`; `dedicated_joiner_cp()` for the reserved seat
- HarfBuzz: joiner survives GSUB; last-slot / classical-cache advance 1000 — see `engine/results/harfbuzz.md`
- CoreText / TextEdit: see `engine/results/coretext.md`
