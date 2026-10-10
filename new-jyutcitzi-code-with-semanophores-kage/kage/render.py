"""Call vendored @kurgm/kage-engine via Node."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
VENDOR = PKG / "vendor"
RENDER_JS = VENDOR / "render-glyph.cjs"
NODE = "node"


def render_glyph(buhin: dict[str, str], name: str) -> str:
    """Return SVG string for glyph `name` given a buhin map."""
    if name not in buhin:
        raise KeyError(name)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(buhin, f, ensure_ascii=False)
        tmp = Path(f.name)
    try:
        proc = subprocess.run(
            [NODE, str(RENDER_JS), str(tmp), name],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(VENDOR),
        )
        return proc.stdout
    finally:
        tmp.unlink(missing_ok=True)


def render_to_svg_file(buhin: dict[str, str], name: str, dest: Path) -> Path:
    dest = Path(dest).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if name not in buhin:
        raise KeyError(name)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(buhin, f, ensure_ascii=False)
        tmp = Path(f.name)
    try:
        subprocess.run(
            [NODE, str(RENDER_JS), str(tmp), name, str(dest)],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(VENDOR),
        )
    finally:
        tmp.unlink(missing_ok=True)
    return dest


RENDER_BATCH_JS = VENDOR / "render-batch.cjs"


def render_batch(buhin: dict[str, str], jobs: list[dict[str, str]]) -> dict:
    """jobs: [{name, out}, …]. Returns Node summary dict."""
    if not jobs:
        return {"ok": 0, "errors": 0}
    # Resolve outs so Node's cwd=vendor does not relocate relative paths.
    jobs = [{"name": j["name"], "out": str(Path(j["out"]).resolve())} for j in jobs]
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(buhin, f, ensure_ascii=False)
        buhin_tmp = Path(f.name)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(jobs, f, ensure_ascii=False)
        jobs_tmp = Path(f.name)
    try:
        proc = subprocess.run(
            [NODE, str(RENDER_BATCH_JS), str(buhin_tmp), str(jobs_tmp)],
            capture_output=True,
            text=True,
            cwd=str(VENDOR),
        )
        if proc.stdout.strip():
            return json.loads(proc.stdout.splitlines()[-1])
        if proc.returncode:
            raise RuntimeError(proc.stderr or f"batch render exit {proc.returncode}")
        return {"ok": 0, "errors": 0}
    finally:
        buhin_tmp.unlink(missing_ok=True)
        jobs_tmp.unlink(missing_ok=True)
