# Fit-compare trials

Stage 1B of the controllable placement engine. Production fonts and
`glyphs.json` are unchanged.

## Run layout

`stage1b-v1/` is the specimen-set id and the run folder.

```
stage1b-v1/
  index.json
  <face>/
    <trial>.manifest.json
    <trial>.specimens.json
    <trial>.png
```

Each manifest records `placement_engine`, `optical_schema`, git revision, face,
policy id, numeric policy definition, and the specimen-set id.

Regenerate:

```bash
PYTHONPATH=font python3 font/tools/fit_compare.py
```

## Specimen set `stage1b-v1`

| Category | Purpose |
| --- | --- |
| `known_failure` | 丨, 口, 夫 in `faa` / `faat` / `ffaa` / `faas`, 亾, 五 / 𠄡, unary ⺍ |
| `representative` | One atom per nonempty (aspect, occupancy) cell, plus one stack context |
| `currently_good` | Atoms with no authored `design_box` (regression sentinels) |
| `special` | One wrap and one tone tile, always the legacy renderer |

Aspect: narrow if `w/h < 0.75`, wide if `w/h > 1.25`, else square.
Occupancy: ink area over the design grid; sparse `< 0.20`, full `> 0.50`, else typical.
Seed: `20261024`.

Trials: `legacy` (grid or `design_box` stretch), `ink-stretch`, `proportional`,
`adaptive-1.1`, `adaptive-1.2`, `adaptive-1.4`.

The generator does not score typography. Each specimen has an empty `decision`
for Stage 2.

## Stages 2–5 are gated

Do not promote a policy, write optical files, or delete `design_box` from this
folder. Stage 2 reviews these sheets at specimen level. An adaptive cap is not
chosen because it would retire overrides.
