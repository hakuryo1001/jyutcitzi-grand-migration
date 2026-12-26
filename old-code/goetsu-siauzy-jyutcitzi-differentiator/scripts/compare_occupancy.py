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
from goetsu_jcz_detect.paths import data_dir
from goetsu_jcz_detect.ranges import GOETSU_BAND, hex_cp


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def overlap_html(goetsu: dict, jcz: dict, comparison: dict, out_path: Path) -> None:
    goetsu_ink = set(goetsu["ink_codepoints"])
    jcz_ink = set(jcz["ink_codepoints"])
    goetsu_font = goetsu["meta"]["font"]
    jcz_font = jcz["meta"]["font"]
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
        ch = chr(cp)
        rows.append(
            f'<tr class="{status}"><td>{hex_cp(cp)}</td>'
            f'<td class="g">{ch if g else ""}</td>'
            f'<td class="j">{ch if j else ""}</td>'
            f"<td>{status}</td></tr>"
        )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Goetsuese vs Jyutcitzi PUA overlap U+F021–U+F545</title>
<style>
  @font-face {{ font-family: Goetsu Siauzy; src: url("{goetsu_font}"); }}
  @font-face {{ font-family: Jyutcitzi; src: url("{jcz_font}"); }}
  body {{ font-family: sans-serif; margin: 1.5rem; }}
  td.g {{ font-family: Goetsu Siauzy, serif; font-size: 28px; }}
  td.j {{ font-family: Jyutcitzi, serif; font-size: 28px; }}
  tr.both {{ background: #eee; }}
  tr.goetsu {{ background: #e8f4e8; }}
  tr.jcz {{ background: #e8eef8; }}
  tr.empty {{ color: #999; }}
  table {{ border-collapse: collapse; }}
  td, th {{ border: 1px solid #ccc; padding: 4px 8px; }}
</style>
</head>
<body>
<h1>U+F021–U+F545 occupancy</h1>
<p>green = Goetsuese only, blue = Jyutcitzi only, grey = both ink, pale = empty in both.</p>
<p>goetsu_only={comparison["meta"]["goetsuese_band"]["goetsu_only"]}
jcz_only={comparison["meta"]["goetsuese_band"]["jcz_only"]}
both={comparison["meta"]["goetsuese_band"]["both_ink"]}</p>
<table>
<thead><tr><th>cp</th><th>Goetsu Siauzy</th><th>Jyutcitzi</th><th>status</th></tr></thead>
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

    goetsu = load_json(out_dir / "occupancy-goetsu-siauzy.json")
    jcz = load_json(out_dir / "occupancy-jyutcitzi.json")
    comparison = compare_occupancy(goetsu, jcz)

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
    overlap_html(goetsu, jcz, comparison, html_path)
    print(f"Wrote {html_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
