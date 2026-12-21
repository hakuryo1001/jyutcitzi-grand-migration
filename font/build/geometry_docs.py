"""Per-face geometry pair: default.json (L0) + designed.json (Lab Apply target).

Each document holds phonetic rules (cell/tone/templates/…) and wrap ``layout``
in one file under ``font/rules/<face>/``. Loaders prefer designed.json; if
absent, fall back to legacy ``rules.json`` + ``data/semanophores/layout.json``.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
LEGACY_LAYOUT = REPO / "data" / "semanophores" / "layout.json"

# Avoid circular import of tone_fit defaults at module load in odd paths.
_DEFAULT_FIT = [0.0, 0.0, 0.80, 1.0]
_DEFAULT_TONE = [0.84, 0.0, 0.16, 0.30]
_DEFAULT_GAP = 0.04
DEFAULT_TUCK = 0.015


def face_dir(base: str) -> Path:
    return PKG / "rules" / base


def designed_path(base: str) -> Path:
    return face_dir(base) / "designed.json"


def glyphs_path(base: str) -> Path:
    """Per-face glyph store: declared design_grid + per-atom design_box."""
    return face_dir(base) / "glyphs.json"


def default_path(base: str) -> Path:
    return face_dir(base) / "default.json"


def legacy_rules_path(base: str) -> Path:
    return face_dir(base) / "rules.json"


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def split_doc(doc: dict) -> tuple[dict, dict]:
    """Split a combined geometry doc into (rules, layout)."""
    rules = {k: copy.deepcopy(v) for k, v in doc.items() if k != "layout"}
    layout = copy.deepcopy(doc.get("layout") or {})
    return rules, layout


def join_doc(rules: dict, layout: dict | None = None) -> dict:
    """Join rules + layout into one designed/default document."""
    doc = copy.deepcopy(rules) if rules else {}
    doc.pop("layout", None)
    if layout is not None:
        doc["layout"] = copy.deepcopy(layout)
    elif "layout" not in doc:
        doc["layout"] = {}
    return doc


def make_l0_doc(layout_seed: dict | None = None) -> dict:
    """Program absolute default: empty slot overrides + stock tone + layout seed."""
    layout = copy.deepcopy(layout_seed) if layout_seed else _read(LEGACY_LAYOUT)
    templates = {
        "D-LR": {"slots": {}},
        "D-TB": {"slots": {}},
        "RA": {"slots": {}},
        "CC": {"slots": {}},
        "U": {"mark": [0, 0, 1, 0.3], "letter": [0, 0.3, 1, 0.7]},
        "NC": {"slots": {}},
        "CO": {"slots": {}},
    }
    return {
        "level": "L0",
        "cell": {
            "frame": "ideo",
            "tuck": DEFAULT_TUCK,
            "note": "Map unit-square boxes into the host letter-source ink union (ideo_box). Options: ideo | em. tuck insets shared edges (negative = overlap).",
        },
        "templates": templates,
        "weightComp": {"model": "linear-in-scale", "k": 0.0},
        "atomClassAdjust": {},
        "tone": {
            "fit": list(_DEFAULT_FIT),
            "box": list(_DEFAULT_TONE),
            "gap": _DEFAULT_GAP,
            "marks": {},
            "note": "Program L0 tone FIT/TONE (build.tone_fit defaults).",
        },
        "layout": layout if layout else {"slots": {}},
    }


def cell_tuck_for(base: str | None = None) -> float:
    """Shared-edge tuck from designed.json#cell.tuck; default +0.015."""
    if not base:
        return DEFAULT_TUCK
    try:
        cell = load_designed_doc(base).get("cell") or {}
    except Exception:
        return DEFAULT_TUCK
    if isinstance(cell, dict) and "tuck" in cell:
        return float(cell["tuck"])
    return DEFAULT_TUCK


