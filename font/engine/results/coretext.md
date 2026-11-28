# Engine result: CoreText (macOS)

- Date: 2026-10-11 (checklist updated 2026-10-12)
- Font: `dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf`
- Command: `PYTHONPATH=font python font/tests/shaping/test_coretext.py`

## Checklist

| Check | Result |
| --- | --- |
| Classical dual (`baa` / `paa` / `gwaa` / `dei`) | **PASS** — 1 glyph, advance 1000 |
| Live ZWJ (`U+200D`) | **PASS** — 1 glyph, advance 1000 |
| Dedicated joiner alias | **PASS** |
| Toneful dual (`baa1` / `zou2`) | **PASS** — T.mk ink inside em square; oracle owns placement |
| TextEdit / Squirrel manual | Install via swift installer; schema `jcz_johab`; type `baa` / `baa1` |

## Manual install checklist (font rebuild)

1. Rebuild under `font/dist/`.
2. From repo root: `swift font/tools/install_macos_fonts.swift font` — copies correct `*Sans*` / `*Serif*` / `*Pmingliu*` TTFs into `~/Library/Fonts/` and registers. Do **not** point scripts at legacy `JyutcitziJohab-Regular.ttf`.
3. Quit/reopen TextEdit; set font = Jyutcitzi Johab Sans (+ CJK fallback for 漢字).
4. Squirrel: face already in `rime/squirrel.custom.yaml`. **No** RIME Deploy / `build_dicts` for a font-only change.
5. Schema **粵切字 (Johab 組字版)**; type `baa` / `baa1`.

**Do not** delete `~/Library/Fonts/JyutcitziJohab*.ttf` without re-running the installer (Font Book ghosts → grey Replace). Font Book’s Install UI is optional; prefer the installer after ghosts. Recovery: [wiki/build.md](../../../wiki/build.md) § Install on macOS.
