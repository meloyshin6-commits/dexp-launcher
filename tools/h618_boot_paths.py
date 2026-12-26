"""Describe conditional branches of the public sun50iw9 BSP on FDT data only.

No hardware detection or image patching. Model the early overlay and the later
kernel handoff independently. The latter can replace the working tree.
"""
from struct import unpack_from

import board_dtb as dt


def choices(tree):
    aliases = tree.get("/aliases", {})
    def resolve(key):
        paths = dt.strings(aliases.get(key))
        if len(paths) == 1 and paths[0].startswith("/") and paths[0] in tree:
            return paths[0]
    power = resolve("pmu0")
    comp = dt.strings(tree.get(power, {}).get("compatible"))
    # The reference loader uses strstr on one C string, not a match of the PCB label.
    name = comp[0] if comp and comp[0].startswith("x-powers,axp") else None
    emmc = {}
    for key in ("mmc2", "sunxi-mmc2"):
        path = resolve(key)
        if not path or path.rsplit("/", 1)[-1] != "sdmmc@4022000":
            continue
        if not any(s.startswith("allwinner,sunxi-mmc") for s in
                   dt.strings(tree[path].get("compatible"))):
            continue
        emmc[key] = {"path": path, "input": dt.strings(tree[path].get("status")) or ["unspecified"],
                     "if_emmc2_detected_and_fixup_succeeds": "okay"}
    return {"pmu0_binding": name, "if_normal_boot_and_valid_overlay": {
            chip: ("unknown" if name is None else
                   "skip" if chip in name else "attempt_overlay")
            for chip in ("axp1530", "axp806")},
            "if_kernel_tree_retains_aliases": emmc,
            "actual_bootloader": "unverified", "detected_pmic": None,
            "sd_card_emmc_state": "unknown", "installation_allowed": False}


def embedded(data, positions):
    """Link validated DTB candidates to raw Android v3/v4 headers and v0 tables."""
    result = {"vendor_boot": [], "dt_tables": []}
    for start in positions(data, b"VNDRBOOT"):
        if len(data) - start < 2112:
            continue
        version, page = unpack_from("<II", data, start + 8)
        size, length = unpack_from("<II", data, start + 2096)
        if size != {3: 2112, 4: 2128}.get(version) or not 512 <= page <= 65536 or page & (page-1):
            continue
        ramdisk, = unpack_from("<I", data, start+24)
        offset = start + dt.aligned(size,page) + dt.aligned(ramdisk,page)
        if not (0 < length <= dt.MAX_REGION and offset + length <= len(data)):
            continue
        try:
            blobs = dt.trees(data[offset:offset+length])
        except ValueError:
            continue
        result["vendor_boot"].append({"offset": start, "version": version, "dtb_offset": offset,
                                      "trees": [b["sha256"] for b in blobs]})
        dt.require(len(result["vendor_boot"]) <= 16, "Too many vendor headers")
    for start in positions(data, dt.TABLE):
        if len(data)-start < 32:
            continue
        size = dt.word(data, start+4)
        if not 32 <= size <= min(dt.MAX_REGION, len(data)-start):
            continue
        try:
            blobs = dt.trees(data[start:start+size])
        except ValueError:
            continue
        result["dt_tables"].append({"offset": start,
                                    "entries": [{k: b[k] for k in ("sha256", "table_id", "table_rev")}
                                                for b in blobs]})
        dt.require(len(result["dt_tables"]) <= 16, "Too many DT tables")
    return result
