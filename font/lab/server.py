#!/usr/bin/env python3
"""Lab v3 server: direct-manipulation stage + scratch Apply + verification build."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import threading
import time
from copy import deepcopy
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
    delete_key,
    flatten_geometry_keys,
    merge_geometry,
    set_key,
)
from lab.inventory_api import lab_inventory  # noqa: E402
from lab.outlines import batch_outlines  # noqa: E402
from lab.scene import build_scene  # noqa: E402
from lab.slice_manifest import DEFAULT_SAMPLES, build_slice_manifest  # noqa: E402

UI = PKG / "lab" / "ui"
SCRATCH = PKG / "lab" / "scratch"
LAYOUT_SRC = REPO / "data" / "semanophores" / "layout.json"
FULL = PKG / "engine" / "full.json"

BASES = [
    "source-han-sans-regular",
    "source-han-serif-regular",
    "pmingliu",
]

# Serialize build swap and Apply.
_LOCK = threading.RLock()
_BUILDING = False


def rules_path(base: str, *, scratch: bool) -> Path:
    if scratch:
        return SCRATCH / base / "rules.json"
    return PKG / "rules" / base / "rules.json"


def layout_path(*, scratch: bool, base: str = "source-han-sans-regular") -> Path:
    if scratch:
        return SCRATCH / base / "layout.json"
    return LAYOUT_SRC


def baseline_path(base: str) -> Path:
    return SCRATCH / base / "baseline.json"


def ensure_scratch(base: str) -> Path:
    d = SCRATCH / base
    d.mkdir(parents=True, exist_ok=True)
    rp = d / "rules.json"
    if not rp.exists():
        shutil.copy2(PKG / "rules" / base / "rules.json", rp)
    lp = d / "layout.json"
    if not lp.exists() and LAYOUT_SRC.exists():
        shutil.copy2(LAYOUT_SRC, lp)
    bp = baseline_path(base)
    if not bp.exists():
        _write_baseline(base)
    return d


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_baseline(base: str) -> None:
    rules = load_json(rules_path(base, scratch=True))
    layout = load_json(layout_path(scratch=True, base=base))
    baseline_path(base).write_text(
        json.dumps({"rules": rules, "layout": layout}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def scratch_etag(base: str) -> str:
    d = ensure_scratch(base)
    h = hashlib.sha256()
    for name in ("rules.json", "layout.json"):
        p = d / name
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def restore_bak_real_if_needed() -> list[str]:
    """On startup: if *.bak-real exists, restore canonical before serving."""
    restored: list[str] = []
    for base in BASES:
        d = SCRATCH / base
        if not d.exists():
            continue
        rb = d / "rules.json.bak-real"
        real_rules = PKG / "rules" / base / "rules.json"
        if rb.exists() and real_rules.exists():
            shutil.copy2(rb, real_rules)
            rb.unlink(missing_ok=True)
            restored.append(str(real_rules))
        lb = d / "layout.json.bak-real"
        if lb.exists() and LAYOUT_SRC.exists():
            shutil.copy2(lb, LAYOUT_SRC)
            lb.unlink(missing_ok=True)
            restored.append(str(LAYOUT_SRC))
    return restored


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

                roman, wrap, sem = parse_sample_token(tok)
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


def build_slice(base: str, samples: list[str], rules: dict, layout: dict) -> dict:
    """Write scratch rules, compile a slice TTF, return timing + paths."""
    global _BUILDING
    t0 = time.perf_counter()
    d = ensure_scratch(base)
    (d / "rules.json").write_text(
        json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (d / "layout.json").write_text(
        json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    real_rules = PKG / "rules" / base / "rules.json"
    backup = d / "rules.json.bak-real"
    shutil.copy2(real_rules, backup)
    shutil.copy2(d / "rules.json", real_rules)

    real_layout = LAYOUT_SRC
    layout_backup = d / "layout.json.bak-real"
    if real_layout.exists():
        shutil.copy2(real_layout, layout_backup)
        shutil.copy2(d / "layout.json", real_layout)

    out = d / "Lab.ttf"
    try:
        _BUILDING = True
        man = build_slice_manifest(samples, base=base)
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
        shutil.copy2(backup, real_rules)
        backup.unlink(missing_ok=True)
        if layout_backup.exists():
            shutil.copy2(layout_backup, real_layout)
            layout_backup.unlink(missing_ok=True)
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


def apply_preview(base: str) -> dict:
    """Diff scratch vs load baseline without writing."""
    d = ensure_scratch(base)
    scratch_rules = load_json(d / "rules.json")
    scratch_layout = load_json(d / "layout.json")
    base_doc = load_json(baseline_path(base))
    baseline_rules = base_doc.get("rules") or {}
    baseline_layout = base_doc.get("layout") or {}
    canon_rules = load_json(rules_path(base, scratch=False))
    canon_layout = load_json(layout_path(scratch=False))
    _nr, _nl, diff = merge_geometry(
        canon_rules,
        canon_layout,
        scratch_rules,
        scratch_layout,
        baseline_rules,
        baseline_layout,
    )
    return {"ok": True, "diff": diff, "etag": scratch_etag(base)}


def apply_to_repo(base: str, *, force: bool = False) -> dict:
    """Merge-by-key Apply under the global lock."""
    d = ensure_scratch(base)
    # Wait for in-flight build
    for _ in range(600):
        if not _BUILDING:
            break
        time.sleep(0.1)
    scratch_rules = load_json(d / "rules.json")
    scratch_layout = load_json(d / "layout.json")
    base_doc = load_json(baseline_path(base))
    baseline_rules = base_doc.get("rules") or {}
    baseline_layout = base_doc.get("layout") or {}
    canon_rules = load_json(rules_path(base, scratch=False))
    canon_layout = load_json(layout_path(scratch=False))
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
    rules_path(base, scratch=False).write_text(
        json.dumps(new_rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    LAYOUT_SRC.write_text(
        json.dumps(new_layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # Rebase baseline + scratch to new canonical
    d.mkdir(parents=True, exist_ok=True)
    (d / "rules.json").write_text(
        json.dumps(new_rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (d / "layout.json").write_text(
        json.dumps(new_layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_baseline(base)
    return {
        "ok": True,
        "diff": diff,
        "applied": [str(rules_path(base, scratch=False)), str(LAYOUT_SRC)],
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
    rules_path(base, scratch=True).write_text(
        json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    layout_path(scratch=True, base=base).write_text(
        json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"ok": True, "etag": scratch_etag(base)}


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
            return self._json(
                200,
                {
                    "bases": BASES,
                    "base": base,
                    "rules": load_json(rules_path(base, scratch=True)),
                    "layout": load_json(layout_path(scratch=True, base=base)),
                    "baseline": load_json(baseline_path(base)),
                    "samples": DEFAULT_SAMPLES,
                    "host_letter_source": host,
                    "has_lab_ttf": (SCRATCH / base / "Lab.ttf").exists(),
                    "etag": scratch_etag(base),
                },
            )

        if u.path == "/api/inventory":
            try:
                return self._json(200, lab_inventory())
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})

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
            ensure_scratch(base)
            rules = load_json(rules_path(base, scratch=True))
            layout = load_json(layout_path(scratch=True, base=base))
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

        if u.path == "/api/rules":
            base = data.get("base") or "source-han-sans-regular"
            rules = data.get("rules")
            if not isinstance(rules, dict):
                return self._json(400, {"error": "rules object required"})
            layout = data.get("layout") if isinstance(data.get("layout"), dict) else load_json(
                layout_path(scratch=True, base=base)
            )
            etag = data.get("etag") or self.headers.get("If-Match")
            with _LOCK:
                result = save_scratch(base, rules, layout, etag=etag)
            return self._json(200 if result.get("ok") else 409, result)

        if u.path == "/api/set":
            """Set one geometry key in scratch (autosave helper)."""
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
                rules = load_json(rules_path(base, scratch=True))
                layout = load_json(layout_path(scratch=True, base=base))
                set_key(rules, layout, key, box)
                result = save_scratch(base, rules, layout, etag=None)
            return self._json(200, result)

        if u.path == "/api/delete":
            base = data.get("base") or "source-han-sans-regular"
            key = data.get("key")
            if not key:
                return self._json(400, {"error": "key required"})
            with _LOCK:
                rules = load_json(rules_path(base, scratch=True))
                layout = load_json(layout_path(scratch=True, base=base))
                delete_key(rules, layout, key)
                result = save_scratch(base, rules, layout, etag=data.get("etag"))
            code = 200 if result.get("ok") else 409
            return self._json(code, result)

        if u.path == "/api/build":
            base = data.get("base") or "source-han-sans-regular"
            samples = data.get("samples") or DEFAULT_SAMPLES
            if isinstance(samples, str):
                samples = [ln for ln in samples.splitlines() if ln.strip()]
            ensure_scratch(base)
            rules = data.get("rules") or load_json(rules_path(base, scratch=True))
            layout = data.get("layout") or load_json(layout_path(scratch=True, base=base))
            with _LOCK:
                try:
                    result = build_slice(base, samples, rules, layout)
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
