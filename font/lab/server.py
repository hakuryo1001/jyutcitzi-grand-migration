#!/usr/bin/env python3
"""Lab v3 server: direct-manipulation stage + scratch Apply + verification build."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from jczspec import parse_syllable, to_johab  # noqa: E402
from jczspec.syllable_seat import to_johab_commit  # noqa: E402
from lab.families import (  # noqa: E402
    apply_key_diff,
    delete_key,
    flatten_geometry_keys,
    is_shared_layout_key,
    merge_geometry,
    parse_family_key,
    reset_family,
    set_key,
)
from build.geometry_docs import (  # noqa: E402
    designed_path,
    ensure_face_pair,
    glyphs_path,
    join_doc,
    load_default_doc,
    load_glyphs_doc,
    load_rules_layout,
    split_doc,
    write_designed,
    write_designed_doc,
    write_glyphs_doc,
)
from build.splits import set_split, SPLIT_WRAPS  # noqa: E402
from lab.budget_count import budget_payload  # noqa: E402
from lab.inventory_api import lab_inventory  # noqa: E402
from lab.outlines import batch_outlines  # noqa: E402
from lab.fit_preview import preview_fits  # noqa: E402
from lab.scene import build_scene  # noqa: E402
from lab.semanophore_compose import compose as compose_semanophore  # noqa: E402
from lab.semanophore_compose import compose_tokens as compose_semanophore_tokens  # noqa: E402
from lab.slice_manifest import DEFAULT_SAMPLES, build_slice_manifest  # noqa: E402

UI = PKG / "lab" / "ui"
SCRATCH = PKG / "lab" / "scratch"
FULL = PKG / "engine" / "full.json"
RARE_FONT = REPO / "font" / "fonts" / "fallback" / "rare-cjk.ttf"

BASES = [
    "source-han-sans-regular",
    "source-han-serif-regular",
    "pmingliu",
]

# Serialize build swap and Apply.
_LOCK = threading.RLock()
_BUILDING = False

LAYOUT_ENDPOINTS = {
    "/api/rules",
    "/api/set",
    "/api/delete",
    "/api/split",
    "/api/reset-family",
    "/api/apply",
    "/api/apply/preview",
    "/api/scratch/reset-l0",
}
GLYPH_ENDPOINTS = {
    "/api/glyphs",
    "/api/glyphs/set",
    "/api/glyphs/delete",
    "/api/glyphs/apply",
    "/api/glyphs/apply/preview",
    "/api/glyphs/reset",
}


def designed_scratch_path(base: str) -> Path:
    return SCRATCH / base / "designed.json"


def glyphs_scratch_path(base: str) -> Path:
    return SCRATCH / base / "glyphs.json"


def baseline_path(base: str) -> Path:
    return SCRATCH / base / "baseline.json"


def glyphs_baseline_path(base: str) -> Path:
    return SCRATCH / base / "glyphs_baseline.json"


def derive_target_store(endpoint: str, payload: dict) -> str:
    """Derive the store a write targets from endpoint + payload (not client mode).

    Returns ``layout``, ``glyph``, or ``forbidden``.
    """
    if "design_grid" in payload:
        return "forbidden"
    key = payload.get("key")
    if isinstance(key, str):
        if key == "design_grid" or key.startswith("design_grid."):
            return "forbidden"
        if key.startswith("glyph.") or key.startswith("atoms."):
            return "glyph"
        if key.endswith(".design_box") or key == "design_box":
            return "glyph"
        meta = parse_family_key(key)
        if meta.get("kind") in (
            "tone",
            "fit",
            "slot",
            "atom",
            "sem",
            "class",
            "radical",
        ):
            return "layout"
    if "design_box" in payload or (
        isinstance(payload.get("atoms"), dict) and endpoint in GLYPH_ENDPOINTS
    ):
        return "glyph"
    if endpoint in GLYPH_ENDPOINTS:
        return "glyph"
    if endpoint in LAYOUT_ENDPOINTS or endpoint == "/api/build":
        return "layout"
    return "layout"


def write_store(claimed_mode: str | None, endpoint: str, payload: dict) -> dict | None:
    """Return an error dict if the claimed mode disagrees with the derived store.

    Returns None when the write is allowed.
    """
    target = derive_target_store(endpoint, payload)
    if target == "forbidden":
        return {
            "ok": False,
            "error": "forbidden",
            "detail": "design_grid is typography-only; use font/tools/change_grid.py",
        }
    mode = (claimed_mode or "").strip().lower()
    if mode not in ("layout", "glyph"):
        return {
            "ok": False,
            "error": "mode required",
            "detail": "pass mode=layout or mode=glyph",
            "derived": target,
        }
    if mode != target:
        return {
            "ok": False,
            "error": "mode/store mismatch",
            "detail": f"claimed mode={mode} but payload targets {target}",
            "derived": target,
            "claimed": mode,
        }
    return None


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_scratch_doc(base: str) -> dict:
    return load_json(designed_scratch_path(base))


def load_scratch_rules_layout(base: str) -> tuple[dict, dict]:
    return split_doc(load_scratch_doc(base))


def ensure_scratch(base: str) -> Path:
    ensure_face_pair(base)
    d = SCRATCH / base
    d.mkdir(parents=True, exist_ok=True)
    sp = designed_scratch_path(base)
    if not sp.exists():
        # Prefer repo designed; migrate legacy scratch rules+layout if present
        legacy_r = d / "rules.json"
        legacy_l = d / "layout.json"
        if legacy_r.exists() or legacy_l.exists():
            rules = load_json(legacy_r) if legacy_r.exists() else {}
            layout = load_json(legacy_l) if legacy_l.exists() else {}
            sp.write_text(
                json.dumps(join_doc(rules, layout), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        else:
            shutil.copy2(designed_path(base), sp)
    gp = glyphs_scratch_path(base)
    if not gp.exists():
        repo_g = glyphs_path(base)
        if repo_g.exists():
            shutil.copy2(repo_g, gp)
        else:
            gp.write_text(
                json.dumps({"design_grid": {}, "atoms": {}}, ensure_ascii=False, indent=2)
                + "\n",
                encoding="utf-8",
            )
    bp = baseline_path(base)
    if not bp.exists():
        _write_baseline(base)
    gbp = glyphs_baseline_path(base)
    if not gbp.exists():
        _write_glyphs_baseline(base)
    return d


def _write_baseline(base: str) -> None:
    doc = load_scratch_doc(base)
    rules, layout = split_doc(doc)
    baseline_path(base).write_text(
        json.dumps({"rules": rules, "layout": layout}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _write_glyphs_baseline(base: str) -> None:
    doc = load_json(glyphs_scratch_path(base))
    glyphs_baseline_path(base).write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_scratch_glyphs(base: str) -> dict:
    ensure_scratch(base)
    return load_json(glyphs_scratch_path(base))


def scratch_etag(base: str) -> str:
    """Combined etag (layout + glyph scratch) for multi-tab detection."""
    d = ensure_scratch(base)
    h = hashlib.sha256()
    for name in ("designed.json", "glyphs.json"):
        p = d / name
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def layout_etag(base: str) -> str:
    ensure_scratch(base)
    h = hashlib.sha256()
    p = designed_scratch_path(base)
    if p.exists():
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def glyph_etag(base: str) -> str:
    ensure_scratch(base)
    h = hashlib.sha256()
    p = glyphs_scratch_path(base)
    if p.exists():
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def restore_bak_real_if_needed() -> list[str]:
    """On startup: if *.bak-real exists, restore canonical designed before serving."""
    restored: list[str] = []
    for base in BASES:
        d = SCRATCH / base
        if not d.exists():
            continue
        bak = d / "designed.json.bak-real"
        real = designed_path(base)
        if bak.exists() and real.exists():
            shutil.copy2(bak, real)
            bak.unlink(missing_ok=True)
            restored.append(str(real))
        # Legacy bak names
        rb = d / "rules.json.bak-real"
        if rb.exists():
            rb.unlink(missing_ok=True)
        lb = d / "layout.json.bak-real"
        if lb.exists():
            lb.unlink(missing_ok=True)
    return restored


def reset_scratch_to_l0(base: str) -> dict:
    """Copy repo default.json → scratch designed.json and rebase baseline."""
    ensure_face_pair(base)
    doc = load_default_doc(base)
    d = ensure_scratch(base)
    (d / "designed.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_baseline(base)
    rules, layout = split_doc(doc)
    return {"ok": True, "etag": scratch_etag(base), "rules": rules, "layout": layout}


def encode_samples(samples: list[str]) -> list[dict]:
    rows = []
    for line in samples:
        parts = []
        for tok in line.split():
            if tok in ("漢", "字", "漢字"):
                parts.append({"kind": "honzi", "text": tok if tok != "漢字" else "漢字"})
                continue
            roman, wrap, sem = tok, None, None
            if "+" in tok:
                from lab.slice_manifest import parse_sample_token
                from jczspec.semanophores import pair_allowed

                roman, wrap, sem = parse_sample_token(tok)
                if sem and (not wrap or not pair_allowed(sem, wrap)):
                    continue
            if not roman:
                continue
            try:
                parses = parse_syllable(roman, dual=True)
            except Exception:
                continue
            if not parses:
                continue
            p = parses[0]
            text = to_johab_commit(p)
            if sem:
                text = text + "\u200d" + sem
            parts.append(
                {
                    "kind": "jcz",
                    "roman": roman,
                    "text": text,
                    "wrap": wrap,
                    "sem": sem,
                }
            )
        rows.append({"line": line, "parts": parts})
    return rows


def build_slice(
    base: str,
    samples: list[str],
    rules: dict,
    layout: dict,
    *,
    include_experimental: bool = False,
) -> dict:
    """Write scratch designed.json + glyphs.json, compile a slice TTF."""
    global _BUILDING
    t0 = time.perf_counter()
    d = ensure_scratch(base)
    doc = join_doc(rules, layout)
    (d / "designed.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    glyphs_doc = load_scratch_glyphs(base)

    real = designed_path(base)
    backup = d / "designed.json.bak-real"
    if real.exists():
        shutil.copy2(real, backup)
    write_designed_doc(base, doc)

    real_g = glyphs_path(base)
    backup_g = d / "glyphs.json.bak-real"
    if real_g.exists():
        shutil.copy2(real_g, backup_g)
    write_glyphs_doc(base, glyphs_doc)

    out = d / "Lab.ttf"
    report: dict = {}
    try:
        _BUILDING = True
        man = build_slice_manifest(
            samples, base=base, include_experimental=include_experimental
        )
        man_path = d / "manifest.json"
        man_path.write_text(
            json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        from build.compile_real import compile_real

        cfg = man["bases"][base]
        src = REPO / cfg["letter_source"]
        chars = REPO / cfg["chars_dir"] if cfg.get("chars_dir") else None
        special = REPO / cfg["special_dir"] if cfg.get("special_dir") else None
        fb = REPO / cfg["fallback_font"] if cfg.get("fallback_font") else None
        family = f"Jyutcitzi Lab {base}"
        compile_real(
            man,
            src,
            out,
            family,
            chars_dir=chars if chars and chars.exists() else None,
            special_dir=special if special and special.exists() else None,
            fallback_font=fb if fb and fb.exists() else None,
            base_id=base,
        )
        report = load_json(out.with_suffix(".report.json"))
    finally:
        if backup.exists():
            shutil.copy2(backup, real)
            backup.unlink(missing_ok=True)
        if backup_g.exists():
            shutil.copy2(backup_g, real_g)
            backup_g.unlink(missing_ok=True)
        _BUILDING = False

    elapsed = time.perf_counter() - t0
    return {
        "ok": True,
        "elapsed_s": round(elapsed, 3),
        "ttf": str(out.relative_to(REPO)),
        "report": {
            "glyphs": report.get("glyphs"),
            "cell_frame": report.get("cell_frame"),
            "cell_mode": report.get("cell_mode"),
            "ideo_box": report.get("ideo_box"),
            "metrics": report.get("metrics"),
        },
        "encoded": encode_samples(samples),
        "bust": int(time.time() * 1000),
        "etag": scratch_etag(base),
    }


def _shared_diff_keys(diff: dict) -> tuple[dict[str, list], list[str]]:
    """Filter merge diff to layout-structure keys that sync across faces."""
    sets = {
        k: v
        for k, v in (diff.get("set") or {}).items()
        if is_shared_layout_key(k)
    }
    deletes = [k for k in (diff.get("delete") or []) if is_shared_layout_key(k)]
    return sets, deletes


def _also_faces(base: str) -> list[str]:
    return [b for b in BASES if b != base]


def apply_preview(base: str) -> dict:
    """Diff scratch vs load baseline without writing."""
    ensure_scratch(base)
    scratch_rules, scratch_layout = load_scratch_rules_layout(base)
    base_doc = load_json(baseline_path(base))
    baseline_rules = base_doc.get("rules") or {}
    baseline_layout = base_doc.get("layout") or {}
    canon_rules, canon_layout = load_rules_layout(base)
    _nr, _nl, diff = merge_geometry(
        canon_rules,
        canon_layout,
        scratch_rules,
        scratch_layout,
        baseline_rules,
        baseline_layout,
    )
    shared_sets, shared_deletes = _shared_diff_keys(diff)
    return {
        "ok": True,
        "diff": diff,
        "also_faces": _also_faces(base),
        "shared_key_count": len(shared_sets) + len(shared_deletes),
        "etag": scratch_etag(base),
    }


def apply_to_repo(base: str, *, force: bool = False) -> dict:
    """Merge-by-key Apply into designed.json for this face and sync shared keys to siblings."""
    d = ensure_scratch(base)
    for _ in range(600):
        if not _BUILDING:
            break
        time.sleep(0.1)
    scratch_rules, scratch_layout = load_scratch_rules_layout(base)
    base_doc = load_json(baseline_path(base))
    baseline_rules = base_doc.get("rules") or {}
    baseline_layout = base_doc.get("layout") or {}
    canon_rules, canon_layout = load_rules_layout(base)
    new_rules, new_layout, diff = merge_geometry(
        canon_rules,
        canon_layout,
        scratch_rules,
        scratch_layout,
        baseline_rules,
        baseline_layout,
    )
    if diff.get("conflicts") and not force:
        return {"ok": False, "error": "conflicts", "diff": diff}
    out = write_designed(base, new_rules, new_layout)
    # Rebase baseline + scratch to new designed (never touch default.json)
    d.mkdir(parents=True, exist_ok=True)
    (d / "designed.json").write_text(
        json.dumps(join_doc(new_rules, new_layout), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _write_baseline(base)

    applied = [str(out.relative_to(REPO))]
    shared_sets, shared_deletes = _shared_diff_keys(diff)
    also = _also_faces(base)
    if shared_sets or shared_deletes:
        for other in also:
            ensure_face_pair(other)
            o_rules, o_layout = load_rules_layout(other)
            apply_key_diff(o_rules, o_layout, shared_sets, shared_deletes)
            o_out = write_designed(other, o_rules, o_layout)
            applied.append(str(o_out.relative_to(REPO)))
            ensure_scratch(other)
            designed_scratch_path(other).write_text(
                json.dumps(join_doc(o_rules, o_layout), ensure_ascii=False, indent=2)
                + "\n",
                encoding="utf-8",
            )
            _write_baseline(other)

    return {
        "ok": True,
        "diff": diff,
        "applied": applied,
        "also_faces": also,
        "shared_key_count": len(shared_sets) + len(shared_deletes),
        "etag": scratch_etag(base),
    }


def save_scratch(
    base: str,
    rules: dict,
    layout: dict,
    *,
    etag: str | None = None,
) -> dict:
    ensure_scratch(base)
    current = scratch_etag(base)
    if etag is not None and etag != current:
        return {
            "ok": False,
            "error": "scratch changed elsewhere",
            "etag": current,
        }
    designed_scratch_path(base).write_text(
        json.dumps(join_doc(rules, layout), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "ok": True,
        "etag": scratch_etag(base),
        "layout_etag": layout_etag(base),
        "glyph_etag": glyph_etag(base),
    }


def save_glyphs_scratch(
    base: str,
    doc: dict,
    *,
    etag: str | None = None,
) -> dict:
    """Write glyph scratch. Rejects any attempt to mutate design_grid."""
    ensure_scratch(base)
    current = scratch_etag(base)
    if etag is not None and etag != current:
        return {
            "ok": False,
            "error": "scratch changed elsewhere",
            "etag": current,
        }
    existing = load_scratch_glyphs(base)
    # Grid is read-only in the lab — keep the scratch header verbatim.
    if "design_grid" in existing:
        doc = dict(doc)
        doc["design_grid"] = existing["design_grid"]
    glyphs_scratch_path(base).write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {
        "ok": True,
        "etag": scratch_etag(base),
        "layout_etag": layout_etag(base),
        "glyph_etag": glyph_etag(base),
    }


def merge_glyphs_docs(
    canonical: dict,
    scratch: dict,
    baseline: dict,
) -> tuple[dict, dict]:
    """Merge-by-atom Apply for the glyph store. design_grid always from canonical."""
    base_atoms = (baseline.get("atoms") or {}) if isinstance(baseline, dict) else {}
    scratch_atoms = (scratch.get("atoms") or {}) if isinstance(scratch, dict) else {}
    canon_atoms = (canonical.get("atoms") or {}) if isinstance(canonical, dict) else {}
    sets: dict[str, dict] = {}
    deletes: list[str] = []
    conflicts: list[str] = []
    all_keys = set(base_atoms) | set(scratch_atoms) | set(canon_atoms)
    new_atoms = dict(canon_atoms)
    for atom in sorted(all_keys):
        b = base_atoms.get(atom)
        s = scratch_atoms.get(atom)
        c = canon_atoms.get(atom)
        if s is None and b is not None:
            if c is not None and c != b:
                conflicts.append(atom)
            else:
                deletes.append(atom)
                new_atoms.pop(atom, None)
        elif s is not None and s != b:
            if c is not None and b is not None and c != b and c != s:
                conflicts.append(atom)
            else:
                sets[atom] = s
                new_atoms[atom] = s
    out = {
        "design_grid": canonical.get("design_grid") or scratch.get("design_grid") or {},
        "atoms": new_atoms,
    }
    return out, {"set": sets, "delete": deletes, "conflicts": conflicts}


def apply_glyphs_preview(base: str) -> dict:
    ensure_scratch(base)
    scratch = load_scratch_glyphs(base)
    baseline = load_json(glyphs_baseline_path(base))
    canon = load_glyphs_doc(base)
    _out, diff = merge_glyphs_docs(canon, scratch, baseline)
    return {"ok": True, "diff": diff, "etag": scratch_etag(base)}


def apply_glyphs_to_repo(base: str, *, force: bool = False) -> dict:
    ensure_scratch(base)
    scratch = load_scratch_glyphs(base)
    baseline = load_json(glyphs_baseline_path(base))
    canon = load_glyphs_doc(base)
    new_doc, diff = merge_glyphs_docs(canon, scratch, baseline)
    if diff.get("conflicts") and not force:
        return {"ok": False, "error": "conflicts", "diff": diff}
    # Never let Apply rewrite design_grid from scratch.
    if canon.get("design_grid"):
        new_doc["design_grid"] = canon["design_grid"]
    out = write_glyphs_doc(base, new_doc)
    glyphs_scratch_path(base).write_text(
        json.dumps(new_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_glyphs_baseline(base)
    return {
        "ok": True,
        "diff": diff,
        "applied": [str(out.relative_to(REPO))],
        "etag": scratch_etag(base),
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(fmt % args)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b"{}"
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return {"__error__": "bad json"}

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, If-Match")
        self.end_headers()

    def do_GET(self) -> None:
        u = urlparse(self.path)
        # Static UI assets
        if u.path in ("/", "/index.html"):
            return self._send(200, (UI / "index.html").read_bytes(), "text/html; charset=utf-8")
        if u.path in ("/typer", "/typer.html"):
            return self._send(200, (UI / "typer.html").read_bytes(), "text/html; charset=utf-8")
        # Old bookmark: /line → typer
        if u.path in ("/line", "/line.html"):
            return self._send(200, (UI / "typer.html").read_bytes(), "text/html; charset=utf-8")
        if u.path in ("/semanophores", "/semanophores.html"):
            return self._send(200, (UI / "semanophores.html").read_bytes(), "text/html; charset=utf-8")
        if u.path.startswith("/ui/"):
            rel = u.path[len("/ui/") :]
            fp = (UI / rel).resolve()
            if not str(fp).startswith(str(UI.resolve())) or not fp.exists():
                return self._send(404, b"missing", "text/plain")
            ctype = {
                ".js": "application/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".json": "application/json; charset=utf-8",
                ".mjs": "application/javascript; charset=utf-8",
            }.get(fp.suffix, "application/octet-stream")
            return self._send(200, fp.read_bytes(), ctype)

        if u.path == "/lab/fonts/rare-cjk.ttf":
            if RARE_FONT.is_file():
                return self._send(200, RARE_FONT.read_bytes(), "font/ttf")
            return self._send(404, b"missing font", "text/plain")

        if u.path.startswith("/lab/scratch/") and u.path.endswith(".ttf"):
            rel = u.path[len("/lab/") :]
            fp = PKG / "lab" / rel
            if fp.exists() and fp.suffix == ".ttf":
                return self._send(200, fp.read_bytes(), "font/ttf")
            return self._send(404, b"missing font", "text/plain")

        if u.path == "/api/state":
            qs = parse_qs(u.query)
            base = qs.get("base", ["source-han-sans-regular"])[0]
            ensure_scratch(base)
            full = load_json(FULL)
            host = None
            cfg = (full.get("bases") or {}).get(base) or {}
            if cfg.get("letter_source"):
                host = str((REPO / cfg["letter_source"]).relative_to(REPO))
            rules, layout = load_scratch_rules_layout(base)
            glyphs = load_scratch_glyphs(base)
            return self._json(
                200,
                {
                    "bases": BASES,
                    "base": base,
                    "rules": rules,
                    "layout": layout,
                    "glyphs": glyphs,
                    "baseline": load_json(baseline_path(base)),
                    "glyphs_baseline": load_json(glyphs_baseline_path(base)),
                    "samples": DEFAULT_SAMPLES,
                    "host_letter_source": host,
                    "has_lab_ttf": (SCRATCH / base / "Lab.ttf").exists(),
                    "etag": scratch_etag(base),
                    "layout_etag": layout_etag(base),
                    "glyph_etag": glyph_etag(base),
                    "designed_path": f"font/rules/{base}/designed.json",
                    "glyphs_path": f"font/rules/{base}/glyphs.json",
                    "default_path": f"font/rules/{base}/default.json",
                    "modes": ["layout", "glyph"],
                },
            )

        if u.path == "/api/budget":
            qs = parse_qs(u.query)
            base = qs.get("base", ["source-han-sans-regular"])[0]
            ensure_scratch(base)
            scratch_r, scratch_l = load_scratch_rules_layout(base)
            repo_r, repo_l = load_rules_layout(base)
            selected = None
            if qs.get("wrap"):
                selected = {
                    "wrap": qs.get("wrap", [""])[0],
                    "thickness": qs.get("thickness", [None])[0] or None,
                    "structure": qs.get("structure", [None])[0] or None,
                }
            try:
                payload = budget_payload(
                    base=base,
                    scratch_layout=scratch_l,
                    scratch_rules=scratch_r,
                    repo_layout=repo_l,
                    repo_rules=repo_r,
                    etag=scratch_etag(base),
                    selected=selected,
                )
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})
            return self._json(200, payload)

        if u.path == "/api/inventory":
            try:
                return self._json(200, lab_inventory())
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})

        if u.path == "/api/parse":
            qs = parse_qs(u.query)
            raw = (qs.get("q", [""])[0] or "").strip()
            if not raw:
                return self._json(200, {"ok": True, "q": "", "parses": []})
            if any(ch.isspace() for ch in raw):
                return self._json(
                    400,
                    {"ok": False, "error": "one syllable (no spaces)", "q": raw, "parses": []},
                )
            try:
                parses = parse_syllable(raw, dual=True)
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e), "q": raw, "parses": []})
            out = []
            for i, p in enumerate(parses):
                out.append(
                    {
                        "index": i,
                        "onset": list(p.onset),
                        "nucleus": p.nucleus or "",
                        "coda": list(p.coda),
                        "tone": p.tone or "",
                        "is_syllabic": bool(p.is_syllabic),
                        "kind": p.kind,
                        "roman_onset": p.roman_onset,
                        "roman_final": p.roman_final,
                        "roman_coda": p.roman_coda,
                        "letters": p.letters,
                        "glyph_id": p.glyph_id,
                        "label": (
                            "".join(p.onset)
                            + (p.nucleus or "")
                            + "".join(p.coda)
                            + (p.tone or "")
                        ),
                    }
                )
            return self._json(
                200 if out else 400,
                {
                    "ok": bool(out),
                    "q": raw.lower(),
                    "parses": out,
                    "error": None if out else f"no parse for {raw!r}",
                },
            )

        if u.path == "/api/outlines":
            qs = parse_qs(u.query)
            base = qs.get("base", ["source-han-sans-regular"])[0]
            atoms_raw = qs.get("atoms", [])
            atoms: list[str] = []
            for chunk in atoms_raw:
                if "," in chunk:
                    atoms.extend(x for x in chunk.split(",") if x)
                elif chunk:
                    atoms.append(chunk)
            # Also accept repeated atoms= keys without commas
            try:
                payload = batch_outlines(base, atoms)
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e), "outlines": {}})
            return self._json(200 if payload.get("ok") else 400, payload)

        if u.path == "/api/placement/warnings":
            qs = parse_qs(u.query)
            base = qs.get("base", ["source-han-sans-regular"])[0]
            atom = qs.get("atom", [None])[0]
            template = qs.get("template", [None])[0]
            slot = qs.get("slot", [None])[0]
            if not atom:
                return self._json(400, {"ok": False, "error": "atom required"})
            try:
                from tools.placement_report import lab_warnings_for_atom

                payload = lab_warnings_for_atom(
                    base, atom, template or "", slot or ""
                )
                payload["ok"] = True
                return self._json(200, payload)
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})

        if u.path == "/api/scene":
            qs = parse_qs(u.query)
            base = qs.get("base", ["source-han-sans-regular"])[0]
            roman = qs.get("q", [None])[0]
            wrap = qs.get("wrap", [None])[0]
            sem = qs.get("sem", [None])[0]
            onset = qs.get("onset", [])
            # onset may be repeated keys or comma-separated
            if len(onset) == 1 and "," in onset[0]:
                onset = [x for x in onset[0].split(",") if x]
            coda = qs.get("coda", [])
            if len(coda) == 1 and "," in coda[0]:
                coda = [x for x in coda[0].split(",") if x]
            nucleus = qs.get("nucleus", [None])[0]
            tone = qs.get("tone", [None])[0]
            siblings = int(qs.get("siblings", ["0"])[0] or 0)
            include_exp = (qs.get("include_experimental", ["0"])[0] or "").lower() in (
                "1",
                "true",
                "yes",
            )
            ensure_scratch(base)
            rules, layout = load_scratch_rules_layout(base)
            glyphs_doc = load_scratch_glyphs(base)
            try:
                scene = build_scene(
                    roman,
                    base=base,
                    rules=rules,
                    layout=layout,
                    wrap=wrap,
                    sem=sem,
                    siblings=siblings,
                    onset=onset or None,
                    nucleus=nucleus,
                    coda=coda or None,
                    tone=tone,
                    glyphs=glyphs_doc,
                    include_experimental=include_exp,
                )
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})
            scene["etag"] = scratch_etag(base)
            scene["has_lab_ttf"] = (SCRATCH / base / "Lab.ttf").exists()
            return self._json(200 if scene.get("ok") else 400, scene)

        self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        u = urlparse(self.path)
        data = self._read_json()
        if data.get("__error__"):
            return self._json(400, {"error": "bad json"})

        if u.path == "/api/fit":
            # Read-only. Cheap affine batch — do not open fonts or compile.
            result = preview_fits(data)
            return self._json(200 if result.get("ok") else 400, result)

        if u.path == "/api/semanophore-compose":
            include_exp = bool(data.get("include_experimental"))
            if "tokens" in data:
                result = compose_semanophore_tokens(
                    data.get("tokens"), include_experimental=include_exp
                )
            else:
                result = compose_semanophore(
                    data.get("tree"), include_experimental=include_exp
                )
            result["seq"] = data.get("seq")
            return self._json(200 if result.get("ok") else 400, result)

        # Mode write guard: every mutating endpoint must declare mode, and the
        # derived store from endpoint+payload must agree (catches UI bugs).
        if u.path in LAYOUT_ENDPOINTS or u.path in GLYPH_ENDPOINTS:
            guard = write_store(data.get("mode"), u.path, data)
            if guard is not None:
                return self._json(403, guard)

        if u.path == "/api/rules":
            base = data.get("base") or "source-han-sans-regular"
            rules = data.get("rules")
            if not isinstance(rules, dict):
                return self._json(400, {"error": "rules object required"})
            layout = data.get("layout") if isinstance(data.get("layout"), dict) else load_scratch_rules_layout(base)[1]
            etag = data.get("etag") or self.headers.get("If-Match")
            with _LOCK:
                result = save_scratch(base, rules, layout, etag=etag)
            return self._json(200 if result.get("ok") else 409, result)

        if u.path == "/api/set":
            """Set one layout geometry key in scratch (autosave helper)."""
            base = data.get("base") or "source-han-sans-regular"
            key = data.get("key")
            box = data.get("box")
            if not key or not isinstance(box, (list, tuple)) or len(box) != 4:
                return self._json(400, {"error": "key and box[4] required"})
            etag = data.get("etag")
            with _LOCK:
                ensure_scratch(base)
                current = scratch_etag(base)
                if etag is not None and etag != current:
                    return self._json(
                        409,
                        {"ok": False, "error": "scratch changed elsewhere", "etag": current},
                    )
                rules, layout = load_scratch_rules_layout(base)
                set_key(rules, layout, key, box)
                result = save_scratch(base, rules, layout, etag=None)
            return self._json(200, result)

        if u.path == "/api/delete":
            base = data.get("base") or "source-han-sans-regular"
            key = data.get("key")
            if not key:
                return self._json(400, {"error": "key required"})
            with _LOCK:
                rules, layout = load_scratch_rules_layout(base)
                delete_key(rules, layout, key)
                result = save_scratch(base, rules, layout, etag=data.get("etag"))
            code = 200 if result.get("ok") else 409
            return self._json(code, result)

        if u.path == "/api/split":
            """Apply a 1:3 / 1:2 / 1:1 chip to one (wrap, thickness) family."""
            base = data.get("base") or "source-han-sans-regular"
            wrap = data.get("wrap")
            thickness = data.get("thickness")
            ratio = data.get("ratio")
            if wrap not in SPLIT_WRAPS or not thickness or not ratio:
                return self._json(
                    400, {"error": "wrap, thickness, and ratio required"}
                )
            with _LOCK:
                ensure_scratch(base)
                current = scratch_etag(base)
                etag = data.get("etag")
                if etag is not None and etag != current:
                    return self._json(
                        409,
                        {
                            "ok": False,
                            "error": "scratch changed elsewhere",
                            "etag": current,
                        },
                    )
                rules, layout = load_scratch_rules_layout(base)
                try:
                    set_split(layout, wrap, thickness, ratio)
                except ValueError as e:
                    return self._json(400, {"error": str(e)})
                result = save_scratch(base, rules, layout, etag=None)
            return self._json(200, result)

        if u.path == "/api/reset-family":
            """Program-default the active semanophore family / phonetic structure."""
            base = data.get("base") or "source-han-sans-regular"
            wrap = data.get("wrap") or "full"
            thickness = data.get("thickness")
            template = data.get("template")
            onset_n = int(data.get("onset_n") or 0)
            coda_n = int(data.get("coda_n") or 0)
            with _LOCK:
                ensure_scratch(base)
                current = scratch_etag(base)
                etag = data.get("etag")
                if etag is not None and etag != current:
                    return self._json(
                        409,
                        {
                            "ok": False,
                            "error": "scratch changed elsewhere",
                            "etag": current,
                        },
                    )
                rules, layout = load_scratch_rules_layout(base)
                reset_family(
                    rules,
                    layout,
                    wrap=wrap,
                    thickness=thickness,
                    template=template,
                    onset_n=onset_n,
                    coda_n=coda_n,
                )
                result = save_scratch(base, rules, layout, etag=None)
                result["rules"] = rules
                result["layout"] = layout
            return self._json(200, result)

        if u.path == "/api/scratch/reset-l0":
            base = data.get("base") or "source-han-sans-regular"
            with _LOCK:
                try:
                    result = reset_scratch_to_l0(base)
                except Exception as e:
                    return self._json(500, {"ok": False, "error": str(e)})
            return self._json(200, result)

        if u.path == "/api/glyphs":
            base = data.get("base") or "source-han-sans-regular"
            doc = data.get("glyphs")
            if not isinstance(doc, dict):
                return self._json(400, {"error": "glyphs object required"})
            with _LOCK:
                result = save_glyphs_scratch(base, doc, etag=data.get("etag"))
            return self._json(200 if result.get("ok") else 409, result)

        if u.path == "/api/glyphs/set":
            base = data.get("base") or "source-han-sans-regular"
            atom = data.get("atom")
            box = data.get("design_box") or data.get("box")
            ink = data.get("ink_at_set")
            family = data.get("family") or None
            if not atom or not isinstance(box, (list, tuple)) or len(box) != 4:
                return self._json(400, {"error": "atom and design_box[4] required"})
            with _LOCK:
                ensure_scratch(base)
                doc = load_scratch_glyphs(base)
                atoms = doc.setdefault("atoms", {})
                entry = dict(atoms.get(atom) or {})
                written = [float(x) for x in box]
                ink_written = (
                    [float(x) for x in ink]
                    if isinstance(ink, (list, tuple)) and len(ink) == 4
                    else None
                )
                if family:
                    fams = dict(entry.get("families") or {})
                    fe = dict(fams.get(family) or {})
                    fe["design_box"] = written
                    if ink_written is not None:
                        fe["ink_at_set"] = ink_written
                    fams[family] = fe
                    entry["families"] = fams
                else:
                    entry["design_box"] = written
                    if ink_written is not None:
                        entry["ink_at_set"] = ink_written
                atoms[atom] = entry
                result = save_glyphs_scratch(base, doc, etag=data.get("etag"))
            from tools.placement_report import report_for_base

            report_for_base.cache_clear()
            return self._json(200 if result.get("ok") else 409, result)

        if u.path == "/api/glyphs/delete":
            base = data.get("base") or "source-han-sans-regular"
            atom = data.get("atom")
            family = data.get("family") or None
            if not atom:
                return self._json(400, {"error": "atom required"})
            with _LOCK:
                doc = load_scratch_glyphs(base)
                atoms = doc.get("atoms") or {}
                if family:
                    entry = atoms.get(atom)
                    if isinstance(entry, dict):
                        fams = dict(entry.get("families") or {})
                        fams.pop(family, None)
                        if fams:
                            entry["families"] = fams
                        else:
                            entry.pop("families", None)
                        if (
                            not entry.get("design_box")
                            and not entry.get("families")
                            and not entry.get("ink_at_set")
                        ):
                            del atoms[atom]
                        else:
                            atoms[atom] = entry
                elif atom in atoms:
                    del atoms[atom]
                doc["atoms"] = atoms
                result = save_glyphs_scratch(base, doc, etag=data.get("etag"))
            from tools.placement_report import report_for_base

            report_for_base.cache_clear()
            return self._json(200 if result.get("ok") else 409, result)

        if u.path == "/api/glyphs/apply/preview":
            base = data.get("base") or "source-han-sans-regular"
            with _LOCK:
                return self._json(200, apply_glyphs_preview(base))

        if u.path == "/api/glyphs/apply":
            base = data.get("base") or "source-han-sans-regular"
            force = bool(data.get("force"))
            with _LOCK:
                try:
                    result = apply_glyphs_to_repo(base, force=force)
                except Exception as e:
                    return self._json(500, {"ok": False, "error": str(e)})
            return self._json(200 if result.get("ok") else 409, result)

        if u.path == "/api/glyphs/reset":
            base = data.get("base") or "source-han-sans-regular"
            with _LOCK:
                ensure_scratch(base)
                repo = load_glyphs_doc(base)
                glyphs_scratch_path(base).write_text(
                    json.dumps(repo, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                _write_glyphs_baseline(base)
            return self._json(
                200,
                {
                    "ok": True,
                    "glyphs": repo,
                    "etag": scratch_etag(base),
                    "glyph_etag": glyph_etag(base),
                },
            )

        if u.path == "/api/build":
            base = data.get("base") or "source-han-sans-regular"
            samples = data.get("samples") or DEFAULT_SAMPLES
            if isinstance(samples, str):
                samples = [ln for ln in samples.splitlines() if ln.strip()]
            include_exp = bool(data.get("include_experimental"))
            ensure_scratch(base)
            scratch_r, scratch_l = load_scratch_rules_layout(base)
            rules = data.get("rules") or scratch_r
            layout = data.get("layout") or scratch_l
            with _LOCK:
                try:
                    result = build_slice(
                        base,
                        samples,
                        rules,
                        layout,
                        include_experimental=include_exp,
                    )
                except Exception as e:
                    return self._json(500, {"ok": False, "error": str(e)})
            return self._json(200, result)

        if u.path == "/api/apply/preview":
            base = data.get("base") or "source-han-sans-regular"
            with _LOCK:
                return self._json(200, apply_preview(base))

        if u.path == "/api/apply":
            base = data.get("base") or "source-han-sans-regular"
            force = bool(data.get("force"))
            with _LOCK:
                try:
                    result = apply_to_repo(base, force=force)
                except Exception as e:
                    return self._json(500, {"ok": False, "error": str(e)})
            return self._json(200 if result.get("ok") else 409, result)

        self._send(404, b"not found", "text/plain")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    SCRATCH.mkdir(parents=True, exist_ok=True)
    restored = restore_bak_real_if_needed()
    if restored:
        print("restored from bak-real:", restored)
    httpd = HTTPServer(("127.0.0.1", port), Handler)
    print(f"lab server http://127.0.0.1:{port}/")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
