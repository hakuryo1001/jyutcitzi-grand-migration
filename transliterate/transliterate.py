#!/usr/bin/env python3
"""Transliterate Honzi / Latin Cantonese text into jyutcitzi (IDS or johab).

No middle-dot (·) delimiters — use IDS interchange or johab (SPUA-B letters + ZWJ).
"""

from __future__ import annotations

import re
import sqlite3
import sys
import warnings
from pathlib import Path

from jczspec.rime_encode import encode_syllable

PKG = Path(__file__).resolve().parent
CMUDICT = PKG / "cmudict.db"


_NLP = None


def _lazy_nlp():
    """Import heavy NLP deps only when running full transliterate."""
    global _NLP
    if _NLP is not None:
        return _NLP
    import pycantonese as pc
    import ToJyutping
    import wordsegment
    from words_to_jyutping import word_to_jyutping
    from mouth_radicals import mouth_list

    _NLP = (pc, ToJyutping, wordsegment, word_to_jyutping, mouth_list)
    return _NLP

puncs = (
    "！？｡。＂＃＄％＆＇（）＊＋，－／：；＜＝＞＠［＼］＾＿｀｛｜｝～｟｠｢｣､、"
    "〃》「」『』【】〔〕〖〗〘〙〚〛〜〝〞〟〰〾〿–—‘’‛“”„‟…‧﹏."
)

is_alphabetic = lambda x: x.isascii() and x.isalpha()
is_alphanum = lambda x: x.isascii() and x.isalnum()
is_loweralphanum = lambda x: x.isascii() and x.isalnum() and (
    x.islower() or (x.isdigit() and len(x) == 1)
)


def extract_components(input_str: str, orthography: str = "honzi_jcz"):
    pc, _, _, _, mouth_list = _lazy_nlp()
    assert orthography in {"honzi_jcz", "jcz_only"}
    jpings_list = pc.characters_to_jyutping(input_str)
    assert len(jpings_list) == 1
    _, jpings = jpings_list[0]
    x = pc.parse_jyutping(jpings)
    if orthography == "jcz_only":
        return [str(y) for y in x]

    targets = [
        pc.characters_to_jyutping(glyph)[0]
        for glyph in input_str
        if not is_alphabetic(glyph) and glyph != "-"
    ]
    idx = 0
    tgt_idx = 0
    outs = []
    while idx < len(x):
        elem = x[idx]
        if tgt_idx >= len(targets):
            outs.extend([str(y) for y in x[idx:]])
            return outs
        if str(elem)[:-1] == targets[tgt_idx][1][:-1]:
            if targets[tgt_idx][0] in mouth_list:
                outs.append(str(elem))
            else:
                outs.append(targets[tgt_idx][0])
            tgt_idx += 1
        else:
            outs.append(str(elem))
        idx += 1
    return outs


def words_to_jyutping(glyphs, cur_cmu, outs, unparsed, prev_was_eng_word):
    _, _, wordsegment, word_to_jyutping, _ = _lazy_nlp()
    if prev_was_eng_word:
        outs.append(" ")
        prev_was_eng_word = False

    from syllable.parse import parse_syllable as _ps

    is_jyutping = bool(_ps(glyphs, dual=False))

    if is_jyutping or (len(glyphs) == 1 and glyphs.isupper()):
        outs.append(glyphs)
    else:
        fragments = list(filter(None, re.split(r"(\d+)", glyphs)))
        for frag in fragments:
            words = wordsegment.segment(frag)
            temp = []
            failed = False
            for word in words:
                parsed = word_to_jyutping(word, cur_cmu=cur_cmu)
                if parsed is not None:
                    temp.extend(parsed)
                else:
                    warnings.warn(
                        f"Warning: {word} from {frag} is not converted into Jyutping"
                    )
                    failed = True
                    break
            if failed:
                outs.append(frag)
                unparsed.add(frag)
                prev_was_eng_word = False
            else:
                outs.extend(temp)
                prev_was_eng_word = True
    return outs, unparsed, prev_was_eng_word


