"""Read-only Lab preview of ``fit_transform``. No font I/O, no JSON writes."""

from __future__ import annotations

from typing import Any

from build.compile_real import cell_box_to_font
from build.fit import (
    DEFAULT_ANCHOR,
    OPTICAL_SCHEMA,
    PLACEMENT_ENGINE,
    POLICY_DEFINITIONS,
    fit_report,
    policy_definition,
)


def preview_fits(payload: dict[str, Any]) -> dict[str, Any]:
    """Batch-resolve affines from explicit ink + target or unit cell + frame."""
    policy = payload.get("policy") or "proportional"
    if policy not in POLICY_DEFINITIONS:
        return {"ok": False, "error": f"unknown fit policy {policy!r}"}
    raw_anchor = payload.get("anchor") or list(DEFAULT_ANCHOR)
    if not (isinstance(raw_anchor, (list, tuple)) and len(raw_anchor) == 2):
        return {"ok": False, "error": "anchor must be [x_align, y_align]"}
    anchor = (raw_anchor[0], raw_anchor[1])
    frame = payload.get("cell_frame")
    items = payload.get("items") or []
    out: list[dict[str, Any]] = []
    try:
        for it in items:
            src = it.get("source_ink")
            if not (isinstance(src, (list, tuple)) and len(src) == 4):
                return {"ok": False, "error": "each item needs source_ink[4]"}
            if it.get("target") is not None:
                tgt = it["target"]
            else:
                cell = it.get("cell")
                if not (isinstance(cell, (list, tuple)) and len(cell) == 4):
                    return {"ok": False, "error": "item needs target[4] or cell[4]"}
                if not (isinstance(frame, (list, tuple)) and len(frame) == 4):
                    return {"ok": False, "error": "cell_frame[4] required when using cell"}
                tuck = it.get("tuck", True)
                tgt = cell_box_to_font(
                    tuple(float(v) for v in cell),
                    tuple(float(v) for v in frame),
                    tuck=bool(tuck),
                )
            rec = fit_report(
                tuple(float(v) for v in src),
                tuple(float(v) for v in tgt),
                policy,
                anchor,
            )
            rec["id"] = it.get("id")
            out.append(rec)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": True,
        "placement_engine": PLACEMENT_ENGINE,
        "optical_schema": OPTICAL_SCHEMA,
        "policy": policy,
        "policy_definition": policy_definition(policy),
        "policy_origin": payload.get("policy_origin") or "session trial",
        "anchor": list(anchor),
        "items": out,
    }
