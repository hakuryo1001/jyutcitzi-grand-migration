# Encoding

## Classical jyutcitzi

Classical syllables are **duals**: one initial letter + one final letter.

Initials carry a preferred composition operator (left-right or top-bottom IDC) used when stacking with a final. See [inventory.md](inventory.md).

Short `/a/` is **下**; `/aa/` remains **乍**.

## Extended jyutcitzi

Foreign / loanword phonology needs consonant clusters. Finals split into:

- **V glyphs** — pure vowel nuclei (e.g. `aa` 乍, `a` 下, `e` 旡, `i` 子)
- **VC glyphs** — vowel+ending nuclei that stay **one** atom (e.g. `aam` 彡, `en` 円, `im` 欠)

Rules:

1. A block admits **only one** final glyph. A vowel after a previous vowel starts a **new** block.
2. Onset and coda may each stack up to **three** consonant letters. **`gw` / `kw`** (古 / 夸) count as whole-slot letters only — never as stack atoms — so `sgw` is 厶丩禾, not 厶古.
3. Maximal shape: `ccc-[vc]-ccc` (or `ccc-[v]-ccc`).
4. Where both `ccc-[vc]-cc` and `ccc-[v]-ccc` parse, **both are valid**.

Example — English *strengths* → `sdwenfs`:

| Parse | Columns | Letters |
| --- | --- | --- |
| `sdw-en-fs` | onset / VC / coda | 厶大禾 / 円 / 夫厶 |
| `sdw-e-nfs` | onset / V / coda | 厶大禾 / 旡 / 乃夫厶 |

## Surfaces

| Surface | Mode | Form for `baa1` |
| --- | --- | --- |
| IDS (interchange) | `ids` | IDC sequence for 比+乍, plus Unicode tone mark |
| Johab decomposed | `johab` spelling | SPUA-B(比) + ZWJ + SPUA-B(乍) + Mn(tone 1) |
| Johab IME commit | `johab` spelling | Closed-set: algebraic seat (`U+109000+`, `to_johab_commit`) + Mn(tone). Open clusters: SPUA-B letters + ZWJ + Mn. Seats expand under `ccmp`/`liga`/`rlig` then the same wrap chains — see [rime.md](rime.md) |
| Linear letters | (bare) | Hanzi letters + Mn tone (no joiner, no `⺍`) |

Decomposed johab is interchange (export, search, tokenizer input). Closed-set seats are a local alias under `compose` / `decompose` ([`spec/seat_indexes.json`](../spec/seat_indexes.json)); copy out of our web surface yields the decomposed form. Extended and wrapped squares are never seated.

Live tones are eight combining marks (Mn), not ASCII `'` / `"` and not SPUA tone seats. Digits 1–8 map to U+0315, U+0301, U+0300, U+0308, U+030B, U+3099, U+0304, U+030E. Suzhou numerals 〡–〦 are not used.

**Do not** use the legacy middle-dot “web” orthography.

## Composed IDS

| Structure | IDS pattern | Notes |
| --- | --- | --- |
| Unary `[v]` / `[vc]` / `[c]` | unary mark over letter | always top-bottom; length-1 composed only |
| Classical C+V / C+[vc] | onset’s preferred IDC | |
| `c[v]c` remaining-axis | tb: nest dual then `⿰` with coda; lr: three equal columns `⿲` | **only** one onset + **V** nucleus + one coda letter |
| `[v]c` / `[vc]c` | always left-right | nucleus then coda; no unary mark |
| `cc` / `ccc` | leading IDC / three-stack | |
| Cluster + nucleus (+ coda) | onset ≥ `cc`: columns; lone onset keeps its IDC with the nucleus, coda stack on the right | tb → `⿰(⿱c v, coda…)`; lr → `⿲ c v coda…` |

A lone onset always keeps its own IDC with the nucleus; only an onset cluster, or an lr initial, uses equal columns. Remaining-axis examples: `kis` → `⿰⿱臼子厶`; `paas` → `⿲并乍厶`.

Encoder: [`jczspec`](../jczspec/) (`parse_syllable`, `to_ids`, `to_johab`).

## Semanophores

A finished phonetic may take **one** wrap (IDC + radical). Radical lists live in [`data/semanophores/`](../data/semanophores/). The full johab inventory currently ships narrow wraps 亻 / 艹 only. IME attach of arbitrary wraps remains deferred — see [later.md](later.md).
