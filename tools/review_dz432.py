"""Offline comparison of DZ-432 board files. No flashing, mounting or installation."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import unpack_from
from zlib import crc32

from board_dtb import MAX_REGION, require, trees, vendor_trees
from review_h618 import load_manifest

# The on-device report is filtered. Other partition names are not contradictions.
PAIRED = ("boot", "vendor_boot", "dtbo", "vbmeta")
OBSERVED = {"super"} | {p + suffix for p in PAIRED for suffix in ("_a", "_b")}
SECTOR = 512
# StatFs(getFilesDir()) was displayed to one decimal place as 25.7 GiB.
DATA_MIN = 2565 * (1 << 30) // 100
REFERENCES = Path(__file__).resolve().parents[1] / "firmware/dz432-reference.json"
# Markings on this DZ-432 and observations from its stock system. These describe
# the destination, never the origin or compatibility of a supplied file.
PHYSICAL_TARGET = {
    "pcb": "JH-H618-DZ-432-B4-V1.0", "pcb_code": "20250825", "soc": "H618",
    "dram_marking": "D9PQL", "dram_packages": 8, "emmc": "KLMBG2JETD-B041",
    "emmc_name": "BJTD4R", "radio": "AW869A", "pmic": "AXP313A", "display": "FD650B-S",
    "stock_build": "DZ-432_TVM1_261013", "sdio": ["544A:0146", "5449:0145"],
}
RADIO_LIMIT = 4 << 20
# aic_bsp_8800d.c, AICBSP_CPMODE_WORK. U04 uses the same names as U03.
RADIO_TABLES = {
    "U02": {"fmacfw.bin", "fw_adid.bin", "fw_patch.bin", "fw_patch_table.bin"},
    "U03/U04": {"fmacfw.bin", "fw_adid_u03.bin", "fw_patch_u03.bin", "fw_patch_table_u03.bin"},
}
RADIO_FILES = set.union(*RADIO_TABLES.values()) | {"aic_userconfig.txt"}


def read_file(path, limit):
    require(path.is_file() and not path.is_symlink(), "Expected a regular input file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(0 < len(data) <= limit, "Input is empty or too large")
    return data


def partition_name(name):
    require(re.fullmatch(r"[A-Za-z0-9_.-]{1,36}", name), "Invalid partition name")
    return name


def primary_gpt(raw):
    """512-byte sectors. A packaging prefix need not include the disk or backup GPT."""
    require(len(raw) >= 1024 and raw[512:520] == b"EFI PART", "No primary GPT at LBA 1")
    revision, size, check, reserved = unpack_from("<4I", raw, 520)
    require(revision == 0x10000 and 92 <= size <= SECTOR and not reserved, "Invalid GPT header")
    header = bytearray(raw[512:512 + size])
    header[16:20] = bytes(4)
    require(crc32(header) == check, "GPT header CRC mismatch")
    current, backup, first, last = unpack_from("<4Q", header, 24)
    lba, count, stride, crc = unpack_from("<QIII", header, 72)
    begin = lba * SECTOR
    end = begin + count * stride
    require(current == 1 and 2 <= lba < first <= last < backup and 1 <= count <= 4096
            and stride >= 128 and (stride & (stride - 1)) == 0
            and end <= min(len(raw), first * SECTOR), "Invalid primary GPT geometry")
    require(crc32(raw[begin:end]) == crc, "GPT entries CRC mismatch")
    parts = {}
    for off in range(begin, end, stride):
        if raw[off:off+16] == bytes(16):
            continue
        start, finish = unpack_from("<QQ", raw, off + 32)
        name = partition_name(raw[off+56:off+128].decode("utf-16le").split("\0", 1)[0])
        require(first <= start <= finish <= last and name not in parts, "Invalid GPT partition")
        parts[name] = (start, finish)
    require(parts, "Empty GPT")
    previous = first - 1
    sizes = {}
    for name, (start, finish) in sorted(parts.items(), key=lambda pair: pair[1]):
        require(start > previous, "Overlapping GPT partitions")
        previous = finish
        sizes[name] = (finish - start + 1) * SECTOR
    return {"bytes_by_name": sizes, "primary_crc_ok": True, "backup_checked": False,
            "declared_disk_bytes": (backup + 1) * SECTOR}


def fex_size(text):
    # In Allwinner's [partition] sections an unsuffixed integer counts sectors.
    match = re.fullmatch(r"(\d{1,16}(?:\.\d{1,6})?)([BKMG]?)", text)
    require(match, "Invalid FEX size")
    units = {"": SECTOR, "B": 1, "K": 1024, "M": 1 << 20, "G": 1 << 30}
    size = Decimal(match[1]) * units[match[2]]
    require(0 < size < 2**64 and not size % SECTOR, "Unaligned or empty FEX partition")
    return int(size)


def layout(raw):
    parts, current = {}, None
    require(b"\0" not in raw, "Expected text sys_partition.fex")
    for line in raw.decode("utf-8-sig").splitlines() + ["[end]"]:
        line = line.partition(";")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            if current is not None:
                name = partition_name(current.get("name", ""))
                require(name not in parts, "Duplicate FEX partition")
                require("size" in current or name == "UDISK", "Missing FEX size")
                parts[name] = fex_size(current["size"]) if "size" in current else None
            require(re.fullmatch(r"\[\w+\]", line), "Malformed FEX section")
            current = {} if line == "[partition]" else None
        elif current is not None:
            key, sep, value = line.partition("=")
            key = key.strip()
            require(sep and key, "Malformed FEX assignment")
            if key in ("name", "size"):
                require(key not in current, "Repeated FEX field")
                current[key] = value.strip()
    require(parts and all(v is not None for v in list(parts.values())[:-1]), "Invalid FEX layout")
    return parts


def check_layout(sizes, label, issues):
    missing = sorted(OBSERVED - sizes.keys())
    if missing:
        issues.append(f"{label} missing observed partitions: " + ", ".join(missing))
    for part in PAIRED:
        if sizes.get(part + "_a") != sizes.get(part + "_b"):
            issues.append(f"{label} inconsistent A/B pair: {part}")
    if "userdata" in sizes and sizes["userdata"] < DATA_MIN:
        issues.append(f"{label} userdata smaller than observed /data. Check final resized layout")


def radio_inventory(read, issues):
    """Compare one location at a time. Never infer the silicon revision from filenames."""
    bpi = {Path(p).name: digest for p, (group, _, digest) in load_manifest().items()
           if group == "sdio-firmware"}
    radxa = {Path(p).name: digest for p, digest in
             json.loads(REFERENCES.read_text())["Radxa"]["files"].items()}
    require(bpi.keys() == radxa.keys() == RADIO_FILES, "Inconsistent radio references")
    found, missing = {}, []
    for name in sorted(bpi):
        data = read(name)
        if data is None:
            missing.append(name)
            continue
        digest = sha256(data).hexdigest()
        matches = [source for source, hashes in (("Apollo", bpi), ("Radxa", radxa))
                   if digest == hashes[name]]
        found[name] = {"sha256": digest, "matches": matches}
    if not found:
        issues.append("No recognized radio filenames")
    singles = {item["matches"][0] for item in found.values() if len(item["matches"]) == 1}
    if len(singles) > 1:
        issues.append("Radio files match different reference sets. Check vendor provenance")
    gaps = {label: sorted(names - found.keys()) for label, names in RADIO_TABLES.items()}
    if found and all(gaps.values()):
        issues.append("No complete AIC8800D working-mode filename set in this location")
    matches = [source for source in ("Apollo", "Radxa")
               if not missing and all(source in item["matches"] for item in found.values())]
    return {"files": found, "absent_from_directory": missing, "chip_revision": "unknown",
            "missing_by_table": gaps, "full_reference_matches": matches}


def radio_files(folder, issues):
    require(folder.is_dir() and not folder.is_symlink(), "Expected a radio firmware directory")

    def read(name):
        path = folder / name
        if not path.exists() and not path.is_symlink():
            return None
        return read_file(path, RADIO_LIMIT)

    return radio_inventory(read, issues)


def check_trees(report, issues):
    """Check each described tree without guessing which overlays the loader chooses."""
    if "overlays" in report:
        if not all(tree["overlay"] for tree in report["overlays"]):
            issues.append("Unrecognized overlay structure")
        base_chips = {chip for tree in report.get("base", []) for chip in tree["pmic"]}
        overlay_chips = {chip for tree in report["overlays"] for chip in tree["pmic"]}
        if base_chips and overlay_chips - base_chips:
            issues.append("Overlay changes power controller binding. Check actual overlay selection")
    for group in ("base", "overlays"):
        for index, tree in enumerate(report.get(group, [])):
            for path, node in tree["power_nodes"].items():
                if node["axp313a_evidence"] == "other":
                    issues.append(f"{group}[{index}] {path} names {node['compatible'][0]}. "
                                  "Check against photographed AXP313A and effective tree")
    for entry in report.get("base", []):
        if entry.get("reference"):
            issues.append("Known TX68 reference DTB. No verified DZ-432 provenance")
        if not entry["same_dt_strings_only"]:
            issues.append("Base tree differs from the observed DT model or compatible strings")
        for node, properties in entry.get("controllers", {}).items():
            if node.endswith("/sdmmc@4022000") and properties["status"] == ["disabled"]:
                issues.append("eMMC controller disabled in base DTB. Check effective tree")


def review(*, dtb=None, vendor_boot=None, dtbo=None, gpt=None, fex=None, radio=None):
    require(any((dtb, vendor_boot, dtbo, gpt, fex, radio)) and not (dtb and vendor_boot),
            "Specify board files and choose only one base tree source")
    issues = []
    report = {"physical_target": PHYSICAL_TARGET, "board_revision": "unverified",
              "usb_ready": False, "issues": issues,
              "overlays_applied": False, "device_tested": False}
    if vendor_boot:
        require(vendor_boot.is_file() and not vendor_boot.is_symlink(), "Expected a vendor_boot file")
        with vendor_boot.open("rb") as stream:
            report["base"] = vendor_trees(stream)
    elif dtb:
        report["base"] = trees(read_file(dtb, MAX_REGION))
    if dtbo:
        report["overlays"] = trees(read_file(dtbo, MAX_REGION))
    check_trees(report, issues)
    if radio:
        report["radio"] = radio_files(radio, issues)
    if gpt:
        raw = read_file(gpt, 4 << 20)
        table = report["gpt"] = primary_gpt(raw)
        table["sha256"] = sha256(raw).hexdigest()
        check_layout(table["bytes_by_name"], "GPT", issues)
        if table["declared_disk_bytes"] < DATA_MIN:
            issues.append("Declared disk is smaller than observed /data. Check final resized layout")
    if fex:
        raw = read_file(fex, 1 << 20)
        sizes = layout(raw)
        report["layout"] = {"bytes_by_name": sizes, "sha256": sha256(raw).hexdigest()}
        check_layout(sizes, "FEX", issues)
        if gpt:
            actual = table["bytes_by_name"]
            if list(sizes) != list(actual):
                issues.append("Partition names or order differ between FEX and GPT")
            for name, size in sizes.items():
                if size is not None and name in actual and size != actual[name]:
                    issues.append("FEX/GPT size mismatch: " + name)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    base = parser.add_mutually_exclusive_group()
    base.add_argument("--dtb", type=Path, help="Raw DTB or concatenated DTBs")
    base.add_argument("--vendor-boot", type=Path, help="Android v3/v4 vendor_boot.img")
    parser.add_argument("--dtbo", type=Path, help="Separate overlay or uncompressed Android v0 table")
    parser.add_argument("--gpt", type=Path, help="Primary GPT prefix with LBA 0, max 4 MiB")
    parser.add_argument("--fex", type=Path, help="Allwinner text sys_partition.fex")
    parser.add_argument("--radio", type=Path, help="Flat directory of AIC working-mode files")
    try:
        result = review(**vars(parser.parse_args()))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 2 if result["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
