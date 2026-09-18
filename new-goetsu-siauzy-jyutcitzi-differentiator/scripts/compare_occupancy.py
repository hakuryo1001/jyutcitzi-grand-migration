#!/usr/bin/env python3
"""Compare font occupancy dumps and freeze occupancy_sets.json for the detector."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from goetsu_jcz_detect.occupancy import compare_occupancy, comparison_report, frozen_occupancy_sets
from goetsu_jcz_detect.paths import data_dir, maps_dir
from goetsu_jcz_detect.ranges import GOETSU_BAND, hex_cp, is_goetsuese_grid_hole


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _old_to_new_map() -> dict[int, int]:
    """Best-effort old_cp → new_cp (first wins for collisions)."""
    mapping: dict[int, int] = {}
    tsv = maps_dir() / "old-to-new.tsv"
    if not tsv.is_file():
        return mapping
    for line in tsv.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        old_cp = int(parts[0], 16)
        new_cp = int(parts[1], 16)
        mapping.setdefault(old_cp, new_cp)
    return mapping


def overlap_html(
    goetsu: dict,
    jcz: dict,
    comparison: dict,
    out_path: Path,
    *,
    jcz_new_font: str | None = None,
) -> None:
    goetsu_ink = set(goetsu["ink_codepoints"])
    jcz_ink = set(jcz["ink_codepoints"])
    goetsu_font = goetsu["meta"]["font"]
    jcz_font = jcz["meta"]["font"]
    old_to_new = _old_to_new_map()
    new_face = ""
    if jcz_new_font:
        new_face = (
            f'@font-face {{ font-family: JyutcitziSPUAB; src: url("{jcz_new_font}"); }}'
        )
    rows = []
    for cp in GOETSU_BAND:
        g = cp in goetsu_ink
        j = cp in jcz_ink
        if not g and not j:
            status = "empty"
        elif g and j:
            status = "both"
        elif g:
            status = "goetsu"
        else:
            status = "jcz"
        hole = is_goetsuese_grid_hole(cp)
        ch = chr(cp)
        new_cp = old_to_new.get(cp)
        if new_cp is not None:
            new_cell = f'<td class="n">{chr(new_cp)}</td><td>{hex_cp(new_cp)}</td>'
        else:
            new_cell = '<td class="n"></td><td></td>'
        hole_mark = " hole" if hole else ""
        rows.append(
            f'<tr class="{status}{hole_mark}"><td>{hex_cp(cp)}</td>'
            f'<td class="g">{ch if g else ""}</td>'
            f'<td class="j">{ch if j else ""}</td>'
            f"{new_cell}"
            f"<td>{status}{' hole' if hole else ''}</td></tr>"
        )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Goetsuese / old JCZ / new JCZ overlap U+F021–U+F545</title>
<style>
  @font-face {{ font-family: Goetsusioji; src: url("{goetsu_font}"); }}
  @font-face {{ font-family: Jyutcitzi; src: url("{jcz_font}"); }}
  {new_face}
  body {{ font-family: sans-serif; margin: 1.5rem; }}
  td.g {{ font-family: Goetsusioji, serif; font-size: 28px; }}
  td.j {{ font-family: Jyutcitzi, serif; font-size: 28px; }}
  td.n {{ font-family: JyutcitziSPUAB, serif; font-size: 28px; }}
  tr.both {{ background: #eee; }}
  tr.goetsu {{ background: #e8f4e8; }}
  tr.jcz {{ background: #e8eef8; }}
  tr.empty {{ color: #999; }}
  tr.hole {{ outline: 1px dashed #6a7bb0; }}
  table {{ border-collapse: collapse; }}
  td, th {{ border: 1px solid #ccc; padding: 4px 8px; }}
</style>
</head>
<body>
<h1>U+F021–U+F545 occupancy (three-way)</h1>
<p>green = Goetsuese only, blue = old Jyutcitzi only, grey = both ink, pale = empty.
New column shows the mapped SPUA-B seat when present in old-to-new.tsv.</p>
<p>goetsu_only={comparison["meta"]["goetsuese_band"]["goetsu_only"]}
jcz_only={comparison["meta"]["goetsuese_band"]["jcz_only"]}
both={comparison["meta"]["goetsuese_band"]["both_ink"]}
jcz_new_ink={comparison["meta"].get("jcz_new_ink", "n/a")}
seat_move_ok={comparison["meta"].get("seat_move_ok", "n/a")}</p>
<table>
<thead><tr><th>old cp</th><th>Goetsusioji</th><th>Old JCZ</th>
<th>New JCZ</th><th>new cp</th><th>status</th></tr></thead>
<tbody>
{"".join(rows)}
</tbody>
</table>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=None)
    args = parser.parse_args()
    out_dir = args.data_dir or data_dir()

    goetsu = load_json(out_dir / "occupancy-goetsusioji.json")
    jcz = load_json(out_dir / "occupancy-jyutcitzi.json")
    jcz_new_path = out_dir / "occupancy-jyutcitzi-spuab.json"
    jcz_new = load_json(jcz_new_path) if jcz_new_path.is_file() else None
    comparison = compare_occupancy(goetsu, jcz, jcz_new)

    report_path = out_dir / "occupancy-comparison.json"
    dump_json(report_path, {"meta": comparison["meta"]})
    print(comparison_report(comparison))
    print(f"Wrote {report_path}")

    frozen = frozen_occupancy_sets(comparison)
    frozen_path = out_dir / "occupancy_sets.json"
    dump_json(frozen_path, frozen)
    packaged = ROOT / "src" / "goetsu_jcz_detect" / "data" / "occupancy_sets.json"
    packaged.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(frozen_path, packaged)
    print(f"Wrote {frozen_path}")
    print(f"Copied {packaged}")

    html_path = out_dir / "overlap-F021-F545.html"
    jcz_new_font = comparison["meta"].get("jcz_new_font")
    overlap_html(goetsu, jcz, comparison, html_path, jcz_new_font=jcz_new_font)
    print(f"Wrote {html_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
