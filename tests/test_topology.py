import json
import unittest
from pathlib import Path

from circuit_sprite.parser import parse_esch2
from circuit_sprite.topology import build_graph, check, route

ROOT = Path(__file__).resolve().parents[1]


def wire(uid, a, b, page="P", net=None):
    return dict(page=page, id=uid, net=net, segments=[
        dict(id=uid, startX=a[0], startY=a[1], endX=b[0], endY=b[1])])


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.data = parse_esch2(ROOT / "examples/led")
        self.design = json.loads((ROOT / "design/led.json").read_bytes())

    def test_led(self):
        r = check(self.data, self.design)
        self.assertFalse(r["issues"] or r["pending"])
        self.assertEqual([p["edges"][0]["segment_id"] for p in r["paths"]], ["l0", "l1", "l2"])
        self.assertEqual(r["electrical"], "unverified")

    def test_open_and_required_pins(self):
        self.data["wires"].pop(1)
        r = check(self.data, self.design)
        self.assertEqual([i["kind"] for i in r["issues"]], ["floating", "floating", "open"])
        self.assertEqual(r["issues"][-1]["pins"], ["R1.2", "D1.1"])

    def test_short_despite_different_labels(self):
        page = self.data["wires"][0]["page"]
        self.data["wires"].append(wire("bridge", (180, 200), (220, 200), page))
        r = check(self.data, self.design)
        self.assertEqual(len(r["issues"]), 1)
        self.assertEqual(r["issues"][0]["kind"], "short")
        self.assertIn("bridge", [e["segment_id"] for e in r["issues"][0]["edges"]])

    def test_allowed_floating(self):
        self.data["components"][0]["pins"].append(dict(number="2", x=0, y=0))
        self.design["allow_floating"] = ["V1.2"]
        r = check(self.data, self.design)
        self.assertFalse(r["issues"] or r["pending"])

    def test_unknown_floating_pin_needs_review(self):
        self.design["allow_floating"] = ["Z.1"]
        report = check(self.data, self.design)
        self.assertFalse(report["issues"])
        self.assertEqual(report["pending"], ["Unresolved allow_floating pin Z.1"])

    def test_scope(self):
        wires = [wire("a", (0, 0), (1, 0), net="A"),
                 wire("b", (3, 0), (4, 0), net="A"),
                 wire("c", (0, 0), (1, 0), "Q", "A")]
        g = build_graph(wires, set(), {})
        self.assertEqual(route(g, ("P", 0, 0), ("P", 3, 0))[0]["label"], "A")
        self.assertIsNone(route(g, ("P", 0, 0), ("Q", 0, 0)))
        g = build_graph(wires, set(), {"A": "project"})
        self.assertIsNone(route(g, ("P", 0, 0), ("Q", 0, 0))[0]["segment_id"])

    def test_crossing_and_branches(self):
        wires = [wire("h", (0, 0), (10, 0)), wire("v", (5, -2), (5, 2)),
                 wire("a", (2, 0), (2, 2)), wire("b", (8, 0), (8, -2))]
        g = build_graph(wires, set(), {})
        self.assertIsNone(route(g, ("P", 0, 0), ("P", 5, 2)))
        path = route(g, ("P", 2, 2), ("P", 8, -2))
        self.assertEqual([e["segment_id"] for e in path], ["a", "h", "b"])

    def test_ambiguous_pins(self):
        self.data["components"].append(self.data["components"][0])
        self.assertTrue(check(self.data, self.design)["pending"])

    def test_real_mutants(self):
        from tempfile import TemporaryDirectory
        from circuit_sprite.eda_lab import create
        with TemporaryDirectory() as folder:
            for fault, expected in [("open", "open"), ("short", "short"),
                                    ("resistance", "value_mismatch")]:
                page = create(ROOT / "examples/led", Path(folder) / fault, fault)
                report = check(parse_esch2(page), self.design)
                self.assertIn(expected, [issue["kind"] for issue in report["issues"]])
                if fault == "open":
                    self.assertEqual(report["issues"][-1]["stub"]["end"][1:], (260, 200))

    def test_eda_pin_measurements(self):
        from circuit_sprite.symbols import resolve_component
        from collections import defaultdict
        for mirror, positions in [
            (False, [(180, 200), (200, 180), (220, 200), (200, 220)]),
            (True, [(220, 200), (200, 180), (180, 200), (200, 220)]),
        ]:
            for angle, position in zip(range(0, 360, 90), positions):
                part = dict(attrs={"Symbol": "S"}, x=200, y=200, rotation=angle, isMirror=mirror)
                symbols = {"S": [("p", {"x": -20, "y": 0})]}
                pin = resolve_component("P", "R1", part, defaultdict(dict), symbols, [])["pins"][0]
                self.assertEqual((pin["x"], pin["y"]), position)

    def test_diagonal_branch_decimal_and_near_miss(self):
        for y, expected in [(0.1, True), (0.10000000000001, False)]:
            wires = [wire("main", (0, 0), (0.9, 0.3)), wire("tap", (0.3, y), (0.3, 1))]
            g = build_graph(wires, set(), {})
            self.assertEqual(route(g, ("P", 0, 0), ("P", 0.3, 1)) is not None, expected)

    def test_duplicate_ref_disjoint_pin_numbers(self):
        from copy import deepcopy
        other = deepcopy(self.data["components"][0])
        other["id"] = "second"
        other["pins"][0]["number"] = "9"
        self.data["components"].append(other)
        r = check(self.data, self.design)
        self.assertTrue(r["pending"])
        self.assertNotIn("V1.1", r["pins"])

    def test_trace_ambiguous_pages(self):
        from circuit_sprite.trace import trace_net
        wires = [wire("a", (0, 0), (1, 0), "P", "A"), wire("b", (1, 0), (2, 0), "Q", "A")]
        with self.assertRaises(ValueError):
            trace_net({"wires": wires}, "A", (0, 0), (2, 0))

    def test_allow_floating_types(self):
        for invalid in [1, [], {}, None, ""]:
            self.design["allow_floating"] = [invalid]
            with self.assertRaises(ValueError):
                check(self.data, self.design)
