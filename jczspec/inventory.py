"""Letter inventory from the ruleset (root README). Roles: C, F, U.

Fresh copy for jczspec — do not import the old syllable package.
"""

from __future__ import annotations

# Classical singles + whole-slot digraphs (gw/kw) + loan alias. Stacks use tokenize().
ONSETS: dict[str, list[str]] = {
    "b": ["比"],
    "p": ["并"],
    "m": ["文"],
    "f": ["夫"],
    "d": ["大"],
    "t": ["天"],
    "n": ["乃"],
    "l": ["力"],
    "z": ["止"],
    "c": ["此"],
    "s": ["厶"],
    "j": ["央"],
    "g": ["丩"],
    "k": ["臼"],
    "h": ["亾"],
    "ng": ["乂"],
    "gw": ["古"],
    "kw": ["夸"],
    "w": ["禾"],
    # English /r/ ≈ wl
    "wl": ["禾", "力"],
}

# Atomic roman → glyph. Digraph atoms: ng (stack); gw/kw (whole onset/coda only).
# Default m is 文. A stack of 2–3 atoms offers 文 and 五 at each m.
CONS_LETTERS: dict[str, str] = {
    "b": "比",
    "p": "并",
    "m": "文",
    "f": "夫",
    "d": "大",
    "t": "天",
    "n": "乃",
    "l": "力",
    "z": "止",
    "c": "此",
    "s": "厶",
    "j": "央",
    "g": "丩",
    "k": "臼",
    "h": "亾",
    "ng": "乂",
    "w": "禾",
    "gw": "古",
    "kw": "夸",
}

# gw/kw are whole-slot letters only — not stack atoms (weight-2 digraphs).
_WHOLE_SLOT_CONS = frozenset({"gw", "kw"})

SYLLABIC_M = "五"
SYLLABIC_NG = "乂"

# Classical / extended finals (romanization → letter).
# Short /a/ is 下 (not 乍; 乍 is /aa/).
FINALS: dict[str, str] = {
    "aa": "乍",
    "aai": "介",
    "aau": "丂",
    "aam": "彡",
    "aan": "万",
    "aang": "生",
    "aap": "甲",
    "aat": "压",
    "aak": "百",
    "a": "下",
    "ai": "兮",
    "au": "久",
    "am": "今",
    "an": "云",
    "ang": "亙",
    "ap": "十",
    "at": "乜",
    "ak": "仄",
    "e": "旡",
    "ei": "丌",
    "eu": "了",
    "em": "壬",
    "en": "円",
    "eng": "正",
    "ep": "夾",
    "et": "叐",
    "ek": "尺",
    "i": "子",
    "iu": "么",
    "im": "欠",
    "in": "千",
    "ing": "丁",
    "ip": "頁",
    "it": "必",
    "ik": "夕",
    "o": "个",
    "oi": "丐",
    "ou": "冇",
    "on": "干",
    "ong": "王",
    "ot": "匃",
    "ok": "乇",
    "u": "乎",
    "ui": "会",
    "un": "本",
    "ung": "工",
    "ut": "末",
    "uk": "玉",
    "oe": "居",
    "oeng": "丈",
    "oek": "勺",
    "eoi": "句",
    "eon": "卂",
    "eot": "朮",
    "yu": "仒",
    "yun": "元",
    "yut": "乙",
}

# Pure V nuclei (no coda ending baked into the letter).
V_FINALS: frozenset[str] = frozenset(
    {
        "aa",
        "aai",
        "aau",
        "a",
        "ai",
        "au",
        "e",
        "ei",
        "eu",
        "i",
        "iu",
        "o",
        "oi",
        "ou",
        "u",
        "ui",
        "oe",
        "eoi",
        "yu",
    }
)

# VC → (pure V romanization, coda romanization letters as jyutping fragment).
# Short-a VC splits use V "a" → 下 (e.g. am → 下+文 vs atom 今).
VC_SPLIT: dict[str, tuple[str, str]] = {
    "aam": ("aa", "m"),
    "aan": ("aa", "n"),
    "aang": ("aa", "ng"),
    "aap": ("aa", "p"),
    "aat": ("aa", "t"),
    "aak": ("aa", "k"),
    "am": ("a", "m"),
    "an": ("a", "n"),
    "ang": ("a", "ng"),
    "ap": ("a", "p"),
    "at": ("a", "t"),
    "ak": ("a", "k"),
    "em": ("e", "m"),
    "en": ("e", "n"),
    "eng": ("e", "ng"),
    "ep": ("e", "p"),
    "et": ("e", "t"),
    "ek": ("e", "k"),
    "im": ("i", "m"),
    "in": ("i", "n"),
    "ing": ("i", "ng"),
    "ip": ("i", "p"),
    "it": ("i", "t"),
    "ik": ("i", "k"),
    "on": ("o", "n"),
    "ong": ("o", "ng"),
    "ot": ("o", "t"),
    "ok": ("o", "k"),
    "un": ("u", "n"),
    "ung": ("u", "ng"),
    "ut": ("u", "t"),
    "uk": ("u", "k"),
    "oeng": ("oe", "ng"),
    "oek": ("oe", "k"),
    "eon": ("eo", "n"),  # eo not in FINALS as bare; skip if invalid
    "eot": ("eo", "t"),
    "yun": ("yu", "n"),
    "yut": ("yu", "t"),
}

