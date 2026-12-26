"""Offline DZ-432 scenarios. Real merges use a tiny synthetic overlay."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from review_dz432_test import board, cells, dt, fdt, gpt, vendor
from simulate_dz432 import differences, simulate


def enable_storage(target="/sdmmc@4022000"):
    """Fragment that replaces only the status property of the selected node."""
    def padded(value):
        return value.ljust(dt.aligned(len(value)), b"\0")

    path = target.encode() + b"\0"
    keys = b"target-path\0status\0"
    data = (cells(1, 0, 1) + padded(b"fragment@0\0")
            + cells(3, len(path), 0) + padded(path)
            + cells(1) + padded(b"__overlay__\0")
            + cells(3, 5, keys.index(b"status")) + padded(b"okay\0")
            + cells(2, 2, 2, 9))
    end = 56 + len(data)
    return (cells(0xd00dfeed, end + len(keys), 56, end, 40, 17, 16, 0, len(keys), len(data))
            + bytes(16) + data + keys)


class Simulation(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.base = self.save("base.dtb", fdt())
        self.overlay = self.save("change.dtbo", enable_storage())

    def save(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_base_only_no_native_tool_or_install_verdict(self):
        with patch("shutil.which", return_value=None):
            report = simulate(dtb=self.base)
        self.assertFalse(report["usb_ready"] or report["device_tested"] or report["overlays_applied"])
        self.assertIsNone(report["after"])
        self.assertTrue(any("eMMC" in issue for issue in report["issues"]))
        self.assertNotIn("must-not-be-emitted", json.dumps(report))

    def test_preserve_missing_vs_unresolved_supply(self):
        before = dt.describe(fdt())
        after = dt.describe(fdt(supply=99))
        self.assertEqual(differences(before, after)["cpu_supplies"]["/cpu"], {"after": None})
        self.assertEqual(differences(after, before)["cpu_supplies"]["/cpu"], {"before": None})

    def test_invalid_roles_and_indices(self):
        for args in ({}, dict(dtb=self.overlay), dict(dtb=self.base, dtbo=self.base),
                     dict(dtb=self.base, overlay_index=0), dict(dtb=self.base, base_index=-1),
                     dict(dtb=self.base, vendor_boot=self.base),
                     dict(dtb=self.base, dtbo=self.save("bad", enable_storage()[:-1]))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                simulate(**args)

    def test_multiple_vendor_trees_require_index(self):
        second = fdt(emmc_status=b"okay\0")
        image = self.save("vendor.img", vendor(fdt() + second, version=4))
        for i in (None, -1, 2):
            with self.subTest(index=i), self.assertRaises(ValueError):
                simulate(vendor_boot=image, base_index=i)
        report = simulate(vendor_boot=image, base_index=1)
        self.assertEqual(report["before"]["sha256"], dt.describe(second)["sha256"])
        self.assertFalse(report["usb_ready"])
        self.assertEqual(report["result"], "inconclusive")
        self.assertIn("disk_geometry", report["unverified"])
        small = self.save("gpt.bin", gpt(sorted(board.OBSERVED), small=True))
        report = simulate(vendor_boot=image, base_index=1, gpt=small)
        self.assertTrue(any("disk" in issue for issue in report["issues"]))
        self.assertEqual(report["result"], "review_required")

    def test_missing_tool_or_timeout_cannot_look_like_a_merge(self):
        with patch("shutil.which", return_value=None), self.assertRaises(ValueError):
            simulate(dtb=self.base, dtbo=self.overlay)

        with patch("shutil.which", return_value="/fake/fdtoverlay"), patch(
                "subprocess.run", side_effect=subprocess.TimeoutExpired("fdtoverlay", 10)):
            with self.assertRaises(ValueError):
                simulate(dtb=self.base, dtbo=self.overlay)
        self.assertEqual(self.overlay.read_bytes(), enable_storage())

    @unittest.skipUnless(shutil.which("fdtoverlay"), "needs device-tree-compiler")
    def test_select_overlay_from_table_and_recheck_storage(self):
        bad, good = enable_storage("/absent"), enable_storage()
        table = (cells(0xd7b7ab1e, 96 + len(bad + good), 32, 32, 2, 32, 2048, 0)
                 + cells(len(bad), 96, 0x6800, 1, 0, 0, 0, 0)
                 + cells(len(good), 96 + len(bad), 0x6800, 2, 0, 0, 0, 0) + bad + good)
        bundle = self.save("dtbo.img", table)
        for i in (None, -1, 0, 2):
            with self.subTest(index=i), self.assertRaises(ValueError):
                simulate(dtb=self.base, dtbo=bundle, overlay_index=i)
        with patch.object(dt, "TX68", dt.describe(self.base.read_bytes())["sha256"]):
            report = simulate(dtb=self.base, dtbo=bundle, overlay_index=1)
        self.assertTrue(any("TX68" in issue for issue in report["issues"]))
        self.assertEqual(report["overlay"]["table_rev"], 2)
        self.assertTrue(report["overlays_applied"])
        self.assertIn("controllers", report["changes"])
        for key, expected in (("before", "disabled"), ("after", "okay")):
            self.assertEqual(report[key]["controllers"]["/sdmmc@4022000"]["status"], [expected])
        self.assertFalse(any("eMMC" in issue and "disabled" in issue for issue in report["issues"]))
        self.assertFalse(report["usb_ready"] or report["device_tested"])
        self.assertNotIn("must-not-be-emitted", json.dumps(report))
        self.assertEqual(bundle.read_bytes(), table)
        self.assertEqual(self.base.read_bytes(), fdt())


if __name__ == "__main__":
    unittest.main()
