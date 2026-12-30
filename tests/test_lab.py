import json
import unittest
from copy import deepcopy
from pathlib import Path
from random import Random

from circuit_sprite.lab import FAULTS, compare, inject, run


class LabTest(unittest.TestCase):
    def setUp(self):
        self.sample = json.loads((Path(__file__).parents[1] / "eval/led.json").read_text())

    def test_single_faults(self):
        original = deepcopy(self.sample)
        for seed in range(100):
            report = run(self.sample, seed)
            self.assertEqual(len(report["cases"]), 8)
            for row in report["cases"]:
                self.assertEqual(row["expected"], row["found"])
                self.assertTrue(row["stable"])
        self.assertEqual(self.sample, original)

    def test_injection(self):
        circuit, design = self.sample["circuit"], self.sample["design"]
        for fault in FAULTS:
            first = inject(circuit, design, fault, Random(5))
            self.assertEqual(first, inject(circuit, design, fault, Random(5)))
            self.assertNotEqual(first, circuit)
        reversed_led = inject(circuit, design, "reversed", Random(5))
        self.assertIn(["R1.2", "D1.K"], reversed_led["links"])
        self.assertIn(["D1.A", "GND"], reversed_led["links"])

    def test_wrong_detector_and_repair(self):
        def bad_detector(circuit, design):
            self.assertEqual(set(circuit), {"parts", "links"})
            circuit.clear()
            return {"short"}

        def bad_repair(circuit, design, findings):
            circuit["parts"]["R1"] = {"package": "0603", "ohms": 0}
            return circuit

        report = run(self.sample, 42, bad_detector, bad_repair)
        metrics = report["metrics"]
        self.assertEqual(metrics["recall"], 1 / 7)
        self.assertEqual(metrics["precision"], 1 / 8)
        self.assertEqual(metrics["false_positive_rate"], 7 / 49)
        self.assertEqual(metrics["repair_success_rate"], 0)
        self.assertEqual(metrics["new_error_rate"], 6 / 7)
        self.assertLess(compare(report, run(self.sample, 42))["recall"], 0)
        with self.assertRaises(ValueError):
            compare(report, run(self.sample, 41))

    def test_reject_broken_reference(self):
        self.sample["circuit"]["links"][0][1] = "GND"
        with self.assertRaises(ValueError):
            run(self.sample, 1)
