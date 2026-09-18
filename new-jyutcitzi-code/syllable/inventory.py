"""Letter inventory: onsets, V/VC finals, tones, classical composition modes."""

from __future__ import annotations

# Jyutping onset → letter glyph(s). Multi-letter clusters expand to stacks.
# Digraphs (ng, gw, kw) and known clusters are matched longest-first.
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
    "ng": ["爻"],
    "gw": ["古"],
    "kw": ["夸"],
    "w": ["禾"],
    # loan convenience clusters (English /r/ ≈ wl)
    "wl": ["禾", "力"],
    # two-consonant clusters
    "st": ["厶", "天"],
    "sg": ["厶", "丩"],
    "sk": ["厶", "臼"],
    "sb": ["厶", "比"],
    "sj": ["厶", "央"],
    "sw": ["厶", "禾"],
    "sl": ["厶", "力"],
    "sn": ["厶", "乃"],
    "cw": ["此", "禾"],
    "pj": ["并", "央"],
    "sp": ["厶", "并"],
    "sm": ["厶", "文"],
    "sf": ["厶", "夫"],
    "sd": ["厶", "大"],
    "mw": ["文", "禾"],
    "bl": ["比", "力"],
    "pl": ["并", "力"],
    "fl": ["夫", "力"],
    "cl": ["此", "力"],
    "gl": ["丩", "力"],
    "kl": ["臼", "力"],
    "sz": ["厶", "止"],
    "lw": ["力", "禾"],
    "bj": ["比", "央"],
    "mj": ["文", "央"],
    "fj": ["夫", "央"],
    "dj": ["大", "央"],
    "tj": ["天", "央"],
    "zj": ["止", "央"],
    "cj": ["此", "央"],
    "gj": ["丩", "央"],
    "kj": ["臼", "央"],
    "sh": ["厶", "亾"],
    "sgw": ["厶", "古"],
    "skw": ["厶", "夸"],
    "bw": ["比", "禾"],
    "pw": ["并", "禾"],
    "fw": ["夫", "禾"],
    "dw": ["大", "禾"],
    "tw": ["天", "禾"],
    "nw": ["乃", "禾"],
    "zw": ["止", "禾"],
    "hw": ["亾", "禾"],
    "ngw": ["爻", "禾"],
    "hj": ["亾", "央"],
    "nj": ["乃", "央"],
    "lj": ["力", "央"],
    "ngj": ["爻", "央"],
    "zh": ["止", "亾"],
    "ch": ["此", "亾"],
    # three-consonant
    "sbw": ["厶", "比", "禾"],
    "spw": ["厶", "并", "禾"],
    "smw": ["厶", "文", "禾"],
    "sdw": ["厶", "大", "禾"],
    "stw": ["厶", "天", "禾"],
    "szw": ["厶", "止", "禾"],
    "scw": ["厶", "此", "禾"],
    "sjw": ["厶", "央", "禾"],
    "shw": ["厶", "亾", "禾"],
    "zhw": ["止", "亾", "禾"],
    "chw": ["此", "亾", "禾"],
}

# Single-consonant letters usable in coda (and for letter-by-letter onset fallback).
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
    "ng": "爻",
    "w": "禾",
    "gw": "古",
    "kw": "夸",
}

# Multi-letter coda clusters (romanization → letter list).
CODA_CLUSTERS: dict[str, list[str]] = {
    "sp": ["厶", "并"],
    "sm": ["厶", "文"],
    "st": ["厶", "天"],
    "sk": ["厶", "臼"],
    "zj": ["止", "央"],
    "cj": ["此", "央"],
    "sj": ["厶", "央"],
    "zh": ["止", "亾"],
    "ch": ["此", "亾"],
    "sh": ["厶", "亾"],
    "bl": ["比", "力"],
    "pl": ["并", "力"],
    "fl": ["夫", "力"],
    "sl": ["厶", "力"],
    "zl": ["止", "力"],
    "wl": ["禾", "力"],
    "fs": ["夫", "厶"],
    "ks": ["臼", "厶"],
    "nfs": ["乃", "夫", "厶"],
    "ng": ["爻"],
}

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
    "eot": "𥘅",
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

# Tone digit → mark (horizontal default).
TONES_HORIZONTAL: dict[str, str] = {
    "1": "¯",
    "2": "´",
    "3": "`",
    "4": "⁼",
    "5": "˝",
    "6": "ﾞ",
    "7": "'",
    "8": '"',
}

TONES_VERTICAL: dict[str, str] = {
    "1": "'",
    "2": "´",
    "3": "`",
    "4": '"',
    "5": "˝",
    "6": "ﾞ",
    "7": "¯",
    "8": "⁼",
}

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
    "爻": "tb",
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

# Syllabic nasal glyph (Unicode, not PUA).
SYLLABIC_NG_M = "𠄡"

# Longest onset keys for greedy match.
_ONSET_KEYS = sorted(ONSETS.keys(), key=len, reverse=True)
_CODA_KEYS = sorted(set(list(CODA_CLUSTERS.keys()) + list(CONS_LETTERS.keys())), key=len, reverse=True)
_FINAL_KEYS = sorted(FINALS.keys(), key=len, reverse=True)


def onset_letters(roman: str) -> list[str] | None:
    """Map onset romanization to letter list. Returns None if unparseable."""
    if roman == "":
        return []

    if roman in ONSETS:
        return list(ONSETS[roman])

    # Letter-by-letter fallback for unknown clusters (max 3).
    letters: list[str] = []
    rest = roman
    while rest:
        matched = False
        for key in _ONSET_KEYS:
            if rest.startswith(key) and key in ONSETS:
                letters.extend(ONSETS[key])
                rest = rest[len(key) :]
                matched = True
                break
        if not matched:
            for key in sorted(CONS_LETTERS.keys(), key=len, reverse=True):
                if rest.startswith(key):
                    letters.append(CONS_LETTERS[key])
                    rest = rest[len(key) :]
                    matched = True
                    break
        if not matched:
            return None
    if len(letters) > 3:
        return None
    return letters


def coda_letters(roman: str) -> list[str] | None:
    """Map coda romanization to letter list (≤3)."""
    if roman == "":
        return []
    if roman in CODA_CLUSTERS:
        return list(CODA_CLUSTERS[roman])
    letters: list[str] = []
    rest = roman
    while rest:
        matched = False
        for key in _CODA_KEYS:
            if rest.startswith(key):
                if key in CODA_CLUSTERS:
                    letters.extend(CODA_CLUSTERS[key])
                else:
                    letters.append(CONS_LETTERS[key])
                rest = rest[len(key) :]
                matched = True
                break
        if not matched:
            return None
    if len(letters) > 3:
        return None
    return letters


def final_letter(roman: str) -> str | None:
    return FINALS.get(roman)


def tone_mark(digit: str | None, vertical: bool = False) -> str:
    if not digit:
        return ""
    table = TONES_VERTICAL if vertical else TONES_HORIZONTAL
    return table.get(digit, "")
