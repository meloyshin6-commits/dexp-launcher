"""Offline tests for the H618 source comparison. No Android build or downloads."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import review_h618 as review


class ComparisonTest(unittest.TestCase):
    def test_reference_inventory(self):
        entries = review.load_manifest()
        self.assertEqual(len(entries), 240)
        self.assertEqual(sum(e[1] for e in entries.values()), 4076119)
        self.assertEqual(len([e for e in entries.values() if e[0] == "sdio-firmware"]), 8)

    def test_no_model_is_not_a_match(self):
        files = {review.APOLLO + "p7.mk": b"PRODUCT_MODEL :=   # unknown\nPRODUCT_NAME := other\n",
                 review.APOLLO + "p2.mk": b"PRODUCT_MODEL := QUAD-CORE H618 p2\n"}
        models = review.product_models("$(LOCAL_DIR)/p7.mk $(LOCAL_DIR)/p2.mk", files)
        self.assertEqual(models, {"p7": None, "p2": "QUAD-CORE H618 p2"})

    def test_matching_strings_different_bluetooth(self):
        ids = 'model = "sun50iw9";\ncompatible = "allwinner,h616", "arm,sun50iw9p1";\n'
        self.assertFalse(review.board_strings(ids.replace("sun50iw9\"", "other\"")))
        for level in ("LOW", "HIGH"):
            src = ids + "bt_hostwake = <&pio PG 16 GPIO_ACTIVE_" + level + ">;\n"
            src += "/*\nbt_hostwake = <&pio PE 11 GPIO_ACTIVE_HIGH>;\n*/"
            self.assertTrue(review.board_strings(src))
            self.assertEqual(review.pin_settings(src), {"bt_hostwake": "PG16 " + level})

    def test_radio_pins_and_uart_are_independent(self):
        source = """uart_index = <0x1>;
        wlan_busnum = <2>;
        bt_wake = <&pio PG 17 GPIO_ACTIVE_HIGH>;
        wlan_hostwake = <&pio PG 15 GPIO_ACTIVE_HIGH>;
        // uart_index = <3>;
        /* bt_hostwake = <&pio PG 16 GPIO_ACTIVE_HIGH>; */"""
        self.assertEqual(review.pin_settings(source), {
            "bt_wake": "PG17 HIGH", "wlan_hostwake": "PG15 HIGH", "uart_index": 1, "wlan_busnum": 2})

    def test_id_must_belong_to_the_named_driver(self):
        header = '#define AICWF_SDIO_NAME "aicwf_sdio"'
        code = """
        static const struct sdio_device_id other[] = {{SDIO_DEVICE(0x5449, 0x0145)}};
        static const struct sdio_device_id live[] = {
            // {SDIO_DEVICE(0x5449, 0x0145)},
            {SDIO_DEVICE(0xc8a1, 0xc08d)}
        };
        static struct sdio_driver wifi = {
            .name = AICWF_SDIO_NAME,
            .id_table = live,
        };
        """
        def observed(src, hdr=header):
            return review.sdio_binding(src, hdr, "5449:0145", "AICWF_SDIO_NAME")["observed_pair"]
        self.assertFalse(observed(code))
        self.assertFalse(observed(code.replace("//", ""), header.replace("aicwf", "other")))
        self.assertTrue(observed(code.replace("//", "")))

    def test_ignore_radio_test_mode(self):
        source = ""
        for rev in ("u02", "u03"):
            source += "fw_" + rev + '[] = { [AICBSP_CPMODE_WORK] = { .bt_adid = "a.bin",'
            source += '.bt_patch = "b.bin", .bt_table = "' + rev + '.bin", .wl_fw = "fmacfw.bin" },'
            source += '[AICBSP_CPMODE_TEST] = { .wl_fw = "fmacfw_rf.bin" } };'
        tables = review.work_firmware(source)
        self.assertEqual(tables["u03"], ["a.bin", "b.bin", "u03.bin", "fmacfw.bin"])
        self.assertIn("u02.bin", tables["u02"])
        with self.assertRaises(ValueError):
            review.work_firmware(source.replace("fw_u02", "missing"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "ref"
        self.entries = {"dir/sample": ("fixture", 3, sha256(b"abc").hexdigest())}

    def test_only_new_external_directory(self):
        with patch.object(review, "urlopen", return_value=BytesIO(b"abc")) as request:
            review.fetch(self.root, self.entries)
            self.assertEqual(review.verified_files(self.root, self.entries), {"dir/sample": b"abc"})
            with self.assertRaises(FileExistsError):
                review.fetch(self.root, self.entries)
            with self.assertRaises(ValueError):
                review.fetch(review.PROJECT / "vendor", self.entries)
            request.assert_called_once_with(review.RAW + "dir/sample", timeout=30)

    def test_damage_and_links_rejected(self):
        path = self.root / "dir/sample"
        path.parent.mkdir(parents=True)
        for data in (b"abd", b"ab", b"abcd"):
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "mismatch"):
                review.verified_files(self.root, self.entries)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            review.verified_files(self.root, self.entries)
        other = self.root.parent / "outside"
        other.write_bytes(b"abc")
        path.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "linked"):
            review.verified_files(self.root, self.entries)

    def test_incorrect_download_not_written(self):
        with patch.object(review, "urlopen", return_value=BytesIO(b"abcd")):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                review.fetch(self.root, self.entries)
        self.assertFalse((self.root / "dir/sample").exists())


if __name__ == "__main__":
    unittest.main()
