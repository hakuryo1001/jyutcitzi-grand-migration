#!/usr/bin/env python3
"""Compare goetsu-siauzy private-use seats with the four Johab faces.

Scans cmaps, prints a collision report, and serves a side-by-side viewer.
Goetsu lives outside the repo; pass ``--goetsu`` when it is not in a known path.

  PYTHONPATH=font python font/tools/pua_collision.py
  PYTHONPATH=font python font/tools/pua_collision.py --no-serve
"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from build.sources import babelstone_path

VIEW_DIR = Path(__file__).resolve().parent / "collision_viewer"

# U+F021–U+F545 is the whole of goetsu-siauzy's private use in the scanned face.
GOETSU_BAND_START = 0xF021
GOETSU_BAND_END = 0xF545
# Old jyutcitzi documents. The live map leaves this span empty.
LEGACY_SPUA_A_START = 0xF0000
LEGACY_SPUA_A_END = 0xF732A

FACES = (
    ("sans", "Johab Sans", "Sans", PKG / "dist/source-han-sans-regular/JyutcitziJohabSans-Regular.ttf"),
    ("serif", "Johab Serif", "Serif", PKG / "dist/source-han-serif-regular/JyutcitziJohabSerif-Regular.ttf"),
    ("pmingliu", "Johab PMingLiU", "PMingLiU", PKG / "dist/pmingliu/JyutcitziJohabPmingliu-Regular.ttf"),
    ("babelstone", "Johab BabelStone", "BabelStone", PKG / "dist/babelstone-han/JyutcitziJohabBabelstone-Regular.ttf"),
)

GOETSU_CANDIDATES = (
    Path("/Users/bon/Documents/goetsuese/goetsu-siauzy-mapping/goetsu-siauzy.ttf"),
    Path("/Users/bon/Documents/goetsuese/goetsu-siauzy-jyutcitzi-differentiator/fonts/goetsu-siauzy.ttf"),
    Path("/Users/bon/Documents/goetsuese/goetsu-siauzy-reference/goetsu-siauzy.ttf"),
    Path("/Users/bon/Documents/fonts/goetsu-siauzy.ttf"),
    Path("/Users/bon/Documents/latex-books/fonts/goetsu-siauzy.ttf"),
)


def bucket(cp: int) -> str:
    """Range name for a private-use codepoint. Matches the viewer."""
    if 0xE000 <= cp <= 0xEFFF:
        return "bmp_e000_efff"
    if 0xF000 <= cp <= 0xF020:
        return "bmp_f000_f020"
    if GOETSU_BAND_START <= cp <= GOETSU_BAND_END:
        return "goetsu_band"
    if 0xF546 <= cp <= 0xF8FF:
        return "bmp_f546_f8ff"
    if LEGACY_SPUA_A_START <= cp <= LEGACY_SPUA_A_END:
        return "legacy_spua_a"
    if 0xF732B <= cp <= 0xFFFFD:
        return "spua_a_mirrors"
    if 0x100000 <= cp <= 0x10A6DF:
        return "spua_b_extb"
    if 0x10B000 <= cp <= 0x10DFFF:
        return "seats"
    if 0x10E000 <= cp <= 0x10EFFF:
        return "spill"
    if 0x10F000 <= cp <= 0x10F0FF:
        return "letters"
    if 0x10F100 <= cp <= 0x10F1FF:
        return "controls"
    if 0x10F200 <= cp <= 0x10F3FF:
        return "specials"
    if 0x100000 <= cp <= 0x10FFFD:
        return "spua_b_other"
    return "other_pua"


def is_pua(cp: int) -> bool:
    return (
        0xE000 <= cp <= 0xF8FF
        or 0xF0000 <= cp <= 0xFFFFD
        or 0x100000 <= cp <= 0x10FFFD
    )


def is_bmp_pua(cp: int) -> bool:
    return 0xE000 <= cp <= 0xF8FF


def blocks(codepoints: set[int] | list[int]) -> list[list[int]]:
    """Inclusive [start, end] runs. The viewer expands these into a set."""
    ordered = sorted(codepoints)
    if not ordered:
        return []
    runs: list[list[int]] = []
    start = prev = ordered[0]
    for cp in ordered[1:]:
        if cp == prev + 1:
            prev = cp
            continue
        runs.append([start, prev])
        start = prev = cp
    runs.append([start, prev])
    return runs


def bucket_counts(codepoints: set[int]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for cp in codepoints:
        name = bucket(cp)
        counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items()))


def region_blocks(codepoints: set[int], *names: str) -> list[list[int]]:
    return blocks({cp for cp in codepoints if bucket(cp) in names})


def summarise(pua: set[int], goetsu: set[int]) -> dict[str, int]:
    overlap = pua & goetsu
    return {
        "pua": len(pua),
        "overlap": len(overlap),
        "bmp_pua": sum(1 for cp in pua if is_bmp_pua(cp)),
        "legacy_spua_a": sum(
            1 for cp in pua if LEGACY_SPUA_A_START <= cp <= LEGACY_SPUA_A_END
        ),
        "band": sum(1 for cp in pua if GOETSU_BAND_START <= cp <= GOETSU_BAND_END),
    }


def find_goetsu(explicit: Path | None = None) -> Path | None:
    if explicit is not None:
        path = explicit.expanduser()
        return path if path.is_file() else None
    for path in GOETSU_CANDIDATES:
        if path.is_file():
            return path
    return None


def unicode_codepoints(path: Path) -> set[int]:
    """Every codepoint in a Unicode cmap subtable, private-use or not."""
    from fontTools.ttLib import TTFont

    font = TTFont(str(path), lazy=True)
    try:
        found: set[int] = set()
        for table in font["cmap"].tables:
            if table.format == 14:
                continue
            is_unicode = table.platformID == 0 or (
                table.platformID == 3 and table.platEncID in (1, 10)
            )
            if not is_unicode:
                continue
            found.update(int(cp) for cp in (table.cmap or {}))
        return found
    finally:
        font.close()


def pua_codepoints(path: Path) -> set[int]:
    return {cp for cp in unicode_codepoints(path) if is_pua(cp)}


def _source(
    *,
    sid: str,
    label: str,
    short: str,
    kind: str,
    path: Path | None,
    pua: set[int] | None,
    goetsu: set[int],
    note: str = "",
) -> dict:
    present = path is not None and pua is not None
    seats = pua or set()
    stats = summarise(seats, goetsu) if present else {
        "pua": 0,
        "overlap": 0,
        "bmp_pua": 0,
        "legacy_spua_a": 0,
        "band": 0,
    }
    return {
        "id": sid,
        "label": label,
        "short": short,
        "kind": kind,
        "present": present,
        "file": path.name if path is not None else "",
        "note": note,
        "pua": stats["pua"],
        "overlap": stats["overlap"],
        "bmp_pua": stats["bmp_pua"],
        "legacy_spua_a": stats["legacy_spua_a"],
        "band": stats["band"],
        "buckets": bucket_counts(seats) if present else {},
        "blocks": blocks(seats) if present else [],
        "letters": region_blocks(seats, "letters") if present else [],
        "seats": region_blocks(seats, "seats") if present else [],
        "mirrors": region_blocks(
            seats, "spua_a_mirrors", "spua_b_extb", "spill"
        ) if present else [],
    }


def build_payload(
    goetsu_path: Path | None,
    face_paths: list[tuple[str, str, str, Path]],
    host_path: Path | None,
) -> tuple[dict, dict[str, Path]]:
    """Viewer JSON plus the font files the server is allowed to send."""
    goetsu_pua: set[int] = set()
    fonts: dict[str, Path] = {}
    if goetsu_path is not None and goetsu_path.is_file():
        goetsu_pua = pua_codepoints(goetsu_path)
        fonts["goetsu"] = goetsu_path
    goetsu = _source(
        sid="goetsu",
        label="Goetsu-siauzy",
        short="Goetsu",
        kind="goetsu",
        path=goetsu_path if goetsu_path is not None and goetsu_path.is_file() else None,
        pua=goetsu_pua if goetsu_path is not None and goetsu_path.is_file() else None,
        goetsu=goetsu_pua,
    )

    faces = []
    for sid, label, short, path in face_paths:
        if path.is_file():
            pua = pua_codepoints(path)
            fonts[sid] = path
            faces.append(_source(
                sid=sid, label=label, short=short, kind="johab",
                path=path, pua=pua, goetsu=goetsu_pua,
            ))
        else:
            faces.append(_source(
                sid=sid, label=label, short=short, kind="johab",
                path=None, pua=None, goetsu=goetsu_pua,
                note=f"missing {path}",
            ))

    host_pua: set[int] | None = None
    host_file: Path | None = None
    if host_path is not None and host_path.is_file():
        host_pua = pua_codepoints(host_path)
        host_file = host_path
        fonts["babelstone-han"] = host_path
    host = _source(
        sid="babelstone-han",
        label="BabelStone Han donor",
        short="Han donor",
        kind="donor",
        path=host_file,
        pua=host_pua,
        goetsu=goetsu_pua,
        note="The installed host. The Johab BabelStone face does not copy this cmap.",
    )

    payload = {
        "band": {"start": GOETSU_BAND_START, "end": GOETSU_BAND_END},
        "legacy": {"start": LEGACY_SPUA_A_START, "end": LEGACY_SPUA_A_END},
        "goetsu": goetsu,
        "faces": faces,
        "host": host,
    }
    return payload, fonts


def report(payload: dict) -> str:
    goetsu = payload["goetsu"]
    lines = [
        "PUA collision",
        f"  Goetsu-siauzy: {goetsu['file'] or 'not found'}",
        f"    private-use seats {goetsu['pua']}, in U+F021–U+F545: {goetsu['band']}",
    ]
    for face in payload["faces"]:
        if not face["present"]:
            lines.append(f"  {face['label']}: missing ({face['note']})")
            continue
        lines.append(
            f"  {face['label']}: overlap {face['overlap']}"
            f"  BMP PUA {face['bmp_pua']}"
            f"  legacy SPUA-A {face['legacy_spua_a']}"
        )
        buckets = ", ".join(f"{name} {count}" for name, count in face["buckets"].items())
        lines.append(f"    {buckets}")
    host = payload["host"]
    if host["present"]:
        lines.append(
            f"  {host['label']}: overlap {host['overlap']} of {goetsu['pua']}"
            f"  (band {host['band']}, BMP PUA {host['bmp_pua']})"
        )
        lines.append(f"    {host['note']}")
    else:
        lines.append("  BabelStone Han donor: not installed")
    collisions = sum(face["overlap"] for face in payload["faces"])
    lines.append(
        "  Johab faces share private-use seats with goetsu: "
        + ("yes" if collisions else "no")
    )
    return "\n".join(lines)


def _content_type(path: Path) -> str:
    if path.suffix == ".css":
        return "text/css; charset=utf-8"
    if path.suffix == ".js":
        return "text/javascript; charset=utf-8"
    if path.suffix == ".html":
        return "text/html; charset=utf-8"
    return "application/octet-stream"


def serve(payload: dict, fonts: dict[str, Path], host: str, port: int, open_browser: bool) -> None:
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    pages = {
        "/": VIEW_DIR / "index.html",
        "/index.html": VIEW_DIR / "index.html",
        "/app.js": VIEW_DIR / "app.js",
        "/style.css": VIEW_DIR / "style.css",
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            path = unquote(urlparse(self.path).path)
            if path == "/data.json":
                self._bytes(body, "application/json; charset=utf-8")
                return
            page = pages.get(path)
            if page is not None and page.is_file():
                self._file(page, _content_type(page))
                return
            if path.startswith("/font/"):
                key = path.removeprefix("/font/")
                font = fonts.get(key)
                if font is None or not font.is_file():
                    self.send_error(404)
                    return
                self._font(font)
                return
            self.send_error(404)

        def _bytes(self, data: bytes, content_type: str, extra: list[tuple[str, str]] | None = None) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            for key, value in extra or []:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def _file(self, path: Path, content_type: str) -> None:
            self._bytes(path.read_bytes(), content_type)

        def _font(self, path: Path) -> None:
            size = path.stat().st_size
            start, end = 0, size - 1
            range_header = self.headers.get("Range")
            partial = False
            if range_header and range_header.startswith("bytes="):
                spec = range_header.split("=", 1)[1].split(",", 1)[0].strip()
                start_s, _, end_s = spec.partition("-")
                if start_s == "" and end_s:
                    length = int(end_s)
                    start = max(0, size - length)
                else:
                    start = int(start_s or "0")
                    end = int(end_s) if end_s else size - 1
                end = min(end, size - 1)
                if start > end or start < 0:
                    self.send_error(416)
                    return
                partial = True
            length = end - start + 1
            with path.open("rb") as fh:
                fh.seek(start)
                data = fh.read(length)
            code = 206 if partial else 200
            self.send_response(code)
            self.send_header("Content-Type", "font/ttf")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data)))
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt: str, *args) -> None:
            sys.stderr.write("  " + (fmt % args) + "\n")

    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print(f"\nViewer {url}")
    print("Stop with Ctrl-C.")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--goetsu", type=Path, default=None, help="goetsu-siauzy.ttf")
    parser.add_argument("--host-babelstone", type=Path, default=None)
    parser.add_argument("--no-serve", action="store_true", help="print the report and exit")
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8767)
    args = parser.parse_args(argv)

    goetsu = find_goetsu(args.goetsu)
    if args.goetsu is not None and goetsu is None:
        print(f"Goetsu font not found: {args.goetsu}", file=sys.stderr)
        return 1
    host = args.host_babelstone.expanduser() if args.host_babelstone else babelstone_path()
    if host is not None and not host.is_file():
        host = None

    payload, fonts = build_payload(goetsu, list(FACES), host)
    print(report(payload))
    if goetsu is None:
        print("Pass --goetsu /path/to/goetsu-siauzy.ttf to include that face.", file=sys.stderr)
    if args.no_serve:
        return 0
    missing = [name for name in ("index.html", "app.js", "style.css") if not (VIEW_DIR / name).is_file()]
    if missing:
        print(f"Viewer files missing: {', '.join(missing)}", file=sys.stderr)
        return 1
    serve(payload, fonts, args.bind, args.port, open_browser=not args.no_open)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
