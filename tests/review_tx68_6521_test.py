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


def mbr(*, first=2, last=10, tail=0, label=b"UDISK"):
    from struct import pack_into
    from zlib import crc32
    raw = bytearray(16384)
    pack_into("<II8sIII", raw, 0, 0, 0x100, b"softw411", 4, 0, 2)
    for i,(start, length, name) in enumerate(((first, 8, b"boot_a"), (last, tail, label))):
        pack_into("<4I16x16s", raw, 32+i*128, start>>32, start & 0xffffffff,
                  length>>32, length & 0xffffffff, name)
    pack_into("<I", raw, 0, crc32(raw[4:]))
    return bytes(raw)


class Layout(unittest.TestCase):
    def test_verified_copy_and_64bit_sector_order(self):
        parsed = survey(b"pre"+mbr(last=(1<<32)+15,tail=(1<<32)+11))["sunxi_layout"]
        self.assertEqual(parsed["mbr_copies"][0]["offset"], 3)
        self.assertEqual(parsed["layouts"][0]["starts_lba"]["UDISK"], (1<<32)+15)
        self.assertEqual(parsed["layouts"][0]["bytes_by_name"]["UDISK"], ((1<<32)+11)*512)
        self.assertFalse(parsed["runtime_resize_verified"] or parsed["installation_allowed"])

    def test_invalid_copy_not_used(self):
        valid = mbr()
        for data in (valid[:-1], valid[:-1]+b"a", mbr(last=9), mbr(label=b"boot_a",tail=1),
                     mbr(label=b"empty"), mbr(last=2**64-1,tail=2), mbr(label=b"\xff")):
            self.assertEqual(survey(data)["sunxi_layout"]["mbr_copies"], [])

    def test_package_membership_and_copy_disagreement(self):
        from struct import pack_into
        data = bytearray(2048)+mbr()+mbr()+mbr(last=11)
        pack_into("<8sII8xQ",data,0,b"IMAGEWTY",0x300,1024,len(data))
        pack_into("<III",data,56,1024,1,1024)
        data[1040:1056] = b"1234567890___MBR"
        pack_into("<QQQ",data,1024+292,32768,32768,2048)
        report = survey(data)
        self.assertTrue(any("disagree" in item for item in report["issues"]))
        layout = report["sunxi_layout"]
        self.assertEqual([c["layout"] for c in layout["mbr_copies"]],[0,0,1])
        self.assertEqual(layout["package"]["items"][0]["mbr_offsets"],[2048,18432])
        self.assertFalse(layout["package"]["items"][0]["primary_gpt_at_start"])
        pack_into("<I",data,12,96)
        self.assertEqual(survey(data)["sunxi_layout"]["package"]["items"][0]["mbr_offsets"],[2048,18432])
        pack_into("<I",data,12,95)
        self.assertEqual(survey(data)["sunxi_layout"]["package"]["status"], "unverified")
        pack_into("<I",data,12,96)
        pack_into("<Q",data,1024+308,40960)
        self.assertEqual(survey(data)["sunxi_layout"]["package"]["status"],"invalid_item")
        self.assertEqual(survey(data[:4096])["sunxi_layout"]["package"]["items"],[])

    def test_matching_order_requires_matching_fixed_sizes(self):
        import sunxi_layout
        from review_tx68_6521 import positions
        tables = [{"bytes_by_name": d,"offset":i} for i,d in enumerate((
            {"boot_a":4096,"UDISK":512}, {"boot_a":512,"UDISK":512}, {"UDISK":512,"boot_a":4096}))]
        result = sunxi_layout.inspect(mbr(),positions,tables)
        self.assertEqual(result["layouts"][0]["matching_gpt_offsets_except_last_size"],[0])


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
