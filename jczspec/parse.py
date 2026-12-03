"""Parse Jyutping (and loan clusters) into column structure(s)."""

from __future__ import annotations

from dataclasses import dataclass

from .inventory import (
    FINALS,
    SYLLABIC_M,
    SYLLABIC_NG,
    VC_SPLIT,
    _SKIP_SPLIT_V,
    coda_letters,
    final_letter,
    onset_letters,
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


def _make_parse(
    onset_r: str,
    final_r: str,
    coda_r: str,
    tone_digit: str | None,
    *,
    vertical_tones: bool,
    replace_r_in_onset: bool,
) -> SyllableParse | None:
    if replace_r_in_onset and len(onset_r) > 1 and onset_r.endswith("r"):
        onset_r = onset_r[:-1] + "w"

    is_syllabic = onset_r in {"m", "ng"} and final_r == "" and coda_r == ""
    if is_syllabic:
        letter = SYLLABIC_M if onset_r == "m" else SYLLABIC_NG
        return SyllableParse(
            onset=(),
            nucleus=letter,
            coda=(),
            tone=tone_mark(tone_digit, vertical_tones),
            is_syllabic=True,
            roman_onset=onset_r,
            kind="syllabic",
        )

    onset = onset_letters(onset_r)
    if onset is None:
        return None
    nuc = final_letter(final_r) if final_r else ""
    if final_r and nuc is None:
        return None
    coda = coda_letters(coda_r)
    if coda is None:
        return None
    if len(onset) > 3 or len(coda) > 3:
        return None
    if not onset and not nuc and not coda:
        return None

    kind = "extended"
    if not onset and nuc and not coda:
        kind = "standalone"
    elif len(onset) == 1 and nuc and not coda:
        kind = "classical"
    elif not nuc and len(onset) == 1 and not coda:
        kind = "standalone"
    elif not nuc and onset and not coda:
        kind = "extended"

    return SyllableParse(
        onset=tuple(onset),
        nucleus=nuc or "",
        coda=tuple(coda),
        tone=tone_mark(tone_digit, vertical_tones),
        is_syllabic=False,
        roman_onset=onset_r,
        roman_final=final_r,
        roman_coda=coda_r,
        kind=kind,
    )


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
            p = _make_parse(
                "h",
                "ng",
                "",
                tone_digit if tone_digit and tone_digit.isdigit() else None,
                vertical_tones=vertical_tones,
                replace_r_in_onset=False,
            )
            return [p] if p else []

    body, tone_digit = _strip_tone(raw)
    onset_r, rem = _split_onset(body)

    if body in {"m", "ng"}:
        p = _make_parse(
            body, "", "", tone_digit,
            vertical_tones=vertical_tones, replace_r_in_onset=False,
        )
        return [p] if p else []

    final_r, coda_r = _longest_final(rem)
    primary = _make_parse(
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

    _add(primary)

    if dual and final_r in VC_SPLIT:
        v_r, end_r = VC_SPLIT[final_r]
        if v_r not in _SKIP_SPLIT_V and v_r in FINALS:
            alt = _make_parse(
                onset_r, v_r, end_r + coda_r, tone_digit,
                vertical_tones=vertical_tones, replace_r_in_onset=replace_r_in_onset,
            )
            if alt and (alt.onset, alt.nucleus, alt.coda) != (
                primary.onset if primary else (),
                primary.nucleus if primary else "",
                primary.coda if primary else (),
            ):
                _add(alt)

    # Classical dual first; remaining-axis / cluster parses stay after.
    out.sort(key=lambda p: 0 if p.kind == "classical" else 1)
    return out


def parse_all(syllable: str, **kwargs) -> list[SyllableParse]:
    kwargs.setdefault("dual", True)
    return parse_syllable(syllable, **kwargs)
