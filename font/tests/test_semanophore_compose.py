#!/usr/bin/env python3
"""Combinatorial semanophore grammar, geometry, and isolation."""

from __future__ import annotations

import itertools
import json
import sys
import threading
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parent
sys.path.insert(0, str(PKG))
sys.path.insert(0, str(REPO))

from jczspec.semanophores import ALL_JSON  # noqa: E402
from lab import semanophore_compose as sc  # noqa: E402
from lab import server as lab_server  # noqa: E402

# Experimental s-right thick; not in all.json.
EXPERIMENTAL_LEAF = "\u43cd"  # 䏍


def leaf(char: str | None = None) -> dict:
    node: dict = {"kind": "leaf"}
    if char is not None:
        node["char"] = char
    return node


def split(axis: str, *kids: dict) -> dict:
    return {"kind": "split", "axis": axis, "children": list(kids)}


def enclose(op: str, outer: str | None, inner: dict) -> dict:
    return {"kind": "enclose", "op": op, "outer": leaf(outer), "inner": inner}


def h(*kids: dict) -> dict:
    return split("horizontal", *kids)


def v(*kids: dict) -> dict:
    return split("vertical", *kids)


def leaf_boxes(result: dict) -> list[tuple]:
    return [tuple(n["box"]) for n in result["nodes"] if n["kind"] == "leaf"]


def enumerate_split_shapes(max_leaves: int = 6) -> dict[int, int]:
    """Canonical Split/Leaf shapes with no Enclose. Leaves are indistinguishable."""

    def rooted(axis: str, n: int) -> int:
        if n < 2:
            return 0
        other = "vertical" if axis == "horizontal" else "horizontal"
        total = 0
        for arity in (2, 3):
            for parts in itertools.product(range(1, n), repeat=arity):
                if sum(parts) != n:
                    continue
                ways = 1
                for p in parts:
                    if p == 1:
                        continue
                    w = rooted(other, p)
                    if w == 0:
                        ways = 0
                        break
                    ways *= w
                total += ways
        return total

    counts = {1: 1}
    for n in range(2, max_leaves + 1):
        counts[n] = rooted("horizontal", n) + rooted("vertical", n)
    return counts


