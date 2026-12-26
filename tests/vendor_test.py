"""Small vendor configuration excerpts. No Android calls or image construction."""
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZipInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import review_vendor as vendor

MEDIA = b"""<MediaCodecs>
<!-- <!DOCTYPE MediaCodecs [ ]> -->
<Decoders>
 <MediaCodec name="OMX.allwinner.video.decoder.avc" type="video/avc">
  <Limit name="block-size" value="16x16"/>
  <Limit name="blocks-per-second" min="1" max="489600"/>
  <Limit name="performance-point-1920x1080" value="50"/>
 </MediaCodec>
 <MediaCodec name="c2.android.hevc.decoder"><Type name="video/hevc"/></MediaCodec>
</Decoders>
<Encoders><MediaCodec name="Encoder" type="video/avc"/></Encoders>
<Include href="media_codecs_google_video.xml"/>
</MediaCodecs>"""
PERF = b"""<MediaCodecs><Decoders>
 <MediaCodec name="OMX.allwinner.video.decoder.avc" type="video/avc" update="true">
  <Limit name="measured-frame-rate-1920x1088" range="37-182"/>
 </MediaCodec></Decoders></MediaCodecs>"""
REMOTE = "Vendor_1d5a_Product_c081.kl"
FSTAB = b"""system /system ext4 ro wait,logical,slotselect
vendor_dlkm /vendor_dlkm ext4 ro wait,logical,slotselect,first_stage_mount
/devices/platform/**/usb* auto auto defaults voldmanaged=usb:auto
# bad /other ext4 ro wait,logical
"""

