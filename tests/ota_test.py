import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from review_ota import review, META, PROPS

class Review(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.zip"

    def candidate(self,extra="",device="lab",props=None):
        data=b"CrAU"+(2).to_bytes(8,"big")+(2).to_bytes(8,"big")+(1).to_bytes(4,"big")+b"ABCD"
        with ZipFile(self.path,"w") as out:
            out.writestr(META,"ota-type=AB\npre-device="+device+"\npost-build=unit\n"+extra)
            out.writestr(PROPS,props or "FILE_SIZE=28\nMETADATA_SIZE=26\n")
            out.writestr("payload.bin",data)

    def test_is_not_install_authorization(self):
        self.candidate(device="lab|second")
        r=review(self.path,"second")
        self.assertEqual([],r["blocks"])
        self.assertFalse(r["installation_allowed"])
        self.assertEqual("not checked",r["signature"])

    def test_wrong_device_or_build(self):
        self.candidate(extra="pre-build=old\npre-build-incremental=3")
        self.assertEqual(3,len(review(self.path,"other","different","4")["blocks"]))
        self.assertEqual(3,len(review(self.path)["blocks"]))

    def test_corrupt_or_unrelated(self):
        self.path.write_bytes(b"not an archive")
        self.assertTrue(review(self.path)["blocks"])
        with ZipFile(self.path,"w") as out:out.writestr("src/example","test")
        self.assertEqual("other ZIP",review(self.path)["format"])
        self.candidate(props="FILE_SIZE=0")
        self.assertEqual(2,len(review(self.path,"lab")["blocks"]))

    def test_unsafe_flags_and_duplicate_field(self):
        for line in ["ota-wipe=yes","ota-downgrade=yes","pre-device=lab","serialno=example"]:
            self.candidate(extra=line)
            self.assertTrue(review(self.path,"lab")["blocks"])

if __name__=="__main__":unittest.main()
