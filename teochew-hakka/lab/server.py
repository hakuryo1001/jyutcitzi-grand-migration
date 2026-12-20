#!/usr/bin/env python3
"""Serve the Teochew and Hakka labs.

    PYTHONPATH=. python teochew-hakka/lab/server.py

Then open http://127.0.0.1:8770/
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

LAB = Path(__file__).resolve().parent
FOLDER = LAB.parent
REPO = FOLDER.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(FOLDER))

import spell  # noqa: E402

FONT = REPO / "font/dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf"
HOST = "127.0.0.1"
PORT = 8770

INDEX = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Teochew and Hakka</title>
<style>
  body { margin: 3rem auto; max-width: 36rem; font: 18px/1.5 system-ui, sans-serif; color: #1c1915; }
  a { color: #8a3b12; }
  p { color: #5c564c; }
</style>
</head>
<body>
  <h1>Teochew and Hakka</h1>
  <p><a href="/teochew">潮切字</a> — Peng’im, Chaozhou city.</p>
  <p><a href="/hakka">客切字</a> — Taiwan MOE 2024, Sixian.</p>
</body>
</html>
"""


def _enrich(cell: dict) -> dict:
    if not cell.get("keys"):
        return cell
    keys = cell["keys"]
    composed, linear = spell.spell_keys(keys, 1)
    composed2, linear2 = spell.spell_keys(keys, 2)
    return {
        **cell,
        "composed": composed,
        "linear": linear,
        "composed2": composed2,
        "linear2": linear2,
        "shape": spell.key_shape(keys, "final", 1),
        "shape2": spell.key_shape(keys, "final", 2),
    }


def page_data(lang: str) -> dict:
    meta = spell.META[lang]
    rows = []
    for row in spell.mapping_rows(lang):
        keys = (row.get("jcz_keys") or "").strip()
        kind = row.get("type") or ""
        letters = spell.inventory_letters(keys, kind) if keys else ""
        letters2 = spell.inventory_letters(keys, kind, 2) if keys else ""
        rows.append({
            "type": kind,
            "romanization": row.get("romanization") or "",
            "other": row.get("puj") or "",
            "ipa": row.get("ipa") or "",
            "jcz_ipa": row.get("jcz_ipa") or "",
            "jcz_ipa2": spell.jcz_ipa(keys, kind, 2) if keys else "",
            "keys": keys,
            "letters": letters,
            "letters2": letters2,
            "shape": spell.key_shape(keys, kind, 1) if keys else "",
            "shape2": spell.key_shape(keys, kind, 2) if keys else "",
            "vowel2": spell.has_vowel(keys) if keys and kind == "final" else False,
        })
    udhr = spell.load_json(f"udhr_{lang}.json")
    for article in udhr["articles"]:
        article["lines"] = [[_enrich(cell) for cell in line] for line in article["lines"]]
    phrases = spell.load_json(f"phrases_{lang}.json")
    for line in phrases["lines"]:
        line["cells"] = [_enrich(cell) for cell in line["cells"]]
    return {
        "lang": lang,
        "pages": [
            {"id": name, "title": spell.META[name]["title"], "href": f"/{name}"}
            for name in spell.LANGUAGES
        ],
        **meta,
        "rows": rows,
        "udhr": udhr,
        "phrases": phrases,
    }


def render(lang: str) -> str:
    payload = json.dumps(page_data(lang), ensure_ascii=False).replace("<", "\\u003c")
    page = (LAB / "page.html").read_text(encoding="utf-8")
    return page.replace("__PAYLOAD__", payload)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._bytes(200, "text/html; charset=utf-8", INDEX.encode())
        elif path in ("/teochew", "/hakka"):
            body = render(path[1:]).encode()
            self._bytes(200, "text/html; charset=utf-8", body)
        elif path == "/font/JyutcitziJohabSans-Regular.ttf":
            if not FONT.is_file():
                self.send_error(404, "Johab Sans is not built")
                return
            self._bytes(200, "font/ttf", FONT.read_bytes())
        else:
            self.send_error(404)

    def _bytes(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.address_string()} {fmt % args}")


def main() -> None:
    if not FONT.is_file():
        sys.exit(f"missing font: {FONT}")
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"http://{HOST}:{PORT}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
