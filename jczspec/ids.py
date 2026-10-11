"""SyllableParse -> composed-mode IDS (ruleset)."""

from __future__ import annotations

from .inventory import (
    IDC_LR,
    IDC_TB,
    IDC_THREE_LR,
    IDC_THREE_TB,
    INITIAL_MODE,
    UNARY_MARK,
)
from .parse import SyllableParse


def _stack_ids(parts: list[str]) -> str:
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{IDC_TB}{parts[0]}{parts[1]}"
    if len(parts) == 3:
        return f"{IDC_THREE_TB}{parts[0]}{parts[1]}{parts[2]}"
    acc = parts[0]
    for p in parts[1:]:
        acc = f"{IDC_TB}{acc}{p}"
    return acc


def _unary_ids(letter: str) -> str:
    return f"{IDC_TB}{UNARY_MARK}{letter}"


def _classical_ids(initial: str, final: str) -> str:
    mode = INITIAL_MODE.get(initial, "lr")
    idc = IDC_TB if mode == "tb" else IDC_LR
    return f"{idc}{initial}{final}"


def _cc_ids(parts: list[str]) -> str:
    if len(parts) == 1:
        return _unary_ids(parts[0])
    if len(parts) == 2:
        mode = INITIAL_MODE.get(parts[0], "lr")
        idc = IDC_TB if mode == "tb" else IDC_LR
        return f"{idc}{parts[0]}{parts[1]}"
    return _stack_ids(parts)


def to_ids(parse: SyllableParse) -> str:
    onset = list(parse.onset)
    nuc = parse.nucleus
    coda = list(parse.coda)
    tone = parse.tone

    if parse.is_syllabic:
        return _unary_ids(nuc) + tone
    if not onset and nuc and not coda:
        return _unary_ids(nuc) + tone
    if onset and not nuc and not coda:
        return _cc_ids(onset) + tone
    if len(onset) == 1 and nuc and not coda:
        return _classical_ids(onset[0], nuc) + tone
    if not onset and nuc and coda:
        return f"{IDC_LR}{nuc}{_stack_ids(coda)}{tone}"
    # Lone onset keeps its own IDC with the nucleus; coda stack sits to the right.
    # tb → nested dual + coda; lr → three equal columns (covers remaining-axis and longer codas).
    if len(onset) == 1 and nuc and coda:
        mode = INITIAL_MODE.get(onset[0], "lr")
        if mode == "tb":
            inner = _classical_ids(onset[0], nuc)
            return f"{IDC_LR}{inner}{_stack_ids(coda)}{tone}"
        return f"{IDC_THREE_LR}{onset[0]}{nuc}{_stack_ids(coda)}{tone}"
    if onset and nuc:
        left = _stack_ids(onset) if len(onset) > 1 else onset[0]
        if coda:
            return f"{IDC_THREE_LR}{left}{nuc}{_stack_ids(coda)}{tone}"
        return f"{IDC_LR}{left}{nuc}{tone}"
    if onset and not nuc and coda:
        return f"{IDC_LR}{_stack_ids(onset)}{_stack_ids(coda)}{tone}"
    return ("".join(onset) + nuc + "".join(coda)) + tone
