# Engine result: editing / atomic squares

- Date: 2026-10-12
- Fonts: rebuilt Sans / Serif / PMingLiU (`glyphs=27275`, `seats=9102`)

## Automated

| Check | Result |
| --- | --- |
| Tone-fit clearance assertion | PASS (`FIT_SCALE=0.81`, gap ≥ 4%) |
| Seat + Mn is one `\X` / CFString cluster | PASS (`test_clusters.py`) |
| Decomposed extended cluster count recorded | PASS (`sdwenfs` → 6) |
| `compose`/`decompose` round-trip | PASS (`test_johab_roundtrip.py`) |
| HarfBuzz: seat and spelling same glyphs | PASS (`baa`/`baa1`/`kis`) |
| HarfBuzz: toned dual uses `.tf` + `T.mk` | PASS |
| CoreText: `baa`/`baa1` advance 1000 | PASS (`test_coretext.py`) |
| Full shaping suite × 3 faces | PASS |

## Manual checklist (unchecked until run)

- [ ] TextEdit: Left/Right, Shift-arrow, Backspace, type after seat
- [ ] Notes (macOS)
- [ ] Safari / Chrome / Firefox with `font/samples/editor.html`
- [ ] Pages, iOS Notes, Notepad, Word

## Notes

- GSUB repack warning on Serif/PMingLiU compile; fontTools fallback succeeded; shaping OK.
- Web editor stores decomposed spelling; copy yields letters+ZWJ(+Mn), never a seat.
