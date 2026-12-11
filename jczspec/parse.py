"""Parse Jyutping (and loan clusters) into column structure(s)."""

from __future__ import annotations

from dataclasses import dataclass

from .inventory import (
    FINALS,
    SYLLABIC_M,
    SYLLABIC_NG,
    VC_SPLIT,
    _SKIP_SPLIT_V,
    coda_readings,
    final_letter,
    onset_readings,
    tone_mark,
)


@dataclass(frozen=True)
class SyllableParse:
    """One valid column parse of a syllable."""

    onset: tuple[str, ...]
    nucleus: str
    coda: tuple[str, ...]
    tone: str = ""
    is_syllabic: bool = False
    roman_onset: str = ""
    roman_final: str = ""
    roman_coda: str = ""
    kind: str = "extended"

    @property
    def letters(self) -> str:
        if self.is_syllabic:
            return self.nucleus
        return "".join(self.onset) + self.nucleus + "".join(self.coda)

    @property
    def glyph_id(self) -> str:
        if self.is_syllabic:
            return f"{self.nucleus}`{self.tone}" if self.tone else f"{self.nucleus}`"
        letters = self.letters
        if not self.onset and self.nucleus and not self.coda:
            return f"{self.nucleus}`{self.tone}" if self.tone else f"{self.nucleus}`"
        if len(self.onset) == 1 and not self.nucleus and not self.coda:
            return f"{self.onset[0]}`{self.tone}" if self.tone else f"{self.onset[0]}`"
        return f"{letters}{self.tone}"


def _strip_tone(syllable: str) -> tuple[str, str | None]:
    if syllable and syllable[-1].isdigit():
        return syllable[:-1], syllable[-1]
    return syllable, None


def _split_onset(body: str) -> tuple[str, str]:
    i = 0
    while i < len(body) and body[i] not in "aeiouy":
        i += 1
    return body[:i], body[i:]


def _longest_final(remainder: str) -> tuple[str, str]:
    for n in range(len(remainder), -1, -1):
        cand = remainder[:n]
        if cand in FINALS or cand == "":
            return cand, remainder[n:]
    return "", remainder


def _column_kind(onset: tuple[str, ...], nuc: str, coda: tuple[str, ...]) -> str:
    if not onset and nuc and not coda:
        return "standalone"
    if len(onset) == 1 and nuc and not coda:
        return "classical"
    if not nuc and len(onset) == 1 and not coda:
        return "standalone"
    return "extended"


def _ordered_pairs(
    onsets: list[list[str]], codas: list[list[str]]
) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    """All-文 pair, then all-五 pair, then the remaining combinations."""
    pairs: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
    seen: set[tuple[tuple[str, ...], tuple[str, ...]]] = set()

    def add(onset: list[str], coda: list[str]) -> None:
        key = (tuple(onset), tuple(coda))
        if key in seen:
            return
        seen.add(key)
        pairs.append(key)

    add(onsets[0], codas[0])
    add(onsets[1] if len(onsets) > 1 else onsets[0], codas[1] if len(codas) > 1 else codas[0])
    for onset in onsets:
        for coda in codas:
            add(onset, coda)
    return pairs


def _make_parses(
    onset_r: str,
    final_r: str,
    coda_r: str,
    tone_digit: str | None,
    *,
    vertical_tones: bool,
    replace_r_in_onset: bool,
) -> list[SyllableParse]:
    if replace_r_in_onset and len(onset_r) > 1 and onset_r.endswith("r"):
        onset_r = onset_r[:-1] + "w"

    is_syllabic = onset_r in {"m", "ng"} and final_r == "" and coda_r == ""
    if is_syllabic:
        letter = SYLLABIC_M if onset_r == "m" else SYLLABIC_NG
        return [
            SyllableParse(
                onset=(),
                nucleus=letter,
                coda=(),
                tone=tone_mark(tone_digit, vertical_tones),
                is_syllabic=True,
                roman_onset=onset_r,
                kind="syllabic",
            )
        ]

    onsets = onset_readings(onset_r)
    if onsets is None:
        return []
    nuc = final_letter(final_r) if final_r else ""
    if final_r and nuc is None:
        return []
    codas = coda_readings(coda_r)
    if codas is None:
        return []
    if len(onsets[0]) > 3 or len(codas[0]) > 3:
        return []
    if not onsets[0] and not nuc and not codas[0]:
        return []

    tone = tone_mark(tone_digit, vertical_tones)
    nucleus = nuc or ""
    out: list[SyllableParse] = []
    for onset, coda in _ordered_pairs(onsets, codas):
        out.append(
            SyllableParse(
                onset=onset,
                nucleus=nucleus,
                coda=coda,
                tone=tone,
                is_syllabic=False,
                roman_onset=onset_r,
                roman_final=final_r,
                roman_coda=coda_r,
                kind=_column_kind(onset, nucleus, coda),
            )
        )
    return out


def parse_syllable(
    syllable: str,
    *,
    vertical_tones: bool = False,
    replace_r_in_onset: bool = True,
    dual: bool = True,
) -> list[SyllableParse]:
    raw = syllable.strip().lower()
    if not raw:
        return []

    if raw.startswith("hng"):
        tone_digit = raw[3:] if len(raw) > 3 else None
        if not tone_digit or tone_digit.isdigit():
            return _make_parses(
                "h",
                "ng",
                "",
                tone_digit if tone_digit and tone_digit.isdigit() else None,
                vertical_tones=vertical_tones,
                replace_r_in_onset=False,
            )

    body, tone_digit = _strip_tone(raw)
    onset_r, rem = _split_onset(body)

    if body in {"m", "ng"}:
        return _make_parses(
            body, "", "", tone_digit,
            vertical_tones=vertical_tones, replace_r_in_onset=False,
        )

    final_r, coda_r = _longest_final(rem)
    primary = _make_parses(
        onset_r, final_r, coda_r, tone_digit,
        vertical_tones=vertical_tones, replace_r_in_onset=replace_r_in_onset,
    )
    out: list[SyllableParse] = []
    seen: set[tuple] = set()

    def _add(p: SyllableParse | None) -> None:
        if p is None:
            return
        key = (p.onset, p.nucleus, p.coda, p.tone, p.is_syllabic)
        if key not in seen:
            seen.add(key)
            out.append(p)

    for parse in primary:
        _add(parse)

    if dual and final_r in VC_SPLIT:
        v_r, end_r = VC_SPLIT[final_r]
        if v_r not in _SKIP_SPLIT_V and v_r in FINALS:
            alt = _make_parses(
                onset_r, v_r, end_r + coda_r, tone_digit,
                vertical_tones=vertical_tones, replace_r_in_onset=replace_r_in_onset,
            )
            primary_cols = {
                (p.onset, p.nucleus, p.coda) for p in primary
            }
            for parse in alt:
                if (parse.onset, parse.nucleus, parse.coda) not in primary_cols:
                    _add(parse)

    # Classical dual first; remaining-axis / cluster parses stay after.
    out.sort(key=lambda p: 0 if p.kind == "classical" else 1)
    return out


def parse_all(syllable: str, **kwargs) -> list[SyllableParse]:
    kwargs.setdefault("dual", True)
    return parse_syllable(syllable, **kwargs)
