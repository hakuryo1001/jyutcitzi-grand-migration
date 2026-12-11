# Joiner evidence

- **Live default:** dedicated SPUA joiner `U+10F056` (`JCZ_JOINER`, cmap name `jcz.J`) — between SPUA-B **phonetic** letters and before a wrap mirror. `U+200D` (`JCZ_JOINER_ZWJ`) remains a cmap alias; Playfair / PingFang default cascade itemizes at ZWJ.
- **Tone:** combining mark (Mn) appended with **no** joiner — see `TONE_ATOMS` in `jczspec.inventory`
- **IME commit:** algebraic seat (`U+10B000+`, `to_johab_commit`) when the syllable is closed-set. An unseated syllable is the first letter, one continuation selector per later letter, then the tone. A wrap appends the radical's selector pair. Letters joined by `U+10F056` are what the font expands to, and what old text still contains. Seats expand under `ccmp`. Ranges: [`spec/encoding.json`](../../../spec/encoding.json). Lessons: [defects.md](../defects.md) rows N and O.
- **Linear (no joiner):** `to_johab_linear` concatenates the hanzi letters with no joiner
- **Constants:** `JCZ_JOINER` is `U+10F056`. `JCZ_JOINER_ZWJ` is `U+200D`. `dedicated_joiner_cp()` reads the joiner row of `spec/letters.json`, which must match `spec/encoding.json`.
- HarfBuzz / CoreText: see `engine/results/harfbuzz.md`, `coretext.md`, `editing.md`
