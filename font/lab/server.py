#!/usr/bin/env python3
"""Lab server: compose + render through the shipping backend; browser displays/edits."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))

from jczspec import parse_syllable  # noqa: E402
from lab.compose.tree import compose, tree_to_dict  # noqa: E402
from lab.backends.affine import render_affine  # noqa: E402
from lab.backends.offset import render_offset  # noqa: E402
from lab.backends.kage import render_kage  # noqa: E402
from lab.backends.b1k import render_b1k  # noqa: E402

UI = PKG / "lab" / "ui"
RULES = PKG / "rules" / "source-han-sans-regular" / "rules.json"

BACKENDS = {
    "B0": lambda t, **kw: render_affine(t, weight=0.0, **kw),
    "B1": lambda t, **kw: render_offset(t, k=1.0, **kw),
    "B2": lambda t, **kw: render_kage(t, **kw),
    "B1K": lambda t, **kw: render_b1k(t, k=1.0, **kw),
}


def load_rules() -> dict:
    if RULES.exists():
        return json.loads(RULES.read_text(encoding="utf-8"))
    return {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(fmt % args)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            html = (UI / "index.html").read_bytes()
            return self._send(200, html, "text/html; charset=utf-8")
        if u.path == "/api/compose":
            qs = parse_qs(u.query)
            syl = qs.get("q", ["baa"])[0]
            backend = qs.get("backend", ["B0"])[0]
            wrap = qs.get("wrap", [None])[0]
            sem = qs.get("sem", [None])[0]
            parses = parse_syllable(syl)
            if not parses:
                return self._send(400, b'{"error":"no parse"}', "application/json")
            tree = compose(parses[0], load_rules(), wrap=wrap, semanophore=sem)
            svg = BACKENDS.get(backend, BACKENDS["B0"])(tree, size=200)
            payload = {"tree": tree_to_dict(tree), "svg": svg, "ids": None, "backend": backend}
            from jczspec import to_ids
            payload["ids"] = to_ids(parses[0])
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            return self._send(200, body, "application/json; charset=utf-8")
        if u.path == "/api/rules":
            return self._send(200, json.dumps(load_rules()).encode(), "application/json")
        self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        if u.path == "/api/rules":
            data = json.loads(raw.decode("utf-8"))
            RULES.parent.mkdir(parents=True, exist_ok=True)
            RULES.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return self._send(200, b'{"ok":true}', "application/json")
        self._send(404, b"not found", "text/plain")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    httpd = HTTPServer(("127.0.0.1", port), Handler)
    print(f"lab server http://127.0.0.1:{port}/")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
