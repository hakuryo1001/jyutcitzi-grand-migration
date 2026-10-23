# Combinatorial semanophore rules

Phonetic-free compounds of classified radicals. Not a wrap on a jyutcitzi syllable.

Shipped Jyutcitzi still admits **one** wrap per finished phonetic (`wiki/encoding.md`). This note is the other generator: radicals combine with radicals, inside a 1000-unit square, with no letter, no tone, no johab seat. The lab tab (`/semanophores`) is the playground. It reads `data/semanophores/all.json` and writes nothing.

Two accounts of the same language: first the algebra, then the code.

---

## 1. Combinatorial / algebraic

### 1.1 Sort and generators

A **term** `T` is a finite tree. Every node is one of:

| Kind | Form | Meaning |
| --- | --- | --- |
| Leaf | `a` or `?` | One classified radical, or a vacant slot |
| Split | `H(t1, …, tk)` or `V(t1, …, tk)` | `k` in `{2, 3}` children on one axis |
| Enclose | `E_op(o, t)` | Wrap `o` around inner term `t` |

The **alphabet** of filled leaves is the classified inventory: every radical that appears under a wrap family in `all.json`. Phonetic atoms and unclassified CJK are not in the alphabet. Repeats are allowed (`H(木, 木, 木)` is legal).

`?` is a lab placeholder, not an IDS character and not a radical. A term may contain `?` (partial). A term is **complete** when it has at least one leaf and every leaf is filled.

**Leaf count** `|t|` is the number of leaf nodes, vacant included. Enclose outer is a leaf, so it counts.

```
|a| = |?| = 1
|H(t1, …, tk)| = |V(t1, …, tk)| = sum |ti|
|E_op(o, t)| = 1 + |t|
```

Budget: `|t| ≤ 6`.

### 1.2 The two axes

Think of the unit square `[0, 1]²` as the only carrier.

- `H` partitions a cell into **equal** vertical strips (left to right).
- `V` partitions a cell into **equal** horizontal strips (top to bottom).

Arity 2 is `⿰` / `⿱`. Arity 3 is `⿲` / `⿳`. There is no arity 1 (a lone child is just the child) and no arity 4 or more.

Same-axis composition is **associative and flattens**. Nested `H` is not a binary tree of halves; it is one n-ary split with equal shares:

```
H(H(a, b), c)  ≡  H(a, b, c)     widths 1/3, 1/3, 1/3 — not 1/4 + 1/4 + 1/2
H(a, H(b, c))  ≡  H(a, b, c)
V(V(a, b), c)  ≡  V(a, b, c)
```

This is the algebraic content of a **run**. After flatten, a run longer than 3 is illegal:

```
H(H(a, b), H(c, d))  →  H(a, b, c, d)  ⊥    (horizontal run is 4)
```

Opposite-axis nesting does **not** flatten. `V(H(a, b, c), H(d, e, f))` is six leaves in two rows of three. That is the largest split-only rectangle the budget allows.

An enclose is **one unit** on a parent axis. `H(H(a, b), E_op(o, c))` flattens to `H(a, b, E_op(o, c))` — three columns, not four. The inner of the enclose is invisible to the parent run.

### 1.3 Enclose as a typed operator around a leaf

Five operators. The outer leaf, when filled, must belong to one wrap family:

| Op | Code | Outer family |
| --- | --- | --- |
| `⿴` | OC | `s-surrounding` |
| `⿵` | OD | `s-cap` |
| `⿸` | OL | `s-top-left-cover` |
| `⿹` | OR | `s-top-right-cover` |
| `⿺` | LD | `s-bottom-left-support` |

Sort: `E_op : Leaf × T → T`. The outer **is** a leaf. It may be `?`. It may not be a split or another enclose. If the next constructor in the prefix is itself an operator, the outer is taken to be `?` and that operator starts the inner:

```
LD UD LR 糹 牙 傘   ≡   E_⿺(?, V(H(糹, 牙), 傘))
```

A filled outer that is not in the operator’s family is a type error (`outer 木 is not s-cap`). A vacant outer is untyped and legal; the term is just incomplete.

Geometry of enclose is not a partition. The outer paints the whole cell; the inner sits in an inset box. Margins depend on the operator and, when the outer is filled, on that radical’s **thickness** (`thin` / `medium` / `thick`) for that family. Thickness scales the medium inset; the inner side is floored at a quarter of the enclose cell.

### 1.4 What is not in the algebra

No `⿶` or `⿷` (cup / left-surround). No overlap operators. No phonetic sort, tone, ZWJ spelling, or second carrier.

The shipped one-wrap rule (phonetic × one IDC × one radical) is a **different** signature. This algebra does not wrap a johab cluster; it only combines leaves from the radical inventory.

### 1.5 Canonical form and identity

Two prefix spellings that flatten to the same tree are the same term. Identity is the canonical tree, not the token string:

```
LR LR 木 口 火   ≡   LL 木 口 火   ≡   H(木, 口, 火)
```

IDS of a canonical term is prefix, with `?` for vacant leaves. Arity 3 is always `⿲` / `⿳`, even when one child is `?`:

```
H(木, 口, ?)                      →  ⿲木口?
V(H(木, 口, 火), H(日, 月, 山))    →  ⿱⿲木口火⿲日月山
E_⿺(?, V(H(糹, 牙), 傘))          →  ⿺?⿱⿰糹牙傘
```

### 1.6 Finite split shapes

Ignore enclose and treat leaves as indistinguishable. Let `S(n)` be the number of canonical split/leaf shapes on `n` leaves, `1 ≤ n ≤ 6`. A shape of `n ≥ 2` is a root `H` or `V` of arity 2 or 3 whose parts sum to `n`. Each part of size greater than 1 is itself a shape on the **other** axis (same-axis would have flattened).

```
S(1) = 1
S(2) = 2      H(1,1)  V(1,1)
S(3) = 6
S(4) = 20
S(5) = 76
S(6) = 308
sum S(n) = 413
```

Enclose multiplies this: each inner is any legal term, plus a typed-or-vacant outer, still under the 6-leaf cap. We do not enumerate that product; the 413 is the split skeleton only.

### 1.7 Prefix language

Terms are written as a prefix token word over

```
Ops     = {LR, LL, UD, UU, OC, OD, OL, OR, LD}
          ∪ {⿰, ⿲, ⿱, ⿳, ⿴, ⿵, ⿸, ⿹, ⿺}
Letters = classified radicals
```

A **split** token consumes 2 or 3 sub-words. An **enclose** token consumes an outer leaf (a letter, or empty if the next token is an operator) then one inner sub-word. A letter is a leaf. The empty word is `?`.

If tokens remain after one complete term: extra. If a constructor runs out of tokens: pad remaining children with `?`. So `LR 木` is `H(木, ?)`, not an error.

The caret on the type bar is an index into this word, not into the tree. Insert and backspace edit the word; the algebra is recovered by parse-then-canonicalize.

### 1.8 Laws (compact)

1. Leaves only from the classified set, or `?`.
2. `|t| ≤ 6`.
3. Same-axis flatten; after flatten, run length is 2 or 3.
4. Enclose outer is a leaf, typed by `op` when filled.
5. Enclose is one summand on a parent split.
6. Equal shares in a split cell; enclose inner sits in a data inset.
7. No phonetic sort. Isolation from johab, RIME, and font write paths.

---

## 2. Technical / code

Source of truth: [`font/lab/semanophore_compose.py`](../font/lab/semanophore_compose.py). Tests: [`font/tests/test_semanophore_compose.py`](../font/tests/test_semanophore_compose.py). UI: [`font/lab/ui/semanophores.js`](../font/lab/ui/semanophores.js). Route: `POST /api/semanophore-compose` in [`font/lab/server.py`](../font/lab/server.py). Not in `LAYOUT_ENDPOINTS` or `GLYPH_ENDPOINTS`.

### 2.1 Pipeline

```
tokens | tree
   |
   v
parse_tokens          only if `tokens` is present
   |                  prefix walk; pad `?`; vacant enclose outer
   v
compose
   |- _walk_shape            JSON shape, depth <= 12, nodes <= 32
   |- classified_inventory   cached on all.json mtime; read-only
   |- _canonicalize          flatten same-axis; reject run > 3
   |- _check_leaves          classified set; enclose-family on filled outer
   |- leaf-count cap         reject if n > 6
   |- _annotate              boxes in [0,1]^2; enclose inset_for(op, thickness)
   +- _ids                   prefix string for the readout
```

`compose_tokens` wraps parse plus compose and adds `hint` from `next_needed` (arity walk: `IDC or letter` or `done`).

Failure is `{ok: false, error}` plus `seq` (and `hint` on the token path). Success is `{ok, ids, leaves, filled, complete, tree, nodes, seq}`. `complete` is `filled == leaves && leaves > 0`.

Nothing in this path writes scratch, `designed.json`, `glyphs.json`, `all.json`, or a TTF.

### 2.2 Token parse

`TOKEN_SPEC` maps both short codes and IDS characters to the same operator. Split entries are `(kind, axis, arity)`. Enclose entries are `(kind, op)`.

`parse_tokens` is an index walk:

- Letter of length 1, not in `TOKEN_SPEC` → leaf.
- Split → recurse `arity` times.
- Enclose → `parse_enclose_outer` then one inner. If the next token is missing or is itself an operator, emit `{kind: leaf, char: null}` without consuming; otherwise consume one letter as the outer.
- Tokens left after the root term → `extra tokens`.
- Empty list → one vacant leaf.

`?` in IDS output is assigned later by `_ids`, not stored as the character `"?"`.