def cell_face_for(base: str) -> tuple[float, float, float, float]:
    """Target box the johab square maps into, in font units (x0, y0, x1, y1).

    ``designed.json#cell.face`` when declared. Otherwise the face's design
    grid, so a face with no face box compiles as before. The design grid
    stays the source frame; this box is only the placement target.
    """
    try:
        cell = load_designed_doc(base).get("cell") or {}
    except Exception:
        cell = {}
    if isinstance(cell, dict):
        face = cell.get("face")
        if isinstance(face, (list, tuple)) and len(face) == 4:
            box = tuple(float(x) for x in face)
            if box[2] > box[0] and box[3] > box[1]:
                return box  # type: ignore[return-value]
            raise ValueError(f"{base}: cell.face must be [x0,y0,x1,y1] with x1>x0 and y1>y0")
    return design_grid_for(base)["font"]


def load_designed_doc(base: str) -> dict:
    """Load shipping/designed geometry for a face (with legacy shim)."""
    dp = designed_path(base)
    if dp.exists():
        return _read(dp)
    rules = _read(legacy_rules_path(base))
    layout = _read(LEGACY_LAYOUT)
    if not rules and not layout:
        return make_l0_doc()
    return join_doc(rules, layout)


def load_glyphs_doc(base: str) -> dict:
    """Load glyph store (design_grid + atoms). Empty dict if missing."""
    return _read(glyphs_path(base))


def write_glyphs_doc(base: str, doc: dict) -> Path:
    p = glyphs_path(base)
    _write(p, doc)
    return p


def design_grid_for(base: str) -> dict:
    """Return the declared design_grid header, or raise if missing/invalid.

    Keys: version (int), font, font_fb, optional svg (each x0,y0,x1,y1), reason.
    """
    doc = load_glyphs_doc(base)
    grid = doc.get("design_grid")
    if not isinstance(grid, dict):
        raise FileNotFoundError(
            f"font/rules/{base}/glyphs.json missing design_grid; "
            "freeze via Phase 1 / change_grid.py"
        )
    font = grid.get("font")
    font_fb = grid.get("font_fb")
    if not (isinstance(font, (list, tuple)) and len(font) == 4):
        raise ValueError(f"{base}: design_grid.font must be [x0,y0,x1,y1]")
    if not (isinstance(font_fb, (list, tuple)) and len(font_fb) == 4):
        font_fb = font
    out = {
        "version": int(grid.get("version") or 1),
        "font": tuple(float(x) for x in font),
        "font_fb": tuple(float(x) for x in font_fb),
        "reason": str(grid.get("reason") or ""),
    }
    svg = grid.get("svg")
    if isinstance(svg, (list, tuple)) and len(svg) == 4:
        out["svg"] = tuple(float(x) for x in svg)
    return out


def _as_box(val: Any) -> tuple[float, float, float, float] | None:
    if isinstance(val, (list, tuple)) and len(val) == 4:
        return tuple(float(x) for x in val)
    return None


def _atom_entry(base: str, atom: str, doc: dict | None = None) -> dict | None:
    data = doc if doc is not None else load_glyphs_doc(base)
    atoms = data.get("atoms") or {}
    entry = atoms.get(atom) if isinstance(atoms, dict) else None
    return entry if isinstance(entry, dict) else None


def atom_design_box(
    base: str,
    atom: str,
    *,
    source: str = "font",
    family: str | None = None,
    doc: dict | None = None,
) -> tuple[float, float, float, float] | None:
    """Explicit design_box for an atom, or None to mean 'use the design grid'.

    Most specific first: ``atoms.<atom>.families.<family>.design_box``, then
    ``atoms.<atom>.design_box``. ``source`` is ``font``, ``font_fb``, or ``svg``.
    """
    entry = _atom_entry(base, atom, doc)
    if entry is None:
        return None
    if family:
        fams = entry.get("families") or {}
        fam_entry = fams.get(family) if isinstance(fams, dict) else None
        if isinstance(fam_entry, dict):
            box = _as_box(fam_entry.get("design_box"))
            if box is not None:
                return box
    return _as_box(entry.get("design_box"))


