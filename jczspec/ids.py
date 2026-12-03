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


# IDC used for each wrap slot (matches data/semanophores/all.json keys).
WRAP_IDC = {
    "s-left": "⿰",
    "s-right": "⿰",
    "s-top": "⿱",
    "s-bottom": "⿱",
    "s-surrounding": "⿴",
    "s-cap": "⿵",
    "s-cup": "⿶",
    "s-left-parentheses": "⿷",
    "s-top-left-cover": "⿸",
    "s-top-right-cover": "⿹",
    "s-bottom-left-support": "⿺",
}


def to_ids(
    parse: SyllableParse,
    *,
    wrapped_semanophore: str | tuple[str, str] | None = None,
) -> str:
    """Phonetic IDS, optionally wrapped as IDC+radical+phonetic (or radical on the right)."""
    onset = list(parse.onset)
    nuc = parse.nucleus
    coda = list(parse.coda)
    tone = parse.tone or ""

    if parse.is_syllabic:
        core = _unary_ids(nuc) + tone
    elif not onset and nuc and not coda:
        core = _unary_ids(nuc) + tone
    elif onset and not nuc and not coda:
        core = _cc_ids(onset) + tone
    elif len(onset) == 1 and nuc and not coda:
        core = _classical_ids(onset[0], nuc) + tone
    elif not onset and nuc and coda:
        core = f"{IDC_LR}{nuc}{_stack_ids(coda)}{tone}"
    elif len(onset) == 1 and nuc and coda:
        mode = INITIAL_MODE.get(onset[0], "lr")
        if mode == "tb":
            inner = _classical_ids(onset[0], nuc)
            core = f"{IDC_LR}{inner}{_stack_ids(coda)}{tone}"
        else:
            core = f"{IDC_THREE_LR}{onset[0]}{nuc}{_stack_ids(coda)}{tone}"
    elif onset and nuc:
        left = _stack_ids(onset) if len(onset) > 1 else onset[0]
        if coda:
            core = f"{IDC_THREE_LR}{left}{nuc}{_stack_ids(coda)}{tone}"
        else:
            core = f"{IDC_LR}{left}{nuc}{tone}"
    elif onset and not nuc and coda:
        core = f"{IDC_LR}{_stack_ids(onset)}{_stack_ids(coda)}{tone}"
    else:
        core = ("".join(onset) + (nuc or "") + "".join(coda)) + tone

    if not wrapped_semanophore:
        return core
    if isinstance(wrapped_semanophore, tuple):
        ch, wrap = wrapped_semanophore
    else:
        ch, wrap = wrapped_semanophore, None
    if wrap is None:
        from .wrap_encode import default_wrap

        wrap = default_wrap(ch) or "s-left"
    idc = WRAP_IDC.get(wrap, "⿰")
    # Left / cover / surround: radical first; right / bottom / cup: phonetic first.
    if wrap in ("s-right", "s-bottom", "s-cup"):
        return f"{idc}{core}{ch}"
    return f"{idc}{ch}{core}"


def import_ids(text: str) -> str:
    """Strip structure characters.

    The operators are a rendering of the frozen spatial rules. They are not
    a choice a later face may reinterpret, and import does not store them.
    The same IDS string imports to the same text under every face.
    """
    return "".join(ch for ch in text if not ("\u2ff0" <= ch <= "\u2fff"))