class TestVendor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def run_zip(self, files):
        path = self.root / "subset.zip"
        with ZipFile(path, "w") as z:
            for name, content in files.items():
                z.writestr(name, content)
        return vendor.inspect(path)

    def test_codec_limits_not_guarantees(self):
        r = self.run_zip({"VENDOR/etc/media_codecs.xml": MEDIA,
                          "VENDOR/etc/media_codecs_performance.xml": PERF})
        avc, hevc = r["media"]["VENDOR/etc/media_codecs.xml"]["decoders"]
        self.assertEqual(avc["blocks_per_second_1080p60"], 489600)
        self.assertEqual(avc["declared_max_blocks_per_second"], 489600)
        self.assertEqual(avc["limits"]["performance-point-1920x1080"], "50")
        self.assertEqual(hevc["type"], "video/hevc")
        self.assertNotIn("blocks_per_second_1080p60", hevc)
        update, = r["media"]["VENDOR/etc/media_codecs_performance.xml"]["decoders"]
        self.assertTrue(update["update"])
        self.assertEqual(update["limits"]["measured-frame-rate-1920x1088"], "37-182")
        self.assertFalse(r["device_tested"] or r["usb_ready"])

    def test_includes_are_not_merged_across_partitions(self):
        r = self.run_zip({"vendor/etc/media_codecs.xml": MEDIA,
                          "system/etc/media_codecs_google_video.xml": MEDIA})
        self.assertEqual(r["media"]["vendor/etc/media_codecs.xml"]["missing_in_directory"],
                         ["media_codecs_google_video.xml"])
        self.assertEqual(len(r["media"]), 2)

    def test_all_five_stock_decoder_declarations(self):
        pairs = [("avc", "avc"), ("hevc", "hevc"), ("x-vnd.on2.vp9", "vp9"),
                 ("x-vnd.on2.vp8", "vp8"), ("mpeg2", "mpeg2")]
        body = "".join(f'<MediaCodec name="OMX.allwinner.video.decoder.{name}" type="video/{t}"/>'
                       for t, name in pairs)
        data = "<MediaCodecs><Decoders>" + body + "</Decoders></MediaCodecs>"
        result = self.run_zip({"media_codecs.xml": data})
        row = result["media"]["media_codecs.xml"]
        self.assertEqual(row["stock_hw_names"], {"video/"+t: "OMX.allwinner.video.decoder."+name
                                                 for t, name in pairs})
        self.assertFalse(result["device_tested"] or result["usb_ready"])

    def test_stock_name_match_requires_correct_type_and_declaration(self):
        other = b"""<MediaCodecs><Decoders>
          <MediaCodec name="OMX.allwinner.video.decoder.vp9" type="video/x-vnd.on2.vp8"/>
          <MediaCodec name="c2.allwinner.hevc.decoder" type="video/hevc"/>
          <MediaCodec name="c2.android.av1.decoder" type="video/av01"/>
          <MediaCodec name="example.decoder" type="video/dolby-vision"/>
        </Decoders></MediaCodecs>"""
        r = self.run_zip({"vendor/etc/media_codecs.xml": MEDIA,
                          "vendor/etc/media_codecs_performance.xml": PERF,
                          "system/etc/media_codecs.xml": other})["media"]
        self.assertEqual(r["vendor/etc/media_codecs.xml"]["stock_hw_names"],
                         {"video/avc":"OMX.allwinner.video.decoder.avc"})
        self.assertEqual(r["vendor/etc/media_codecs_performance.xml"]["stock_hw_names"], {})
        self.assertEqual(len(r["system/etc/media_codecs.xml"]["decoders"]), 4)
        self.assertEqual(r["system/etc/media_codecs.xml"]["stock_hw_names"], {})

    def test_tvm_right_scan_code_is_not_a_usage_or_a_test_of_the_remote(self):
        for line, status in [(b"key 106 DPAD_RIGHT", "match"),
                             (b"key 0x6a DPAD_RIGHT WAKE", "match"),
                             (b"key 106 DPAD_LEFT", "different"),
                             (b"key usage 106 DPAD_RIGHT", "not_listed")]:
            with self.subTest(line=line):
                result = self.run_zip({REMOTE:line})
                seen = result["keylayouts"][REMOTE]["observed_right"]
                self.assertEqual((seen["scan"], seen["keycode"]), (106, "KEYCODE_DPAD_RIGHT"))
                self.assertEqual(seen["comparison"], status)
                self.assertFalse(result["remote_tested"] or result["usb_ready"])

    def test_standalone_transfer_does_not_read_adjacent_files(self):
        path = self.root / "media_codecs.xml"
        path.write_bytes(MEDIA)
        (self.root / "media_codecs_google_video.xml").write_bytes(b"should not be read")
        result = vendor.inspect(path)
        self.assertEqual(list(result["hashes"]), [path.name])
        self.assertEqual(result["media"][path.name]["missing_in_directory"],
                         ["media_codecs_google_video.xml"])

    def test_flat_subset_matches_archive(self):
        data = {"media_codecs.xml": MEDIA, REMOTE: b"key 0x67 DPAD_UP WAKE\nkey usage 0xc00b2 MEDIA_RECORD\n",
                "fstab.sun50iw9p1": FSTAB, "modules.load": b"aic8800_fdrv.ko\nohci-sunxi.ko\n"}
        for name, buf in data.items():
            (self.root / name).write_bytes(buf)
        r = self.run_zip(data)
        self.assertEqual(vendor.inspect(self.root), r)
        self.assertEqual(r["keylayouts"][REMOTE]["bindings"], {"103": "DPAD_UP", "usage:786610": "MEDIA_RECORD"})
        self.assertEqual(r["fstab"]["fstab.sun50iw9p1"]["logical"], ["system","vendor_dlkm"])
        self.assertTrue(r["fstab"]["fstab.sun50iw9p1"]["usb_vold"])
        self.assertEqual(r["module_lists"]["modules.load"], ["aic8800_fdrv.ko", "ohci-sunxi.ko"])

    def test_layout_candidates_not_assumed_selected(self):
        layout = "VENDOR/usr/keylayout/" + REMOTE
        version = layout[:-3] + "_Version_0101.kl"
        r = self.run_zip({version:b"key 1 BACK", layout:b"key 2 HOME",
                          "SYSTEM/usr/keylayout/TVM_Remote_Keyboard.kl":b"key 3 POWER",
                          "VENDOR/usr/keylayout/Vendor_ffff_Product_c081.kl":b"key 3 MENU",
                          "data/usr/keylayout/"+REMOTE:b"key 5 MENU"})
        self.assertEqual(len(r["keylayouts"]), 3)
        self.assertEqual(r["keylayouts"][layout]["bindings"], {"2":"HOME"})
        self.assertEqual(r["keylayouts"][version]["bindings"], {"1":"BACK"})
        self.assertFalse(r["remote_tested"])

    def test_init_is_read_as_text_and_comments_are_ignored(self):
        path = "VENDOR/etc/init/hw/init.sun50iw9p1.rc"
        config = b"""on late-fs
            # insmod /vendor/lib/modules/sunxi-hci.ko
            insmod /vendor/lib/modules/mali_kbase.ko
            insmod /other/lib/modules/ehci-sunxi.ko
            write /some/target 1
        """
        r = self.run_zip({path:config, "VENDOR_DLKM/lib/modules/modules.load":b""})
        self.assertEqual(r["init_modules"], {path:["mali_kbase.ko"]})
        self.assertEqual(r["module_lists"]["VENDOR_DLKM/lib/modules/modules.load"], [])

    def test_link_or_zero_bytes_cannot_stand_in_for_a_module(self):
        name = "VENDOR_DLKM/lib/modules/ehci-sunxi.ko"
        entry = ZipInfo(name)
        entry.create_system = 3
        entry.external_attr = 0o120777 << 16
        for archive in ({entry:b"target"}, {name:b""}):
            self.assertEqual(self.run_zip({**archive, REMOTE:b"key 9 HOME"})["binary_paths"], [])

    def test_collect_only_relevant_binaries_without_loading(self):
        r = self.run_zip({"VENDOR_DLKM/lib/modules/5.4.125+/aic8800_fdrv.ko":b"not loaded",
                          "VENDOR/lib/egl/libGLES_mali.so":b"not loaded",
                          "VENDOR/lib64/hw/hwcomposer.apollo.so":b"not loaded",
                          "VENDOR_RAMDISK/lib/modules/ehci-sunxi.ko":b"not loaded",
                          "VENDOR_DLKM/lib/modules/garbage.ko":b"ignored",
                          "PRODUCT/aic8800_fdrv.ko":b"ignored",
                          "SYSTEM/bin/build.prop":b"private", "data/misc/bluetooth/keys":b"private"})
        self.assertEqual(len(r["binary_paths"]), 4)
        self.assertNotIn("private", str(r))
        self.assertNotIn("not loaded", str(r))

    def test_firmware_stays_under_one_root(self):
        r = self.run_zip({"vendor/etc/firmware/fmacfw.bin":b"um",
                          "VENDOR/etc/firmware/fw_adid.bin":b"x",
                          "VENDOR/etc/firmware/fw_patch.bin":b"y",
                          "VENDOR/etc/firmware/fw_patch_table.bin":b"z"})
        self.assertEqual(len(r["radio"]), 2)
        for info in r["radio"].values():
            self.assertTrue(info["missing_by_table"]["U02"])

    def test_block_bad_config(self):
        for name, data in [("media_codecs.xml",b'<!DOCTYPE x [<!ENTITY x "text">]><MediaCodecs/>'),
                           ("media_codecs.xml", b"<wrong/>"),
                           ("media_codecs.xml", MEDIA.replace(b"media_codecs_google_video",b"../secret")),
                           (REMOTE, b"key 14 HOME\nkey 0xe BACK"),
                           (REMOTE, b"x" * (1024 * 1024 + 1)),
                           ("../"+REMOTE,b"key 1 HOME")]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.run_zip({name:data})

    def test_do_not_follow_links(self):
        entry = ZipInfo("VENDOR/etc/media_codecs.xml")
        entry.create_system = 3
        entry.external_attr = 0o120777 << 16
        with self.assertRaises(ValueError):
            self.run_zip({entry:MEDIA})
        path = self.root / "secret"
        path.write_bytes(MEDIA)
        (self.root / "media_codecs.xml").symlink_to(path)
        with self.assertRaises(ValueError):
            vendor.inspect(self.root)

if __name__ == "__main__":
    unittest.main()
