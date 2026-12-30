import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from circuit_sprite.eda_lab import FILES, PAGE, create, verify
from circuit_sprite.repair import adopt, preview

SOURCE = Path(__file__).parents[1] / "examples/led"


class RepairTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "fault"
        self.output = self.root / "fixed"
        create(SOURCE, self.source, "resistance")

    def test_reject(self):
        with self.assertRaises(ValueError):
            preview(SOURCE)
        create(SOURCE, self.root / "open", "open")
        with self.assertRaises(ValueError):
            preview(self.root / "open")
        digest = preview(self.source)["sha256"]
        with self.assertRaises(ValueError):
            adopt(self.source, self.source, digest)
        with (self.source / FILES[0]).open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            adopt(self.source, self.output, digest)
        self.assertFalse(self.output.exists())

    def test_reject_extra_page_after_preview(self):
        digest = preview(self.source)["sha256"]
        (self.source / "other.esch2").write_text("extra")
        with self.assertRaises(ValueError):
            preview(self.source)
        with self.assertRaises(ValueError):
            adopt(self.source, self.output, digest)
        self.assertFalse(self.output.exists())

    def test_reject_supply_change(self):
        page = self.source / PAGE
        page.write_bytes(page.read_bytes().replace(b"3V3", b"5V"))
        with self.assertRaises(ValueError):
            preview(self.source)

    def test_rollback(self):
        digest = preview(self.source)["sha256"]
        with patch("circuit_sprite.repair.validate", side_effect=ValueError("invalid format")):
            with self.assertRaisesRegex(ValueError, "invalid format"):
                adopt(self.source, self.output, digest)
        self.assertEqual(list(self.root.iterdir()), [self.source])
        self.assertEqual(preview(self.source)["sha256"], digest)

    @unittest.skipUnless(shutil.which("lceda-pro"), "EDA CLI unavailable")
    def test_adopt(self):
        plan = preview(self.source)
        self.assertEqual((plan["before"], plan["after"]), ("3300", "330"))
        self.assertTrue(adopt(self.source, self.output, plan["sha256"])["format_valid"])
        self.assertEqual(verify(self.output / PAGE), set())
        self.assertEqual(plan, preview(self.source))
        self.assertTrue((self.output / PAGE).read_bytes().startswith((self.source / PAGE).read_bytes()))
        with self.assertRaises(ValueError):
            adopt(self.source, self.output, plan["sha256"])
