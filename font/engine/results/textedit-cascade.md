# TextEdit cascade probe

Date: 2026-10-25. Command: `PYTHONPATH=font python font/tests/shaping/test_textedit_cascade.py`.

Primary font only — no `NSFontDescriptor.cascadeList`. Advances are **em** at 22 pt (`1000 = 1 em`). Raw dump: [textedit-cascade.json](textedit-cascade.json).

## 1. Input integrity

Live Lua menu `sdwx` candidate 1 (same runner as `rime/tools/test_jcz_menu.py`):

```
10F00A 200D 10F004 200D 10F012 200D F73E6
```

Not `U+4EBB`. IME display-mirror path is intact. Class is not IME.

| String | Scalars |
| --- | --- |
| ime_sdwx | `10F00A 200D 10F004 200D 10F012 200D F73E6` |
| seat_zwj_mirror | `109000 200D F73E6` |
| legacy_亻 | `109000 200D 4EBB` |
| bare_seat | `109000` |
| mixed | `61 62 109000 200D F73E6 6F22` |

## 2. Cascade lists (preference, not proof)

All three primaries put PingFang in the default cascade. Helvetica’s list also starts with Lucida Grande / Apple Symbols / PingFang. Playfair’s list starts with Helvetica, then the same CJK stack. The list does **not** predict the run dump: Helvetica and Playfair share PingFang in the cascade, and only Playfair/PingFang split ZWJ clusters.

## 3. Johab-forced control

`Jyutcitzi Johab Sans` as primary (and CTLine on the TTF file):

| String | runs | ct_em | gids (Sans) |
| --- | --- | --- | --- |
| ime_sdwx | 1 | 1000 | 8794, 29811, 9176, 29811, 9638, 29811, 19200 |
| seat_zwj_mirror | 1 | 1000 | 594, 29811, 727, 29811, 19200 |
| bare_seat | 1 | 1000 | 19569 |

GSUB works when the whole cluster is one run on a johab face. The bug is not “GSUB tables broken.”

File-forced `seat_zwj_mirror` (1000 UPM): width 1000, same gid pattern.

## 4. Fallback / substitution (primary only)

### Helvetica

One johab PMingLiU run for every wrap/seat string. `ime_sdwx` and `seat_zwj_mirror` gids match the control. `legacy_亻` also composes (one johab run; PingFang does not steal). Mixed: `ab` → Helvetica, wrap → one johab run, `漢` → PingFang HK.

### Playfair Display

Correct scalars. **Same johab face, multiple CTRuns, GSUB dead.**

`ime_sdwx` — 4 runs, all `JyutcitziJohabPmingliu-Regular`, ct_em **4000**:

| run | scalars | gids | adv_em |
| --- | --- | --- | --- |
| 0 | 10F00A 200D | 21 | 1000 |
| 1 | 10F004 200D | 9 | 1000 |
| 2 | 10F012 200D | 37 | 1000 |
| 3 | F73E6 | 225 | 1000 |

`seat_zwj_mirror` — 2 runs, ct_em **2000**: seat+ZWJ as bare seat gid 19569; `F73E6` as bare gid 225. No foreign cmap on the mirror.

`legacy_亻` — seat+ZWJ johab + `4EBB` → **PingFang HK** (CJK steal). That is the old encoding, not today’s IME.

`bare_seat` — 1 run, 1000. Unwrapped phonetics stay atomic.

TextKit `tk_em` for Playfair wraps reports **1000** while CTLine is 4000/2000. TextKit bbox is a **false pass**. Dissolve matches CTLine.

### PingFang SC

Same ZWJ split as Playfair for mirror strings (4 / 2 johab runs, ct_em 4000 / 2000). `legacy_亻` stolen by PingFang SC. `漢` stays PingFang (regression OK).

## 5. Distinguishing table

| Observation | Class |
| --- | --- |
| IME `sdwx` is `… F73E6`, not `4EBB` | not IME |
| Playfair/PingFang: correct scalars, **multiple CTRuns**, johab gids are **unsubstituted** (21/9/37/225 vs control 8794…) | **fallback run segmentation at U+200D** |
| Helvetica / johab-forced: one run, control gids | GSUB OK when one run |
| `legacy_亻` under Playfair/PingFang: PingFang takes `4EBB` | CJK steal (old text only) |
| Mixed `漢` stays PingFang; `ab` stays the primary | 漢字 / Latin not forced into johab |
| TextKit width 1000 vs CT 4000 on Playfair | CT is the dissolve; TextKit width is not substitution integrity |

## 6. Dedicated joiner follow-up

Dump named **ZWJ as the split**. Same strings with `U+10F056` (`dedicated_joiner_cp`, cmap alias of `jcz.J`):

| primary | seat+ded+F73E6 | sdw+ded+F73E6 | sdw+ZWJ+F73E6 |
| --- | --- | --- | --- |
| Helvetica | 1 run, 1000, control gids | 1 run, 1000 | 1 run, 1000 |
| Playfair Display | 1 run, 1000, control gids | 1 run, 1000 | 4 runs, 4000 |
| PingFang SC | 1 run, 1000, control gids | 1 run, 1000 | 4 runs, 4000 |
| Johab Sans | 1 run, 1000 | 1 run, 1000 | 1 run, 1000 |

## 7. Application parity

User report: Helvetica holds, Playfair dissolves. CTLine matches that. TextEdit was not driven from this session (Computer Use needs Accessibility + Screen Recording). TextEdit-model attributed string (primary only) is the instrument; the dissolve is multiple johab runs at ZWJ, not a Playfair glyph and not a PingFang steal of `U+F73E6`.

## 8. Repair

Class: fallback split at `U+200D`. Not wrap seats. Not a font rebuild (cmap already aliases the dedicated joiner). Live IME/Python `to_johab` joiner is `U+10F056`. `U+200D` stays a cmap alias for old text and johab-primary tests. Ordinary 漢字 remain on the selected face.

Post-repair Lua `sdwx` candidate 1: `10F00A 10F056 10F004 10F056 10F012 10F056 F73E6`.

TextEdit-model (primary only), same gids as johab-forced control, 1 run, ct_em 1000:

| primary | runs | ct_em | gids |
| --- | --- | --- | --- |
| Helvetica | 1 | 1000 | 8794 29811 9176 29811 9638 29811 19200 |
| Playfair Display | 1 | 1000 | same |
| PingFang SC | 1 | 1000 | same |
| Jyutcitzi Johab Sans | 1 | 1000 | same |

Retype wraps. Old `…200D…` lines still split under Playfair/PingFang.
