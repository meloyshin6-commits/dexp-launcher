import sys
import base64
import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from review_ota import review, META, PROPS, manifest_info

def manifest(names, minor=0, partial=False):
    head=bytes([0x60, minor, 0x80, 1, int(partial)])
    return head+b"".join(bytes([0x6a,len(n)+2,10,len(n)])+n.encode() for n in names)

def group(name, parts, size=b"\x80\x40"):
    # Small protobuf fixtures, each message fits a one-byte length.
    def field(tag, raw):
        assert len(raw) < 128
        return bytes([tag, len(raw)]) + raw
    body = field(10, name.encode()) + b"\x10" + size
    return field(10, body + b"".join(field(26, part.encode()) for part in parts))

def dynamic(*groups, snapshot=False):
    raw = b"".join(groups) + bytes([16, int(snapshot)])
    assert len(raw) < 128
    return bytes([122, len(raw)]) + raw

def write_fixture(path, extra="", device="lab", props=None, damage=None,
                  compression=ZIP_STORED, data_len=1, padding=False, metadata=None, extra_props=""):
    # Invented bytes for the streaming and envelope tests. No valid partition data.
    if metadata is None:
        metadata=manifest(("boot","vendor_boot","dtbo","vbmeta","system","vendor"))+dynamic(
            group("sb",["system","vendor"]))
    if padding:
        metadata+=b"\x92\x01\x80\x80\x40"+b"X"*1048576
    prefix=(b"CrAU"+(2).to_bytes(8,"big")+len(metadata).to_bytes(8,"big")
            +(1).to_bytes(4,"big")+metadata)
    data=prefix+b"S"+b"B"*data_len
    encoded=lambda b:base64.b64encode(hashlib.sha256(b).digest()).decode()
    if props is None:
        props=(f"FILE_SIZE={len(data)}\nMETADATA_SIZE={len(prefix)}\n"
               f"FILE_HASH={encoded(data)}\nMETADATA_HASH={encoded(prefix)}\n")
    elif props=="sizes-only":
        props=f"FILE_SIZE={len(data)}\nMETADATA_SIZE={len(prefix)}\n"
    if damage is not None:
        body=bytearray(data)
        body[damage]^=1
        data=bytes(body)
    with ZipFile(path,"w") as out:
        out.writestr(META,"ota-type=AB\npre-device="+device+"\npost-build=unit\n"+extra)
        out.writestr(PROPS,props+extra_props)
        out.writestr("payload.bin",data,compress_type=compression)

class Review(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.zip"

    def candidate(self,extra="",device="lab",props=None):
        write_fixture(self.path,extra,device,props)

    def test_stream_integrity_covers_header_and_body(self):
        for damage in (None,24,-1):
            with self.subTest(damage=damage):
                write_fixture(self.path,damage=damage,data_len=1048589,padding=True)
                result=review(self.path,"lab")
                self.assertEqual(result["hashes_match"],damage is None)
                self.assertEqual(bool(result["blocks"]),damage is not None)
                self.assertEqual("METADATA_HASH mismatch" in result["blocks"],damage==24)
                self.assertFalse(result["installation_allowed"])

    def test_require_payload_hashes_and_stored_format(self):
        self.candidate(props="sizes-only")
        self.assertIn("FILE_HASH mismatch",review(self.path,"lab")["blocks"])
        write_fixture(self.path,compression=ZIP_DEFLATED)
        self.assertFalse(review(self.path,"lab")["hashes_match"])

    def test_partition_manifest(self):
        self.assertEqual(manifest_info(manifest(["boot","vendor"]))["partitions"],["boot","vendor"])
        for malformed in (b"", b"\x80"*12, b"\x6a\x50\x10", b"\x6a\x01\x0a",
                          manifest(["boot","boot"]), manifest([".."]), manifest([""])):
            with self.assertRaises(ValueError):
                manifest_info(malformed)
        for meta in (manifest(["boot"],minor=6),manifest(["boot"],partial=True)):
            write_fixture(self.path,metadata=meta)
            self.assertTrue(review(self.path,"lab")["blocks"])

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

    def test_partition_group_tables(self):
        system = group("sb", ["system", "vendor_dlkm"])
        other = group("apps", ["product"])
        base = manifest(["system", "vendor_dlkm", "product", "boot"])
        table = manifest_info(base+dynamic(system, other, snapshot=True))
        self.assertEqual(table["dynamic_groups"], {"sb":["system","vendor_dlkm"],"apps":["product"]})
        self.assertEqual(table["group_sizes"]["sb"], 8192)
        self.assertTrue(table["snapshot_enabled"])
        for bad in (dynamic(system,system), dynamic(system,group("apps",["vendor_dlkm"])),
                    dynamic(group("sb",["x","x"])), dynamic(group("../sb",["system"])),
                    dynamic(group("sb",["../vendor"])), dynamic(b"\x0a\x01\x00"),
                    dynamic(b"\x08\x01"), dynamic(group("sb",["system"],b"\x01\x10\x02"))):
            with self.subTest(case=bad), self.assertRaises(ValueError):
                manifest_info(base+bad)

    def test_snapshot_metadata(self):
        base=manifest(["system"])
        self.assertFalse(manifest_info(base)["has_dynamic_metadata"])
        m=manifest_info(base+b"\x7a\x04\x10\x01\x18\x01")
        self.assertTrue(m["snapshot_enabled"] and m["vabc_enabled"])
        for bad in (b"\x7a\x02\x10\x02", b"\x7a\x02\x18\x01",
                    b"\x7a\x04\x10\x01\x10\x01",b"\x7a\x00\x7a\x00"):
            with self.assertRaises(ValueError): manifest_info(base+bad)

    def test_payload_wipe_and_handoff(self):
        for line in ("POWERWASH=1","POWERWASH=yes","SWITCH_SLOT_ON_REBOOT=0"):
            write_fixture(self.path,extra_props=line)
            self.assertTrue(review(self.path,"lab")["blocks"])
        write_fixture(self.path,extra_props="POWERWASH=0\nSWITCH_SLOT_ON_REBOOT=1")
        self.assertFalse(review(self.path,"lab")["blocks"])

if __name__=="__main__":unittest.main()
