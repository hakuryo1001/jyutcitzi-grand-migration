# Engine result: CoreText (macOS)

- Date: 2026-10-11
- Font: `dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf`
- Command: `PYTHONPATH=font python font/tests/shaping/test_coretext.py`

## Checklist

| Check | Result |
| --- | --- |
| Classical dual (`baa` / `paa` / `gwaa` / `dei`) | **PASS** — 1 glyph, advance 1000 |
| Live ZWJ (`U+200D`) | **PASS** — 1 glyph, advance 1000 |
| Dedicated joiner alias | **PASS** |
| Toneful dual (`baa1` / `zou2`) | **PASS** — T.mk ink inside em square |
| TextEdit / Squirrel manual | Reinstall fonts; Redeploy RIME; schema `jcz_johab`; type `baa` / `baa1` (tone inside square; default 1/4 = `'/"`) |

## Manual redeploy checklist

1. Fonts already rebuilt under `font/dist/`; copy TTFs into `~/Library/Fonts/` (done if you used the agent install step).
2. RIME dicts rebuilt with ZWJ composed + linear monosyllables: copy every `rime/jcz_*.yaml` into `~/Library/Rime/` including `jcz_core.lettered.dict.yaml`.
3. Squirrel → **Deploy**; confirm `~/Library/Rime/build/jcz_johab.table.bin` exists.
4. TextEdit font = Jyutcitzi Johab Sans (+ CJK fallback for 漢字).
5. Schema **粵切字 (Johab 組字版)**; Chinese mode; type `baa` / `baa1` — pick composed or linear; neither should show �.
