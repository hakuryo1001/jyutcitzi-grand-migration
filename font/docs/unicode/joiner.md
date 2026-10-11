# Joiner evidence

- **Live default:** `U+200D` (ZWJ) — between SPUA-B **phonetic** letters
- **Tone:** combining mark (Mn) appended with **no** joiner — see `TONE_ATOMS` in `jczspec.inventory`
- **Closed-set IME commit:** algebraic seat at `U+109000+` (`spec/seat_indexes.json`); font expands via `ccmp` to letters+ZWJ
- **Linear (no joiner):** `to_johab_linear` concatenates letter seats with no joiner
- **Dedicated seat (compatibility only):** reserved SPUA-B `jcz.J.dedicated`; cmap alias onto `jcz.J`
- Constants: `JCZ_JOINER` / `JCZ_JOINER_ZWJ` in `jczspec.johab`; `dedicated_joiner_cp()` for the reserved seat
- HarfBuzz / CoreText: see `engine/results/harfbuzz.md`, `coretext.md`, `editing.md`
