"""Read a DZ-432 configuration subset or an Android target-files ZIP, never a live device."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from review_dz432 import PHYSICAL_TARGET, RADIO_FILES, RADIO_LIMIT, radio_inventory
from stock_dz432 import compare_props, driver_info, property_pair

TEXT_LIMIT = 1 << 20
DRIVER_LIMIT = 32 << 20
DRIVER_BUDGET = 128 << 20
MEDIA_NAME = r"media_codecs(?:_[A-Za-z0-9_.-]+)?\.xml"
# Diagnostics 1.1, pages 6 and 7 on DZ-432_TVM1_261013. A name listed
# with the HW flag does not tell us which decoder a player actually opens.
STOCK_HW = {
    "video/avc": "OMX.allwinner.video.decoder.avc",
    "video/hevc": "OMX.allwinner.video.decoder.hevc",
    "video/x-vnd.on2.vp9": "OMX.allwinner.video.decoder.vp9",
    "video/x-vnd.on2.vp8": "OMX.allwinner.video.decoder.vp8",
    "video/mpeg2": "OMX.allwinner.video.decoder.mpeg2",
}
VIDEO_TYPES = set(STOCK_HW) | {"video/av01", "video/dolby-vision"}
TVM_RIGHT_SCAN = 106
# Android InputDevice.cpp formats the ids as lower-case hex. Retain the exact
# case to avoid implying that a differently named file would be selected.
REMOTE = r"(?:Vendor_1d5a_Product_c081(?:_Version_[a-f0-9]{4})?|TVM_Remote_Keyboard)\.kl"
MODULE = (r"(?:aic8800_(?:bsp|fdrv|btlpm)|bluetooth|8250(?:_core|_base)?|mali_kbase|r8152|ehci[-_]sunxi|"
          r"ohci[-_]sunxi|sunxi[-_]hci|sunxi_rfkill|sunxi_usbc|gpio[-_]sunxi|fd650|cedar_ve)"
          r"\.ko(?:\.(?:gz|xz|zst))?")
LIB = (r"(?:libbt-aic|egl/libGLES_mali|hw/(?:gralloc|hwcomposer|audio\.primary|hdmi_cec|vulkan)\.apollo"
       r"|lib(?:Omx[Vv]dec|vdecoder|videoengine|MemAdapter|VE|cdc_base))\.so")
PART = r"(?:(?:VENDOR|ODM|SYSTEM|SYSTEM/vendor|VENDOR/odm|vendor|odm|system|system/vendor|vendor/odm)/)?"
KERNEL = (r"(?:(?:VENDOR_DLKM|ODM_DLKM|VENDOR_RAMDISK|vendor_dlkm|odm_dlkm|vendor_ramdisk|"
          r"VENDOR|SYSTEM/vendor|vendor|system/vendor|SYSTEM|system|ODM|odm)/)?lib/modules/(?:[A-Za-z0-9_+.-]+/){0,4}")
KINDS = {
    "stock_properties": re.compile(r"(?:(?:SYSTEM|VENDOR|SYSTEM/vendor|system|vendor|system/vendor)/)?build\.prop"),
    "media": re.compile(PART + r"(?:etc/)?" + MEDIA_NAME),
    "fstab": re.compile(PART + r"(?:etc/)?fstab\.(?:sun50iw9p1|apollo|exdroid)"),
    "keylayouts": re.compile(PART + r"(?:usr/keylayout/|keylayout/)?" + REMOTE),
    "init_modules": re.compile(PART + r"(?:etc/init/(?:hw/)?)?init\.(?:sun50iw9p1|secondmodules)\.rc"),
    "module_lists": re.compile(r"(?:" + KERNEL + r")?modules\.load"),
    "builtin_lists": re.compile(r"(?:" + KERNEL + r")?modules\.builtin"),
    "radio": re.compile(PART + r"(?:(?:etc/)?firmware/)?(?:" + "|".join(map(re.escape, sorted(RADIO_FILES))) + ")"),
    "binary_paths": re.compile(r"(?:" + KERNEL + MODULE + "|" + PART + "lib(?:64)?/" + LIB +
                               "|" + MODULE + r"|libbt-aic\.so|libGLES_mali\.so)"),
}


class NoDTD(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("Unsupported media XML document type")


def codec_info(data, path, names):
    # Real Android XML often has a commented-out DTD and sample decoders.
    try:
        root = ET.fromstring(data, parser=ET.XMLParser(target=NoDTD()))
    except (ET.ParseError, LookupError) as exc:
        raise ValueError("Unreadable XML in " + path) from exc
    if root.tag not in ("MediaCodecs", "Included"):
        raise ValueError("Unexpected codec root in " + path)
    includes = [item.get("href", "") for item in root.iter("Include")]
    if any(not re.fullmatch(MEDIA_NAME, name) for name in includes):
        raise ValueError("Unsupported codec include in " + path)
    missing = sorted({name for name in includes if str(Path(path).with_name(name)) not in names})
    rows = []
    for codec in root.findall("./Decoders/MediaCodec"):
        for item in [codec] + codec.findall("Type"):
            mime = codec.get("type") if item is codec else item.get("name")
            if mime not in VIDEO_TYPES:
                continue
            limits = {}
            for limit in item.findall("Limit"):
                key = limit.get("name", "")
                if key in ("size","block-size","blocks-per-second","bitrate","frame-rate") or \
                        key.startswith(("performance-point-", "measured-frame-rate-")):
                    limits[key] = limit.get("value") or limit.get("range") or (
                        limit.get("min", "") + "-" + limit.get("max", ""))
            row = {"name": codec.get("name"), "type": mime, "limits": limits,
                   "update": codec.get("update") in ("true", "1")}
            block = re.fullmatch(r"([1-9][0-9]{0,4})x([1-9][0-9]{0,4})", limits.get("block-size",""))
            rate = re.fullmatch(r"(?:[0-9]*)-([0-9]{1,18})", limits.get("blocks-per-second",""))
            if block and rate:
                w, h = map(int, block.groups())
                row["blocks_per_second_1080p60"] = ((1920+w-1)//w) * ((1080+h-1)//h) * 60
                row["declared_max_blocks_per_second"] = int(rate[1])
            rows.append(row)
    # A performance-only update is not itself a decoder declaration. Never
    # pool separate XML files to infer what is installed or selected at runtime.
    matches = {row["type"]: row["name"] for row in rows
               if not row["update"] and row["type"] in STOCK_HW
               and row["name"] == STOCK_HW[row["type"]]}
    return {"decoders": rows, "includes": includes, "missing_in_directory": missing,
            "stock_hw_names": matches}


def lines(data):
    for line in data.decode("utf-8-sig").splitlines():
        parts = line.partition("#")[0].split()
        if parts:
            yield parts


def key_layout(data):
    bindings = {}
    for fields in lines(data):
        if fields[0] != "key":
            continue
        usage = fields[1:2] == ["usage"]
        code = 2 if usage else 1
        if len(fields) < code + 2 or not re.fullmatch(r"(?:0[xX][0-9a-fA-F]{1,8}|[0-9]{1,10})", fields[code]):
            raise ValueError("Invalid Android key binding")
        number = int(fields[code], 0)
        identifier = ("usage:" if usage else "") + str(number)
        if identifier in bindings:
            raise ValueError("Duplicate Android key binding")
        bindings[identifier] = fields[code+1]
    binding = bindings.get(str(TVM_RIGHT_SCAN))
    comparison = "not_listed" if binding is None else (
        "match" if binding == "DPAD_RIGHT" else "different")
    return {"bindings": bindings,
            "observed_right": {"device": "TVM Remote Keyboard", "vid_pid": "1D5A:C081",
                               "scan": TVM_RIGHT_SCAN, "keycode": "KEYCODE_DPAD_RIGHT",
                               "comparison": comparison}}


def mount_info(data):
    logical, slotted, usb = set(), set(), False
    for fields in lines(data):
        if len(fields) < 5:
            continue
        flags = set(fields[4].split(","))
        if "logical" in flags:
            logical.add(fields[0])
            if "slotselect" in flags:
                slotted.add(fields[0])
        usb |= any(flag.startswith("voldmanaged=usb") for flag in flags)
    return {"logical": sorted(logical), "slotselect": sorted(slotted), "usb_vold": usb}


def compare_modules(tables):
    """Count shared requirements within a single directory, without a kernel."""
    groups = {}
    for path, table in tables.items():
        groups.setdefault(path.rpartition("/")[0] or ".", []).append(table)
    summaries = {}
    for directory, rows in groups.items():
        first, shared, conflicts = {}, set(), set()
        for table in rows:
            for name, crc in table.items():
                if name in first:
                    shared.add(name)
                    if first[name] != crc:
                        conflicts.add(name)
                else:
                    first[name] = crc
        summaries[directory] = {
            "modules_with_versions": len(rows), "distinct": len(first),
            "shared": len(shared), "conflicts": len(conflicts),
            "compared_to_kernel": False,
        }
    return summaries


def inventory(names, read):
    """Treat each directory independently. A filename does not prove that a driver is loaded."""
    report = {"physical_target": PHYSICAL_TARGET, "usb_ready": False, "device_tested": False,
              "board_revision": "unverified", "remote_tested": False, "hashes": {},
              "media": {}, "fstab": {}, "keylayouts": {}, "radio": {},
              "module_lists": {}, "builtin_lists": {}, "init_modules": {}, "binary_paths": [],
              "stock_properties": {}, "factory_origin_verified": False, "driver_metadata": {}}
    radios = {}
    tables = {}
    total = 0
    remaining = DRIVER_BUDGET
    for path in sorted(names):
        if len(path) > 256 or any(p in ("", ".", "..") for p in path.split("/")):
            continue
        kind = next((k for k, pattern in KINDS.items() if pattern.fullmatch(path)), None)
        if not kind:
            continue
        if kind == "binary_paths":
            report[kind].append(path)
            metadata = report["driver_metadata"]
            if not path.endswith((".ko", ".so")):
                metadata[path] = {"status": "compressed_not_inspected"}
                continue
            data = read(path, min(remaining, DRIVER_LIMIT))
            if data is None:
                metadata[path] = {"status": "size_limit"}
                continue
            remaining -= len(data)
            metadata[path] = driver_info(path, data, tables)
            continue
        data = read(path, RADIO_LIMIT if kind == "radio" else TEXT_LIMIT)
        total += len(data)
        if total > 32 << 20 or len(report["hashes"]) >= 256:
            raise ValueError("Too much vendor metadata")
        report["hashes"][path] = sha256(data).hexdigest()
        if kind == "stock_properties":
            report[kind][path] = compare_props(path, data)
        elif kind == "radio":
            radios.setdefault(path.rpartition("/")[0] or ".", {})[Path(path).name] = data
        elif kind == "media":
            report[kind][path] = codec_info(data, path, names)
        elif kind == "fstab":
            report[kind][path] = mount_info(data)
        elif kind == "keylayouts":
            report[kind][path] = key_layout(data)
        elif kind == "init_modules":
            # Only record literal requests. Triggers, alternative paths and the
            # return value of insmod cannot be inferred by a static inspection.
            report[kind][path] = [Path(fields[1]).name for fields in lines(data)
                if len(fields) >= 2 and fields[0] == "insmod" and
                re.fullmatch("/vendor/lib/modules/" + MODULE, fields[1])]
        elif kind in ("module_lists", "builtin_lists"):
            # A built-in listing uses .ko names too, but does not require a
            # corresponding separate .ko file in the vendor module directory.
            mods = [Path(fields[0]).name for fields in lines(data)]
            report[kind][path] = [name for name in mods if re.fullmatch(MODULE, name)]
    report["module_symbol_crcs"] = compare_modules(tables)
    report["stock_label_pair"] = property_pair(report["stock_properties"])
    for location, files in radios.items():
        warnings = []
        report["radio"][location] = dict(radio_inventory(files.get, warnings), warnings=warnings)
    return report


def verify_diagnostics(names, read):
    # Both 2.0 and 2.1 use this manifest format. A match only checks the
    # supplied payload against its list, not the authenticity of either.
    manifest = read("SHA256.txt", TEXT_LIMIT).decode("utf-8").splitlines()
    if not manifest or not re.fullmatch(r"VARDEN 2\.[01] \| .*", manifest[0]):
        raise ValueError("Unsupported diagnostics manifest")
    read("Varden-Report.txt", TEXT_LIMIT)  # Require a regular file with a valid ZIP CRC.
    counts = {"copy": 0, "filtered": 0, "hash only": 0, "unavailable": 0, "size limit": 0}
    seen, payload = set(), set()
    remaining = 20 << 20
    for line in manifest[1:]:
        parts = line.split(" | ")
        if len(parts) not in (2, 3):
            raise ValueError("Invalid diagnostics row")
        path, kind = parts[:2]
        if (kind not in counts or path in seen or not re.fullmatch(r"[A-Za-z0-9._+/-]+", path)
                or path.split("/")[0] not in {"system", "vendor", "odm", "vendor_dlkm"}
                or any(p in ("", ".", "..") for p in path.split("/"))):
            raise ValueError("Unexpected diagnostics entry")
        seen.add(path)
        counts[kind] += 1
        if kind in ("size limit", "unavailable"):
            if len(parts) != 2:
                raise ValueError("Unexpected diagnostics status")
            continue
        if len(parts) != 3 or not re.fullmatch("[0-9a-f]{64}", parts[2]):
            raise ValueError("Invalid diagnostics digest")
        if kind == "hash only":
            continue
        if path not in names:
            raise ValueError("Missing diagnostics copy")
        data = read(path, remaining)
        if not data or sha256(data).hexdigest() != parts[2]:
            raise ValueError("Invalid diagnostics copy or SHA-256 mismatch")
        remaining -= len(data)
        payload.add(path)
    if payload != names - {"SHA256.txt", "Varden-Report.txt"}:
        raise ValueError("Unlisted diagnostics copy")
    return {"verified_copies": len(payload), "entries": counts}


def from_zip(z):
    names = {entry.filename for entry in z.infolist() if not entry.is_dir()}
    if len(names) != sum(not entry.is_dir() for entry in z.infolist()):
        raise ValueError("Duplicate ZIP paths")

    def regular(info):
        return not (info.flag_bits & 1) and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)

    def read(path, limit):
        info = z.getinfo(path)
        if KINDS["binary_paths"].fullmatch(path) and info.file_size > limit:
            return None
        if not regular(info) or info.file_size > limit or (not info.file_size and
                Path(path).name not in ("modules.load", "modules.builtin")):
            raise ValueError("Invalid vendor metadata: " + path)
        return z.read(info)
    checks = None
    if "Varden-Report.txt" in names:
        if "SHA256.txt" not in names:
            raise ValueError("Missing diagnostics manifest")
        checks = verify_diagnostics(names, read)
    result = inventory({p for p in names if not KINDS["binary_paths"].fullmatch(p)
                        or (regular(z.getinfo(p)) and z.getinfo(p).file_size)}, read)
    if checks is not None:
        result["diagnostics_integrity"] = checks
    return result


def read_selected(source, limit):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Invalid vendor metadata: " + source.name)
    if source.stat().st_size > limit:
        if source.name.endswith((".ko", ".so")):
            return None
        raise ValueError("Invalid vendor metadata: " + source.name)
    with source.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit or (not data and source.name not in ("modules.load", "modules.builtin")):
        raise ValueError("Unexpected vendor metadata length")
    return data


def inspect(path):
    if path.is_symlink():
        raise ValueError("Expected a local copy, not a link")
    if path.is_file() and any(pattern.fullmatch(path.name) for pattern in KINDS.values()):
        # A phone can transfer just one file. Never look for neighbouring files:
        # unprovided XML includes should remain visible as missing evidence.
        report = inventory({path.name}, lambda name, limit: read_selected(path, limit))
    elif path.is_file():
        with ZipFile(path) as z:
            report = from_zip(z)
    elif path.is_dir():
        names = set()
        for here, subdirs, files in os.walk(path, followlinks=False):
            folder = Path(here).relative_to(path)
            if len(folder.parts) >= 8:
                subdirs.clear()
            for name in files:
                relative = str(folder / name)
                if KINDS["binary_paths"].fullmatch(relative):
                    source = path / relative
                    if source.is_symlink() or not source.is_file() or not source.stat().st_size:
                        continue
                names.add(relative)
            if len(names) > 100000:
                raise ValueError("Use a smaller vendor subset")

        report = inventory(names, lambda name, limit: read_selected(path / name, limit))
    else:
        raise ValueError("Expected a single configuration, directory or ZIP of copied vendor files")
    if not report["hashes"] and not report["binary_paths"]:
        raise ValueError("No recognized vendor inputs")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    try:
        print(json.dumps(inspect(parser.parse_args().source), indent=2))
    except (BadZipFile, ValueError, RuntimeError, EOFError, OSError) as exc:
        parser.error(str(exc))
