#!/usr/bin/env python3
"""Lab server: edit rules → scratch slice build → @font-face shaped preview."""

from __future__ import annotations

import json
import shutil
import sys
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
from lab.compose.tree import compose, tree_to_dict  # noqa: E402
from lab.backends.affine import render_affine  # noqa: E402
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


def rules_path(base: str, *, scratch: bool) -> Path:
    if scratch:
        return SCRATCH / base / "rules.json"
    return PKG / "rules" / base / "rules.json"


def layout_path(*, scratch: bool, base: str = "source-han-sans-regular") -> Path:
    if scratch:
        return SCRATCH / base / "layout.json"
    return LAYOUT_SRC


def ensure_scratch(base: str) -> Path:
    d = SCRATCH / base
    d.mkdir(parents=True, exist_ok=True)
    rp = d / "rules.json"
    if not rp.exists():
        shutil.copy2(PKG / "rules" / base / "rules.json", rp)
    lp = d / "layout.json"
    if not lp.exists() and LAYOUT_SRC.exists():
        shutil.copy2(LAYOUT_SRC, lp)
    return d


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def encode_samples(samples: list[str]) -> list[dict]:
    """Turn sample tokens into johab text for @font-face preview."""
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
    t0 = time.perf_counter()
    d = ensure_scratch(base)
    (d / "rules.json").write_text(
        json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (d / "layout.json").write_text(
        json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Point gen_variants / tone_fit at scratch rules by temporarily swapping?
    # Instead: write rules into the real rules path's sibling via base_id path —
    # compile_real loads font/rules/<base>/rules.json. For lab we monkey-patch
    # by copying scratch → a lab base id, OR by writing into rules after backup.
    # Plan: compile with base_id=base but override rules file in scratch by
    # copying scratch rules over the real path temporarily.
    real_rules = PKG / "rules" / base / "rules.json"
    backup = d / "rules.json.bak-real"
    shutil.copy2(real_rules, backup)
    shutil.copy2(d / "rules.json", real_rules)

    real_layout = LAYOUT_SRC
    layout_backup = d / "layout.json.bak-real"
    if real_layout.exists():
        shutil.copy2(real_layout, layout_backup)
        shutil.copy2(d / "layout.json", real_layout)

    try:
        man = build_slice_manifest(samples, base=base)
        man_path = d / "manifest.json"
        man_path.write_text(
            json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        from build.compile_real import compile_real, ps_name

        cfg = man["bases"][base]
        src = REPO / cfg["letter_source"]
        chars = REPO / cfg["chars_dir"] if cfg.get("chars_dir") else None
        special = REPO / cfg["special_dir"] if cfg.get("special_dir") else None
        fb = REPO / cfg["fallback_font"] if cfg.get("fallback_font") else None
        family = f"Jyutcitzi Lab {base}"
        out = d / "Lab.ttf"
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
        if layout_backup.exists():
            shutil.copy2(layout_backup, real_layout)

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
    }


def apply_to_repo(base: str) -> dict:
    d = ensure_scratch(base)
    shutil.copy2(d / "rules.json", PKG / "rules" / base / "rules.json")
    if (d / "layout.json").exists():
        shutil.copy2(d / "layout.json", LAYOUT_SRC)
    return {"ok": True, "applied": [str(PKG / "rules" / base / "rules.json"), str(LAYOUT_SRC)]}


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

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            html = (UI / "index.html").read_bytes()
            return self._send(200, html, "text/html; charset=utf-8")
        if u.path.startswith("/lab/scratch/") and u.path.endswith(".ttf"):
            # /lab/scratch/<base>/Lab.ttf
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
                    "samples": DEFAULT_SAMPLES,
                    "host_letter_source": host,
                    "has_lab_ttf": (SCRATCH / base / "Lab.ttf").exists(),
                },
            )
        if u.path == "/api/compose":
            qs = parse_qs(u.query)
            syl = qs.get("q", ["baa"])[0]
            wrap = qs.get("wrap", [None])[0]
            sem = qs.get("sem", [None])[0]
            base = qs.get("base", ["source-han-sans-regular"])[0]
            parses = parse_syllable(syl)
            if not parses:
                return self._json(400, {"error": "no parse"})
            rules = load_json(rules_path(base, scratch=True))
            tree = compose(parses[0], rules, wrap=wrap, semanophore=sem)
            svg = render_affine(tree, size=200)
            from jczspec import to_ids

            return self._json(
                200,
                {
                    "tree": tree_to_dict(tree),
                    "svg": svg,
                    "ids": to_ids(parses[0]),
                    "johab": to_johab(parses[0]),
                },
            )
        self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return self._json(400, {"error": "bad json"})

        if u.path == "/api/rules":
            base = data.get("base") or "source-han-sans-regular"
            ensure_scratch(base)
            rules = data.get("rules")
            if not isinstance(rules, dict):
                return self._json(400, {"error": "rules object required"})
            rules_path(base, scratch=True).write_text(
                json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            if "layout" in data and isinstance(data["layout"], dict):
                layout_path(scratch=True, base=base).write_text(
                    json.dumps(data["layout"], ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            return self._json(200, {"ok": True})

        if u.path == "/api/build":
            base = data.get("base") or "source-han-sans-regular"
            samples = data.get("samples") or DEFAULT_SAMPLES
            if isinstance(samples, str):
                samples = [ln for ln in samples.splitlines() if ln.strip()]
            ensure_scratch(base)
            rules = data.get("rules") or load_json(rules_path(base, scratch=True))
            layout = data.get("layout") or load_json(layout_path(scratch=True, base=base))
            try:
                result = build_slice(base, samples, rules, layout)
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})
            return self._json(200, result)

        if u.path == "/api/apply":
            base = data.get("base") or "source-han-sans-regular"
            try:
                return self._json(200, apply_to_repo(base))
            except Exception as e:
                return self._json(500, {"ok": False, "error": str(e)})

        self._send(404, b"not found", "text/plain")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    SCRATCH.mkdir(parents=True, exist_ok=True)
    httpd = HTTPServer(("127.0.0.1", port), Handler)
    print(f"lab server http://127.0.0.1:{port}/")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
