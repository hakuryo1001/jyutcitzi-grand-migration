# Encoding

## Classical jyutcitzi

Classical syllables are **duals**: one initial letter + one final letter.

Initials carry a preferred composition operator (`⿰` left–right or `⿱` top–bottom) used when stacking with a final. See [inventory.md](inventory.md).

Short `/a/` is **下**; `/aa/` remains **乍**.

## Extended jyutcitzi

Foreign / loanword phonology needs consonant clusters. Finals split into:

- **V glyphs** — pure vowel nuclei (e.g. `aa` 乍, `a` 下, `e` 旡, `i` 子)
- **VC glyphs** — vowel+ending nuclei that stay **one** atom (e.g. `aam` 彡, `en` 円, `im` 欠)

Rules:

1. A block admits **only one** final glyph. A vowel after a previous vowel starts a **new** block.
2. Onset and coda may each stack up to **three** consonant letters.
3. Maximal shape: `ccc-[vc]-ccc` (or `ccc-[v]-ccc`).
4. Where both `ccc-[vc]-cc` and `ccc-[v]-ccc` parse, **both are valid**.

Example — English *strengths* → `sdwenfs`:

| Parse | Columns | Letters |
| --- | --- | --- |
| `sdw-en-fs` | onset / VC / coda | 厶大禾 / 円 / 夫厶 |
| `sdw-e-nfs` | onset / V / coda | 厶大禾 / 旡 / 乃夫厶 |

## Composed IDS (default interchange)

Prefer Unicode Ideographic Description Sequences over PUA for new text.

**Do not** use the legacy middle-dot (`·`) “web” orthography to separate letters or syllables.

| Structure | IDS | Notes |
| --- | --- | --- |
| Unary `[v]` / `[vc]` / `[c]` | `⿱⺍X` | always ⿱; length-1 composed only |
| Classical C+V / C+[vc] | `⿰` or `⿱` | per **onset** initial’s preferred operator |
| `c[v]c` remaining-axis | e.g. `⿰⿱臼子厶` | **only** one onset + **V** nucleus + one coda letter |
| `[v]c` / `[vc]c` | `⿰` **always** | nucleus \| coda; no ⺍ |
| `cc` | leading IDC | |
| `ccc` | `⿳` | vertical stack |
| Cluster + nucleus (+ coda) | `⿰` / `⿲` | including `c[vc]c`, `c[v]cc`, onset ≥ `cc` |

Zero-onset final+coda pairs (e.g. `了文`, `乍比`, `彡比`) **line up horizontally**. Do **not** reuse `INITIAL_MODE[coda]` — that legacy ad hoc rule incorrectly stacked the vowel on top of tb-preferring consonants.

`sdw-en-fs`:

```text
⿲⿳厶大禾円⿱夫厶
```

`sdw-e-nfs`:

```text
⿲⿳厶大禾旡⿳乃夫厶
```

`kis` / `paas` (remaining-axis, not ⿲):

```text
⿰⿱臼子厶
⿰⿰并乍厶
```

Linear (`mode=letters`) is bare letter concatenation with no ⺍ and no IDC.

## Semanophores

Deferred. A finished phonetic may later take **one** semanophore wrap. Not implemented in `new-jyutcitzi-code` yet. See [later.md](later.md) and the ruleset.