# eoi is V (句); eon/eot are VC. Bare "eo" is not a V atom — skip those splits.
_SKIP_SPLIT_V = frozenset({"eo"})

# Legacy spacing / PUA tone identities (stable SPUA seat order — do not reorder).
LEGACY_TONE_ATOMS: tuple[str, ...] = ("¯", "´", "`", "⁼", "˝", "ﾞ", "'", '"')

# Live combining tone marks (Mn / Mc). Digits 1..8 use LEGACY_TONE_ATOMS art.
# Digits 1..8 → U+0315, U+0301, U+0300, U+0308, U+030B, U+3099, U+0304, U+030E.
# Circumflex and caron are extra marks. They are not Jyutping digits.
TONE_ATOMS: tuple[str, ...] = (
    "\u0315",  # 1 combining comma above right
    "\u0301",  # 2 acute
    "\u0300",  # 3 grave
    "\u0308",  # 4 diaeresis
    "\u030b",  # 5 double acute
    "\u3099",  # 6 combining voiced sound mark
    "\u0304",  # 7 macron
    "\u030e",  # 8 combining double vertical line above
    "\u0302",  # extra circumflex
    "\u030c",  # extra caron
)

# Mn mark → legacy drawing atom (glyph art / SVG names).
TONE_DRAW_ATOM: dict[str, str] = {
    "\u0315": "'",
    "\u0301": "´",
    "\u0300": "`",
    "\u0308": '"',
    "\u030b": "˝",
    "\u3099": "ﾞ",
    "\u0304": "¯",
    "\u030e": "⁼",
}
TONE_MN_FROM_LEGACY: dict[str, str] = {v: k for k, v in TONE_DRAW_ATOM.items()}

# Default digit → Mn mark.
TONES_DEFAULT: dict[str, str] = {
    "1": "\u0315",
    "2": "\u0301",
    "3": "\u0300",
    "4": "\u0308",
    "5": "\u030b",
    "6": "\u3099",
    "7": "\u0304",
    "8": "\u030e",
}

# Alternate digit → mark (swap 1/4 with 7/8 carriers).
TONES_ALTERNATE: dict[str, str] = {
    "1": "\u0304",
    "2": "\u0301",
    "3": "\u0300",
    "4": "\u030e",
    "5": "\u030b",
    "6": "\u3099",
    "7": "\u0315",
    "8": "\u0308",
}

TONES_HORIZONTAL = TONES_DEFAULT
TONES_VERTICAL = TONES_ALTERNATE

# Classical dual preferred IDC for each initial letter.
INITIAL_MODE: dict[str, str] = {
    "比": "tb",
    "并": "lr",
    "文": "tb",
    "夫": "lr",
    "大": "tb",
    "天": "tb",
    "乃": "lr",
    "力": "lr",
    "止": "lr",
    "此": "tb",
    "厶": "tb",
    "央": "tb",
    "丩": "lr",
    "臼": "tb",
    "亾": "lr",
    "乂": "tb",
    "五": "tb",
    "古": "lr",
    "夸": "lr",
    "禾": "tb",
}

IDC_LR = "⿰"
IDC_TB = "⿱"
IDC_THREE_TB = "⿳"
IDC_THREE_LR = "⿲"

# Unary composed-mode head (IDS character; picture may be 𭕄 / three_dots).
UNARY_MARK = "⺍"

# Longest consonant keys for stack match (ng before n; gw/kw excluded).
_CONS_KEYS = sorted(
    (k for k in CONS_LETTERS if k not in _WHOLE_SLOT_CONS),
    key=len,
    reverse=True,
)
_FINAL_KEYS = sorted(FINALS.keys(), key=len, reverse=True)


def _tokenize(roman: str) -> list[str] | None:
    """Greedy longest-match over stack alphabet keys. Returns atom keys or None."""
    tokens: list[str] = []
    rest = roman
    while rest:
        matched = False
        for key in _CONS_KEYS:
            if rest.startswith(key):
                tokens.append(key)
                rest = rest[len(key) :]
                matched = True
                break
        if not matched:
            return None
    return tokens


