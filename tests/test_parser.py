import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from circuit_sprite.parser import parse_esch2, parse_v3_log


def row(kind, rid, payload, ticket=1):
    return json.dumps({"type": kind, "id": rid, "ticket": ticket}) + "||" + json.dumps(payload) + "|\n"


def head(uuid, kind="SCH_PAGE", client="a"):
    return row("DOCHEAD", uuid, {"uuid": uuid, "docType": kind, "client": client})


class ParserTests(unittest.TestCase):
    def test_page_local_ids_and_directory(self):
        with TemporaryDirectory() as folder:
            for page in ("a", "b"):
                log = (head(page) + row("ATTR", "n", {"key": "NET", "parentId": "w", "value": page})
                       + row("LINE", "l", {"lineGroup": "w", "startX": ord(page)})
                       + row("WIRE", "w", {}) + row("NET", "net", {"name": page}))
                (Path(folder) / (page + ".esch2")).write_text(log)
            parsed = parse_esch2(Path(folder))
        self.assertEqual([(w["page"], w["net"], w["segments"][0]["startX"])
                          for w in parsed["wires"]], [("a", "a", 97), ("b", "b", 98)])
        self.assertEqual([n["name"] for n in parsed["nets"]], ["a", "b"])

    def test_equal_ticket_and_tombstones(self):
        log = (head("a") + row("WIRE", "w", {"v": 1}) + head("a", client="z")
               + row("WIRE", "w", {"v": 2}) + row("WIRE", "gone", {})
               + row("WIRE", "gone", "", 2) + head("b") + row("WIRE", "w", {})
               + row("DELETE_DOC", "b", ""))
        self.assertEqual([r["data"] for r in parse_v3_log(log)], [{"v": 1}])

    def test_part_pin_transform_and_unknown_symbol(self):
        log = (head("s", "SYMBOL") + row("PIN", "p", {"partId": "A", "x": 3, "y": 4})
               + row("PIN", "q", {"partId": "B", "x": 2, "y": 5})
               + row("ATTR", "n", {"parentId": "p", "key": "Pin Number", "value": "1"})
               + head("a") + row("ATTR", "s", {"parentId": "r", "key": "Symbol", "value": "s"})
               + row("COMPONENT", "r", {"x": 100, "y": 50, "partId": "A",
                                         "rotation": 90, "isMirror": True})
               + row("COMPONENT", "unknown", {"x": 10, "y": 20}))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "page.esch2"
            path.write_text(log)
            parsed = parse_esch2(path)
        pin, = parsed["components"][0]["pins"]
        self.assertEqual((pin["number"], pin["x"], pin["y"]), ("1", 104, 53))
        self.assertIn("unknown", parsed["warnings"][0])

    def test_corrupt_record_reports_line(self):
        for record in ("truncated", "[]||{}|", "{BROKEN}||{}|",
                       row("WIRE", "w", {}, True), row("LINE", [], {})):
            with self.subTest(record=record), self.assertRaisesRegex(ValueError, "line 2"):
                parse_v3_log(head("a") + record)

    def test_no_document_leak_across_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.esch2").write_text(head("a") + row("WIRE", "w", {}))
            (root / "b.esch2").write_text(row("LINE", "l", {"lineGroup": "w"}))
            with self.assertRaisesRegex(ValueError, "b.esch2.*line 1"):
                parse_esch2(root)

    def test_inspect_failure_is_actionable(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from circuit_sprite.cli import main
        with TemporaryDirectory() as folder:
            path = Path(folder) / "bad.esch2"
            path.write_text(head("a") + "{BROKEN}||{}|")
            errors = StringIO()
            with redirect_stderr(errors), self.assertRaises(SystemExit) as exc:
                main(["inspect", str(path)])
            self.assertEqual(exc.exception.code, 2)
            self.assertIn("bad.esch2: line 2", errors.getvalue())
            self.assertNotIn("Traceback", errors.getvalue())

    def test_reject_invalid_payload_and_reference_types(self):
        for record in (row("WIRE", "bridge", []), row("WIRE", "bridge", None),
                       row("ATTR", "a", {"key": "NET", "parentId": []}),
                       row("ATTR", "a", {"key": [], "parentId": "w"}),
                       row("LINE", "l", {"lineGroup": []})):
            with self.subTest(record=record), self.assertRaisesRegex(ValueError, "line 2"):
                parse_v3_log(head("A") + record)

    def test_reject_ambiguous_json(self):
        for record in ('{"type":"WIRE","id":"w","ticket":1,"ticket":0}||{}|',
                       '{"type":"LINE","id":"l","ticket":1}||{"x":1,"x":2}|',
                       row("LINE", "l", {"startX": float("nan")}),
                       row("LINE", "l", {"startX": float("inf")}),
                       '{"type":"LINE","id":"l","ticket":1}||{"x":1e400}|'):
            with self.subTest(record=record), self.assertRaisesRegex(ValueError, "line 2"):
                parse_v3_log(head("A") + record)

    def test_orphan_wire_segment_warns(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "page.esch2"
            path.write_text(head("A") + row("LINE", "l", {"lineGroup": "missing"}))
            self.assertEqual(parse_esch2(path)["warnings"], ["A/l: unresolved wire missing"])
