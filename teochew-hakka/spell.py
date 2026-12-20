"""Spell Teochew and Hakka keys with the Johab encoder.

The inventory is the TSV. A space in ``jcz_keys`` is two blocks: each token
is encoded on its own, and the spellings are concatenated. The encoder is
the spelling; the TeX posters are a proof of that spelling, not a second map.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from jczspec.continuations import mark_for
from jczspec.inventory import CONS_LETTERS, CONSONANT_ATOMS, SYLLABIC_M, onset_letters, v_letters
from jczspec.johab import letter_char, to_johab_linear
from jczspec.parse import SyllableParse, parse_syllable
from jczspec.rime_encode import encode_syllable_johab, encode_syllable_johab_linear
from jczspec.syllable_seat import to_johab_commit

HERE = Path(__file__).resolve().parent

LANGUAGES = ("teochew", "hakka")

TEOCHEW_TONES = [
    {"cls": "陰平", "source": "1", "other": "a", "jcz": "1"},
    {"cls": "陰上", "source": "2", "other": "á", "jcz": "2"},
    {"cls": "陰去", "source": "3", "other": "à", "jcz": "3"},
    {"cls": "陰入", "source": "4", "other": "ak", "jcz": "4"},
    {"cls": "陽平", "source": "5", "other": "â", "jcz": "5"},
    {"cls": "陽上", "source": "6", "other": "ã", "jcz": "6"},
    {"cls": "陽去", "source": "7", "other": "ā", "jcz": "7"},
    {"cls": "陽入", "source": "8", "other": "a̍k", "jcz": "8"},
]

HAKKA_TONES = [
    {"cls": "陰平", "source": "ˊ", "other": "24", "jcz": "1"},
    {"cls": "陽平", "source": "ˇ", "other": "11", "jcz": "5"},
    {"cls": "上聲", "source": "ˋ", "other": "31", "jcz": "2"},
    {"cls": "去聲", "source": "unmarked", "other": "55", "jcz": "3"},
    {"cls": "陰入", "source": "ˋ", "other": "2", "jcz": "4"},
    {"cls": "陽入", "source": "unmarked", "other": "5", "jcz": "8"},
]

META = {
    "teochew": {
        "title": "潮切字",
        "subtitle": "廣東潮州話拼音 · 潮州府城音",
        "roman_label": "Peng’im",
        "other_label": "PUJ",
        "tone_source": "Peng’im",
        "tone_other": "PUJ",
        "tones": TEOCHEW_TONES,
    },
    "hakka": {
        "title": "客切字",
        "subtitle": "臺灣客語拼音方案（2024）· 四縣",
        "roman_label": "MOE",
        "other_label": "",
        "tone_source": "MOE mark",
        "tone_other": "Pitch",
        "tones": HAKKA_TONES,
    },
}


def mapping_rows(lang: str) -> list[dict[str, str]]:
    path = HERE / f"{lang}_grand_mapping.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def load_json(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def _pack_letters(atoms: list[str]) -> str:
    """One letter, or the first letter plus a continuation for each later letter."""
    if not atoms:
        raise ValueError("no letters")
    text = letter_char(atoms[0])
    for atom in atoms[1:]:
        mark = mark_for(atom)
        if mark is None:
            raise ValueError(f"no continuation for {atom!r}")
        text += chr(mark)
    return text


def _final_atoms(token: str) -> list[str]:
    """Letters of a final key. Bare m is 五; m beside a vowel stays 文."""
    if token == "m":
        return [SYLLABIC_M]
    parses = parse_syllable(token)
    if not parses:
        raise ValueError(f"rejected key {token!r}")
    parse = parses[0]
    if parse.is_syllabic:
        return [parse.nucleus]
    atoms = list(parse.onset)
    if parse.nucleus:
        atoms.append(parse.nucleus)
    atoms.extend(parse.coda)
    if not parse.nucleus:
        atoms = [SYLLABIC_M if atom == CONS_LETTERS["m"] else atom for atom in atoms]
    return atoms


def _phonetic_atoms(parse: SyllableParse) -> list[str]:
    """Letters of one parse, with the unary mark left off."""
    if parse.is_syllabic:
        return [parse.nucleus]
    atoms = list(parse.onset)
    if parse.nucleus:
        atoms.append(parse.nucleus)
    atoms.extend(parse.coda)
    return atoms


def v_parse(token: str) -> SyllableParse | None:
    """First parse whose nucleus is a [v] letter inside [c][c][c][v][c][c][c].

    Onset and coda are consonant letters, at most three on each side.
    A [vc] letter is not a nucleus of this parse.
    """
    vowels = v_letters()
    consonants = set(CONSONANT_ATOMS)
    for parse in parse_syllable(token):
        if parse.is_syllabic or parse.nucleus not in vowels:
            continue
        if len(parse.onset) > 3 or len(parse.coda) > 3:
            continue
        if any(letter not in consonants for letter in parse.onset):
            continue
        if any(letter not in consonants for letter in parse.coda):
            continue
        return parse
    return None


def _shape_label(parse: SyllableParse) -> str:
    """Occupied slots. ``c[v]cc`` is [c][c][c][v][c][c][c] with empty slots omitted."""
    if parse.is_syllabic:
        return "c"
    if not parse.nucleus:
        return "c" * len(parse.onset)
    kind = "v" if parse.nucleus in v_letters() else "vc"
    return f"{'c' * len(parse.onset)}[{kind}]{'c' * len(parse.coda)}"


def key_shape(keys: str, kind: str, proposal: int = 1) -> str:
    """Slot label for each block. A space stays a space."""
    labels: list[str] = []
    for token in keys.split():
        if kind == "onset":
            letters = onset_letters(token)
            if not letters:
                raise ValueError(f"rejected onset {token!r}")
            labels.append("c" * len(letters))
            continue
        parse = v_parse(token) if proposal == 2 else None
        if parse is None:
            parses = parse_syllable(token)
            if not parses:
                raise ValueError(f"rejected key {token!r}")
            parse = parses[0]
        labels.append(_shape_label(parse))
    return " ".join(labels)


def has_vowel(keys: str) -> bool:
    """True when every block has a proposal-2 [v] nucleus."""
    tokens = keys.split()
    return bool(tokens) and all(v_parse(token) is not None for token in tokens)


def inventory_letters(keys: str, kind: str, proposal: int = 1) -> str:
    """Letter spelling of an inventory row.

    A single letter is that letter, with no unary mark. An onset m is 文.
    A final m, the standalone nasal, is 五. Proposal 2 uses the [v] parse
    when the block has one, and the proposal-1 letters when it does not.
    """
    parts: list[str] = []
    for token in keys.split():
        if proposal == 2 and kind != "onset":
            parse = v_parse(token)
            if parse is not None:
                parts.append(_pack_letters(_phonetic_atoms(parse)))
                continue
        if kind == "onset":
            letters = onset_letters(token)
            if not letters:
                raise ValueError(f"rejected onset {token!r}")
        else:
            letters = _final_atoms(token)
        parts.append(_pack_letters(letters))
    return "".join(parts)


_IPA = load_json("jyutping_ipa.json")
_ROMAN_OF = {glyph: roman for roman, glyph in CONS_LETTERS.items()}


def _initial_ipa(glyph: str) -> str:
    roman = _ROMAN_OF.get(glyph)
    if roman is None or roman not in _IPA["initials"]:
        raise ValueError(f"no Jyutping value for letter {glyph!r}")
    return _IPA["initials"][roman]


def _coda_ipa(glyph: str) -> str:
    roman = _ROMAN_OF.get(glyph)
    if roman is None or roman not in _IPA["codas"]:
        raise ValueError(f"no coda value for letter {glyph!r}")
    return _IPA["codas"][roman]


def _consonant_block(glyphs: list[str], *, bare_m_syllabic: bool) -> str:
    """IPA of letters that have no vowel. A stack is joined with a dot."""
    parts: list[str] = []
    for glyph in glyphs:
        if bare_m_syllabic and glyph == CONS_LETTERS["m"]:
            parts.append(_IPA["syllabic"]["m"])
        else:
            parts.append(_initial_ipa(glyph))
    if len(parts) == 1:
        return parts[0]
    return ".".join(parts)


def _ipa_of_parse(parse: SyllableParse) -> str:
    """IPA of one parse's letters, in order."""
    if parse.is_syllabic:
        if parse.nucleus == SYLLABIC_M:
            return _IPA["syllabic"]["m"]
        return _IPA["syllabic"]["ng"]
    if not parse.nucleus:
        return _consonant_block(list(parse.onset), bare_m_syllabic=True)
    if parse.roman_final not in _IPA["finals"]:
        raise ValueError(f"no final value for {parse.roman_final!r}")
    onset = "".join(_initial_ipa(glyph) for glyph in parse.onset)
    coda = "".join(_coda_ipa(glyph) for glyph in parse.coda)
    return onset + _IPA["finals"][parse.roman_final] + coda


