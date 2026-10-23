"""Phonetic-free combinatorial semanophore preview.

Reads the classified inventory. Writes nothing: no scratch, no all.json,
no font, no encoding. See the Semanophores lab tab.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jczspec.semanophores import ALL_JSON, load_classified_inventory

MAX_LEAVES = 6
MAX_RUN = 3
MAX_DEPTH = 12
MAX_NODES = 32

AXIS_H = "horizontal"
AXIS_V = "vertical"
AXES = (AXIS_H, AXIS_V)

KIND_LEAF = "leaf"
KIND_SPLIT = "split"
KIND_ENCLOSE = "enclose"

OP_H2 = "⿰"
OP_H3 = "⿲"
OP_V2 = "⿱"
OP_V3 = "⿳"

ENCLOSE_SLOT = {
    "⿴": "s-surrounding",
    "⿵": "s-cap",
    "⿸": "s-top-left-cover",
    "⿹": "s-top-right-cover",
    "⿺": "s-bottom-left-support",
}
ENCLOSE_OPS = frozenset(ENCLOSE_SLOT)

# Short codes and IDS characters both map to the same operator.
# split: (kind, axis, arity)  enclose: (kind, op)
TOKEN_SPEC: dict[str, tuple] = {
    "LR": (KIND_SPLIT, AXIS_H, 2),
    OP_H2: (KIND_SPLIT, AXIS_H, 2),
    "LL": (KIND_SPLIT, AXIS_H, 3),
    OP_H3: (KIND_SPLIT, AXIS_H, 3),
    "UD": (KIND_SPLIT, AXIS_V, 2),
    OP_V2: (KIND_SPLIT, AXIS_V, 2),
    "UU": (KIND_SPLIT, AXIS_V, 3),
    OP_V3: (KIND_SPLIT, AXIS_V, 3),
    "OC": (KIND_ENCLOSE, "⿴"),
    "⿴": (KIND_ENCLOSE, "⿴"),
    "OD": (KIND_ENCLOSE, "⿵"),
    "⿵": (KIND_ENCLOSE, "⿵"),
    "OL": (KIND_ENCLOSE, "⿸"),
    "⿸": (KIND_ENCLOSE, "⿸"),
    "OR": (KIND_ENCLOSE, "⿹"),
    "⿹": (KIND_ENCLOSE, "⿹"),
    "LD": (KIND_ENCLOSE, "⿺"),
    "⿺": (KIND_ENCLOSE, "⿺"),
}
HINT_IDC_OR_LETTER = "IDC or letter"
HINT_LETTER = "letter"
HINT_DONE = "done"

# Medium inner boxes, fractions of the Enclose cell. Thickness scales margins.
ENCLOSE_MEDIUM: dict[str, tuple[float, float, float, float]] = {
    "⿴": (0.22, 0.22, 0.56, 0.56),
    "⿵": (0.18, 0.36, 0.64, 0.52),
    "⿸": (0.32, 0.32, 0.56, 0.56),
    "⿹": (0.12, 0.32, 0.56, 0.56),
    "⿺": (0.32, 0.12, 0.56, 0.56),
}
MARGIN_FACTOR = {"thin": 2.0 / 3.0, "medium": 1.0, "thick": 1.5}
MIN_INNER_SIDE = 0.25

_INV_CACHE: dict[str, Any] = {"mtime": None, "path": None, "inv": None}


class ComposeError(Exception):
    """Illegal tree; ``str(err)`` is the public error line."""


def classified_inventory(path: Path | None = None) -> dict[str, Any]:
    """``load_classified_inventory`` cached on ``all.json`` mtime. Read-only."""
    src = path or ALL_JSON
    mtime = src.stat().st_mtime_ns
    key = str(src)
    if (
        _INV_CACHE["inv"] is not None
        and _INV_CACHE["mtime"] == mtime
        and _INV_CACHE["path"] == key
    ):
        return _INV_CACHE["inv"]
    inv = load_classified_inventory(src)
    _INV_CACHE["mtime"] = mtime
    _INV_CACHE["path"] = key
    _INV_CACHE["inv"] = inv
    return inv


def inset_for(op: str, thickness: str | None) -> tuple[float, float, float, float]:
    """Inner box of an Enclose, fractions of the Enclose cell."""
    if op not in ENCLOSE_MEDIUM:
        raise ComposeError(f"unknown enclose op {op!r}")
    x, y, w, h = ENCLOSE_MEDIUM[op]
    factor = MARGIN_FACTOR.get(thickness or "medium", 1.0)
    ml, mt = x * factor, y * factor
    mr, mb = (1.0 - x - w) * factor, (1.0 - y - h) * factor
    nx, ny = ml, mt
    nw, nh = 1.0 - ml - mr, 1.0 - mt - mb
    nw = max(nw, MIN_INNER_SIDE)
    nh = max(nh, MIN_INNER_SIDE)
    if nx + nw > 1.0:
        nx = 1.0 - nw
    if ny + nh > 1.0:
        ny = 1.0 - nh
    nx = min(max(nx, 0.0), 1.0 - nw)
    ny = min(max(ny, 0.0), 1.0 - nh)
    return (nx, ny, nw, nh)


def _nest(
    outer: tuple[float, float, float, float],
    inner: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    return (ox + ix * ow, oy + iy * oh, iw * ow, ih * oh)


def _walk_shape(raw: Any) -> None:
    """Reject hostile / ill-typed JSON before any semantic walk."""
    if not isinstance(raw, dict):
        raise ComposeError("not an object")
    stack: list[tuple[Any, int]] = [(raw, 1)]
    count = 0
    while stack:
        node, depth = stack.pop()
        if not isinstance(node, dict):
            raise ComposeError("not an object")
        if depth > MAX_DEPTH:
            raise ComposeError("depth over 12")
        count += 1
        if count > MAX_NODES:
            raise ComposeError("more than 32 nodes")
        kind = node.get("kind")
        if kind == KIND_LEAF:
            continue
        if kind == KIND_SPLIT:
            axis = node.get("axis")
            if axis not in AXES:
                raise ComposeError("unknown kind")
            children = node.get("children")
            if not isinstance(children, list) or len(children) not in (2, 3):
                raise ComposeError("split children must be 2 or 3")
            for child in reversed(children):
                stack.append((child, depth + 1))
            continue
        if kind == KIND_ENCLOSE:
            op = node.get("op")
            if op not in ENCLOSE_OPS:
                raise ComposeError("unknown kind")
            outer = node.get("outer")
            if not isinstance(outer, dict) or outer.get("kind") != KIND_LEAF:
                raise ComposeError("enclose outer is not a leaf")
            stack.append((node.get("inner"), depth + 1))
            stack.append((outer, depth + 1))
            continue
        raise ComposeError("unknown kind")


def _leaf_char(node: dict) -> str | None:
    ch = node.get("char")
    if ch is None or ch == "":
        return None
    if not isinstance(ch, str) or len(ch) != 1:
        raise ComposeError("phonetic or unclassified leaf")
    return ch


def _canonicalize(node: dict) -> dict:
    kind = node["kind"]
    if kind == KIND_LEAF:
        return {"kind": KIND_LEAF, "char": _leaf_char(node)}
    if kind == KIND_ENCLOSE:
        return {
            "kind": KIND_ENCLOSE,
            "op": node["op"],
            "outer": _canonicalize(node["outer"]),
            "inner": _canonicalize(node["inner"]),
        }
    axis = node["axis"]
    flat: list[dict] = []
    for child in node["children"]:
        c = _canonicalize(child)
        if c["kind"] == KIND_SPLIT and c["axis"] == axis:
            flat.extend(c["children"])
        else:
            flat.append(c)
    if len(flat) > MAX_RUN:
        label = "horizontal" if axis == AXIS_H else "vertical"
        raise ComposeError(f"{label} run is {len(flat)}; max is {MAX_RUN}")
    if len(flat) == 1:
        return flat[0]
    return {"kind": KIND_SPLIT, "axis": axis, "children": flat}


def _classified_chars(inv: dict) -> set[str]:
    out: set[str] = set()
    for recs in (inv.get("radicals_by_slot") or {}).values():
        out.update(recs)
    return out


def _check_leaves(node: dict, inv: dict, classified: set[str]) -> list[str | None]:
    """Return every leaf char (None if empty). Raises on illegal chars / outer."""
    kind = node["kind"]
    if kind == KIND_LEAF:
        ch = node.get("char")
        if ch is None:
            return [None]
        if ch not in classified:
            raise ComposeError("phonetic or unclassified leaf")
        return [ch]
    if kind == KIND_ENCLOSE:
        op = node["op"]
        slot = ENCLOSE_SLOT[op]
        outer = node["outer"]
        och = outer.get("char")
        if och is not None:
            slots = (inv.get("char_to_slots") or {}).get(och) or []
            if slot not in slots:
                raise ComposeError(f"outer {och} is not {slot}")
        inner_leaves = _check_leaves(node["inner"], inv, classified)
        return [och] + inner_leaves
    leaves: list[str | None] = []
    for child in node["children"]:
        leaves.extend(_check_leaves(child, inv, classified))
    return leaves


def _thickness(inv: dict, char: str | None, slot: str) -> str | None:
    if not char:
        return None
    return (inv.get("thickness_of") or {}).get((char, slot))


def _ids(node: dict) -> str:
    kind = node["kind"]
    if kind == KIND_LEAF:
        return node["char"] or "?"
    if kind == KIND_ENCLOSE:
        return node["op"] + _ids(node["outer"]) + _ids(node["inner"])
    kids = node["children"]
    n = len(kids)
    if node["axis"] == AXIS_H:
        op = OP_H2 if n == 2 else OP_H3
    else:
        op = OP_V2 if n == 2 else OP_V3
    return op + "".join(_ids(k) for k in kids)


def _path_join(prefix: str, part: str) -> str:
    return part if not prefix else f"{prefix}.{part}"


def _annotate(
    node: dict,
    cell: tuple[float, float, float, float],
    inv: dict,
    path: str,
    nodes: list[dict],
) -> dict:
    """Copy the canonical tree, attach id + box, flatten into ``nodes``."""
    kind = node["kind"]
    box = [cell[0], cell[1], cell[2], cell[3]]
    if kind == KIND_LEAF:
        out = {"kind": KIND_LEAF, "char": node.get("char"), "id": path, "box": box}
        nodes.append(
            {
                "id": path,
                "kind": KIND_LEAF,
                "char": node.get("char"),
                "box": box,
            }
        )
        return out
    if kind == KIND_ENCLOSE:
        op = node["op"]
        slot = ENCLOSE_SLOT[op]
        och = node["outer"].get("char")
        inset = inset_for(op, _thickness(inv, och, slot))
        inner_cell = _nest(cell, inset)
        outer_path = _path_join(path, "outer")
        inner_path = _path_join(path, "inner")
        outer = _annotate(node["outer"], cell, inv, outer_path, nodes)
        inner = _annotate(node["inner"], inner_cell, inv, inner_path, nodes)
        out = {
            "kind": KIND_ENCLOSE,
            "op": op,
            "id": path,
            "box": box,
            "outer": outer,
            "inner": inner,
        }
        nodes.append({"id": path, "kind": KIND_ENCLOSE, "op": op, "box": box})
        return out
    kids_in = node["children"]
    n = len(kids_in)
    children: list[dict] = []
    nodes.append(
        {
            "id": path,
            "kind": KIND_SPLIT,
            "axis": node["axis"],
            "box": box,
        }
    )
    x, y, w, h = cell
    for i, child in enumerate(kids_in):
        if node["axis"] == AXIS_H:
            sub = (x + (w * i) / n, y, w / n, h)
        else:
            sub = (x, y + (h * i) / n, w, h / n)
        children.append(_annotate(child, sub, inv, _path_join(path, str(i)), nodes))
    return {
        "kind": KIND_SPLIT,
        "axis": node["axis"],
        "id": path,
        "box": box,
        "children": children,
    }


def parse_tokens(tokens: Any) -> dict:
    """Prefix-parse a token stream into a tree. Pad missing children with ``?``.

    Tokens may be short codes (``LR``) or IDS characters (``⿰``). An empty
    stream is one empty leaf. Leftover tokens after one complete tree raise
    ``ComposeError("extra tokens")``. Enclose outer is always a leaf: a
    following operator leaves it vacant (``?``) so ``LD UD …`` wraps the
    subtree instead of failing.
    """
    if tokens is None:
        tokens = []
    if not isinstance(tokens, list):
        raise ComposeError("tokens must be a list")
    i = 0
    n = len(tokens)

    def peek() -> Any:
        return tokens[i] if i < n else None

    def take() -> Any:
        nonlocal i
        if i >= n:
            return None
        tok = tokens[i]
        i += 1
        return tok

    def parse_enclose_outer() -> dict:
        """Enclose outer is always a leaf. An operator next means a vacant ``?``."""
        tok = peek()
        if tok is None:
            return {"kind": KIND_LEAF, "char": None}
        if not isinstance(tok, str) or tok == "":
            take()
            raise ComposeError("unknown token")
        if tok in TOKEN_SPEC:
            return {"kind": KIND_LEAF, "char": None}
        take()
        if len(tok) != 1:
            raise ComposeError(f"unknown token {tok!r}")
        return {"kind": KIND_LEAF, "char": tok}

    def parse_one() -> dict:
        tok = take()
        if tok is None:
            return {"kind": KIND_LEAF, "char": None}
        if not isinstance(tok, str) or tok == "":
            raise ComposeError("unknown token")
        spec = TOKEN_SPEC.get(tok)
        if spec is None:
            if len(tok) != 1:
                raise ComposeError(f"unknown token {tok!r}")
            return {"kind": KIND_LEAF, "char": tok}
        kind = spec[0]
        if kind == KIND_SPLIT:
            _, axis, arity = spec
            return {
                "kind": KIND_SPLIT,
                "axis": axis,
                "children": [parse_one() for _ in range(arity)],
            }
        return {
            "kind": KIND_ENCLOSE,
            "op": spec[1],
            "outer": parse_enclose_outer(),
            "inner": parse_one(),
        }

    if not tokens:
        return {"kind": KIND_LEAF, "char": None}
    tree = parse_one()
    if peek() is not None:
        raise ComposeError("extra tokens")
    return tree


def next_needed(tokens: Any) -> str:
    """Arity walk: ``IDC or letter`` or ``done``. Enclose outer may be a vacant leaf."""
    if not isinstance(tokens, list):
        return HINT_IDC_OR_LETTER
    i = 0
    n = len(tokens)

    def walk() -> str | None:
        nonlocal i
        if i >= n:
            return HINT_IDC_OR_LETTER
        tok = tokens[i]
        if not isinstance(tok, str) or tok == "":
            return HINT_IDC_OR_LETTER
        spec = TOKEN_SPEC.get(tok)
        if spec is None:
            i += 1
            return None
        i += 1
        if spec[0] == KIND_SPLIT:
            for _ in range(spec[2]):
                hint = walk()
                if hint:
                    return hint
            return None
        if i < n:
            nxt = tokens[i]
            if isinstance(nxt, str) and nxt and nxt not in TOKEN_SPEC:
                i += 1
        return walk()

    if n == 0:
        return HINT_IDC_OR_LETTER
    hint = walk()
    if hint:
        return hint
    return HINT_DONE


def compose_tokens(tokens: Any, *, path: Path | None = None) -> dict[str, Any]:
    """Parse a token stream, then ``compose``. Includes a ``hint`` field."""
    hint = next_needed(tokens)
    try:
        tree = parse_tokens(tokens)
    except ComposeError as e:
        return {"ok": False, "error": str(e), "hint": hint}
    result = compose(tree, path=path)
    result["hint"] = hint
    return result


def compose(tree: Any, *, path: Path | None = None) -> dict[str, Any]:
    """Validate, canonicalize, and box a combinatorial semanophore tree.

    Returns ``{ok, ids, leaves, filled, complete, tree, nodes}`` or
    ``{ok: False, error}``. Never writes files.
    """
    try:
        _walk_shape(tree)
        inv = classified_inventory(path)
        classified = _classified_chars(inv)
        canon = _canonicalize(tree)
        leaf_chars = _check_leaves(canon, inv, classified)
        n = len(leaf_chars)
        if n > MAX_LEAVES:
            raise ComposeError(f"{n} leaves; max is {MAX_LEAVES}")
        filled = sum(1 for ch in leaf_chars if ch is not None)
        nodes: list[dict] = []
        annotated = _annotate(canon, (0.0, 0.0, 1.0, 1.0), inv, "", nodes)
        ids = _ids(canon)
        return {
            "ok": True,
            "ids": ids,
            "leaves": n,
            "filled": filled,
            "complete": filled == n and n > 0,
            "tree": annotated,
            "nodes": nodes,
        }
    except ComposeError as e:
        return {"ok": False, "error": str(e)}
