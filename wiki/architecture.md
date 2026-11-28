# Architecture

## Packages

```text
jczspec/          shared core: tokenize, parse, ids, johab, inventory, families, rime_encode, cli
spec/             letters.json, slots.json, wrapslots.json (written by jczspec.cli)
font/             johab font builder (bases, rules, build, engine, lab, samples, dist)
rime/             schemas + generated dicts (johab, ids)
transliterate/    Honzi/Latin → jyutcitzi CLI
data/
  semanophores/   combining radical lists
  legacy-pua/     old→retired-seat map (document migration)
  goetsu/         goetsu-siauzy PUA occupancy (clash analysis)
wiki/             this documentation
old-code/         frozen predecessors (git submodules)
```

Install the shared core once at the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[font]"
```

## Data flow

```text
README ruleset ──► jczspec.inventory / parse / ids / johab
data/semanophores/all.json ──► jczspec.cli enumerate-wraps ──► spec/wrapslots.json
jczspec.cli write-letters / enumerate-slots ──► spec/letters.json, slots.json
spec/ + font/bases/*.json + font/rules/<base>/ ──► font/build/*.py
font/build/compile_real.py ──► font/dist/<base>/JyutcitziJohab*-Regular.ttf
jczspec.rime_encode ──► rime/tools/build_dicts.py ──► rime/jyutcitzi_{johab,ids}*.yaml
jczspec.rime_encode ──► transliterate
```

## Johab text encoding

- Letter atoms, unary mark ⺍, and eight tone marks (role T) sit in SPUA-B starting at **`U+10F000`** (`jczspec.johab.LETTER_BASE`). See [`spec/letters.json`](../spec/letters.json).
- Within a block, live text joins letters (and tone) with **ZWJ** (`U+200D`). A reserved dedicated SPUA-B joiner seat remains a font cmap alias. RIME also offers a **linear** candidate (same letters, no joiner).
- Tone is a johab component: joined after the phonetic letters, composed into the top-right slot.
- Optional narrow semanophore wraps (亻, 艹 in the full inventory) append after another joiner (after tone when present).

Example: `baa1` → letter(比) + J + letter(乍) + J + letter('). Digits 7/8 select alternate marks ¯ / ⁼.

## Font templates

OpenType `ccmp` substitutes letter sequences into slot-variant glyphs. Templates:

| Template | Family | Example |
| --- | --- | --- |
| U | Unary | `ei` → ⺍+丌 |
| D-TB / D-LR | Classical dual | `baa` / `paa` |
| RA | Remaining-axis `c[v]c` | `kis`, `paas` |
| NC | Nucleus ‖ coda | `as`, `ams` |
| CO | Consonant-only stack | `sm`, `zzz` |
| CC | Cluster columns | `sdaa`, `sdwenfs` |

Per-base geometry lives under [`font/rules/`](../font/rules/). Letter outlines come from host fonts / SVG specials under [`old-code/jyutcitzi-code/font/`](../old-code/jyutcitzi-code/font/) as declared in [`font/engine/full.json`](../font/engine/full.json).

## Gates (font)

| Gate | Phase | Status |
| --- | --- | --- |
| G0 | Budget / GSUB dry-run | PASS |
| G1 | Spike engines (HarfBuzz) | PASS (other engines pending) |
| G2 | Lab holdout | pending |
| G3 | Full phonetic × Sans / Serif / PMingLiU | PASS (~4592 glyphs) |
| G5 | Verification | pending |

Lab experiments (`font/lab/`, `font/engine/spike/`) stay for refinement; they are not deleted.

## What was retired

- Precomposed-syllable SVG pipeline and its SPUA-B seat cache at `U+100000+`
- Semanophore / KAGE experiment forks
- Goetsu three-way viewer (occupancy data kept in `data/goetsu/`)
- RIME precomposed-seat schema (replaced by johab + ids)
