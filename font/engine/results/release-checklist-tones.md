# Release checklist — tone marks (Mn) / DirectWrite / Word

Gate a **release**, not every commit. Oracle (`test_geometry.py`) covers HarfBuzz + CoreText every commit.

Font under test: `font/dist/<base>/JyutcitziJohab*-Regular.ttf`.

| Engine / app | Platform | Sample | Expect | Pass? | Notes |
| --- | --- | --- | --- | --- | --- |
| Word for Mac | macOS | `baa1` `zou2` `baa`+`比乍` | Tone inside square; following hanzi untouched | | |
| Word for Windows | Windows | same | same; Mn advances not zeroed | | |
| Notepad | Windows | same | same | | |
| DirectWrite sample / Edge | Windows | same | same | | |

Strings (seat or spelling): jczspec `to_johab` / RIME commit output for `baa1`, `zou2`, and toneless `baa` followed by U+6BD4 U+4E4D (`比乍`).

Date / tester / build commit: ________
