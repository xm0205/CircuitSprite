import json
import unittest
from pathlib import Path

from circuit_sprite.parser import parse_esch2
from circuit_sprite.view import render


ROOT = Path(__file__).resolve().parents[1]


class ViewTests(unittest.TestCase):
    def test_overlay_and_disconnected_pins(self):
        source = ROOT / "examples/led"
        design = json.loads((ROOT / "design/led.json").read_text())
        parsed = parse_esch2(source)
        parsed["wires"].pop(1)
        parsed["warnings"].append("</script><script>alert(1)</script>")
        html = render(parsed, design, source / "LED.svg")
        self.assertNotIn("</script><script>alert(1)", html)
        payload = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertTrue(payload["wisp"].startswith("iVBORw0KGgo"))
        self.assertIn("image", payload["background"])
        self.assertIn({"kind": "open", "pins": ["R1.2", "D1.1"], "expected": "anode"},
                      payload["report"]["issues"])
        self.assertEqual(len(payload["report"]["paths"]), 2)