The UI holds `state.tokens` and `state.caret`. Left and right move the caret; Backspace deletes `tokens[caret - 1]`; IDC and radical clicks insert at `caret`. The square is a preview of the last successful `nodes` list. Clicking it does not edit.

### 2.3 Shape guard vs semantics

`_walk_shape` runs **before** inventory load. It only checks structure: object, known `kind`, split children length 2 or 3, enclose `op` in `ENCLOSE_OPS`, enclose outer a leaf node. Depth and node caps exist so a hostile JSON tree cannot explode the walk. A tree that is well-shaped can still fail later (unclassified leaf, wrong outer family, run of 4 after flatten, 7 leaves).

`_canonicalize` is the flatten. It is also where `horizontal run is N; max is 3` is raised — on the **flattened** child list, not on the raw nesting. A 4-across written as `H(H(a, b), H(c, d))` dies here.

`_check_leaves` is the typing pass. Every filled leaf must be in the union of `radicals_by_slot`. Every filled enclose outer must list the operator’s slot in `char_to_slots`. Vacant leaves contribute `None` and do not type-check.

### 2.4 Geometry

The unit cell is `(x, y, w, h)` with `y` down, matching SVG.

Split: child `i` of `n` gets

```
H: (x + w * i / n,  y,  w / n,  h)
V: (x,  y + h * i / n,  w,  h / n)
```

so thirds stay in the square and are equal. That is why `H(H(a, b), c)` must flatten before boxing — otherwise the last third would be a half.

Enclose: outer is boxed as the **whole** enclose cell (it draws the wrap). Inner is `_nest(cell, inset_for(op, thickness))`. Medium insets live in `ENCLOSE_MEDIUM`. `MARGIN_FACTOR` scales them (`thin = 2/3`, `medium = 1`, `thick = 3/2`). `MIN_INNER_SIDE = 0.25` keeps a usable hole. Thickness comes from `inv["thickness_of"][(char, slot)]`; a vacant outer uses medium.

The UI then maps `[0, 1]` boxes onto a 360 SVG, shrinks a cell if its aspect exceeds 4, and paints CJK. Missing-glyph detection is a canvas probe against U+E000, not a font-table read.

### 2.5 Isolation and what not to touch

| This path | Does not |
| --- | --- |
| `compose` / `compose_tokens` | Write any JSON or TTF |
| `/api/semanophore-compose` | Enter the layout/glyph write guard |
| Semanophores tab | Call `build_dicts`, RIME Deploy, or the Swift installer |
| Token grammar | Change `jczspec` seat indexes or RIME commit |

Do not fix a square by editing tone or seat encoding. Do not rewrite `all.json` from this tab. Do not add a new mechanism when the miss is a number in `ENCLOSE_MEDIUM` or a classified-slot row.

A font-only rebuild of Jyutcitzi johab is unrelated: this tab never consumes those faces. Conversely, adding a radical to `all.json` (elsewhere, with the usual check-semanophores flow) is what enlarges the leaf alphabet here.

### 2.6 Error lines the UI actually shows

| Error | When |
| --- | --- |
| `extra tokens` | Prefix already a full term; more chips remain |
| `unknown token` | Empty string or a multi-character non-code |
| `phonetic or unclassified leaf` | Leaf char not in the classified set |
| `outer X is not {slot}` | Filled enclose outer fails the family |
| `enclose outer is not a leaf` | JSON tree path only — token parse pads instead |
| `horizontal run is N; max is 3` | Flattened H-list longer than 3 |
| `vertical run is N; max is 3` | Same for V |
| `N leaves; max is 6` | After canonicalize |
| `depth over 12` / `more than 32 nodes` | Shape guard |

### 2.7 How to extend (and how not to)

- New split arity or a fourth-across: that is a change to the algebra (`MAX_RUN`), not a CSS tweak.
- New enclose IDC: add to `ENCLOSE_SLOT`, `ENCLOSE_MEDIUM`, and `TOKEN_SPEC`. Give it a wrap family that already exists in `all.json`, or classify outers first.
- New radical: classify it in `all.json`; do not special-case a character in the compose module.
- Inset looks wrong: change `ENCLOSE_MEDIUM` / thickness, then look at the lab SVG, not `font/dist/`.
- Want this in the johab font: that is a different project (OpenType / `wiki/later.md`). This module does not emit GSUB.

---

## 3. Relation to the rest of the repo

[`semanophore-ultimate-evolution.md`](semanophore-ultimate-evolution.md) wants a compound ideograph system with a small leaf cap (4, maybe 6) and, eventually, wraps that attach to a **word** rather than a syllable. This lab is the first closed generator that matches the cap: six classified leaves, runs of three, five enclose families, prefix IDS, no minted codepoint per picture.

The Unicode / IRG warning in [`README.md`](README.md) still holds. We encode the **recipe** (token word / tree / IDS), not a PUA seat per compound. The 413 split shapes plus enclose are a language, not a character list.