def _block_ipa(token: str, kind: str) -> str:
    """IPA of one block: each Jyutping letter's own value, in order."""
    if kind == "onset":
        letters = onset_letters(token)
        if not letters:
            raise ValueError(f"rejected onset {token!r}")
        return _consonant_block(letters, bare_m_syllabic=False)
    if token == "m":
        return _IPA["syllabic"]["m"]
    parses = parse_syllable(token)
    if not parses:
        raise ValueError(f"rejected key {token!r}")
    parse = parses[0]
    if parse.is_syllabic:
        if parse.nucleus == SYLLABIC_M:
            return _IPA["syllabic"]["m"]
        return _IPA["syllabic"]["ng"]
    if not parse.nucleus:
        return _consonant_block(list(parse.onset), bare_m_syllabic=True)
    if parse.roman_final not in _IPA["finals"]:
        raise ValueError(f"no final value for {parse.roman_final!r} in {token!r}")
    onset = "".join(_initial_ipa(glyph) for glyph in parse.onset)
    coda = "".join(_coda_ipa(glyph) for glyph in parse.coda)
    return onset + _IPA["finals"][parse.roman_final] + coda


def jcz_ipa(keys: str, kind: str, proposal: int = 1) -> str:
    """IPA of the Jyutping letters in ``keys``.

    A space is a block boundary and stays a space. 子 is the letter ``i``
    and 下 is the letter ``a``, so ``i a`` is ``iː ɐ``. Proposal 2 reads
    the [v] parse, so ``im`` is ``iː`` plus ``m`` rather than the [vc] letter.
    """
    parts: list[str] = []
    for token in keys.split():
        parse = v_parse(token) if proposal == 2 and kind != "onset" else None
        if parse is not None:
            parts.append(_ipa_of_parse(parse))
        else:
            parts.append(_block_ipa(token, kind))
    return " ".join(parts)