def atom_ink_at_set(
    base: str,
    atom: str,
    *,
    family: str | None = None,
    doc: dict | None = None,
) -> tuple[float, float, float, float] | None:
    entry = _atom_entry(base, atom, doc)
    if entry is None:
        return None
    if family:
        fams = entry.get("families") or {}
        fam_entry = fams.get(family) if isinstance(fams, dict) else None
        if isinstance(fam_entry, dict):
            ink = _as_box(fam_entry.get("ink_at_set"))
            if ink is not None:
                return ink
    return _as_box(entry.get("ink_at_set"))


def design_box_scope(
    base: str,
    atom: str,
    *,
    family: str | None = None,
    doc: dict | None = None,
) -> str:
    """Which layer won: ``family``, ``face``, or ``grid``."""
    entry = _atom_entry(base, atom, doc)
    if entry is None:
        return "grid"
    if family:
        fams = entry.get("families") or {}
        fam_entry = fams.get(family) if isinstance(fams, dict) else None
        if isinstance(fam_entry, dict) and _as_box(fam_entry.get("design_box")) is not None:
            return "family"
    if _as_box(entry.get("design_box")) is not None:
        return "face"
    return "grid"


def load_default_doc(base: str) -> dict:
    """Load absolute L0 default for a face (create from seed if missing)."""
    p = default_path(base)
    if p.exists():
        return _read(p)
    layout = load_designed_doc(base).get("layout") or _read(LEGACY_LAYOUT)
    return make_l0_doc(layout)


def load_rules_layout(base: str) -> tuple[dict, dict]:
    """Convenience: designed doc split for APIs that still take rules + layout."""
    return split_doc(load_designed_doc(base))


def load_layout_for_base(base: str | None = None) -> dict:
    """Wrap layout for compile overlay. Prefer designed.json#layout."""
    if base:
        _, layout = load_rules_layout(base)
        if layout:
            return layout
    return _read(LEGACY_LAYOUT)


def write_designed(base: str, rules: dict, layout: dict) -> Path:
    p = designed_path(base)
    _write(p, join_doc(rules, layout))
    return p


def write_designed_doc(base: str, doc: dict) -> Path:
    p = designed_path(base)
    _write(p, doc)
    return p


def write_default_doc(base: str, doc: dict) -> Path:
    p = default_path(base)
    _write(p, doc)
    return p


def ensure_face_pair(base: str) -> dict[str, Any]:
    """Migrate/create default.json + designed.json for one face. Idempotent."""
    ddir = face_dir(base)
    ddir.mkdir(parents=True, exist_ok=True)
    created: list[str] = []

    designed = designed_path(base)
    if not designed.exists():
        legacy_r = _read(legacy_rules_path(base))
        legacy_l = _read(LEGACY_LAYOUT)
        if legacy_r or legacy_l:
            write_designed(base, legacy_r or {}, legacy_l or {})
        else:
            write_designed_doc(base, make_l0_doc())
        created.append(str(designed.relative_to(REPO)))

    default = default_path(base)
    if not default.exists():
        # L0: clear overrides from a copy of designed layout seed
        designed_doc = _read(designed_path(base))
        layout_seed = designed_doc.get("layout") or _read(LEGACY_LAYOUT)
        write_default_doc(base, make_l0_doc(layout_seed))
        created.append(str(default.relative_to(REPO)))

    return {"base": base, "created": created}


def ensure_all_faces(bases: list[str] | None = None) -> list[dict]:
    if bases is None:
        bases = sorted(p.name for p in (PKG / "rules").iterdir() if p.is_dir())
    return [ensure_face_pair(b) for b in bases]


def annotate_legacy_layout_moved() -> None:
    """Leave a pointer in the old shared layout path (do not dual-write)."""
    if not LEGACY_LAYOUT.exists():
        return
    data = _read(LEGACY_LAYOUT)
    note = data.get("note") or ""
    marker = "MOVED: wrap boxes now live in font/rules/<face>/designed.json#layout"
    if marker in note:
        return
    data["note"] = f"{marker}. {note}".strip()
    data["deprecated_path"] = True
    _write(LEGACY_LAYOUT, data)
