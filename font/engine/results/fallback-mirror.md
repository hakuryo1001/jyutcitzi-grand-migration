# Fallback-safe wrap mirrors (probe)

Date: 2026-10-25. Command: `PYTHONPATH=font python font/tests/shaping/test_fallback_mirror.py`.

Old `JyutcitziWith*` / `JyutcitziSPUAB` / `JCZRawCopy` were unregistered from `~/Library/Fonts` first. LastResort is excluded from the cmap preflight (it claims every codepoint).

| Check | Result |
| --- | --- |
| Used mirrors in johab cmap | 428 / 428 |
| `numGlyphs` | 29,812 (did not grow) |
| cmap format 12 (platform 3, encoding 10) | present |
| Foreign user/system cmap claims | none (LastResort ignored) |
| `CTFontCreateForString` from PingFang SC | 428 → `Jyutcitzi Johab PMingLiU` |
| Seat / seat+tone / seat+ZWJ+mirror / mirror+VS width | 1000 |
| Tone on mirror | same run, width 1000 |
| PingFang-first cascade (CTLine + TextKit) | 1000 |

`亻` display form is `U+F73E6`. Ext B mapped mirrors at `U+100000+(cp−U+20000)` resolved to a johab face, so that base is frozen.

TextEdit / Notes / Safari / Pages were opened with the three paste strings. Apple Events to TextEdit and Pages were refused (`-1743`); Computer Use needs Accessibility + Screen Recording. Re-check those four apps by eye with their default fonts.