def pycantonese_converter(input_str, cur_cmu, orthography="honzi_jcz", sep_eng_words=True):
    pc, _, _, _, mouth_list = _lazy_nlp()
    assert orthography in {"honzi_jcz", "jcz_only"}
    frags = re.split(r"(\s+)", input_str)
    frags = list(filter(lambda x: x not in {"", " "}, frags))
    outs, unparsed = [], set()
    prev_was_eng_word = False
    for frag in frags:
        if frag.isspace() and (frag != " " and sep_eng_words):
            outs.append(frag)
            prev_was_eng_word = False
            continue
        for glyphs, jpings in pc.characters_to_jyutping(frag):
            if jpings is not None:
                jping_arr = pc.parse_jyutping(jpings)
                if re.search("[a-zA-Z]", glyphs):
                    outs.extend(extract_components(glyphs, orthography=orthography))
                else:
                    if orthography == "jcz_only":
                        outs.extend([str(x) for x in jping_arr])
                    else:
                        for i, glyph in enumerate(glyphs):
                            outs.append(
                                str(jping_arr[i]) if glyph in mouth_list else glyph
                            )
                prev_was_eng_word = False
            elif len(glyphs) == 1 and not is_alphanum(glyphs):
                outs.append(glyphs)
                prev_was_eng_word = False
            else:
                outs, unparsed, prev_was_eng_word = words_to_jyutping(
                    glyphs, cur_cmu, outs, unparsed, prev_was_eng_word and sep_eng_words
                )
    return outs, unparsed


def tojyutping_converter(input_str, cur_cmu, orthography="honzi_jcz", sep_eng_words=True):
    pc, ToJyutping, _, _, mouth_list = _lazy_nlp()
    outs, unparsed = [], set()
    tj_parse = ToJyutping.get_jyutping_list(input_str)

    new_tj_parse, ptr = [], 0
    while ptr < len(tj_parse):
        glyph, jping = tj_parse[ptr]
        if not is_loweralphanum(glyph):
            if glyph != " ":
                new_tj_parse.append(tj_parse[ptr])
            ptr += 1
        else:
            word = ""
            while ptr < len(tj_parse):
                glyph, jping = tj_parse[ptr]
                if is_loweralphanum(glyph) and jping is None:
                    word += glyph
                    ptr += 1
                else:
                    break
            if word != " ":
                new_tj_parse.append((word, None))

    prev_was_eng_word = False
    for glyphs, jpings in new_tj_parse:
        if jpings is not None:
            jping_arr = pc.parse_jyutping(jpings.replace(" ", ""))
            for j, glyph in enumerate(glyphs):
                if orthography == "jcz_only":
                    outs.extend(jpings.split(" "))
                elif orthography == "honzi_jcz":
                    outs.append(str(jping_arr[j]) if glyph in mouth_list else glyph)
            prev_was_eng_word = False
        elif len(glyphs) == 1 and not is_alphanum(glyphs):
            outs.append(glyphs)
            prev_was_eng_word = False
        else:
            outs, unparsed, prev_was_eng_word = words_to_jyutping(
                glyphs, cur_cmu, outs, unparsed, prev_was_eng_word and sep_eng_words
            )
    return outs, unparsed


def jyutping_to_jcz(
    syllable: str,
    mode: str = "ids",
    *,
    vertical_tones: bool = False,
) -> str:
    """Encode one Jyutping syllable; prefer primary (longest-final) parse."""
    outs = encode_syllable(
        syllable,
        mode=mode,
        dual=True,
        vertical_tones=vertical_tones,
    )
    if not outs:
        return syllable
    return outs[0]


def transliterate(
    input_str: str,
    mode: str = "ids",
    orthography: str = "honzi_jcz",
    use_repeat_char: bool = False,
    initial_r_block: str = "r",
    v_block: str = "v",
    tone_config: str = "default",
    use_schwa_char: bool = False,
    algorithm: str = "PyCantonese",
    sep_eng_words: bool = True,
):
    assert mode in {"ids", "johab", "johab_linear"}
    assert orthography in {"jcz_only", "honzi_jcz"}
    assert initial_r_block in {"r", "wl", "w"}
    assert v_block in {"v", "f"}
    assert tone_config in {"horizontal", "vertical", "default"}
    assert algorithm in {"PyCantonese", "ToJyutping"}
    # initial_r_block / v_block / use_schwa_char kept for CLI compatibility; unused by jczspec.

    # Default and classical "vertical" aesthetic: '/" for 1/4.
    # "horizontal" selects alternate ¯/⁼ for 1/4 (inventory vertical_tones=True).
    vertical = tone_config == "horizontal"

    _, _, wordsegment, _, _ = _lazy_nlp()
    con_cmu = sqlite3.connect(str(CMUDICT))
    cur_cmu = con_cmu.cursor()
    wordsegment.load()

    converter = (
        tojyutping_converter if algorithm == "ToJyutping" else pycantonese_converter
    )
    outs, unparsed = converter(
        input_str, cur_cmu, orthography=orthography, sep_eng_words=sep_eng_words
    )

    outs_neo = []
    for out in outs:
        if is_alphanum(out) and out.islower() and out not in unparsed:
            try:
                outs_neo.append(
                    jyutping_to_jcz(
                        out,
                        mode=mode,
                        vertical_tones=vertical,
                    )
                )
            except Exception:
                outs_neo.append(out)
        else:
            outs_neo.append(out)
    outs = outs_neo

    if use_repeat_char and len(outs) > 1:
        new_outs = [outs[0]]
        i = 1
        while i < len(outs):
            if (
                outs[i] == outs[i - 1]
                and not is_alphanum(outs[i])
                and outs[i] not in puncs
            ):
                new_outs.append("々")
            else:
                new_outs.append(outs[i])
            i += 1
        outs = new_outs

    con_cmu.close()
    text = "".join(outs).replace("\u2028", "\n")
    # Belt-and-suspenders: never emit legacy middle-dot delimiters.
    return text.replace("·", "")