def stack_readings(tokens: list[str]) -> list[list[str]]:
    """Glyph lists for one consonant slot.

    One atom keeps m as 文. Two or three atoms offer 文 and 五 at every m.
    Order is all 文, then all 五, then the mixed assignments, with the
    rightmost m changing first.
    """
    base = [CONS_LETTERS[t] for t in tokens]
    if len(tokens) < 2:
        return [base]
    m_at = [i for i, t in enumerate(tokens) if t == "m"]
    if not m_at:
        return [base]
    readings: list[list[str]] = []

    def walk(pos: int, row: list[str]) -> None:
        if pos == len(m_at):
            readings.append(list(row))
            return
        idx = m_at[pos]
        row[idx] = CONS_LETTERS["m"]
        walk(pos + 1, row)
        row[idx] = SYLLABIC_M
        walk(pos + 1, row)

    walk(0, base)
    ordered = [readings[0], readings[-1]]
    ordered.extend(readings[1:-1])
    return ordered


def _tokens_to_glyphs(tokens: list[str]) -> list[str]:
    """First stack reading. Every m is 文."""
    return list(stack_readings(tokens)[0])


def onset_readings(roman: str) -> list[list[str]] | None:
    """Every legal onset letter list. None if the romanization cannot be a slot."""
    if roman == "":
        return [[]]
    if roman in ONSETS:
        return [list(ONSETS[roman])]
    tokens = _tokenize(roman)
    if tokens is None or not (1 <= len(tokens) <= 3):
        return None
    return stack_readings(tokens)


def onset_letters(roman: str) -> list[str] | None:
    """First onset reading (≤3 atoms). Returns None if unparseable."""
    readings = onset_readings(roman)
    if readings is None:
        return None
    return list(readings[0])


def coda_readings(roman: str) -> list[list[str]] | None:
    """Every legal coda letter list. None if the romanization cannot be a slot."""
    if roman == "":
        return [[]]
    if roman in _WHOLE_SLOT_CONS:
        return [[CONS_LETTERS[roman]]]
    tokens = _tokenize(roman)
    if tokens is None or not (1 <= len(tokens) <= 3):
        return None
    return stack_readings(tokens)


def coda_letters(roman: str) -> list[str] | None:
    """First coda reading (≤3 atoms)."""
    readings = coda_readings(roman)
    if readings is None:
        return None
    return list(readings[0])


def final_letter(roman: str) -> str | None:
    return FINALS.get(roman)


def tone_mark(digit: str | None, vertical: bool = False) -> str:
    """Map Jyutping tone digit to a mark atom.

    Default (vertical=False): ' \" for 1/4; ¯ ⁼ on digits 7/8.
    Alternate (vertical=True): ¯ ⁼ for 1/4; ' \" on digits 7/8.
    Suzhou/Hangzhou numerals are not used.
    """
    if not digit:
        return ""
    table = TONES_ALTERNATE if vertical else TONES_DEFAULT
    return table.get(digit, "")


# --- Role typing and atom lists for johab font --------------------------------

CONSONANT_ATOMS: tuple[str, ...] = (
    "比", "并", "文", "夫", "大", "天", "乃", "力", "止", "此",
    "厶", "央", "丩", "臼", "亾", "乂", "古", "夸", "禾", "五",
)
FINAL_ATOMS: tuple[str, ...] = tuple(dict.fromkeys(FINALS.values()))
# Seat offset order keeps LEGACY_TONE_ATOMS so dedicated-joiner cp stays put.
ALL_ATOMS: tuple[str, ...] = (
    CONSONANT_ATOMS + FINAL_ATOMS + (UNARY_MARK,) + LEGACY_TONE_ATOMS
)
ROLE: dict[str, str] = {
    **{a: "C" for a in CONSONANT_ATOMS},
    **{a: "F" for a in FINAL_ATOMS},
    UNARY_MARK: "U",
    **{a: "T" for a in LEGACY_TONE_ATOMS},
    **{a: "T" for a in TONE_ATOMS},
}


def tone_draw_atom(mark: str) -> str:
    """Glyph-art identity for a live Mn mark or legacy tone atom."""
    if mark in TONE_DRAW_ATOM:
        return TONE_DRAW_ATOM[mark]
    return mark


def tokenize_cons(roman: str) -> list[str] | None:
    return _tokenize(roman)


def tokens_to_glyphs(tokens: list[str]) -> list[str]:
    return _tokens_to_glyphs(tokens)


def v_letters() -> frozenset[str]:
    return frozenset(FINALS[r] for r in V_FINALS if r in FINALS)
