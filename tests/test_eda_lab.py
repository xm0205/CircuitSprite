import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from circuit_sprite.eda_lab import FAULTS, FILES, PAGE, create, validate, verify

SOURCE = Path(__file__).parents[1] / "examples/led"


class EdaLabTest(unittest.TestCase):
    def test_copies(self):
        original = {p: (SOURCE / p).read_bytes() for p in FILES}
        self.assertEqual(verify(SOURCE / PAGE), set())
        with TemporaryDirectory() as root:
            for fault in FAULTS:
                output = Path(root) / fault
                page = create(SOURCE, output, fault)
                self.assertEqual(verify(page), {fault})
                self.assertTrue(page.read_bytes().startswith(original[PAGE].rstrip()))
                self.assertTrue(all((output / p).is_file() for p in FILES))
                with self.assertRaises(FileExistsError):
                    create(SOURCE, output, fault)
        self.assertEqual(original, {p: (SOURCE / p).read_bytes() for p in FILES})
        with self.assertRaises(ValueError):
            create(SOURCE, SOURCE / "nested", "short")

    @unittest.skipUnless(shutil.which("lceda-pro"), "EDA CLI unavailable")
    def test_format(self):
        with TemporaryDirectory() as root:
            for fault in FAULTS:
                with self.subTest(fault=fault):
                    validate(create(SOURCE, Path(root) / fault, fault))
