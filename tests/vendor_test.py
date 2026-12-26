"""Small vendor configuration excerpts. No Android calls or image construction."""
import sys
from hashlib import sha256
from struct import pack, pack_into
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile, ZipInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import review_vendor as vendor
import stock_dz432 as stock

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


def example_elf(metadata=None, wide=True, versions=None):
    """An ELF header and minimal sections for module metadata."""
    head, size, arch = (64, 64, 183) if wide else (52, 40, 40)
    count = 3 if versions is None else 4
    buf = bytearray(head + count * size)
    buf[:7] = b"\x7fELF" + bytes([2 if wide else 1, 1, 1])
    pack_into("<HHI", buf, 16, 3 if metadata is None else 1, arch, 1)
    pack_into("<H", buf, 52 if wide else 40, head)
    if metadata is None:
        return bytes(buf)
    pack_into("<Q" if wide else "<I", buf, 40 if wide else 32, head)
    pack_into("<HHH", buf, 58 if wide else 46, size, count, 1)
    names = b"\0.shstrtab\0.modinfo\0__versions\0"
    sections = [(1, 3, names), (11, 1, metadata)]
    if versions is not None:
        sections.append((names.index(b"__versions"), 1, versions))
    for i, (name, kind, section) in enumerate(sections, 1):
        start = head + i * size
        pack_into("<II", buf, start, name, kind)
        pack_into("<QQ" if wide else "<II", buf, start + (24 if wide else 16), len(buf), len(section))
        buf.extend(section)
    return bytes(buf)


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

    def test_diagnostics_copy_and_filtered_hashes_only(self):
        header = b"VARDEN 2.0 | Files read locally.\n"
        xml, cfg = "vendor/etc/media_codecs.xml", "vendor/etc/hwinfo.conf"
        digest = sha256(MEDIA).hexdigest()
        row = f"{xml} | copy | {digest}\n{cfg} | filtered | {sha256(b'filtered').hexdigest()}\n"
        row += f"vendor/lib/egl/libGLES_mali.so | hash only | {digest}\n"
        row += "vendor/lib/modules/other.ko | unavailable\n"
        files = {"Varden-Report.txt": b"report", "SHA256.txt": header + row.encode(),
                 xml: MEDIA, cfg: b"filtered"}
        result = self.run_zip(files)
        check = result["diagnostics_integrity"]
        self.assertEqual(check["verified_copies"], 2)
        self.assertEqual(check["entries"]["hash only"], 1)
        self.assertFalse(result["factory_origin_verified"])
        for patch_files in ({cfg: b"changed"}, {xml: b"changed"},
                            {"vendor/lib/egl/libGLES_mali.so": MEDIA}, {"extra": b"other"},
                            {"SHA256.txt": header + (row * 2).encode()},
                            {"SHA256.txt": header + row.replace(cfg, "../path").encode()}):
            with self.assertRaises(ValueError):
                self.run_zip({**files, **patch_files})
        for missing in (cfg, "SHA256.txt"):
            with self.assertRaises(ValueError):
                self.run_zip({p: data for p, data in files.items() if p != missing})

    def test_symbol_versions_are_local_to_each_module_directory(self):
        def module(crc, other=b""):
            return example_elf(b"vermagic=5.4.125+ SMP modversions aarch64\0",
                               versions=pack("<Q56s", crc, b"module_layout") + other)
        path = "vendor/lib/modules/"
        for crc in (9, 10):
            result = self.run_zip({
                path+"aic8800_bsp.ko": module(9, pack("<Q56s", 8, b"other")),
                path+"sunxi_rfkill.ko": module(crc),
                path+"r8152.ko": module(crc, b"broken"),
                "system/lib/modules/r8152.ko": module(11),
                path+"modules.load": b"sunxi_rfkill.ko\n",
            })
            self.assertEqual(result["module_lists"][path+"modules.load"], ["sunxi_rfkill.ko"])
            self.assertEqual(result["module_symbol_crcs"][path[:-1]],
                             dict(modules_with_versions=2, shared=1, distinct=2,
                                  conflicts=int(crc != 9), compared_to_kernel=False))
            self.assertEqual(result["driver_metadata"][path+"r8152.ko"]["symbol_crc_status"],
                             "unsupported_or_invalid")
            self.assertEqual(result["module_symbol_crcs"]["system/lib/modules"]["shared"], 0)
        duplicate = pack("<Q56s", 7, b"duplicate") * 2
        for section in (duplicate, b"X"*64, pack("<Q56s", 1 << 40, b"name")):
            with self.assertRaises(ValueError):
                stock.symbol_crcs(section)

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

    def test_separate_build_and_vendor_identifiers_never_certify_a_board(self):
        system = "\n".join(k+"="+v for k,v in stock.SYSTEM_PROPS.items())
        system += "\nro.build.fingerprint=app-label\nro.serialno=PRIVATE\n"
        vendor_prop = "ro.vendor.build.fingerprint=vendor-label\n"
        with patch.object(stock, "BUILD_FP", sha256(b"app-label").hexdigest()), \
                patch.object(stock, "VENDOR_FP", sha256(b"vendor-label").hexdigest()):
            files = {"SYSTEM/build.prop":system, "VENDOR/build.prop":vendor_prop}
            result = self.run_zip(files)
            self.assertEqual(result["stock_label_pair"], "labels_match")
            self.assertNotIn("PRIVATE", str(result))
            self.assertNotIn("vendor-label", str(result))
            self.assertFalse(result["factory_origin_verified"] or result["device_tested"])
            self.assertEqual(self.run_zip({"build.prop":system+vendor_prop})["stock_label_pair"], "incomplete")
            files["VENDOR/build.prop"] = vendor_prop.replace("vendor-label","app-label")
            self.assertEqual(self.run_zip(files)["stock_label_pair"], "different_or_conflicting")
            files["SYSTEM/vendor/build.prop"] = vendor_prop
            self.assertEqual(self.run_zip(files)["stock_label_pair"], "ambiguous_roots")

    def test_fingerprint_derivation_requires_all_fields_from_one_file(self):
        data = "\n".join(k+"="+str(i) for i,k in enumerate(stock.FP_PARTS)).encode()
        with patch.object(stock, "BUILD_FP", sha256(b"0/1/2:3/4/5:6/7").hexdigest()):
            def compare(buf):
                return stock.compare_props("system/build.prop", buf)["comparisons"]["build_fingerprint"]
            self.assertEqual(compare(data), "match")
            self.assertEqual(compare(data+b"\nro.build.fingerprint=other"), "different")
            self.assertEqual(compare(data+b"\nro.product.brand=other"), "unavailable")
            self.assertEqual(compare(b"ro.system.build.fingerprint=0/1/2:3/4/5:6/7"), "unavailable")

    def test_properties_are_scoped_and_conflicts_are_visible(self):
        report = self.run_zip({"VENDOR/build.prop":"ro.build.fingerprint=x",
                              "SYSTEM/build.prop":"ro.build.display.id=a\nro.build.display.id=b\n",
                              "data/build.prop":"private"})
        self.assertEqual(report["stock_label_pair"], "different_or_conflicting")
        self.assertEqual(len(report["stock_properties"]), 2)
        self.assertEqual(report["stock_properties"]["VENDOR/build.prop"]["comparisons"],
                         {"vendor_fingerprint":"unavailable"})

    def test_module_metadata_specific_sdio_pair_and_dependencies(self):
        path = "VENDOR_DLKM/lib/modules/aic8800_fdrv.ko"
        meta = (b"vermagic=5.4.125+ SMP modversions aarch64\0name=aic8800_fdrv\0"
                b"depends=aic8800_bsp,cfg80211\0alias=sdio:c*v5449d0145*\0")
        row = self.run_zip({path:example_elf(meta)})["driver_metadata"][path]
        self.assertEqual((row["architecture"], row["release_comparison"]), ("aarch64", "match"))
        self.assertEqual(row["observed_id"], "listed")
        self.assertTrue(row["modversions"])
        self.assertEqual(row["internal_name"], "match")
        self.assertEqual(row["depends"], ["aic8800_bsp","cfg80211"])
        self.assertFalse(row["compatibility_verified"])
        row = stock.driver_info("aic8800_bsp.ko", example_elf(meta))
        self.assertEqual((row["observed_id"], row["internal_name"]), ("not_explicit", "different"))

    def test_broad_alias_and_other_kernel_are_not_exact_matches(self):
        path = self.root / "aic8800_bsp.ko"
        path.write_bytes(example_elf(b"vermagic=4.9.191 SMP\0alias=sdio:c07v*d*\0", False))
        row = vendor.inspect(path)["driver_metadata"][path.name]
        self.assertEqual((row["architecture"],row["kernel_release"]), ("arm","4.9.191"))
        self.assertEqual((row["release_comparison"],row["observed_id"]), ("different","not_explicit"))
        self.assertFalse(row["compatibility_verified"])

    def test_invalid_elf_and_decoy_strings_are_not_evidence(self):
        module = example_elf(b"vermagic=5.4.125+\0")
        for data in (module[:-1], module.replace(b".modinfo", b".unknown"), b"vermagic=5.4.125+\0",
                     example_elf(b"vermagic=5.4.125+\0vermagic=4.9\0"),
                     example_elf(None), module[:40] + b"\xff"*8 + module[48:]):
            result = stock.driver_info("r8152.ko", data)
            self.assertEqual(result["status"], "unreadable_or_unsupported")
            self.assertNotIn("kernel_release", result)

    def test_library_header_compared_only_with_its_directory(self):
        paths = ("VENDOR/lib/libbt-aic.so","VENDOR/lib64/egl/libGLES_mali.so")
        data = example_elf(None, False)
        report = self.run_zip(dict.fromkeys(paths,data))["driver_metadata"]
        self.assertEqual([report[p]["directory_class"] for p in paths], ["match", "different"])
        self.assertFalse(any(report[p]["compatibility_verified"] for p in paths))

    def test_builtin_network_driver_is_not_a_request_for_a_loadable_file(self):
        root = "VENDOR_DLKM/lib/modules/"
        result = self.run_zip({root+"modules.builtin":b"kernel/drivers/net/usb/r8152.ko\n",
                               root+"modules.load":b"aic8800_fdrv.ko\n"})
        self.assertEqual(result["builtin_lists"], {root+"modules.builtin":["r8152.ko"]})
        self.assertEqual(result["module_lists"], {root+"modules.load":["aic8800_fdrv.ko"]})
        self.assertEqual(result["binary_paths"], [])

    def test_module_limits_are_explicit_in_both_readers(self):
        files = {"aic8800_bsp.ko":b"x"*8, "aic8800_fdrv.ko.xz":b"compressed"}
        for name,data in files.items():
            (self.root / name).write_bytes(data)
        with patch.object(vendor, "DRIVER_BUDGET", 4):
            a = self.run_zip(files)
            self.assertEqual(a, vendor.inspect(self.root))
            self.assertEqual([m["status"] for m in a["driver_metadata"].values()],
                             ["size_limit","compressed_not_inspected"])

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
