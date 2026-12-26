"""Synthetic ZIPs exercise the TX68 reader with no network or physical device."""
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import unittest

from review_dz432_test import fdt, gpt, vendor, cells, dt
from h618_boot_paths import choices
from review_tx68_6521 import review, survey, sdk_hints, scenario
from simulate_dz432_test import enable_storage
import shutil


class Survey(unittest.TestCase):
    def test_boot_hypotheses_need_both_alias_and_controller(self):
        tree = dt.nodes(fdt())
        self.assertFalse(choices(tree)["if_kernel_tree_retains_aliases"])
        tree["/aliases"] = {"mmc2": b"/sdmmc@4022000\0", "pmu0": b"/pmu\0"}
        report = choices(tree)
        self.assertEqual(report["if_normal_boot_and_valid_overlay"],
                         {"axp1530":"skip", "axp806":"attempt_overlay"})
        self.assertEqual(report["if_kernel_tree_retains_aliases"]["mmc2"]["input"], ["disabled"])
        self.assertFalse(report["installation_allowed"])
        self.assertEqual(report["sd_card_emmc_state"], "unknown")
        tree["/aliases"]["mmc2"] = b"/not-present\0"
        self.assertEqual(choices(tree)["if_kernel_tree_retains_aliases"], {})
        self.assertEqual(tree["/sdmmc@4022000"]["status"], b"disabled\0")

    def test_vendor_and_dtbo_headers_from_unaligned_offsets(self):
        ov = fdt(True)
        table = (cells(0xd7b7ab1e,64+len(ov),32,32,1,32,2048,0)
                 + cells(len(ov),64,0x6800,1,0,0,0,0) + ov)
        data = b"IMG" + vendor(fdt(),4) + table
        info = survey(data)["android_headers"]
        self.assertEqual(info["vendor_boot"][0]["dtb_offset"], 3+4096+2048)
        self.assertEqual(info["dt_tables"][0]["entries"][0]["table_id"], 0x6800)
        self.assertFalse(survey(data[:-1])["android_headers"]["dt_tables"])

    def test_invalid_signatures_dont_seed_boot_hypotheses(self):
        no_data = survey(b"VNDRBOOT" + bytes(2150) + dt.TABLE + bytes(44))
        self.assertEqual(no_data["android_headers"], {"vendor_boot":[], "dt_tables":[]})
        out = choices(dt.nodes(fdt()))
        self.assertTrue(all(v == "unknown" for v in out["if_normal_boot_and_valid_overlay"].values()))
        self.assertIsNone(out["detected_pmic"])

    def test_prefixed_and_false_magics(self):
        tree = fdt()
        raw = b"IMAGEWTY" + b"EFI PART" + tree + fdt(True) + gpt(["boot_a", "boot_b"])
        found = survey(raw)
        self.assertEqual([t["overlay"] for t in found["trees"]], [False, True])
        self.assertEqual(found["trees"][0]["offset"], 16)
        self.assertEqual(list(found["tables"][0]["bytes_by_name"]), ["boot_a", "boot_b"])
        self.assertFalse(found["installation_allowed"] or found["device_tested"] or found["usb_ready"])
        self.assertNotIn("must-not-be-emitted", str(found))

    def test_labels_are_numeric_hints_only(self):
        labels = sdk_hints(b"ro.system.build.version.sdk=31\nro.build.version.release=12\n"
                           b"ro.build.version.release=garbage\nxro.build.version.sdk=32\n")
        self.assertEqual(labels, {"ro.system.build.version.sdk": ["31"],
                                  "ro.build.version.release": ["12"]})

    def test_changed_image_refused_before_scenario(self):
        data = fdt()
        with self.assertRaises(ValueError):
            scenario(data, survey(data), {"image": {"sha256": "0"*64, "bytes": len(data)}})

    @unittest.skipUnless(shutil.which("fdtoverlay"), "requires fdtoverlay")
    def test_selected_scenario_keeps_install_disabled(self):
        data = fdt() + enable_storage()
        r = survey(data)
        pin = {"image": {"sha256": r["image_sha256"], "bytes": len(data)},
               "tree": r["trees"][0]["sha256"], "overlay": r["trees"][1]["sha256"]}
        result = scenario(data, r, pin)
        self.assertIn("controllers", result["changes"])
        self.assertFalse(result["usb_ready"] or result["bootloader_selection_known"])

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