def pipe_transliterator(input_str, **kwargs):
    # Drop removed flags if callers pass them.
    kwargs.pop("legacy_web_dots", None)
    kwargs.pop("file", None)
    return transliterate(input_str, **kwargs)


from argparse import ArgumentParser

if __name__ == "__main__":
    parser = ArgumentParser(
        description=(
            "Transliterate into jyutcitzi. "
            "Composed output is the johab commit; linear output is Chinese characters."
        )
    )
    parser.add_argument(
        "-m",
        "--mode",
        dest="mode",
        help=(
            "ids (description sequences, default), "
            "johab (packed commit: seat or continuations), "
            "or johab_linear (the letters as Chinese characters)"
        ),
        metavar="MODE",
        default="ids",
    )
    parser.add_argument(
        "-s",
        "--style",
        dest="orthography",
        help="jcz_only or honzi_jcz",
        metavar="STYLE",
        default="honzi_jcz",
    )
    parser.add_argument(
        "-r",
        "--r_block",
        dest="initial_r_block",
        help="r, wl, or w for onset 'r'",
        metavar="R",
        default="r",
    )
    parser.add_argument(
        "-v",
        "--v_block",
        dest="v_block",
        help="v or f for onset 'v'",
        metavar="V",
        default="v",
    )
    parser.add_argument(
        "-t",
        "--tone_config",
        dest="tone_config",
        help="default: '/\" for tones 1/4; 'horizontal' selects ¯/⁼ for 1/4 instead",
        metavar="DIRECTION",
        default="default",
    )
    parser.add_argument(
        "--use_repeat_char",
        dest="use_repeat_char",
        help="use repeat glyph 々",
        metavar="BOOL",
        type=lambda x: str(x).lower() in {"1", "true", "yes"},
        default=False,
    )
    parser.add_argument(
        "--use_schwa_char",
        dest="use_schwa_char",
        help="use 亇 for final 'a' instead of 乍",
        metavar="BOOL",
        type=lambda x: str(x).lower() in {"1", "true", "yes"},
        default=False,
    )
    parser.add_argument(
        "-a",
        "--alg",
        dest="algorithm",
        help="PyCantonese or ToJyutping",
        metavar="ALGORITHM",
        default="PyCantonese",
    )
    parser.add_argument(
        "-x",
        "--sep_eng_words",
        dest="sep_eng_words",
        help="whitespace between English words",
        metavar="BOOL",
        type=lambda x: str(x).lower() in {"1", "true", "yes"},
        default=True,
    )

    args = parser.parse_args()
    if args.mode in {"web", "font"}:
        sys.stderr.write(
            "error: mode %r is removed; use -m ids, -m johab, or -m johab_linear\n"
            % (args.mode,)
        )
        sys.exit(2)

    kwargs = vars(args)
    if not sys.stdin.isatty():
        print(pipe_transliterator(sys.stdin.read(), **kwargs))
    else:
        title = "Interactive Jyutcitzi Transliterator"
        print(len(title) * "-")
        print(title)
        print(len(title) * "-")
        print(
            "Modes: ids (default) | johab (packed commit) | "
            "johab_linear (Chinese characters). No · delimiters.\n"
        )
        while True:
            try:
                line = input(
                    "Please enter your text (Quit with CTRL + C):\n"
                )
            except (EOFError, KeyboardInterrupt):
                print()
                break
            t = transliterate(line, **kwargs)
            if t:
                print("Output:")
                print(10 * "-")
                print(t)
                print(10 * "-")
            else:
                print("Unable to transliterate.")
