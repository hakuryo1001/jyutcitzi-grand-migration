"""Renderer-neutral box tree. L0 = equal splits."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jczspec.families import classify_family, slots_for_template, template_for
from jczspec.inventory import INITIAL_MODE, UNARY_MARK
from jczspec.parse import SyllableParse


@dataclass
class BoxNode:
    role: str
    atom: str | None
    box: tuple[float, float, float, float]  # x,y,w,h
    children: list["BoxNode"] = field(default_factory=list)


@dataclass
class BoxTree:
    template: str
    family: str
    nodes: list[BoxNode]
    wrap: str | None = None
    wrap_inner: tuple[float, float, float, float] | None = None
    semanophore: str | None = None


def compose(parse: SyllableParse, rules: dict | None = None,
            wrap: str | None = None, semanophore: str | None = None) -> BoxTree:
    """Compose a box tree. rules may override L0 boxes (L1+)."""
    rules = rules or {}
    fam = classify_family(parse)
    tmpl = template_for(parse)
    onset_mode = "lr"
    if parse.onset:
        onset_mode = INITIAL_MODE.get(parse.onset[0], "lr")
    if fam == "classical" and parse.onset:
        tmpl = "D-TB" if onset_mode == "tb" else "D-LR"
    slots = slots_for_template(
        tmpl,
        onset_n=max(len(parse.onset), 1 if fam == "unary" and parse.onset else 0),
        coda_n=len(parse.coda),
        nucleus=bool(parse.nucleus) or fam == "unary",
        onset_mode=onset_mode,
    )
    # L0 overrides from rules
    l0 = rules.get("templates", {}).get(tmpl, {})
    nodes: list[BoxNode] = []
    if fam == "unary":
        atom = parse.nucleus or (parse.onset[0] if parse.onset else "")
        nodes = [
            BoxNode("unary_mark", UNARY_MARK, tuple(l0.get("mark", [0, 0, 1, 0.3]))),  # type: ignore
            BoxNode("unary_letter", atom, tuple(l0.get("letter", [0, 0.3, 1, 0.7]))),  # type: ignore
        ]
    else:
        # assign atoms to slots in order
        onset_i = coda_i = 0
        for s in slots:
            box = tuple(s.box)
            key = f"{s.role}:{s.index}"
            if key in l0.get("slots", {}):
                box = tuple(l0["slots"][key])
            atom = None
            if s.role == "onset":
                if onset_i < len(parse.onset):
                    atom = parse.onset[onset_i]
                    onset_i += 1
            elif s.role == "nucleus":
                atom = parse.nucleus
            elif s.role == "coda":
                if coda_i < len(parse.coda):
                    atom = parse.coda[coda_i]
                    coda_i += 1
            nodes.append(BoxNode(s.role, atom, box))  # type: ignore

    INNER = {
        "s-left": (0.35, 0.0, 0.65, 1.0),
        "s-top": (0.0, 0.35, 1.0, 0.65),
        "full": (0.0, 0.0, 1.0, 1.0),
    }
    return BoxTree(
        template=tmpl,
        family=fam,
        nodes=nodes,
        wrap=wrap,
        wrap_inner=INNER.get(wrap or "full"),
        semanophore=semanophore,
    )


def tree_to_dict(tree: BoxTree) -> dict[str, Any]:
    return {
        "template": tree.template,
        "family": tree.family,
        "wrap": tree.wrap,
        "wrap_inner": list(tree.wrap_inner) if tree.wrap_inner else None,
        "semanophore": tree.semanophore,
        "nodes": [
            {"role": n.role, "atom": n.atom, "box": list(n.box)} for n in tree.nodes
        ],
    }
