"""Read-only layout evidence for packaging and deployment. No disk or device I/O."""
from hashlib import sha256
from struct import unpack_from
from zlib import crc32

from board_dtb import require
from review_dz432 import OBSERVED, SECTOR, partition_name

SIZE = 16384
MAX_SECTORS = 1 << 64


def read_mbr(raw):
    """Parse one Sunxi softw411 copy. High word precedes low word on disk."""
    require(len(raw) == SIZE and raw[8:16] == b"softw411", "Not a full Sunxi MBR")
    check, version, _, copies, index, count = unpack_from("<II8sIII", raw)
    require(crc32(raw[4:]) == check and 1 <= count <= 120, "Bad CRC or partition count")
    sizes, starts = {}, {}
    end = 0
    for i in range(count):
        off = 32 + 128*i
        hi, lo, length_hi, length_lo = unpack_from("<4I", raw, off)
        begin, length = (hi << 32) | lo, (length_hi << 32) | length_lo
        label = raw[off+32:off+48].split(b"\0", 1)[0].decode("ascii")
        name = partition_name(label)
        require(begin >= end and begin + length <= MAX_SECTORS and name not in sizes,
                "Overlapping, duplicate or overflowing partition")
        require(length or (i == count-1 and name == "UDISK"), "Empty fixed partition")
        sizes[name] = length * SECTOR
        starts[name] = begin
        end = begin + length
    return {"version": version, "copies_field": copies, "index_field": index,
            "crc32_ok": True, "bytes_by_name": sizes, "starts_lba": starts}


def package(data):
    """IMAGEWTY item table. Only report structural metadata and MBR/GPT subtypes."""
    if len(data) < 1024 or data[:8] != b"IMAGEWTY":
        return {"status": "not_recognized", "items": []}
    version, size = unpack_from("<II", data, 8)
    declared, = unpack_from("<Q", data, 24)
    stride, count, offset = unpack_from("<III", data, 56)
    out = {"version": version, "header_size": size, "declared_bytes": declared,
           "stride": stride, "count": count, "table_offset": offset,
           "items": [], "status": "unverified"}
    end = offset + stride*count
    # The pinned 6521 v3 header reports 96 bytes within its 1024-byte block.
    # Use the independently validated itemoffset, never size, to locate entries.
    if (version != 0x300 or size not in (96, 1024) or stride != 1024 or offset != 1024
            or not 1 <= count <= 4096 or not end <= declared <= len(data)):
        return out
    for pos in range(offset, end, stride):
        label = data[pos+16:pos+32]
        if label not in (b"1234567890___MBR", b"1234567890___GPT"):
            continue
        stored, length, start = unpack_from("<QQQ", data, pos+292)
        if not (end <= start < declared and 0 < length <= stored <= declared-start):
            out["status"] = "invalid_item"
            out["items"] = []
            return out
        out["items"].append({"kind": label[-3:].decode("ascii"), "offset": start,
                             "file_bytes": length, "stored_bytes": stored})
    out["status"] = "parsed"
    return out


def inspect(data, positions, tables):
    """Join valid candidates by file offset. Sizes alone cannot identify a board."""
    header = package(data)
    out = {"package": header, "mbr_copies": [], "layouts": [], "actual_media_bytes": None,
           "runtime_resize_verified": False, "installation_allowed": False}
    for hit in positions(data, b"softw411"):
        start = hit - 8
        if start < 0 or len(data)-start < SIZE:
            continue
        raw = data[start:start+SIZE]
        try:
            mbr = read_mbr(raw)
        except ValueError:
            continue
        require(len(out["mbr_copies"]) < 16, "Too many Sunxi MBRs")
        sizes, starts = mbr.pop("bytes_by_name"), mbr.pop("starts_lba")
        layout = {"bytes_by_name": sizes, "starts_lba": starts}
        if layout not in out["layouts"]:
            out["layouts"].append(layout)
        mbr.update(offset=start, sha256=sha256(raw).hexdigest(), layout=out["layouts"].index(layout))
        out["mbr_copies"].append(mbr)
    for layout in out["layouts"]:
        sizes = layout["bytes_by_name"]
        layout["observed_names_present"] = OBSERVED.issubset(sizes)
        layout["matching_gpt_offsets_except_last_size"] = [
            t["offset"] for t in tables
            if list(sizes)[-1] == "UDISK" and list(sizes) == list(t["bytes_by_name"])
            and all(t["bytes_by_name"][n] == sizes[n] for n in list(sizes)[:-1])]
    for item in header["items"]:
        start, end = item["offset"], item["offset"] + item["file_bytes"]
        item["mbr_offsets"] = [m["offset"] for m in out["mbr_copies"]
                               if start <= m["offset"] and m["offset"]+SIZE <= end]
        item["primary_gpt_at_start"] = any(t["offset"] == start for t in tables)
    return out
