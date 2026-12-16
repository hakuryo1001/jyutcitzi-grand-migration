# Jyutcitzi grand migration

This wiki documents the jyutcitzi standard and how this repository realises it with the **johab** engine.

## Goals

1. **Compositional text.** A character's identity is its phonetic plus its semanophore. Johab text stores that. Each initial has one axis. Each radical has one slot and one thickness at a time, in [`data/semanophores/all.json`](../data/semanophores/all.json). IDS is an export-time rendering of those rules. Display is a johab font (SPUA-B letter atoms + the dedicated joiner + OpenType `ccmp`) or an IDS renderer.
2. **Finite glyph budget.** Free semanophore pairing cannot mint one PUA seat per `(phonetic × radical × IDC)`. Fonts ship letter atoms, slot variants, and a narrow wrap set — not an unbounded cartesian product.
3. **Leave goetsu alone.** Old BMP/SPUA-A jyutcitzi seats clash with goetsu-siauzy. Legacy maps live under [`data/legacy-pua/`](../data/legacy-pua/); the live font uses letter seats at `U+10F000+`.

## Three layers

| Layer | What it is | What it is for |
| --- | --- | --- |
| **Recipe** | Phonetic + semanophore. IDS (e.g. `⿲⿳厶大禾円⿱夫厶`, optional one wrap) is the frozen rules rendered | The identity. IDS survives without our font. The structure character is that rendering, and import strips it. |
| **Johab text** | A closed-set seat, or a packed unseated phonetic, plus a tone and a radical's selector pair when those are present. Older letters + `U+10F056` + a display mirror still shape | What the IME commits and the font shapes. The commit rules are in [writing.md](writing.md). |
| **Picture** | OpenType `ccmp` slot variants in [`font/dist/`](../font/dist/) | Makes the johab sequence look like one CJK square. |

Do not promote a picture or a private seat into the recipe.

## What this repo builds now

| Deliverable | Location |
| --- | --- |
| Encoding / architecture docs | [wiki/](.) |
| Shared syllable encoder (Jyutping → IDS / johab) | [`jczspec/`](../jczspec/) |
| Encoding contract (letters, slots, wrapslots) | [`spec/`](../spec/) |
| Johab font builder (Sans / Serif / PMingLiU) | [`font/`](../font/) |
| RIME IME (composed johab, and linear characters) | [`rime/`](../rime/) |
| Transliterate CLI | [`transliterate/`](../transliterate/) |
| Example texts (johab / transliterate / shape matrix) | [`examples/`](../examples/) |
| Semanophore radical lists | [`data/semanophores/`](../data/semanophores/) |
| Legacy PUA maps + goetsu occupancy | [`data/legacy-pua/`](../data/legacy-pua/), [`data/goetsu/`](../data/goetsu/). The four Johab faces are checked with `python font/tools/pua_collision.py` |

Middle-dot (`·`) “web” orthography is **not** used. The retired precomposed-syllable RIME schema (seats at `U+100000+`) was deleted with the old SVG pipeline.

## Reading order

1. [writing.md](writing.md) — the writing system and the input method  
2. [architecture.md](architecture.md) — how a face is composed, the decisions, and what they cost later  
3. [forgers.md](forgers.md) — adding, moving, and drawing radicals on the stack as it is  
4. [encoding.md](encoding.md) — classical duals, extended `ccc-[vc]-ccc`, IDS, johab text  
5. [inventory.md](inventory.md) — letter atoms and finals  
6. [glyph-layout.md](glyph-layout.md) — johab templates and slot variants  
7. [pua-migration.md](pua-migration.md) — legacy maps only  
8. [build.md](build.md) — venv, fonts, RIME, transliterate, tests  
9. [rime.md](rime.md) / [transliterate.md](transliterate.md) — product surfaces  
10. [release.md](release.md) — encoding, font, and RIME version axes  
11. [later.md](later.md) — deferred work  

## Pipeline

```text
ruleset (README) ──► jczspec (parse / IDS / johab)
data/semanophores ──► jczspec.cli enumerate-wraps ──► spec/
spec/ + font/bases + font/rules ──► font/build ──► font/dist/*.ttf
jczspec ──► rime/tools/build_dicts.py ──► johab + ids dicts
jczspec ──► transliterate
```

Legacy sources stay frozen under [`old-code/`](../old-code/) (submodules vs vendored: [`old-code/README.md`](../old-code/README.md)). Clone with `--recurse-submodules`.

Rebuild: see [build.md](build.md).