def spell_token(token: str, proposal: int = 1) -> tuple[str, str]:
    """Return (composed, linear) for one block. Reject an empty encode.

    Proposal 1 is the encoder's first parse. Proposal 2 is the [v] parse
    when the block has a vowel, and proposal 1 when it does not.
    """
    if proposal == 2:
        parse = v_parse(token)
        if parse is not None:
            composed = to_johab_commit(parse)
            linear = to_johab_linear(parse)
            if not composed or not linear:
                raise ValueError(f"rejected key {token!r}")
            return composed, linear
    composed = encode_syllable_johab(token)
    linear = encode_syllable_johab_linear(token)
    if not composed or not linear or not composed[0] or not linear[0]:
        raise ValueError(f"rejected key {token!r}")
    return composed[0], linear[0]


def spell_keys(keys: str, proposal: int = 1) -> tuple[str, str]:
    """Encode each space-separated block and concatenate the spellings."""
    composed: list[str] = []
    linear: list[str] = []
    for token in keys.split():
        block, letters = spell_token(token, proposal)
        composed.append(block)
        linear.append(letters)
    return "".join(composed), "".join(linear)


def keyed_cells(lang: str):
    """Yield (where, keys) for every non-empty key the lab draws."""
    for index, row in enumerate(mapping_rows(lang), start=2):
        keys = (row.get("jcz_keys") or "").strip()
        if keys:
            yield f"{lang} mapping line {index}", keys
    udhr = load_json(f"udhr_{lang}.json")
    for article in udhr["articles"]:
        for line in article["lines"]:
            for cell in line:
                if cell.get("keys"):
                    yield f"{lang} {article['heading']} {cell.get('hanzi', '')}", cell["keys"]
    phrases = load_json(f"phrases_{lang}.json")
    for line in phrases["lines"]:
        for cell in line["cells"]:
            if cell.get("keys"):
                yield f"{lang} phrase {line['title']} {cell.get('hanzi', '')}", cell["keys"]
