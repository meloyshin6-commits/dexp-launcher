"""Offline fixtures for board-file inspection. No device, SDK or private inputs."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from struct import pack, pack_into
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from zlib import crc32

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import board_dtb as dt
import review_dz432 as board


def cells(*values):
    return pack(">" + "I" * len(values), *values)


def fdt(overlay=False, controller=7, handle=7, panel=None, supply=None, local=False, pmic=None,
        emmc_status=b"disabled\0"):
    names, data = bytearray(), bytearray()

    def node(name):
        raw = name.encode() + b"\0"
        data.extend(cells(1) + raw.ljust(dt.aligned(len(raw)), b"\0"))

    def prop(name, value):
        data.extend(cells(3, len(value), len(names)) + value.ljust(dt.aligned(len(value)), b"\0"))
        names.extend(name.encode() + b"\0")

    node("")
    prop("model", b"sun50iw9\0")
    prop("compatible", b"allwinner,h616\0arm,sun50iw9p1\0")
    prop("serial-number", b"must-not-be-emitted\0")
    if overlay:
        node("fragment@1")
        node("__overlay__")
    node("pmu")
    prop("compatible", pmic or (b"x-powers,axp806\0" if overlay else b"x-powers,axp1530\0"))
    prop("reg", cells(0x36))
    node("key")
    prop("compatible", b"x-powers,axp1530-pek\0")
    data.extend(cells(2))
    node("regulator")
    prop("phandle", cells(13))
    prop("regulator-name", b"axp806-dcdca\0" if overlay else b"axp1530-dcdc2\0")
    data.extend(cells(2, 2))
    if supply is not None:
        node("cpu")
        prop("cpu-supply", cells(supply))
        data.extend(cells(2))
    if overlay:
        data.extend(cells(2, 2))
        if local:
            for name in ("__local_fixups__", "fragment@1", "__overlay__", "cpu"):
                node(name)
            prop("cpu-supply", cells(0))
            data.extend(cells(2, 2, 2, 2))
    else:
        node("pio")
        prop("phandle", cells(controller))
        prop("compatible", b"allwinner,sun50iw9-pinctrl\0")
        prop("gpio-controller", b"")
        prop("#gpio-cells", cells(3))
        data.extend(cells(2))
        node("regulator")
        prop("phandle", cells(12))
        prop("compatible", b"regulator-fixed\0")
        prop("gpio", cells(handle, 7, 8, 0))
        prop("enable-active-high", b"")
        data.extend(cells(2))
        node("ehci0")
        prop("compatible", b"allwinner,sunxi-ehci0\0")
        prop("drvvbus-supply", cells(12))
        data.extend(cells(2))
        node("sdmmc@4022000")
        prop("compatible", b"allwinner,sunxi-mmc-v4p6x\0")
        prop("cd-gpios", cells(handle, 8, 16, 17))
        prop("status", emmc_status)
        data.extend(cells(2))
        if panel is not None:
            node("display")
            for key, value in panel.items():
                prop(key, value)
            data.extend(cells(2))
    data.extend(cells(2, 9))
    size = 56 + len(data) + len(names)
    return cells(0xd00dfeed, size, 56, 56+len(data), 40, 17, 16, 0, len(names), len(data)) + bytes(16) + data + names


def vendor(blob, version=3, page=2048):
    header = bytearray(dt.aligned(2112 if version == 3 else 2128, page))
    pack_into("<8sII8xI", header, 0, b"VNDRBOOT", version, page, 31)
    pack_into("<II", header, 2096, 2112 if version == 3 else 2128, len(blob))
    return bytes(header) + bytes(page) + blob


def gpt(names, overlap=False, small=False):
    slots = bytearray(len(names) * 128)
    for i, name in enumerate(names):
        start = 64 if overlap else 64 + 64 * i
        pack_into("<16s16sQQQ72s", slots, i * 128, b"part", bytes([i+1]), start,
                  start + 63, 0, name.encode("utf-16le"))
    last = (1 << 22) if small else (1 << 26)
    header = bytearray(512)
    pack_into("<8sIIIIQQQQ16xQIII", header, 0, b"EFI PART", 0x10000, 92, 0, 0, 1,
              last, 64, last - 33, 2, len(names), 128, crc32(slots))
    pack_into("<I", header, 16, crc32(header[:92]))
    return bytes(512) + header + slots


class BoardFiles(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.names = sorted(board.OBSERVED)

    def save(self, name, content):
        path = self.root / name
        path.write_bytes(content)
        return path

    def test_gpio_requires_controller_and_preserves_flags(self):
        data = dt.trees(fdt() + bytes(123))[0]
        self.assertTrue(data["same_dt_strings_only"])
        self.assertNotIn("must-not-be-emitted", json.dumps(data))
        self.assertEqual(data["signals"]["cd-gpios"][0]["gpio"],
                         {"pin": "PI16", "flags": 17, "active_low": True})
        self.assertEqual(data["controllers"]["/ehci0"]["vbus_gpio"]["pin"], "PH8")
        self.assertIsNone(dt.trees(fdt(handle=77))[0]["signals"]["cd-gpios"][0]["gpio"])
        with self.assertRaisesRegex(ValueError, "phandle"):
            dt.trees(fdt(controller=12))

    def test_fd650_binding_keeps_wiring_local_to_each_tree(self):
        panel = {"compatible": b"oranth,fd650\0", "status": b"okay\0",
                 "fd650_gpio_clk": cells(7, 8, 11, 0), "fd650_gpio_dat": cells(7, 8, 12, 0)}
        first, second = dt.vendor_trees(BytesIO(vendor(fdt(panel=panel) + fdt())))
        found = first["fd650"]["/display"]
        self.assertEqual(found["status"], ["okay"])
        self.assertEqual(found["clk"]["pin"], "PI11")
        self.assertEqual(found["dat"]["pin"], "PI12")
        self.assertFalse(second.get("fd650"))
        panel["compatible"] = b"other,fd650\0"
        self.assertFalse(dt.trees(fdt(panel=panel))[0].get("fd650"))

    def test_fd650_no_fallback_to_reference_pins(self):
        panel = {"compatible": b"oranth,fd650\0", "status": b"disabled\0",
                 "fd650_gpio_clk": cells(99, 8, 11, 0),
                 "fd650_gpio_dat": cells(7, 8, 12, 1, 0xffffffff, 0xffffffff, 0)}
        report = board.review(dtb=self.save("base", fdt(panel=panel)))
        found = report["base"][0]["fd650"]["/display"]
        self.assertEqual(found, {"status": ["disabled"], "clk": None, "dat": None})
        self.assertFalse(report["usb_ready"])
        self.assertEqual(report["board_revision"], "unverified")
        del panel["fd650_gpio_dat"]
        self.assertIsNone(dt.trees(fdt(panel=panel))[0]["fd650"]["/display"]["dat"])

    def test_vendor_boot_and_multiple_trees(self):
        for version, page in ((3, 2048), (4, 4096)):
            raw = vendor(fdt() + fdt(), version, page)
            self.assertEqual(len(dt.vendor_trees(BytesIO(raw))), 2)
            self.assertRaises(ValueError, dt.vendor_trees, BytesIO(raw[:-1]))
            image = self.save("vendor_boot.img", raw)
            result = board.review(vendor_boot=image)
            self.assertTrue(any("eMMC" in reason for reason in result["issues"]))
            self.assertFalse(result["usb_ready"])
            self.assertEqual(image.read_bytes(), raw)

    def test_invalid_vendor_headers(self):
        for off, value in [(8, 5), (12, 0), (12, 3000), (24, 0xffffffff), (2096, 1), (2100, 0)]:
            raw = bytearray(vendor(fdt()))
            pack_into("<I", raw, off, value)
            self.assertRaises(ValueError, dt.vendor_trees, BytesIO(raw))

    def test_bounds_and_trailing_bytes(self):
        sample = fdt()
        for end in range(len(sample)):
            self.assertRaises(ValueError, dt.trees, sample[:end])
        for off, value in [(4, 0), (8, 48), (12, 60), (16, 52), (20, 18), (56, 9),
                           (68, 0xffffffff), (72, 0xffffffff)]:
            raw = bytearray(sample)
            pack_into(">I", raw, off, value)
            self.assertRaises(ValueError, dt.trees, raw)
        self.assertRaises(ValueError, dt.trees, sample + b"hidden")
        self.assertRaises(ValueError, dt.trees, sample * (dt.MAX_TREES + 1))

    def test_overlay_ids_are_not_board_identity(self):
        overlay = fdt(True)
        hdr = cells(0xd7b7ab1e, 64 + len(overlay), 32, 32, 1, 32, 2048, 0)
        item = cells(len(overlay), 64, 0x6800, 42, 0, 0, 0, 0)
        dtbo = self.save("dtbo.img", hdr + item + overlay)
        report = board.review(dtb=self.save("base", fdt()), dtbo=dtbo)
        self.assertEqual(report["overlays"][0]["table_id"], 0x6800)
        self.assertEqual(report["overlays"][0]["pmic"], ["x-powers,axp806"])
        self.assertFalse(report["overlays"][0]["same_dt_strings_only"])
        self.assertEqual(report["base"][0]["pmic"], ["x-powers,axp1530"])
        self.assertTrue(any("power controller" in s for s in report["issues"]))
        self.assertFalse(report["overlays_applied"])
        self.assertEqual(report["board_revision"], "unverified")
        self.assertRaises(ValueError, dt.trees, hdr + item + overlay[:-1])
        self.assertRaises(ValueError, dt.trees, hdr + cells(len(overlay), 32) + item[8:] + overlay)

    def test_identifies_reference_even_inside_vendor_boot(self):
        blob = fdt()
        with patch.object(dt, "TX68", sha256(blob).hexdigest()):
            report = board.review(vendor_boot=self.save("vendor_boot", vendor(blob)))
        self.assertTrue(any("TX68" in issue for issue in report["issues"]))

    def test_photo_marking_and_bsp_name_are_distinct_evidence(self):
        for suffix, evidence in ((b"313a", "marking"), (b"1530", "possible_bsp_name"),
                                 (b"323", "other")):
            fixture = fdt(supply=13, pmic=b"x-powers,axp" + suffix + b"\0")
            report = board.review(dtb=self.save("base", fixture))
            data = report["base"][0]
            self.assertEqual(data["pmic"], ["x-powers,axp" + suffix.decode()])
            self.assertEqual(data["power_nodes"]["/pmu"]["reg"], 0x36)
            self.assertEqual(data["power_nodes"]["/pmu"]["axp313a_evidence"], evidence)
            self.assertEqual(data["cpu_supplies"]["/cpu"], ["axp1530-dcdc2"])
            self.assertFalse(report["usb_ready"])
            self.assertEqual(report["board_revision"], "unverified")
        self.assertIsNone(dt.trees(fdt(supply=99))[0]["cpu_supplies"]["/cpu"])

    def test_power_overlay_separate_even_at_same_address(self):
        for local in (False, True):
            report = board.review(dtb=self.save("base", fdt(supply=13)),
                                  dtbo=self.save("overlay", fdt(True, supply=13, local=local)))
            overlay = report["overlays"][0]
            path = "/fragment@1/__overlay__"
            self.assertEqual(overlay["power_nodes"][path + "/pmu"]["axp313a_evidence"], "other")
            self.assertEqual(overlay["cpu_supplies"][path + "/cpu"],
                             ["axp806-dcdca"] if local else None)
            self.assertFalse(report["overlays_applied"])
            self.assertTrue(any("AXP313A" in issue for issue in report["issues"]))

    def test_gpt_integrity_and_geometry(self):
        sample = gpt(self.names)
        table = board.primary_gpt(sample)
        self.assertEqual(table["bytes_by_name"]["boot_b"], 32768)
        self.assertFalse(table["backup_checked"])
        for off in (528, 540, 1090):
            changed = bytearray(sample)
            changed[off] ^= 1
            self.assertRaisesRegex(ValueError, "CRC", board.primary_gpt, changed)
        for bad in [sample[:-1], gpt(self.names, overlap=True), gpt(["boot_a"] * 2)]:
            self.assertRaises(ValueError, board.primary_gpt, bad)

    def test_small_gpt_even_if_all_slots_match(self):
        report = board.review(gpt=self.save("gpt", gpt(self.names, small=True)))
        self.assertEqual(len(report["issues"]), 1)
        self.assertIn("/data", report["issues"][0])
        self.assertFalse(report["usb_ready"])
        result = board.review(gpt=self.save("gpt", gpt(self.names + ["userdata"])))
        self.assertTrue(any("userdata" in s for s in result["issues"]))

    def test_layout_units_and_unallocated_tail(self):
        self.assertEqual(board.fex_size("0.5M"), board.fex_size("1024"))
        self.assertEqual(board.fex_size("3G"), 3 << 30)
        data = b"; example\n[mbr]\nsize = 16384\n[partition]\nname=super\nsize=3G ; sectors\n"
        tail = b"[partition]\nname=UDISK\n"
        self.assertEqual(board.layout(data + tail), {"super": 3 << 30, "UDISK": None})
        for bad in (data * 2, tail + data, data + b"size=3G\n", data.replace(b"3G", b"1B"),
                    data.replace(b"3G", b"-2"), data.replace(b"3G", b"0")):
            self.assertRaises(ValueError, board.layout, bad)

    def test_observed_pairs_and_gpt_comparison(self):
        g = self.save("gpt", gpt(self.names))
        ok = "".join("[partition]\nname=" + n + "\nsize=32K\n" for n in self.names)
        f = self.save("layout", ok.encode())
        result = board.review(gpt=g, fex=f)
        self.assertEqual(result["issues"], [])
        self.assertFalse(result["usb_ready"])
        f.write_text(ok.replace("32K", "64K", 1).replace("dtbo_b", "alt"))
        flags = " ".join(board.review(gpt=g, fex=f)["issues"])
        for keyword in ("dtbo_b", "inconsistent A/B", "size mismatch", "order"):
            self.assertIn(keyword, flags)

    def test_radio_inventory_and_mixed_files(self):
        refs = json.loads(board.REFERENCES.read_text())
        self.assertEqual(sum(len(r["files"]) for r in refs.values()), 21)
        common = {Path(p).name: d for p, (g, _, d) in board.load_manifest().items()
                  if g == "sdio-firmware"}
        other = {Path(p).name: d for p, d in refs["Radxa"]["files"].items()}
        self.assertEqual({n for n in common if common[n] == other[n]}, {"fw_adid.bin", "fw_adid_u03.bin"})
        self.save("fw_patch.bin", b"one")
        self.save("fmacfw.bin", b"two")
        self.save("fw_patch_test.bin", b"not in scope")
        digests = {b"one": common["fw_patch.bin"], b"two": other["fmacfw.bin"]}
        def fixture_digest(data):
            return Mock(hexdigest=Mock(return_value=digests[data]))

        with patch.object(board, "sha256", side_effect=fixture_digest):
            result = board.review(radio=self.root)
        self.assertEqual(len(result["radio"]["files"]), 2)
        self.assertEqual(result["radio"]["chip_revision"], "unknown")
        self.assertIn("different reference", result["issues"][0])

    def test_full_radio_reference_needs_all_eight_hashes(self):
        refs = {Path(p).name: d for p, d in
                json.loads(board.REFERENCES.read_text())["Radxa"]["files"].items()}
        for name in refs:
            self.save(name, name.encode())
        with patch.object(board, "sha256", side_effect=lambda v: Mock(hexdigest=lambda: refs[v.decode()])):
            result = board.review(radio=self.root)
            self.assertEqual(result["radio"]["full_reference_matches"], ["Radxa"])
            self.assertEqual(result["radio"]["chip_revision"], "unknown")
            self.assertFalse(result["usb_ready"])
            (self.root / "aic_userconfig.txt").unlink()
            result = board.review(radio=self.root)
            self.assertFalse(result["radio"]["full_reference_matches"])
            self.assertEqual(result["radio"]["missing_by_table"], {"U02": [], "U03/U04": []})

    def test_board_marking_does_not_certify_firmware(self):
        result = board.review(dtb=self.save("base", fdt()))
        self.assertEqual(result["physical_target"]["pcb"], "JH-H618-DZ-432-B4-V1.0")
        self.assertEqual(result["physical_target"]["radio"], "AW869A")
        self.assertEqual(result["physical_target"]["emmc"], "KLMBG2JETD-B041")
        self.assertEqual(result["board_revision"], "unverified")
        self.assertFalse(result["usb_ready"])

    def test_aw869a_working_sets_never_mix_bt_revisions(self):
        for name in ("fw_adid.bin", "fw_patch_u03.bin", "fw_patch_table_u03.bin",
                     "fmacfw_rf.bin", "aic_userconfig.txt"):
            self.save(name, b"fixture")
        mixed = board.review(radio=self.root)
        self.assertTrue(any("working-mode" in flag for flag in mixed["issues"]))
        self.assertEqual(mixed["radio"]["missing_by_table"]["U03/U04"],
                         ["fmacfw.bin", "fw_adid_u03.bin"])
        self.save("fmacfw.bin", b"fixture")
        self.save("fw_adid_u03.bin", b"fixture")
        result = board.review(radio=self.root)
        self.assertEqual(result["radio"]["missing_by_table"]["U03/U04"], [])
        self.assertEqual(result["radio"]["missing_by_table"]["U02"],
                         ["fw_patch.bin", "fw_patch_table.bin"])
        self.assertEqual(result["radio"]["chip_revision"], "unknown")
        self.assertEqual(result["radio"]["full_reference_matches"], [])
        self.assertFalse(result["usb_ready"])

    def test_no_links_or_empty_request(self):
        self.assertRaises(ValueError, board.review)
        link = self.root / "link"
        link.symlink_to(self.save("blob", fdt()))
        self.assertRaises(ValueError, board.review, dtb=link)
        self.assertRaises(ValueError, board.review, dtb=link, vendor_boot=link)


if __name__ == "__main__":
    unittest.main()
