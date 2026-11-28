# Unicode dossier (skeleton)

Starts after the atom set freezes. Evidence from P1a joiner tests and `spec/letters.json`.

## Contents (planned)

1. Repertoire (~80 letters + unary mark ⺍ + eight tone marks) — see `spec/letters.json`
2. Joiner semantics — ZWJ prototype vs dedicated SPUA-B (P1a evidence in `engine/results/`)
3. Properties: script, general category, line-break, grapheme-cluster rule
4. Evidence of use: corpus, font, shaping document, IME
5. Argument for separate codepoints from ideographs (phonetic function; kana/Bopomofo precedent)

## Clustering note

A CJK ideograph stays grapheme-break class `Other` permanently, so letters that remain honzi can never join a Hangul-style UAX #29 rule. Distinct letter identity is required for real clustering. Until then: closed-set algebraic seats give one cursor stop in unmodified apps; extended squares stay letter sequences; our web surface enforces atomic units itself. The seat layer is replaceable — `compose` / `decompose` would change, stored decomposed text would not.

## Not proposed

Composed squares; wraps as characters.

## Risk

Letters that look like existing ideographs invite unification objection; redesigned
clumsy initials help against that.
