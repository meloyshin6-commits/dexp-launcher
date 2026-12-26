"""Tests for the engineering build path. Fixtures are not Android images."""
from io import BytesIO
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import build_dz432 as board
from review_dz432_test import fdt, vendor as vendor_boot
from ota_test import dynamic, group, manifest, write_fixture

class BoardTests(unittest.TestCase):
    layout=("dynamic_partition_list=system vendor\nsuper_partition_groups=sb\n"
            "super_sb_partition_list=system vendor\nsuper_sb_group_size=8192\n")

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.archive=self.root/"fixture.zip"
        self.base="device/test/tv/board.mk"

    def write(self, name, contents=""):
        path=self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(contents)

    def test_incomplete_platform(self):
        self.assertTrue(board.inspect_source(self.root,None))
        with self.assertRaises(ValueError):
            board.prepare(self.root,self.base)
        self.assertFalse((self.root/board.MODULE).exists())
        with self.assertRaises(ValueError):
            board.build(self.root,self.root/"out")
        self.assertFalse((self.root/"out").exists())

    def stage_files(self):
        for path in board.BASE_FILES:
            self.write(path)
        self.write(self.base,"PRODUCT_NAME := lab_fixture\n")
        self.write(board.UI/"Android.bp","fixture\n")
        # An unbuilt checkout has no bootanimation.zip. Keep the generated
        # archive in CI, but allow the isolated copy test to run without Chromium.
        self.inputs=ROOT
        if not (ROOT/"boot/bootanimation.zip").is_file():
            scratch=tempfile.TemporaryDirectory()
            self.addCleanup(scratch.cleanup)
            self.inputs=Path(scratch.name)
            for name in ("Android.bp","varden-product.mk","firmware/AndroidProducts.mk",
                         "firmware/build.sh","firmware/varden_dz432.mk.in"):
                (self.inputs/name).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/name,self.inputs/name)
            for folder in ("home","Setup","ota","systemui","overlay"):
                if (ROOT/folder).is_dir():
                    shutil.copytree(ROOT/folder,self.inputs/folder,symlinks=True)
            (self.inputs/"boot").mkdir()
            (self.inputs/"boot/bootanimation.zip").write_bytes(self.resource_fixture(
                ["desc.txt","part0/0000.png","part1/0107.png"]))
            source=patch.object(board,"SRC",self.inputs)
            source.start()
            self.addCleanup(source.stop)

    def test_missing_boot_assets_still_block_staging(self):
        self.stage_files()
        with patch.object(board,"SRC",self.root/"empty"), patch.object(board,"patch",return_value={}):
            self.assertIn("Generate boot assets with boot/build.py", board.inspect_source(self.root,self.base))
            with self.assertRaisesRegex(ValueError, "Generate boot assets"):
                board.prepare(self.root,self.base)
        self.assertFalse((self.root/board.MODULE).exists())

    def test_matching_label_does_not_make_a_platform(self):
        self.stage_files()
        self.write(self.base,"PRODUCT_MODEL := DZ-432\nTARGET_BOARD_IC := h618\n")
        missing=("build/soong/Android.bp","bionic/libc/Android.bp","system/core/init/Android.bp")
        for path in missing:
            (self.root/path).unlink()
        with patch.object(board,"patch",return_value={}):
            issues=board.inspect_source(self.root,self.base)
            for path in missing:
                self.assertIn("Missing "+path,issues)
            with self.assertRaises(ValueError):
                board.prepare(self.root,self.base)
        self.assertFalse((self.root/board.MODULE).exists())

    def test_bad_path(self):
        self.stage_files()
        for bad in ["../other.mk","/tmp/demo.mk","vendor/../test.mk",
                    "device/$(shell ignored).mk","vendor/new\nfile.mk"]:
            with patch.object(board,"patch",return_value={}):
                self.assertTrue(board.inspect_source(self.root,bad))

    def test_early_foreign_product(self):
        self.stage_files()
        with patch.object(board,"patch",return_value={}):
            for key,value in (("PRODUCT_MODEL","QUAD-CORE H618 p2"),("TARGET_BOARD_IC","h616")):
                self.write(self.base,"  "+key+" := "+value+" # not the DZ-432\n")
                with self.assertRaisesRegex(ValueError,"Incompatible "+key):
                    board.prepare(self.root,self.base)
                self.assertFalse((self.root/board.MODULE).exists())
                self.assertEqual((self.root/board.UI/"Android.bp").read_text(),"fixture\n")
            # apollo_p7 declares a blank model. A matching chipset doesn't identify the board.
            self.write(self.base,"TARGET_BOARD_IC := h618\nPRODUCT_MODEL :=   # unset\n")
            with self.assertRaisesRegex(ValueError,"Empty PRODUCT_MODEL"):
                board.prepare(self.root,self.base)
            self.assertFalse((self.root/board.MODULE).exists())
            self.write(self.base,"PRODUCT_MODEL := $(VENDOR_MODEL)\nTARGET_BOARD_IC := h618\n")
            self.assertFalse(board.inspect_source(self.root,self.base))

    def test_prepare_and_repeat(self):
        self.stage_files()
        with patch.object(board,"patch",return_value={"Android.bp":"staged\n"}):
            self.assertFalse(board.inspect_source(self.root,self.base))
            self.assertEqual((self.root/board.UI/"Android.bp").read_text(),"fixture\n")
            board.prepare(self.root,self.base)
            with self.assertRaises(ValueError):
                board.prepare(self.root,self.base)
        dest=self.root/board.MODULE
        self.assertEqual((self.root/board.UI/"Android.bp").read_text(),"staged\n")
        self.assertIn(self.base,(dest/board.MARKER).read_text())
        self.assertEqual((self.root/self.base).read_text(),"PRODUCT_NAME := lab_fixture\n")
        for path in ["boot/bootanimation.zip","home/assets/sounds/VardenLight.ogg",
                     "Setup/assets/intro/sound.webp","home/AndroidManifest.xml",
                     "firmware/AndroidProducts.mk","firmware/build.sh","Android.bp"]:
            self.assertEqual((dest/path).read_bytes(),(self.inputs/path).read_bytes())
        self.assertFalse([p for p in dest.rglob("*") if p.suffix in (".apk",".p12",".img",".jks")])

    def test_wrong_lab_before_make(self):
        self.stage_files()
        env="""
lunch(){ test "$1" = varden_dz432-userdebug; }
get_build_var(){
 case "$1" in
  TARGET_PRODUCT) echo varden_dz432 ;;
  PRODUCT_MODEL) echo DZ-432 ;;
  TARGET_ARCH) echo x86_64 ;;
  PLATFORM_SDK_VERSION) echo 31 ;;
  AB_OTA_UPDATER|PRODUCT_USE_DYNAMIC_PARTITIONS) echo true ;;
  PRODUCT_CHARACTERISTICS) echo tv ;;
 esac
}
m(){ touch SHOULD_NOT_BUILD; }
"""
        self.write("build/envsetup.sh",env)
        process=subprocess.run(["bash",str(ROOT/"firmware/build.sh"),str(self.root/"out")],
                 cwd=self.root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.assertEqual(process.returncode,2)
        self.assertIn("ARM",process.stderr)
        self.assertFalse((self.root/"SHOULD_NOT_BUILD").exists())

    def test_build_requests_full_ota_and_collects_exact_pair(self):
        # A shell double for envsetup verifies build goal and output selection only.
        self.stage_files()
        self.write("build/envsetup.sh", """
lunch(){ export ANDROID_PRODUCT_OUT="$OUT_DIR/target/product/lab"; }
get_build_var(){
 case "$1" in
  TARGET_PRODUCT) echo varden_dz432 ;;
  PRODUCT_MODEL) echo "${MOCK_PRODUCT_MODEL:-DZ-432}" ;;
  TARGET_ARCH) echo arm ;;
  PLATFORM_SDK_VERSION) echo 31 ;;
  AB_OTA_UPDATER|PRODUCT_USE_DYNAMIC_PARTITIONS) echo true ;;
  PRODUCT_CHARACTERISTICS) echo nosdcard,tv ;;
 esac
}
m(){
  [[ " $* " == *" target-files-package "* && " $* " == *" otapackage "* && " $* " == *" dist "* ]] || exit 3
  mkdir -p "$DIST_DIR" "$ANDROID_PRODUCT_OUT"
  cp fixture.zip "$DIST_DIR/varden_dz432-target_files-fixture.zip"
  cp pair.zip "$ANDROID_PRODUCT_OUT/varden_dz432-ota-$TAG.zip"
}
""")
        self.write(board.MODULE/board.MARKER,"fixture")
        self.write(board.MODULE/"firmware/build.sh",(ROOT/"firmware/build.sh").read_text())
        self.stage_zip()
        write_fixture(self.root/"pair.zip", "post-sdk-level=31\npost-build-incremental=42\n")
        from os import environ
        wrong = self.root/"foreign"
        process=subprocess.run(["bash",str(ROOT/"firmware/build.sh"),str(wrong)],
            cwd=self.root,env={**environ,"MOCK_PRODUCT_MODEL":"orangepizero3","TAG":"fixture"},
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.assertEqual(process.returncode,2)
        self.assertIn("PRODUCT_MODEL",process.stderr)
        self.assertFalse(wrong.exists())
        with patch.dict(environ,TAG="fixture"):
            result=board.build(self.root,self.root/"good")
            self.assertEqual(result["issues"],[])
            self.assertTrue(result["ota"]["hashes_match"])
            self.assertFalse(result["usb_ready"])
            self.assertFalse(result["ota"]["installation_allowed"])
            self.assertTrue((self.root/"good/inspection.json").is_file())
        with patch.dict(environ,TAG="unrelated"):
            with self.assertRaises((ValueError,subprocess.CalledProcessError)):
                board.build(self.root,self.root/"bad")

    def test_mixed_builds_and_incrementals_are_rejected(self):
        self.stage_zip()
        write_fixture(self.root/"pair.zip","post-sdk-level=31\npost-build-incremental=42",
                      metadata=manifest(["boot","system"]))
        self.assertIn("OTA: partition set differs from target files",
                      board.review(self.archive,self.root/"pair.zip")["issues"])
        for field in ("post-sdk-level=33\npost-build-incremental=42",
                      "post-sdk-level=31\npost-build-incremental=23",
                      "post-sdk-level=31\npost-build-incremental=42\npre-build-incremental=5",
                      "post-sdk-level=31\npost-build-incremental=42\nota-wipe=yes"):
            with self.subTest(field=field):
                write_fixture(self.root/"pair.zip",field)
                self.assertTrue(board.review(self.archive,self.root/"pair.zip")["issues"])
        for prop,value in (("ro.product.product.device","notlab"),
                           ("ro.build.fingerprint","unrelated"),
                           ("ro.product.product.model","Not-DZ")):
            with self.subTest(prop=prop):
                self.stage_zip({"PRODUCT/etc/build.prop":"ro.varden.tv.version=0.11\n"
                                +prop+"="+value})
                write_fixture(self.root/"pair.zip","post-sdk-level=31\npost-build-incremental=42")
                self.assertTrue(board.review(self.archive,self.root/"pair.zip")["issues"])

    def resource_fixture(self,names):
        stream=BytesIO()
        with ZipFile(stream,"w") as archive:
            for name in names:
                archive.writestr(name,"fixture")
        return stream.getvalue()

    def stage_zip(self,edits=None):
        members={"META/misc_info.txt":"ab_update=true\nuse_dynamic_partitions=true",
                 "META/dynamic_partitions_info.txt": self.layout,
                 "META/ab_partitions.txt":"\n".join(board.IMAGES),
                 "SYSTEM/bin/update_engine":b"fixture",
                 "SYSTEM/bin/update_verifier":b"fixture",
                 "VENDOR/etc/vintf/manifest.xml":('<manifest type="device"><hal format="hidl">'
                    '<name>android.hardware.boot</name><fqname>@1.2::IBootControl/default</fqname>'
                    '</hal></manifest>'),
                 "SYSTEM/build.prop":("ro.build.version.sdk=31\nro.product.cpu.abilist=armeabi-v7a,armeabi\n"
                     "ro.build.version.incremental=42\nro.system.build.fingerprint=unit\n"),
                 "PRODUCT/etc/build.prop":"ro.varden.tv.version=0.11",
                 "VENDOR/build.prop":"ro.product.vendor.model=DZ-432\nro.product.vendor.device=lab",
                 "SYSTEM/media/bootanimation.zip":self.resource_fixture(
                     ["desc.txt","part0/0000.png","part1/0107.png"]),
                 "SYSTEM/media/audio/notifications/VardenLight.ogg":b"test",
                 "SYSTEM_EXT/priv-app/SystemUI/SystemUI.apk":b"test",
                 "PRODUCT/app/VardenTVHome/VardenTVHome.apk":self.resource_fixture(
                     ["AndroidManifest.xml","assets/index.html","assets/ui.js",
                      "assets/intro/sound.webp","assets/sounds/VardenLight.ogg"]),
                 "PRODUCT/app/VardenFirstRun/VardenFirstRun.apk":self.resource_fixture(
                     ["AndroidManifest.xml","assets/intro/remote.webp",
                      "assets/intro/clock.webp","assets/intro/done.webp"])}
        for k in board.IMAGES:members["IMAGES/"+k+".img"]=b"fixture"
        members["IMAGES/vendor_boot.img"]=vendor_boot(fdt(emmc_status=b"okay\0"))
        members["IMAGES/dtbo.img"]=fdt(overlay=True,pmic=b"x-powers,axp1530\0")
        for k in board.ICONS:members["PRODUCT/media/audio/ui/"+k]=b"fixture"
        members.update(edits or {})
        with ZipFile(self.archive,"w") as z:
            for name,data in members.items():
                if data is not None:z.writestr(name,data)
        return board.review(self.archive)

    def test_no_implicit_authorization(self):
        r=self.stage_zip()
        self.assertEqual(r["issues"],[])
        self.assertFalse(r["usb_ready"])
        self.assertEqual(r["restore"],"untested")
        self.assertEqual(r["signature"],"unverified")

    def test_aw869a_vendor_inventory_is_separate_from_target_identity(self):
        base="VENDOR/etc/firmware/"
        files={base+name:b"fixture" for name in (
            "fmacfw.bin","fw_adid.bin","fw_patch.bin","fw_patch_table.bin")}
        files["VENDOR/lib/modules/aic8800_fdrv.ko"]=b"fixture"
        files["PRODUCT/etc/firmware/fw_adid_u03.bin"]=b"other product"
        files["SYSTEM/vendor/etc/firmware/fw_patch_u03.bin"]=b"separate root"
        r=self.stage_zip(files)
        self.assertEqual(r["physical_target"]["pcb"],"JH-H618-DZ-432-B4-V1.0")
        self.assertEqual(r["board_revision"],"unverified")
        self.assertEqual(r["radio_modules"],["aic8800_fdrv.ko"])
        self.assertEqual(r["radio_firmware"][base]["missing_by_table"]["U02"],[])
        self.assertNotIn("fw_patch_u03.bin",r["radio_firmware"][base]["files"])
        self.assertNotIn("fw_adid_u03.bin",r["radio_firmware"][base]["files"])
        self.assertTrue(r["radio_firmware"]["SYSTEM/vendor/etc/firmware/"]["warnings"])
        self.assertEqual(r["radio_firmware"][base]["chip_revision"],"unknown")
        self.assertFalse(r["usb_ready"])
        self.assertEqual(self.stage_zip()["radio_firmware"],{})

    def test_radio_payload_bounds(self):
        for data in (b"",bytes((4<<20)+1)):
            r=self.stage_zip({"VENDOR/etc/firmware/fmacfw.bin":data})
            self.assertTrue(any("fmacfw.bin" in reason for reason in r["issues"]))

    def test_packaged_dtb_is_checked_even_with_correct_model(self):
        report=self.stage_zip()
        self.assertFalse(report["board_trees"]["overlays_applied"])
        self.assertNotIn("must-not-be-emitted", str(report))
        for member, data, error in [
            ("vendor_boot", b"empty", "Expected vendor_boot"),
            ("vendor_boot", vendor_boot(fdt()), "eMMC controller disabled"),
            ("dtbo", fdt(overlay=True), "Overlay changes power controller"),
            ("dtbo", fdt(), "Unrecognized overlay structure"),
            ("dtbo", b"broken", "Invalid DT")]:
            with self.subTest(member=member,error=error):
                report=self.stage_zip({"IMAGES/"+member+".img":data})
                self.assertTrue(any(error in s for s in report["issues"]), report["issues"])
                self.assertFalse(report["usb_ready"])

    def driver_files(self):
        return {"META/dynamic_partitions_info.txt":
                     "dynamic_partition_list=vendor system vendor_dlkm\nsuper_partition_groups=sb\n"
                     "super_sb_partition_list=system vendor vendor_dlkm\nsuper_sb_group_size=8192\n",
                "META/ab_partitions.txt":" ".join(board.IMAGES+("vendor_dlkm",)),
                "IMAGES/vendor_dlkm.img":b"driver fixture",
                "VENDOR/etc/fstab.sun50iw9p1":"vendor_dlkm /vendor_dlkm ext4 ro wait,logical,slotselect",
                "VENDOR_DLKM/lib/modules/modules.load":"ehci-sunxi.ko\naic8800_fdrv.ko",
                "VENDOR_DLKM/lib/modules/ehci-sunxi.ko":b"test",
                "VENDOR_DLKM/lib/modules/aic8800_fdrv.ko":b"test"}

    def test_driver_partition_consistency(self):
        files=self.driver_files()
        result=self.stage_zip(files)
        self.assertFalse(result["issues"])
        self.assertEqual(result["return_path"]["dynamic_groups"],
                         {"sb":["system","vendor","vendor_dlkm"]})
        self.assertEqual(result["drivers"]["unresolved_modules"], [])
        self.assertFalse(result["usb_ready"])
        key="META/dynamic_partitions_info.txt"
        for change in ({"IMAGES/vendor_dlkm.img":None},
                       {"META/ab_partitions.txt":" ".join(board.IMAGES)},
                       {key:files[key].replace("vendor system vendor_dlkm","vendor system")},
                       {key:files[key].replace("system vendor vendor_dlkm","system vendor")},
                       {key:files[key].replace("system vendor vendor_dlkm","system vendor system")},
                       {key:files[key].replace("groups=sb","groups=sb sb")},
                       {key:files[key].replace("8192","unknown")},
                       {"VENDOR_DLKM/lib/modules/ehci-sunxi.ko":None,
                        "VENDOR_RAMDISK/lib/modules/ehci-sunxi.ko":b"different tree"}):
            with self.subTest(change=change):
                self.assertTrue(self.stage_zip({**files,**change})["issues"])
        self.assertTrue(self.stage_zip({"VENDOR/etc/fstab.sun50iw9p1":
            "vendor_dlkm /vendor_dlkm ext4 ro wait,logical,slotselect"})["issues"])

    def test_graphics_init_uses_vendor_module_directory(self):
        files=self.driver_files()
        init="VENDOR/etc/init/hw/init.sun50iw9p1.rc"
        files[init]="on late-fs\n    insmod /vendor/lib/modules/mali_kbase.ko"
        files["VENDOR_RAMDISK/lib/modules/mali_kbase.ko"]=b"wrong"
        r=self.stage_zip(files)
        self.assertEqual(r["drivers"]["unconfirmed_init_modules"],[init+": mali_kbase.ko"])
        files["VENDOR_DLKM/lib/modules/mali_kbase.ko"]=b"test"
        self.assertFalse(self.stage_zip(files)["drivers"]["unconfirmed_init_modules"])
        self.assertTrue(self.stage_zip({"META/dynamic_partitions_info.txt": None})["issues"])

    def test_compare_driver_groups_inside_full_ota(self):
        self.stage_zip(self.driver_files())
        ota=self.root/"paired.zip"
        for wire,ok in [(dynamic(group("sb",["vendor_dlkm","vendor","system"])),True),
                        (dynamic(group("sb",["vendor","system"])),False),
                        (dynamic(group("sb",["vendor","system","vendor_dlkm"],b"\x01")),False),
                        (dynamic(),False)]:
            write_fixture(ota,"post-sdk-level=31\npost-build-incremental=42",
                          metadata=manifest(board.IMAGES+("vendor_dlkm",))+wire)
            report=board.review(self.archive,ota)
            self.assertEqual(not report["issues"],ok,report)
            self.assertFalse(report["usb_ready"])

    def test_runtime_snapshot_properties(self):
        vendor="ro.product.vendor.model=DZ-432\nro.product.vendor.device=lab\n"
        for prop in ("ro.virtual_ab.enabled","ro.virtual_ab.compression.enabled"):
            for value in ("true","maybe"):
                result=self.stage_zip({"VENDOR/build.prop":vendor+prop+"="+value})
                self.assertIn("Inconsistent snapshot property: "+prop,result["issues"])
        report=self.stage_zip({"VENDOR/build.prop":vendor+"ro.virtual_ab.enabled=true",
            "META/dynamic_partitions_info.txt":self.layout+"virtual_ab=true","SYSTEM/bin/bootctl":b"fixture"})
        self.assertFalse(report["issues"])
        self.assertTrue(report["return_path"]["bootctl_present"])
        self.assertFalse(report["return_path"]["fallback_tested"])

    def test_incomplete_return_path(self):
        vendor="VENDOR/etc/vintf/manifest.xml"
        for edits in [{vendor:None}, {vendor:"broken"},
                      {vendor:'<manifest type="device"><hal><name>android.hardware.boot</name></hal></manifest>'},
                      {"SYSTEM/bin/update_engine":None}, {"SYSTEM/bin/update_verifier":None},
                      {"META/ab_partitions.txt":" ".join(board.IMAGES+("bootloader",))},
                      {"META/ab_partitions.txt":" ".join(board.IMAGES+("boot",))},
                      {"META/dynamic_partitions_info.txt":"virtual_ab_compression=true"},
                      {"META/misc_info.txt":"ab_update=true\nuse_dynamic_partitions=true\nvirtual_ab=true",
                       "META/dynamic_partitions_info.txt":"virtual_ab=false"}]:
            with self.subTest(edits=edits):
                self.assertTrue(self.stage_zip(edits)["issues"])
        result=self.stage_zip({vendor:None,"ODM/etc/vintf/manifest/boot.xml":
            '<manifest type="device"><hal><name>android.hardware.boot</name>'
            '<interface><name>IBootControl</name><instance>default</instance></interface></hal></manifest>'})
        self.assertFalse(result["issues"])
        self.assertFalse(result["return_path"]["fallback_tested"])

    def test_payload_and_board_snapshot_agreement(self):
        self.stage_zip({"META/dynamic_partitions_info.txt":self.layout+"virtual_ab=true"})
        base=group("sb",["system","vendor"])
        for suffix,ok in [(b"",False),(dynamic(base),False),
                          (dynamic(base,snapshot=True),True),
                          (dynamic(base+b"\x18\x01",snapshot=True),False)]:
            with self.subTest(suffix=suffix):
                update=self.root/"pair.zip"
                write_fixture(update,"post-sdk-level=31\npost-build-incremental=42",
                              metadata=manifest(board.IMAGES)+suffix)
                report=board.review(self.archive,update)
                self.assertEqual(not report["issues"],ok,report)
                self.assertFalse(report["usb_ready"])

    def test_reject_incomplete_or_wrong_platform(self):
        for edits in [{"SYSTEM/build.prop":"ro.build.version.sdk=31\nro.product.cpu.abilist=x86_64"},
                      {"VENDOR/build.prop":"ro.product.vendor.model=Other-H618"},
                      {"SYSTEM/media/bootanimation.zip":b"renamed file"},
                      {"PRODUCT/app/VardenTVHome/VardenTVHome.apk":self.resource_fixture(["AndroidManifest.xml"])},
                      {"PRODUCT/app/Launcher3/Launcher3.apk":b"test"},
                      {"IMAGES/vendor_boot.img":None},{"IMAGES/dtbo.img":b""},
                      {"META/ab_partitions.txt":"system\nvendor"},
                      {"PRODUCT/app/VardenFirstRun/VardenFirstRun.apk":None},
                      {"PRODUCT/priv-app/Provision/Provision.apk":b"test"},
                      {"META/misc_info.txt":"ab_update=false"},
                      {"PRODUCT/etc/build.prop":"ro.varden.tv.version=0.10"},
                      {"SYSTEM/build.prop":"ro.build.version.sdk=33\nro.product.cpu.abilist=arm64-v8a"}]:
            with self.subTest(edits=edits):
                r=self.stage_zip(edits)
                self.assertTrue(r["issues"])
                self.assertFalse(r["usb_ready"])

    def test_wrong_file(self):
        self.archive.write_bytes(b"not an Android zip")
        for f in [self.archive,ROOT/"boot/bootanimation.zip"]:
            self.assertTrue(board.review(f)["issues"])

if __name__=="__main__":unittest.main()
