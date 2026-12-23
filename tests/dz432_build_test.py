"""Tests for the engineering build path. Fixtures are not Android images."""
from io import BytesIO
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

class BoardTests(unittest.TestCase):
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

    def test_bad_path(self):
        self.stage_files()
        for bad in ["../other.mk","/tmp/demo.mk","vendor/../test.mk",
                    "device/$(shell ignored).mk","vendor/new\nfile.mk"]:
            with patch.object(board,"patch",return_value={}):
                self.assertTrue(board.inspect_source(self.root,bad))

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
            self.assertEqual((dest/path).read_bytes(),(ROOT/path).read_bytes())
        self.assertFalse([p for p in dest.rglob("*") if p.suffix in (".apk",".p12",".img",".jks")])

    def test_wrong_lab_before_make(self):
        self.stage_files()
        env="""
lunch(){ test "$1" = varden_dz432-userdebug; }
get_build_var(){
 case "$1" in
  TARGET_PRODUCT) echo varden_dz432 ;;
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

    def resource_fixture(self,names):
        stream=BytesIO()
        with ZipFile(stream,"w") as archive:
            for name in names:
                archive.writestr(name,"fixture")
        return stream.getvalue()

    def stage_zip(self,edits=None):
        members={"META/misc_info.txt":"ab_update=true\nuse_dynamic_partitions=true",
                 "META/ab_partitions.txt":"\n".join(board.IMAGES),
                 "SYSTEM/build.prop":"ro.build.version.sdk=31\nro.product.cpu.abilist=armeabi-v7a,armeabi\n",
                 "PRODUCT/etc/build.prop":"ro.varden.tv.version=0.11",
                 "VENDOR/build.prop":"ro.product.vendor.model=DZ-432",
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
