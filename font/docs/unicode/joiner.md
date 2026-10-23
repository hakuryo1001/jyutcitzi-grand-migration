# Joiner evidence

- **Live default:** `U+200D` (ZWJ) — between SPUA-B **phonetic** letters
- **Tone:** combining mark (Mn) appended with **no** joiner — see `TONE_ATOMS` in `jczspec.inventory`
- **IME commit:** SPUA-B letters + ZWJ (`to_johab`). Do not commit algebraic seats (`U+109000+`). A seat is an empty placeholder; CoreText expands it in `ccmp` and does not ligate, so the letters draw side by side. Seats remain a `compose` / `decompose` alias only (`spec/seat_indexes.json`).
- **Linear (no joiner):** `to_johab_linear` concatenates letter seats with no joiner
- **Dedicated seat (compatibility only):** reserved SPUA-B `jcz.J.dedicated`; cmap alias onto `jcz.J`
- Constants: `JCZ_JOINER` / `JCZ_JOINER_ZWJ` in `jczspec.johab`; `dedicated_joiner_cp()` for the reserved seat
- HarfBuzz / CoreText: see `engine/results/harfbuzz.md`, `coretext.md`, `editing.md`
