"""Synthetic ZIPs exercise the TX68 reader with no network or physical device."""
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import unittest

from review_dz432_test import fdt, gpt
from review_tx68_6521 import review, survey


class Survey(unittest.TestCase):
    def test_prefixed_and_false_magics(self):
        tree = fdt()
        raw = b"IMAGEWTY" + b"EFI PART" + tree + fdt(True) + gpt(["boot_a", "boot_b"])
        found = survey(raw)
        self.assertEqual([t["overlay"] for t in found["trees"]], [False, True])
        self.assertEqual(found["trees"][0]["offset"], 16)
        self.assertEqual(list(found["tables"][0]["bytes_by_name"]), ["boot_a", "boot_b"])
        self.assertFalse(found["installation_allowed"] or found["device_tested"] or found["usb_ready"])
        self.assertNotIn("must-not-be-emitted", str(found))

    def test_truncated_not_evidence(self):
        result = survey(b"\xd0\x0d\xfe\xed"*3+bytes(256)+fdt()[:-1])
        self.assertEqual(result["analysis"], "inconclusive")
        self.assertEqual(result["trees"], [])

    def test_read_only_no_extraction_by_filename(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "firmware.zip"
            with ZipFile(path, "w", compression=ZIP_DEFLATED) as z:
                z.writestr("../../bad.img", fdt())
                z.writestr("utility.exe", b"other")
            before = path.read_bytes()
            self.assertEqual(len(review(path)["trees"]), 1)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(list(Path(work).iterdir()), [path])
            with ZipFile(path, "a") as z:
                z.writestr("second.img", fdt())
            with self.assertRaises(ValueError):
                review(path)


if __name__ == "__main__":
    unittest.main()