class TestSemanophoreCompose(unittest.TestCase):
    def test_thirds_stay_in_unit_square(self) -> None:
        cases = (("horizontal", "\u2ff2\u6728\u53e3\u706b"), ("vertical", "\u2ff3\u6728\u53e3\u706b"))
        for axis, ids in cases:
            r = sc.compose(split(axis, leaf("\u6728"), leaf("\u53e3"), leaf("\u706b")))
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["ids"], ids)
            boxes = leaf_boxes(r)
            self.assertEqual(len(boxes), 3)
            for x, y, w, h in boxes:
                self.assertGreaterEqual(x, 0.0)
                self.assertGreaterEqual(y, 0.0)
                self.assertLessEqual(x + w, 1.0 + 1e-12)
                self.assertLessEqual(y + h, 1.0 + 1e-12)
            if axis == "horizontal":
                for _x, _y, w, h in boxes:
                    self.assertAlmostEqual(w, 1.0 / 3.0)
                    self.assertAlmostEqual(h, 1.0)
            else:
                for _x, _y, w, h in boxes:
                    self.assertAlmostEqual(w, 1.0)
                    self.assertAlmostEqual(h, 1.0 / 3.0)

    def test_same_axis_nest_canonicalizes_to_thirds(self) -> None:
        raw = h(h(leaf("\u6728"), leaf("\u53e3")), leaf("\u706b"))
        r = sc.compose(raw)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff2\u6728\u53e3\u706b")
        self.assertEqual(r["tree"]["kind"], "split")
        self.assertEqual(len(r["tree"]["children"]), 3)
        boxes = leaf_boxes(r)
        self.assertAlmostEqual(boxes[0][0], 0.0)
        self.assertAlmostEqual(boxes[0][2], 1.0 / 3.0)
        self.assertAlmostEqual(boxes[1][0], 1.0 / 3.0)
        self.assertAlmostEqual(boxes[1][2], 1.0 / 3.0)
        self.assertAlmostEqual(boxes[2][0], 2.0 / 3.0)
        self.assertAlmostEqual(boxes[2][2], 1.0 / 3.0)
        self.assertNotAlmostEqual(boxes[0][2], 0.25)
        self.assertNotAlmostEqual(boxes[2][2], 0.5)

    def test_run_of_four_rejected(self) -> None:
        r = sc.compose(h(h(leaf("\u6728"), leaf("\u53e3")), h(leaf("\u706b"), leaf("\u65e5"))))
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "horizontal run is 4; max is 3")
        r2 = sc.compose(v(v(leaf("\u6728"), leaf("\u53e3")), v(leaf("\u706b"), leaf("\u65e5"))))
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["error"], "vertical run is 4; max is 3")

    def test_six_leaf_alternating_accepted(self) -> None:
        raw = v(
            h(leaf("\u6728"), leaf("\u53e3"), leaf("\u706b")),
            h(leaf("\u65e5"), leaf("\u6708"), leaf("\u5c71")),
        )
        r = sc.compose(raw)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["leaves"], 6)
        self.assertEqual(r["filled"], 6)
        self.assertTrue(r["complete"])
        self.assertEqual(r["ids"], "\u2ff1\u2ff2\u6728\u53e3\u706b\u2ff2\u65e5\u6708\u5c71")

    def test_shape_census_413(self) -> None:
        counts = enumerate_split_shapes(6)
        self.assertEqual(counts, {1: 1, 2: 2, 3: 6, 4: 20, 5: 76, 6: 308})
        self.assertEqual(sum(counts.values()), 413)

    def test_seventh_leaf_rejected(self) -> None:
        raw = h(
            v(
                h(leaf("\u6728"), leaf("\u53e3"), leaf("\u706b")),
                h(leaf("\u65e5"), leaf("\u6708"), leaf("\u5c71")),
            ),
            leaf("\u5dfe"),
        )
        r = sc.compose(raw)
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "7 leaves; max is 6")

    def test_phonetic_and_unclassified_rejected(self) -> None:
        r = sc.compose(leaf("\u4e4d"))
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "phonetic or unclassified leaf")
        r2 = sc.compose(leaf("\u4e2c"))
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["error"], "phonetic or unclassified leaf")

    def test_repeats_allowed(self) -> None:
        r = sc.compose(h(leaf("\u6728"), leaf("\u6728"), leaf("\u6728")))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff2\u6728\u6728\u6728")
        self.assertTrue(r["complete"])

    def test_cover_radical_as_split_leaf(self) -> None:
        r = sc.compose(h(leaf("\u5382"), leaf("\u6728")))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff0\u5382\u6728")

    def test_enclose_accepts_matching_outer(self) -> None:
        r = sc.compose(enclose("\u2ff5", "\u5182", leaf("\u6728")))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff5\u5182\u6728")
        self.assertEqual(r["leaves"], 2)
        self.assertTrue(r["complete"])

    def test_enclose_rejects_wrong_outer(self) -> None:
        r = sc.compose(enclose("\u2ff5", "\u6728", leaf("\u53e3")))
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "outer \u6728 is not s-cap")

    def test_surround_uses_medium_inset(self) -> None:
        r = sc.compose(enclose("\u2ff4", "\u56d7", leaf("\u6728")))
        self.assertTrue(r["ok"], r)
        inner = r["tree"]["inner"]["box"]
        expected = sc.inset_for("\u2ff4", None)
        self.assertEqual(tuple(inner), expected)
        self.assertEqual(expected, sc.inset_for("\u2ff4", "medium"))

    def test_thin_and_thick_insets_differ(self) -> None:
        thin = sc.inset_for("\u2ff5", "thin")
        thick = sc.inset_for("\u2ff5", "thick")
        self.assertNotEqual(thin, thick)
        r_thin = sc.compose(enclose("\u2ff5", "\u5182", leaf("\u6728")))
        r_thick = sc.compose(enclose("\u2ff5", "\u9580", leaf("\u6728")))
        self.assertTrue(r_thin["ok"] and r_thick["ok"])
        self.assertEqual(tuple(r_thin["tree"]["inner"]["box"]), thin)
        self.assertEqual(tuple(r_thick["tree"]["inner"]["box"]), thick)

    def test_enclose_leaves_count_toward_six(self) -> None:
        inner = h(leaf("\u6728"), leaf("\u53e3"), leaf("\u706b"))
        raw = enclose("\u2ff5", "\u5182", v(inner, h(leaf("\u65e5"), leaf("\u6708"), leaf("\u5c71"))))
        r = sc.compose(raw)
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "7 leaves; max is 6")
        raw6 = enclose("\u2ff5", "\u5182", v(inner, leaf("\u65e5")))
        r6 = sc.compose(raw6)
        self.assertTrue(r6["ok"], r6)
        self.assertEqual(r6["leaves"], 5)

    def test_enclose_is_one_unit_on_parent_axis(self) -> None:
        raw = h(
            h(leaf("\u6728"), leaf("\u53e3")),
            enclose("\u2ff5", "\u5182", leaf("\u706b")),
        )
        r = sc.compose(raw)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["tree"]["kind"], "split")
        self.assertEqual(r["tree"]["axis"], "horizontal")
        self.assertEqual(len(r["tree"]["children"]), 3)
        self.assertEqual(r["tree"]["children"][2]["kind"], "enclose")
        self.assertEqual(r["ids"], "\u2ff2\u6728\u53e3\u2ff5\u5182\u706b")

    def test_partial_ids(self) -> None:
        r = sc.compose(h(leaf("\u6728"), leaf()))
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["complete"])
        self.assertIn("?", r["ids"])
        self.assertEqual(r["filled"], 1)
        self.assertEqual(r["leaves"], 2)
        filled = sc.compose(leaf("\u6728"))
        self.assertTrue(filled["ok"])
        self.assertTrue(filled["complete"])
        self.assertEqual(filled["ids"], "\u6728")

    def test_depth_rejected_before_inventory(self) -> None:
        node: dict = leaf("\u6728")
        for _ in range(12):
            node = enclose("\u2ff5", "\u5182", node)
        r = sc.compose(node)
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "depth over 12")

    def test_node_cap_rejected(self) -> None:
        def bush(levels: int) -> dict:
            if levels == 0:
                return leaf("\u6728")
            return h(bush(levels - 1), bush(levels - 1), bush(levels - 1))

        r = sc.compose(bush(3))
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "more than 32 nodes")

    def test_experimental_leaf_rejected_by_default(self) -> None:
        r = sc.compose(leaf(EXPERIMENTAL_LEAF))
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "phonetic or unclassified leaf")

    def test_experimental_leaf_accepted_when_flag_on(self) -> None:
        r = sc.compose(leaf(EXPERIMENTAL_LEAF), include_experimental=True)
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["complete"])
        self.assertEqual(r["ids"], EXPERIMENTAL_LEAF)

    def test_shipping_leaf_still_composes_with_experimental(self) -> None:
        r = sc.compose(leaf("\u6728"), include_experimental=True)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u6728")

    def test_pair_allowed_lab_experimental_flag(self) -> None:
        self.assertFalse(sc.pair_allowed_lab(EXPERIMENTAL_LEAF, "s-right"))
        self.assertTrue(
            sc.pair_allowed_lab(
                EXPERIMENTAL_LEAF, "s-right", include_experimental=True
            )
        )
        self.assertTrue(sc.pair_allowed_lab("\u6728", "s-left"))
        self.assertTrue(
            sc.pair_allowed_lab("\u6728", "s-left", include_experimental=True)
        )
        self.assertEqual(
            sc.thickness_for_lab(
                EXPERIMENTAL_LEAF, "s-right", include_experimental=True
            ),
            "thick",
        )

    def test_compose_does_not_touch_files(self) -> None:
        scratch_base = "source-han-sans-regular"
        lab_server.ensure_scratch(scratch_base)
        designed = lab_server.designed_scratch_path(scratch_base)
        glyphs = lab_server.glyphs_scratch_path(scratch_base)
        watched = [designed, glyphs, ALL_JSON, sc.EXPERIMENTAL_JSON]
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        r = sc.compose(h(leaf("\u6728"), leaf("\u53e3"), leaf("\u706b")))
        self.assertTrue(r["ok"], r)
        sc.compose(h(h(leaf("\u6728"), leaf("\u53e3")), h(leaf("\u706b"), leaf("\u65e5"))))
        sc.compose(enclose("\u2ff5", "\u6728", leaf("\u53e3")))
        sc.compose(leaf(EXPERIMENTAL_LEAF), include_experimental=True)
        after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        self.assertEqual(before, after)
        self.assertNotIn("/api/semanophore-compose", lab_server.LAYOUT_ENDPOINTS)
        self.assertNotIn("/api/semanophore-compose", lab_server.GLYPH_ENDPOINTS)

    def test_http_compose_echoes_seq_and_is_readonly(self) -> None:
        scratch_base = "source-han-sans-regular"
        lab_server.ensure_scratch(scratch_base)
        watched = [
            lab_server.designed_scratch_path(scratch_base),
            lab_server.glyphs_scratch_path(scratch_base),
            ALL_JSON,
        ]
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        httpd = HTTPServer(("127.0.0.1", 0), lab_server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5)
            body = json.dumps(
                {
                    "seq": 9,
                    "tree": h(leaf("\u6728"), leaf("\u53e3"), leaf("\u706b")),
                },
                ensure_ascii=False,
            ).encode("utf-8")
            conn.request(
                "POST",
                "/api/semanophore-compose",
                body=body,
                headers={"Content-Type": "application/json"},
            )
            resp = conn.getresponse()
            payload = json.loads(resp.read().decode("utf-8"))
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(resp.status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["seq"], 9)
        self.assertTrue(payload["complete"])
        after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        self.assertEqual(before, after)

    def test_tokens_short_code_and_ids_char(self) -> None:
        for toks in (["LR", "\u6728", "\u53e3"], ["\u2ff0", "\u6728", "\u53e3"]):
            r = sc.compose_tokens(toks)
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["ids"], "\u2ff0\u6728\u53e3")
            self.assertTrue(r["complete"])
            self.assertEqual(r["hint"], "done")

    def test_tokens_partial_pads_empty(self) -> None:
        r = sc.compose_tokens(["LR", "\u6728"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff0\u6728?")
        self.assertFalse(r["complete"])
        self.assertEqual(r["hint"], "IDC or letter")

    def test_tokens_nested_same_axis_thirds(self) -> None:
        r = sc.compose_tokens(["LR", "LR", "\u6728", "\u53e3", "\u706b"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff2\u6728\u53e3\u706b")
        boxes = leaf_boxes(r)
        self.assertEqual(len(boxes), 3)
        for _x, _y, w, _h in boxes:
            self.assertAlmostEqual(w, 1.0 / 3.0)

    def test_tokens_six_leaf_compound(self) -> None:
        r = sc.compose_tokens(
            ["UD", "LL", "\u6728", "\u53e3", "\u706b", "LL", "\u65e5", "\u6708", "\u5c71"]
        )
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["leaves"], 6)
        self.assertTrue(r["complete"])
        self.assertEqual(r["ids"], "\u2ff1\u2ff2\u6728\u53e3\u706b\u2ff2\u65e5\u6708\u5c71")

    def test_tokens_extra_rejected(self) -> None:
        r = sc.compose_tokens(["LR", "\u6728", "\u53e3", "\u706b"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "extra tokens")

    def test_tokens_enclose_wrong_outer(self) -> None:
        r = sc.compose_tokens(["OD", "\u6728", "\u53e3"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "outer \u6728 is not s-cap")

    def test_tokens_enclose_pads_vacant_outer_before_idc(self) -> None:
        r = sc.compose_tokens(
            ["LD", "UD", "LR", "\u7cf9", "\u7259", "\u5098"]
        )
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ffa?\u2ff1\u2ff0\u7cf9\u7259\u5098")
        self.assertFalse(r["complete"])
        self.assertEqual(r["leaves"], 4)
        self.assertEqual(r["tree"]["kind"], "enclose")
        self.assertEqual(r["tree"]["outer"]["char"], None)
        self.assertEqual(r["hint"], "done")

    def test_tokens_enclose_operator_then_split_is_inner(self) -> None:
        r = sc.compose_tokens(["OD", "LR", "\u6728", "\u53e3"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["ids"], "\u2ff5?\u2ff0\u6728\u53e3")
        self.assertEqual(r["tree"]["kind"], "enclose")
        self.assertEqual(r["tree"]["inner"]["kind"], "split")

    def test_http_tokens_echoes_seq_and_is_readonly(self) -> None:
        scratch_base = "source-han-sans-regular"
        lab_server.ensure_scratch(scratch_base)
        watched = [
            lab_server.designed_scratch_path(scratch_base),
            lab_server.glyphs_scratch_path(scratch_base),
            ALL_JSON,
        ]
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        httpd = HTTPServer(("127.0.0.1", 0), lab_server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5)
            body = json.dumps(
                {"seq": 4, "tokens": ["LR", "\u6728", "\u53e3"]},
                ensure_ascii=False,
            ).encode("utf-8")
            conn.request(
                "POST",
                "/api/semanophore-compose",
                body=body,
                headers={"Content-Type": "application/json"},
            )
            resp = conn.getresponse()
            payload = json.loads(resp.read().decode("utf-8"))
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(resp.status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["seq"], 4)
        self.assertEqual(payload["ids"], "\u2ff0\u6728\u53e3")
        self.assertEqual(payload["hint"], "done")
        after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        self.assertEqual(before, after)

    def test_http_tokens_accept_experimental_flag(self) -> None:
        watched = [ALL_JSON, sc.EXPERIMENTAL_JSON]
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        httpd = HTTPServer(("127.0.0.1", 0), lab_server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5)
            body = json.dumps(
                {
                    "seq": 2,
                    "tokens": [EXPERIMENTAL_LEAF],
                    "include_experimental": True,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            conn.request(
                "POST",
                "/api/semanophore-compose",
                body=body,
                headers={"Content-Type": "application/json"},
            )
            resp = conn.getresponse()
            payload = json.loads(resp.read().decode("utf-8"))
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(resp.status, 200)
        self.assertTrue(payload["ok"], payload)
        self.assertEqual(payload["seq"], 2)
        self.assertEqual(payload["ids"], EXPERIMENTAL_LEAF)
        after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
        self.assertEqual(before, after)
        self.assertNotIn("/api/semanophore-compose", lab_server.LAYOUT_ENDPOINTS)
        self.assertNotIn("/api/semanophore-compose", lab_server.GLYPH_ENDPOINTS)


if __name__ == "__main__":
    unittest.main()
